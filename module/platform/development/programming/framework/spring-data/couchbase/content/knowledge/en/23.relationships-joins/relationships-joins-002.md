# One-to-One, One-to-Many, and Many-to-Many Relationships in Spring Data Couchbase

In relational databases, we typically represent **one-to-one (1:1)**, **one-to-many (1:N)**, and **many-to-many (N:M)** relationships using primary keys, foreign keys, and join tables. In Couchbase, these relationship types still exist in the **business domain**, but storage does not necessarily mean one table/document per entity. Depending on access patterns, a relationship can be modeled as an **embedded object**, an **embedded array**, a **referenced document ID**, or a **link document (edge/membership)**.

The key point: **cardinality tells you how many related objects exist; it does not dictate the storage model**. A customer with exactly one UI configuration can embed that configuration into the profile. Likewise one-to-one, data requiring separate permissions and a different deletion lifecycle may belong in an independent collection. An order with a few line items usually fits an embedded array, whereas a team with millions of members cannot be managed effectively as an ever-growing array of IDs.

This lesson belongs to the **Relationships and JOINs** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate` and SQL++, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs. The goal is to translate cardinality concepts into a data design that is **business-correct, efficient for reads and writes, and sustainable over time**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify 1:1, 1:N, and N:M at the business level and distinguish them from document organization in Couchbase.
2. Choose embedding, reference IDs, or link documents based on count, lifecycle, read/write frequency, consistency requirements, and authorization.
3. Design schemas and deterministic IDs to traverse relationships in both directions; avoid unbounded arrays and hard-to-sync relationship copies.
4. Write SQL++ using `UNNEST`, `ANY ... SATISFIES`, `JOIN ... ON KEYS`, and link-collection queries; recognize when a single KV read suffices.
5. Map documents via `@Document`, `@Scope`, `@Collection`, `@Id`, `@Version`, and Spring Data Couchbase repositories.
6. Design indexes aligned with `WHERE`, `ORDER BY`, and bidirectional access paths, verifying them with `system:indexes` and `EXPLAIN`.
7. Define policies for creating/deleting relationships, uniqueness, two-way synchronization, CAS, transactions, TTL, eventual consistency, and handling missing references.
8. Plan a model migration when real-world cardinality outgrows initial expectations.

## 2. Cardinality Is a Business Rule, Not an Index Definition

### 2.1. Three Relationship Types

| Type | Example | Meaning |
| --- | --- | --- |
| **1:1** | A customer has at most one notification preference set | For each customer, at most one active preferences record exists |
| **1:N** | An order has many line items | Each line belongs to one order; an order contains many lines |
| **N:M** | A user belongs to many teams; each team has many users | Neither side exclusively owns a record of the other |

These are logical rules. Couchbase does not treat `customerId` as a foreign key, does not enforce that only one preferences record exists when an application writes a document, and does not automatically delete line items when an order is deleted. Cardinality and existence invariants must be **enforced through ID design, write operations, validation, transactions, or appropriate reconciliation processes**.

### 2.2. Separate "One vs. Many" from "Few vs. Very Many"

Two relationships are both 1:N:

- An order has at most 20 line items, and the order detail view always loads all 20 lines.
- A team can have 2 million members; the API must paginate and continuously update membership.

The first relationship can embed an array. The second needs a separate membership collection or an appropriately partitioned data model. Therefore, additional parameters to ask include:

- **Actual cardinality:** average, p95, maximum, and growth rate over time.
- **Read direction:** parent→child, child→parent, or both; is pagination needed?
- **Write unit:** update the whole aggregate or update individual children independently?
- **Change frequency:** are child fields updated continuously?
- **Lifecycle:** are children deleted with the parent, or do they have separate retention?
- **Freshness and atomicity:** must an update appear immediately on both sides?
- **Access control:** do the two sides have different data protection levels?

### 2.3. Quick Selection Matrix

| Criterion | Embedded Object/Array | Document ID Reference | Link Document |
| --- | --- | --- | --- |
| Reading small aggregates | Very convenient, one KV read | May require multiple reads | Usually unnecessary |
| Independent element updates | Contention on parent document | Each document has its own CAS | Each relationship has its own lifecycle |
| Unbounded growth | Unsuitable | Suitable when children are stored separately | Suitable for large N:M |
| Reverse lookup child → parent | Needs field/array index if queried | Index on `parentId` or KV by ID | Directional indexes on `leftId`/`rightId` |
| Atomicity | Single mutation of one document | Multiple documents require coordination | Creating/deleting edges needs identity and control |
| Data duplication | Can be low for an aggregate | Usually minimal duplication | Edge holds relationship metadata |
| Independent permissions/retention | Harder | Clearer | Can be managed per relationship collection |

No cell is an absolute mandate: even a small aggregate containing data that requires independent deletion still has a valid reason to use a separate collection.

## 3. Running Model: Customers, Orders, and Collaboration Teams

Assume the `commerce` bucket contains the following scopes and collections:

```text
commerce
├── crm
│   ├── customers
│   └── customer_preferences
├── sales
│   ├── orders
│   └── order_lines
└── collaboration
    ├── users
    ├── teams
    └── memberships
```

Business access paths:

```mermaid
flowchart LR
    C["Customer"] -->|"1:1"| P["Preferences"]
    O["Order"] -->|"1:N"| L["Order lines"]
    U["Users"] -->|"1:N"| M["Membership documents"]
    T["Teams"] -->|"1:N"| M
```

The two arrows from `Users` and `Teams` to `Memberships` represent an N:M relationship decomposed into **two 1:N relationships via a link collection**; they do not mean a user or team stores all memberships inside an array.

Sample IDs:

```text
customer::TENANT-A::C-42
preferences::TENANT-A::C-42
order::TENANT-A::1001
line::TENANT-A::1001::L1
user::TENANT-A::U-9
team::TENANT-A::T-3
membership::TENANT-A::T-3::U-9
```

These sample IDs illustrate tenant boundaries and deterministic relationship addressing. In practice, choose escaping/canonicalization rules or component encoding to prevent collisions when values contain delimiters. Never treat a tenant-prefixed ID as an authorization mechanism.

## 4. One-to-One Relationships: Embed or Separate Document?

### 4.1. Same Lifecycle, Same Read Path: Embed Object

If each customer has a small display configuration object rarely accessed on its own:

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "displayName": "Nguyen An",
  "preferences": {
    "language": "vi",
    "timezone": "Asia/Ho_Chi_Minh",
    "emailNotifications": true
  }
}
```

The customer document ID in `commerce.crm.customers` is `customer::TENANT-A::C-42`. Embedded `preferences` can be read alongside the customer with a single KV `findById`.

Benefits:

- One document holds the state displayed together.
- No extra repository or extra KV read for preferences.
- When saving **one document** succeeds, state within that mutation cannot split into two partially updated records.

Limitations:

- Updating preferences can contend on CAS with editing customer profile fields.
- Access permissions or TTL for preferences cannot be controlled as independently as a separate document.
- If preferences grow into a large object or require independent change history, the initial model may no longer fit.

### 4.2. Different Lifecycle or Permissions: Split 1:1

A separated model:

```json
{
  "_class": "customerPreferences",
  "tenantId": "TENANT-A",
  "customerId": "customer::TENANT-A::C-42",
  "language": "vi",
  "emailNotifications": true,
  "updatedAt": "2026-11-20T10:00:00Z"
}
```

Stored in `commerce.crm.customer_preferences` with deterministic ID `preferences::TENANT-A::C-42`. Knowing the customer ID, the application can **compute the preferences ID** and read via KV directly without a secondary index.

The "one preferences document per customer" ID pattern makes uniqueness easy to enforce **if the application uses insert-if-absent and all writers follow the same ID convention**. Couchbase does not automatically make `customerId` a unique constraint just because the document contains it.

Comparison:

| Decision | Embedded Preferences | Separate Preferences |
| --- | --- | --- |
| Read full profile | One KV read | Possibly two KV reads |
| Edit preferences only | Updates customer document | Updates preferences document |
| Conflict handling | Shared customer CAS | Independent CAS on preferences |
| Separate TTL or deletion | Must operate on entire customer | Can manage preferences document independently |
| Separate index/query on preferences | Query nested fields of customer | Index preferences collection if querying by attributes |

### 4.3. 1:1 Does Not Mean Both Sides Always Exist

At registration time, a customer may not have preferences yet. That is a **0..1** relationship on the preferences side, even though the maximum cardinality remains one. The service must decide:

- Create default preferences upon customer creation, or lazily on first configuration?
- If preferences do not yet exist, return defaults or an error?
- If the customer is deleted, should preferences be deleted/expired per retention policy?
- If updating both related documents requires atomicity, is a transaction needed?

Never assume deleting a Customer document triggers a cascade delete for preferences.

### 4.4. Do Not Use 1:1 to Mimic Foreign Keys Unconditionally

Sensitive payment details, large verification files, or records with separate retention may warrant splitting even when cardinality is one. The primary driver is **independent permissions/lifecycle/writes**, not child count.

Conversely, small, rarely changed display settings do not need a new collection simply because they live in two separate Java classes. In Spring Data Couchbase, a Java class nested inside an entity maps cleanly into a JSON object.

## 5. Small One-to-Many Relationships: Embedded Arrays in an Aggregate

An order has at most a few dozen line items, and the detail view almost always returns all of them:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "customerId": "customer::TENANT-A::C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "items": [
    {
      "lineId": "L1",
      "productId": "product::SKU-42",
      "unitPriceAtPurchase": 350000,
      "quantity": 2
    },
    {
      "lineId": "L2",
      "productId": "product::SKU-18",
      "unitPriceAtPurchase": 800000,
      "quantity": 1
    }
  ],
  "total": 1500000
}
```

Order ID: `order::TENANT-A::1001` in `commerce.sales.orders`.

Embedding is appropriate when:

- Each item belongs to only one order.
- Item count has a **business upper bound** and will not grow indefinitely.
- Displaying the order requires all items.
- Modifying items is typically part of modifying the order aggregate.
- Address, purchase-time unit price, and quantity must remain consistent at order-save time.

### 5.1. Reading the Aggregate via KV

```java
SalesOrder order = orderRepository
    .findById("order::TENANT-A::1001")
    .orElseThrow();
```

When the document embeds the `items` array, a single KV lookup by ID returns the entire order. No SQL++ `JOIN` between the order and its lines is needed, because the lines are **not independent documents**.

### 5.2. Querying Parent Documents by Array Elements

Find orders containing at least one item for a product:

```sql
SELECT META(o).id AS orderId, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY i IN o.items
      SATISFIES i.productId = "product::SKU-42"
      END;
```

`ANY ... SATISFIES` checks for the existence of a matching item; a qualifying order still appears as **one document in the result**, even if multiple items share the same `productId`.

If this query runs frequently on a large collection, consider an array index:

```sql
CREATE INDEX ix_orders_tenant_item_product
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    DISTINCT ARRAY i.productId FOR i IN items END
);
```

Array indexes can generate many entries per document. Measure array length, distinct values, and write overhead when `items` changes; do not create an array index merely because the JSON contains an array.

### 5.3. Expanding Elements into Rows with `UNNEST`

```sql
SELECT META(o).id AS orderId,
       i.lineId,
       i.productId,
       i.quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
  AND i.productId = "product::SKU-42";
```

With two items sharing the same product ID, `UNNEST` can return **two rows**, whereas `ANY` selects the order once. This is a cardinality difference in the **query result**, not a change in storage layout.

### 5.4. Be Careful with Pagination After `UNNEST`

If the UI asks for "the 20 newest orders," never assume:

```sql
SELECT META(o).id AS orderId, i.lineId
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
LIMIT 20;
```

returns 20 orders. Here `LIMIT 20` caps **20 item rows after UNNEST**; a single order with 20 items can fill the entire page. Paginate at the order level first, then expand items as dictated by the API contract.

### 5.5. Single-Document Atomicity Boundaries and CAS

When modifying `items` and `total` within the same document, a successful mutation persists a consistent aggregate state. Still, if two concurrent requests read the same old order and modify different items, lost updates can occur if the application overwrites unchecked.

`@Version`/CAS or appropriate mutation APIs can detect or execute concurrent updates as supported by your Couchbase version. CAS **does not automatically decide how to merge two item lists**; the application must retry and re-verify invariants such as `total = sum(unitPrice × quantity)`.

## 6. Large One-to-Many Relationships: Split Child Documents and Store `parentId`

An order can generate tens of thousands of shipping events, or a team can have vast numbers of tasks. If every event is embedded in the parent array:

- The parent document bloats over time and risks hitting size limits.
- Every request appending an event contends on writing the same document.
- Reading the 20 latest events may require reading unnecessary data.
- Per-event TTL, pagination, search, and retention become difficult to manage.

Place events in `commerce.sales.order_events`:

```json
{
  "_class": "orderEvent",
  "tenantId": "TENANT-A",
  "orderId": "order::TENANT-A::1001",
  "eventType": "PACKAGE_DISPATCHED",
  "eventTime": "2026-11-21T08:00:00Z",
  "sequence": 103
}
```

The event's own ID can be `event::TENANT-A::1001::103` when sequence numbers are allocated reliably. Ensure sequences do not collide and retries are handled; if events already have an upstream business ID, that ID can be used.

### 6.1. Querying from Parent to Child

```sql
SELECT META(e).id AS eventId,
       e.eventType,
       e.eventTime,
       e.sequence
FROM `commerce`.`sales`.`order_events` AS e
WHERE e.tenantId = "TENANT-A"
  AND e.orderId = "order::TENANT-A::1001"
ORDER BY e.eventTime DESC, e.sequence DESC
LIMIT 50;
```

Candidate index:

```sql
CREATE INDEX ix_order_events_by_order_time
ON `commerce`.`sales`.`order_events`(
    `tenantId`,
    `orderId`,
    `eventTime` DESC,
    `sequence` DESC
);
```

The 1:N relationship is now a collection of documents containing `orderId`. The Query Service needs a secondary index on the reference key to locate many children efficiently—unlike a KV lookup for **a single order with a known ID**.

### 6.2. Traversing Back: From Event to Order

Once an event is loaded and `orderId` is known, read the order via KV `findById(event.getOrderId())`; no separate index on the order's document ID is needed just for this lookup.

If using SQL++:

```sql
SELECT META(e).id AS eventId,
       e.eventType,
       o.status,
       o.createdAt
FROM `commerce`.`sales`.`order_events` AS e
JOIN `commerce`.`sales`.`orders` AS o
  ON KEYS e.orderId
WHERE e.tenantId = "TENANT-A"
  AND e.orderId = "order::TENANT-A::1001";
```

`JOIN ... ON KEYS` uses the document ID stored in the event to locate the order. It needs no "foreign key index" on the order's ID side. However, the event side still needs an access path matching `WHERE`.

### 6.3. Why Avoid Keeping an Unbounded `eventIds` Array on the Order?

If the order stores every `eventId`, each new event forces the application to both insert the event and update the order to append the ID. That recreates **a write hot spot** on the parent document and a duplicated list that can drift if only one of the two mutations succeeds.

Keep only truly needed summary fields on the parent, such as:

```json
{
  "lastEventType": "PACKAGE_DISPATCHED",
  "lastEventTime": "2026-11-21T08:00:00Z",
  "eventCount": 103
}
```

These are denormalized/summary fields requiring update and reconciliation policies; sharing a bucket between events and orders does not guarantee synchronization.

## 7. Many-to-Many Relationships: Create Link Documents with Their Own Identity

### 7.1. Users–Teams Scenario

A `User` can join many `Team`s; a `Team` has many `User`s. Beyond link existence, the domain also requires:

- Role: `ADMIN`, `MEMBER`, or `VIEWER`.
- Join timestamp.
- Invitation/acceptance status.
- Actor who granted or revoked membership.
- Preventing the same user from joining the same team twice.

This calls for an **independent membership document**, not just two arrays of IDs.

```json
{
  "_class": "teamMembership",
  "tenantId": "TENANT-A",
  "teamId": "team::TENANT-A::T-3",
  "userId": "user::TENANT-A::U-9",
  "role": "MEMBER",
  "state": "ACTIVE",
  "joinedAt": "2026-11-20T09:00:00Z",
  "updatedAt": "2026-11-20T09:00:00Z"
}
```

Stored in `commerce.collaboration.memberships` with ID:

```text
membership::TENANT-A::T-3::U-9
```

A deterministic ID derived from tenant/team/user provides **one canonical key slot per pair**. If all writers follow the same rule and use **insert-if-absent** on creation, two concurrent requests trying to create the same membership contend on the single document ID; one receives an "already exists" error and the application handles it idempotently.

Blindly calling an upsert-style `save` does not prove "no duplicates" enforcement: it can silently overwrite an existing membership. Choose explicit creation operations, retry policies, and permission checks.

### 7.2. N:M Becomes Two 1:N Lookup Directions

```mermaid
flowchart LR
    T["Team T-3"] -->|"teamId"| M1["Membership T-3 / U-9"]
    T -->|"teamId"| M2["Membership T-3 / U-8"]
    U["User U-9"] -->|"userId"| M1
    U -->|"userId"| M3["Membership T-4 / U-9"]
```

A membership represents one pair. Logically it belongs to both a team and a user, yet it is **stored exactly once** in the memberships collection. If bidirectional queries are needed, create indexes for whichever directions carry real workload.

### 7.3. From Team to User List

```sql
SELECT META(m).id AS membershipId,
       m.userId, m.role, m.joinedAt
FROM `commerce`.`collaboration`.`memberships` AS m
WHERE m.tenantId = "TENANT-A"
  AND m.teamId = "team::TENANT-A::T-3"
  AND m.state = "ACTIVE"
ORDER BY m.joinedAt DESC
LIMIT 50;
```

Candidate index:

```sql
CREATE INDEX ix_memberships_by_team
ON `commerce`.`collaboration`.`memberships`(
    `tenantId`,
    `teamId`,
    `state`,
    `joinedAt` DESC
);
```

### 7.4. From User to Team List

```sql
SELECT m.teamId, m.role, m.joinedAt
FROM `commerce`.`collaboration`.`memberships` AS m
WHERE m.tenantId = "TENANT-A"
  AND m.userId = "user::TENANT-A::U-9"
  AND m.state = "ACTIVE"
ORDER BY m.joinedAt DESC
LIMIT 50;
```

Second candidate index:

```sql
CREATE INDEX ix_memberships_by_user
ON `commerce`.`collaboration`.`memberships`(
    `tenantId`,
    `userId`,
    `state`,
    `joinedAt` DESC
);
```

You cannot expect `(tenantId,teamId,state,joinedAt)` to optimize queries filtering only on `userId`: the leading key after tenant differs. When both directions are hot, two indexes can be justified. When one direction is rare, weigh index maintenance cost against actual SLAs.

### 7.5. Joining Additional User Details

Querying memberships together with user display names:

```sql
SELECT m.role,
       m.joinedAt,
       META(u).id AS userId,
       u.displayName AS userName
FROM `commerce`.`collaboration`.`memberships` AS m
JOIN `commerce`.`collaboration`.`users` AS u
  ON KEYS m.userId
WHERE m.tenantId = "TENANT-A"
  AND m.teamId = "team::TENANT-A::T-3"
  AND m.state = "ACTIVE"
  AND u.tenantId = m.tenantId
ORDER BY m.joinedAt DESC
LIMIT 50;
```

The scan path on `memberships` locates matching edges. `JOIN ... ON KEYS` looks up User documents by the ID stored on each edge. Check the Query Profile: where filters/`LIMIT` apply, how many lookups occur, and whether rows with deleted users are dropped.

When memberships must remain visible even if a User was deleted, use `LEFT JOIN` and design fallbacks for User fields instead of silently dropping memberships in an inner join.

### 7.6. Relationship Attributes Belong on the Edge

`role` and `joinedAt` describe the **User–Team relationship**, not intrinsic properties of either User or Team. One user can be `ADMIN` in team A and `VIEWER` in team B. Putting a single global `role` field on User breaks domain semantics.

This is another reason link documents outperform a `userIds` array: beyond scalability, they provide a natural home for per-relationship metadata, CAS/version, and lifecycle history.

## 8. Why Two Mirrored Reference Arrays Are Hard to Maintain

An initial design might look like:

```json
{
  "teamId": "T-3",
  "userIds": ["U-9", "U-8", "U-7"]
}
```

and on User:

```json
{
  "userId": "U-9",
  "teamIds": ["T-3", "T-4"]
}
```

When User U-9 joins Team T-5, **two documents** must change. If one update succeeds and the other fails, the relationship falls out of symmetry. Furthermore:

- `userIds` can grow unbounded and become a write hot spot.
- There is no natural place for per-pair `role`, `joinedAt`, and state.
- Multiple users joining the same team concurrently contend on the same Team document.
- Duplicate IDs can slip into arrays if unchecked.
- Bidirectional queries still require array indexes, which are not free.

Small bounded arrays with a single source of truth can still work. However, **maintaining two mirrored arrays simultaneously** demands consistency machinery; it is rarely simpler than a membership collection once N:M grows or updates frequently.

### 8.1. One Source of Truth, Multiple Read Models Is Another Option

If ultra-fast bidirectional reads are required, keep membership documents as the **source of truth** and build caches/read models listing members of small or heavily viewed teams. You must then design:

1. A membership-change event stream.
2. Idempotency and version ordering to prevent stale writes from overwriting newer state.
3. Backfill, reconciliation, and sync-lag criteria.
4. Authorization/retention handling when a User or Team is deleted.

An intentionally built derived read model differs from treating two arrays as co-equal sources of truth with no arbitration rules.

## 9. Spring Data Couchbase: Mapping 1:1 and 1:N

### 9.1. Customer with Embedded Preferences

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("customer")
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String displayName;
    private CustomerPreferences preferences;

    // Constructors, getters, and setters omitted.
}

public class CustomerPreferences {
    private String language;
    private boolean emailNotifications;

    // Constructors, getters, and setters omitted.
}
```

In this example, `CustomerPreferences` is a nested value object, not a separate `@Document`. If you choose the split 1:1 model, turn it into a `CustomerPreferencesDocument` entity with `@Id` and `@Collection("customer_preferences")`, keeping `customerId` to trace the source.

`@Version` is used by Spring Data Couchbase for CAS-based optimistic locking in supported versions. It detects whether the document changed before writing; it is **not** a foreign key check or automatic merge mechanism.

### 9.2. Order with Embedded Item List

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String customerId;
    private String status;
    private Instant createdAt;
    private List<OrderItem> items;
    private long total;

    // Constructors, getters, and setters omitted.
}

public class OrderItem {
    private String lineId;
    private String productId;
    private long unitPriceAtPurchase;
    private int quantity;

    // Constructors, getters, and setters omitted.
}
```

`OrderItem` has no `@Id` of its own: it is simply an object inside the order's JSON array. `productId` remains a **string ID**, never automatically invoking a Product repository or performing a JOIN.

### 9.3. Separate OrderEvent

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("orderEvent")
@Scope("sales")
@Collection("order_events")
public class OrderEvent {
    @Id
    private String id;
    private String tenantId;
    private String orderId;
    private Instant eventTime;
    private String eventType;

    // Constructors, getters, and setters omitted.
}
```

Here `OrderEvent` is an independent entity. A document containing `orderId` can be saved even if the order does not exist yet unless the application validates it. To enforce invariants, apply order verification, transactions, or business-level handling for temporary out-of-sync states.

## 10. Spring Data Couchbase: Mapping N:M with Membership

### 10.1. Membership as an Independent Entity

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("teamMembership")
@Scope("collaboration")
@Collection("memberships")
public class TeamMembership {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String teamId;
    private String userId;
    private String role;
    private String state;
    private Instant joinedAt;
    private Instant updatedAt;

    // Constructors, getters, and setters omitted.
}
```

This entity does not need a Java `Team` holding `List<User>` or `User` holding `List<Team>` to represent N:M. `teamId`/`userId` are ID strings; the service decides when to fetch the other document.

### 10.2. Repository for Both Relationship Directions

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface TeamMembershipRepository
        extends CouchbaseRepository<TeamMembership, String> {

    List<TeamMembership> findByTenantIdAndTeamIdAndStateOrderByJoinedAtDesc(
        String tenantId, String teamId, String state
    );

    List<TeamMembership> findByTenantIdAndUserIdAndStateOrderByJoinedAtDesc(
        String tenantId, String userId, String state
    );
}
```

Attribute-based derived queries typically translate into SQL++ and require indexes on the `memberships` collection. They do **not** automatically join User/Team; results are membership documents. Returning full entities may involve `Fetch` operations and `_class` type filters depending on mapping configuration.

### 10.3. Parameterized `@Query`

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface TeamMembershipRepository
        extends CouchbaseRepository<TeamMembership, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND teamId = $2 AND state = $3 " +
           "ORDER BY joinedAt DESC LIMIT 50")
    List<TeamMembership> findRecentMembers(
        String tenantId, String teamId, String state
    );
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` assist entity mapping, including metadata/type filtering in supported Spring Data models. `$1`–`$3` are query parameters, avoiding string concatenation of request values into SQL++.

When benchmarking, inspect `EXPLAIN` on the actual generated SQL++: entity projections, `_class` predicates, and field mappings can produce a different plan than a hand-written SQL++ query selecting only a few fields.

### 10.4. Reading Memberships Then Fetching User/Team via KV on Demand

For example, a "user's teams" screen that only needs Team names:

1. Query memberships by `tenantId`/`userId` with limit and sorting.
2. Collect distinct `teamId` values.
3. Read needed Teams by ID, verifying tenant and permissions.
4. Combine results and decide behavior when a Team has been deleted.

Do not issue a sequential `findById(teamId)` for every membership on a large page when you can deduplicate or use bounded batch/concurrent KV reads. That is an **application-layer N+1 lookup**, even in NoSQL.

## 11. Uniqueness, CAS, and Relationship Invariants

### 11.1. 1:1: Deterministic IDs Are Not Enough Unless All Writers Obey

If every customer's preferences must have ID `preferences::TENANT-A::C-42`, we have chosen a canonical document slot. Yet if another service writes `preferences::TENANT-A::C-42::copy2`, the data can still end up with two preferences records.

Enforcing uniqueness requires:

- Defining a canonical ID and sharing the same generation logic across all writers.
- Preferring KV **insert-if-absent** when creating a new relationship.
- Handling "document already exists" as a concurrency outcome or intentional retry.
- Reconciling to detect legacy non-compliant data.

Do not treat a secondary index like a relational unique constraint.

### 11.2. N:M: Adding Members Must Be Idempotent

Suppose two requests simultaneously create `membership::TENANT-A::T-3::U-9`:

```text
Request A -> KV insert(canonical id) -> succeeds
Request B -> KV insert(same id) -> already exists
```

Outcome B can be treated as "membership already exists" if the intent matches, or flagged as a conflict if payload/role differs. An `upsert` can unintentionally overwrite existing roles or states, so it is not equivalent to "create if absent."

When changing `role` or `state` on an existing membership, CAS/`@Version` detects concurrent edits. The application must determine precedence, authorization, and retry logic.

### 11.3. Split 1:N: Multi-Document Invariants

If order and order_lines live in separate documents, the invariant:

```text
total = sum(unitPriceAtPurchase × quantity across all lines)
```

is no longer protected by a single KV update. Options include:

- Using **transactions** when multi-document atomicity is required and supported by the API/version.
- Using `CREATING` / `CONFIRMED` states so orders become visible only once complete and reconciled.
- Using events + retry/idempotency if eventual consistency is acceptable.

Choose based on correctness, latency, retries, and operability; never treat transactions as free or as a substitute for modeling decisions.

### 11.4. Multi-Sided Relationships Do Not Cascade Automatically

Deleting a Team does not automatically delete all memberships referencing it; deleting a Customer does not automatically delete separate preferences; deleting an Order does not automatically delete order_events. Distinguish among strategies:

| Strategy | When Applicable | Considerations |
| --- | --- | --- |
| Synchronous delete in transaction | Document count within supported limits and atomicity required | Transaction limits/scope, retries, and timeouts |
| Mark `DELETED`, background cleanup | Large fanout | Queries must filter tombstones; cleanup must be idempotent |
| TTL for temporary relations | Expiring invitations, session relations | TTL enforces no FK rules and does not synchronize deletion across sides |
| Retain edges for audit | Business requires history | Authorization, retention, and personal data handling |

Deleting a Team with millions of memberships should not naively attempt to stuff millions of documents into one transaction. Choose state marking and batch cleanup, with the read path recognizing inactive Teams.

## 12. SQL++ JOIN, UNNEST, and KV: Picking the Right Access Path

### 12.1. Distinguishing Three Operations

| What Is Needed? | Candidate Read Path | Why |
| --- | --- | --- |
| Fetch one Customer by ID | KV `findById` | Document ID is known |
| Fetch Order and embedded items | Single KV read of Order, or SQL++ with `UNNEST` if per-item rows are needed | No separate item documents exist |
| List all events of an Order | SQL++ by `orderId` + index on events collection | Individual event IDs are unknown |
| Fetch one event and its corresponding Order | KV event then KV order, or `JOIN ... ON KEYS` | Event stores the Order's key |
| List memberships by team | SQL++ with `teamId` index | One team has many memberships |
| Fetch memberships with Users | SQL++ `JOIN ... ON KEYS m.userId` or batched KV | User IDs are already on the edge |
| Join on an attribute other than document ID | SQL++ ANSI `JOIN ... ON` with supporting indexes | Right-side KV key is not stored |

`CouchbaseTemplate` and the Java SDK can send SQL++ directly, while repository derived queries generate SQL++ from method names. Sharing a `userId`/`teamId` field name across Java classes does **not** trigger automatic JOINs.

### 12.2. ANSI JOIN vs. Key Join

Suppose `Team` has `externalCode` and `Membership` stores `teamExternalCode` **without** storing the document ID:

```sql
SELECT m.userId, t.name
FROM `commerce`.`collaboration`.`memberships` AS m
JOIN `commerce`.`collaboration`.`teams` AS t
  ON m.teamExternalCode = t.externalCode
WHERE m.tenantId = "TENANT-A"
  AND t.tenantId = m.tenantId;
```

This is an **attribute-based join**: verify `externalCode` cardinality, business uniqueness, and Teams-side indexes if needed by the Query Service. It differs from `JOIN ... ON KEYS m.teamId`: a key join uses the document ID directly to address the right-side document.

If the business key `externalCode` is not unique, one membership can match multiple Teams, inflating row counts and breaking semantics. Never use `JOIN` as a substitute for uniqueness validation.

### 12.3. LEFT JOIN and Missing Referenced Data

For memberships referencing a deleted User:

```sql
SELECT META(m).id AS membershipId,
       m.userId,
       u.displayName
FROM `commerce`.`collaboration`.`memberships` AS m
LEFT JOIN `commerce`.`collaboration`.`users` AS u
  ON KEYS m.userId
WHERE m.tenantId = "TENANT-A"
  AND m.teamId = "team::TENANT-A::T-3";
```

`LEFT JOIN` preserves the membership even when the user is missing. However, placing `AND u.tenantId = m.tenantId` directly in `WHERE` without accounting for `MISSING` can inadvertently drop unmatched memberships, defeating the left join.

Place predicates and tenant/permission filters appropriately and test missing-reference cases; never expose a User from another tenant just to keep a result row.

### 12.4. Understanding Row Counts When Joining Multiple Relationships

When joining Team→Membership→User, a Team with 1,000 memberships can produce 1,000 rows. If each User is joined to another collection with many matches, intermediate row counts multiply further.

A `LIMIT 20` after joins does not guarantee only 20 lookups occurred. Inspect `EXPLAIN`, `spans`, `Fetch`, `Order`, and Query Profile to see how many rows were generated/scanned before `LIMIT`.

## 13. Indexing Around Read Directions, Not Relationship Names

### 13.1. 1:1 with Canonical IDs: GSI May Not Be Needed

If the application knows the customer ID and can compute the preferences ID, two KV `findById` calls need no secondary index. Create an index on `customer_preferences` only when querying **many** preferences by attribute—such as all customers opted into email per tenant.

### 13.2. 1:N Child Collection: Index by `parentId`

The query `WHERE tenantId = ? AND orderId = ? ORDER BY eventTime DESC` aligns with `(tenantId,orderId,eventTime DESC)` on `order_events`. This index lives on `order_events`, not `orders`, because `order_events` holds the many documents being filtered.

### 13.3. N:M Often Needs Indexes for Both Directions

`(tenantId,teamId,state,joinedAt DESC)` and `(tenantId,userId,state,joinedAt DESC)` on `memberships` serve distinct purposes. When one direction is rare, a dedicated index may be unnecessary; when both are hot, the extra index maintenance cost can be justified by lower read latency.

### 13.4. Verifying Metadata on the Exact Keyspace

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "collaboration"
  AND keyspace_id = "memberships";
```

Indexes on `commerce.sales.order_events` or `commerce.collaboration.users` do not substitute for indexes on `memberships`. After running DDL, verify the index is available (`online` in standard configurations) before relying on it for new queries.

### 13.5. Reading `EXPLAIN` on the Actual Query Pattern

```sql
EXPLAIN
SELECT m.userId, m.role, m.joinedAt
FROM `commerce`.`collaboration`.`memberships` AS m
WHERE m.tenantId = "TENANT-A"
  AND m.teamId = "team::TENANT-A::T-3"
  AND m.state = "ACTIVE"
ORDER BY m.joinedAt DESC
LIMIT 50;
```

Confirm:

- Which index on `memberships` does `IndexScan`/`IndexScan3` select?
- Are `spans` narrowed by tenant/team/state?
- Is an `Order` operator avoided thanks to the `joinedAt DESC` key?
- Is `Fetch` required for `role`/`userId`, or could a smaller covering projection work?
- What operators/costs appear when joining to User?

Never evaluate an index solely by key order on paper: validate actual SQL++, data shape, and latency under representative load. Maintaining multiple indexes for both relationship directions also adds overhead whenever membership roles or states change.

## 14. Consistency and Lifecycle with References

### 14.1. Foreign Keys Do Not Exist Automatically

In Couchbase, a document:

```json
{
  "teamId": "team::TENANT-A::T-3",
  "userId": "user::TENANT-A::U-9"
}
```

can be saved even if `Team` or `User` does not exist unless the application enforces it. You must design:

- Existence and tenant/permission checks when creating memberships.
- Pending states for unverified references, if the business allows them.
- Recovery/cleanup procedures for orphaned memberships.
- Prevention of cross-tenant references.

Checking existence first and writing afterward still leaves a race window (the parent may be deleted in between). For strict invariants, use transactional flows or appropriate business state machines; never treat pre-write existence checks as absolute atomicity.

### 14.2. TTL Does Not Cascade

If a User expires or is deleted per retention policy, memberships are not deleted simply because they contain `userId`. For expiring team invitations, let a dedicated **invitation document** expire via TTL; accepted memberships follow a different lifecycle.

Retention decisions must align with business needs, access controls, and privacy regulations. When a user is deleted, denormalized read models may still hold their name/email elsewhere; establish procedures to audit all copies.

### 14.3. Eventual Consistency and Index Scans

Couchbase GSIs update asynchronously from data mutations. Right after adding a membership via KV, a SQL++ query listing by `teamId` may temporarily miss the new membership if using non-waiting scan consistency.

| Common Scan Consistency | Consequence |
| --- | --- |
| `NOT_BOUNDED` | May return a temporarily stale index state, typically avoiding wait overhead |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations at query time; can increase latency |

Choose based on UI/authorization requirements. **Do not** rely on a potentially stale membership list as the sole authorization gate when revoking access must take effect immediately; design appropriate state/permission checks.

### 14.4. CAS and Transactions Operate at Different Layers

- **CAS** detects overwriting a document modified concurrently by someone else.
- **Transactions** execute a group of operations atomically within limits/scopes supported by Couchbase and the SDK.
- **Scan consistency** controls how fresh GSI index views are when queried.

These three mechanisms solve three distinct classes of problems. None replaces business rules defining "who can add members," "whether a closed team accepts joins," or "which role can manage another role."

### 14.5. Avoid Mass Cascading Deletes Inside Synchronous Requests

Suppose a team has one million memberships. When deleting the team, avoid assuming you can delete all million edges inside an HTTP request or one giant transaction. A viable strategy:

1. Mark the Team `DELETING`/`DELETED` using CAS, blocking new member additions.
2. Have the read path treat memberships of a deleted team as inactive.
3. Run a checkpointed, idempotent batch cleanup worker to delete edges incrementally.
4. Verify remaining edge counts and sync related read models/search indexes.
5. Handle audit/retention policies and retryable failures.

This is a business-level state machine, not an automatic Couchbase cascade feature.

## 15. Reactive API, N+1, and Fan-Out Control

### 15.1. Reactive Does Not Automatically Batch Accesses

Suppose a service loads 50 memberships and `flatMap`s each to look up the User:

```java
Flux<TeamMembership> memberships = findMembershipsForTeam(teamId);

Flux<UserWithRole> view = memberships.flatMap(
    membership -> userRepository.findById(membership.getUserId())
        .map(user -> new UserWithRole(user, membership.getRole())),
    8 // Limit maximum concurrent active lookups.
);
```

This snippet is **illustrative** and depends on application-defined repository/record types; `UserWithRole` is a sample DTO. Concurrency `8` is not a universal optimum.

Key takeaways:

- It can still trigger one KV lookup **per membership**.
- `flatMap` can reorder results; if the UI requires `joinedAt` ordering, preserve or re-establish order explicitly.
- Bound concurrent lookups to avoid overloading KV/Query Services.
- If multiple memberships point to the same User, deduplicate IDs or cache per request.
- For large list pages, consider bulk reads, `JOIN ... ON KEYS`, or a read model.

### 15.2. Never Run Unpaginated N:M Queries

A team with one million members returning an unbounded `List<TeamMembership>` strains memory, network, and response times. Design APIs with pagination and deterministic ordering; at large scale, consider keyset/cursor pagination rather than deep offsets.

Check `EXPLAIN` when adding secondary tie-breaker sort keys for stable ordering (such as `joinedAt` plus ID/another key). An index on `joinedAt DESC` alone does not guarantee order among rows with identical timestamps.

### 15.3. Measure Both Read and Write Costs

Optimizing N:M may require two secondary indexes for both directions, while every membership add/remove gives the Index Service more work to maintain. Monitor:

| Read Side | Write / Operational Side |
| --- | --- |
| SQL++ p95/p99, timeouts, query profile | KV write p95, mutation rate |
| Entries scanned / rows returned | Index size, Index Service CPU/memory/disk |
| Join fan-out and `Fetch` count | GSI update rate, backlog/lag via supported metrics |
| KV lookup count and concurrency | Build/rebalance cost, replicas/partitions |

Do not maintain two duplicated relationship arrays just to avoid an index if sync and CAS overhead become the bigger problem.

## 16. Access Control and Multi-Tenancy in Multi-Directional Relationships

An index prefixed with `tenantId` makes scans selective; it is **not** an authorization mechanism. For every read or write across User, Team, or Membership:

1. Obtain tenant/identity from the authenticated context; never trust an arbitrary `tenantId` sent by the client.
2. Verify both left and right sides belong to an authorized tenant.
3. When creating a membership, verify the actor has permission to invite/assign roles on that Team.
4. When displaying Users via a join, ensure no cross-tenant data leaks.
5. When a Team is deleted or disabled, do not rely solely on a potentially lagging membership cache.
6. Grant service RBAC only on required collections, and isolate DDL/index permissions separately.

For instance, adding a tenant condition inside a JOIN is necessary but insufficient when team/role business rules are complex. A fast query that crosses authorization boundaries is still a serious defect.

## 17. When Should You Migrate Relationship Models?

### 17.1. From Embedded 1:N to a Child Collection

Suppose `orders.items` originally held at most 10 lines, but can now contain thousands of lines updated independently. Migration steps:

1. Finalize the new `order_lines` schema, stable ID rule, and retention policy.
2. Create the target collection/indexes and wait until they are online.
3. Backfill `items` into standalone line documents using deterministic IDs for idempotent retries.
4. Handle incoming mutations during backfill via dual-write or a controlled sync stream.
5. Reconcile line counts, prices, quantities, and totals, including orders with empty `items`.
6. Shift reads via feature flag/canary while monitoring query counts, latency, and missing-data cases.
7. Remove embedded arrays only after all writers, readers, and jobs have cut over and rollback plans are ready.

Never treat "the index on `order_lines` is online" as proof that the backfill is complete.

### 17.2. From Two N:M Arrays to a Membership Collection

If Team stores `userIds[]` and User stores `teamIds[]`:

1. Decide which side/source is temporarily authoritative and handle mismatched pairs.
2. Generate canonical membership IDs per pair; migrate role/state/metadata from clear sources.
3. Handle duplicate pairs and deleted Users/Teams without silently creating invalid edges.
4. Create `by_team` and `by_user` indexes on memberships; verify `EXPLAIN`.
5. Sync changes occurring during backfill so newly created memberships are not lost.
6. Switch read paths in phases; remove the old arrays only after stabilization.

If the two old arrays contradict each other, migration requires **business arbitration rules**; no UNION or INTERSECT automatically knows which pair is right.

### 17.3. Splitting 1:1 for Retention Requirements

If preferences were embedded inside Customer but now require independent deletion, migrate them to a standalone collection with deterministic IDs. Account for customers lacking preferences, defaults, active CAS operations, and windows where old and new code versions run concurrently.

Rolling back application code does not mean immediately dropping the newly created collection or index; cleanup is a separate phase once dependencies are gone.

## 18. Common Pitfalls and How to Check Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Customer has multiple Preferences despite 1:1 rule | Writer used random IDs or unchecked upserts | Canonical ID + insert-if-absent + reconciliation |
| Order grows continuously with event history | Embedding an unbounded 1:N | Split events, index by `orderId`, and paginate |
| Item update loses another request's change | Overwriting aggregate without CAS | Optimistic locking, invariant-preserving retry/merge |
| Team member list loads very slowly | 1 million `userIds` in Team or N+1 lookups | Membership collection, pagination, indexes, and batching |
| A user has the wrong role on a team | Storing role on User instead of the relationship | Move role onto the membership edge |
| Membership appears twice | No pair ID rule; retries create new edges | Deterministic ID and idempotent insert |
| Deleted Team leaves active edges behind | No automatic cascade delete | Tombstone/state machine + batch cleanup |
| Left join drops memberships missing a User | User-side predicate placed in `WHERE`, dropping `MISSING` | Fix predicate placement and fallback handling |
| `UNNEST LIMIT 20` returns fewer orders than expected | Limiting by item rows instead of orders | Paginate parent documents before unnesting |
| Index exists yet query remains slow | Index on wrong collection, missing leading key, join fan-out | Check `system:indexes`, `EXPLAIN`, and Query Profile |
| Newly added membership missing from list | GSI updates asynchronously | Choose scan consistency or KV by ID |
| User from another tenant appears in list | Reference ID not checked for tenant/permissions | Validate and authorize on each side |
| Updating a relationship array slows writes | Write hot spot and oversized array | Replace with edge/child documents |
| Post-migration read model misses data | Backfill did not cover concurrent mutations | Dual-write/events, reconciliation, and canary |

## 19. Hands-On Exercise: Modeling All Three Relationship Types

### Exercise A — 1:1 Customer–Preferences

Create two designs:

**A1 — embedded:**

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "displayName": "Nguyen An",
  "preferences": {
    "language": "vi",
    "emailNotifications": true
  }
}
```

**A2 — separate document:** Customer stored in `crm.customers`; preferences use ID `preferences::TENANT-A::C-42` in `crm.customer_preferences`.

Answer: what happens when a customer does not have preferences yet; when two requests create preferences concurrently; when only preferences should be deleted; when Customer is edited concurrently? Choose a design and justify it by **shared vs. independent reads, lifecycle, CAS, and permissions**.

### Exercise B — 1:N Order–Events

Input: each Order can accumulate 10–100,000 events over time; the UI needs the 50 newest events.

1. Design an event document with `orderId`, `tenantId`, `eventTime`, `sequence`, and a stable ID.
2. Create an index `(tenantId,orderId,eventTime DESC,sequence DESC)` on `sales.order_events`.
3. Run:

```sql
EXPLAIN
SELECT META(e).id AS eventId, e.eventTime, e.eventType
FROM `commerce`.`sales`.`order_events` AS e
WHERE e.tenantId = "TENANT-A"
  AND e.orderId = "order::TENANT-A::1001"
ORDER BY e.eventTime DESC, e.sequence DESC
LIMIT 50;
```

4. Inspect `IndexScan`, `spans`, `Fetch`, and `Order`; measure on Orders with few events vs. very many events.
5. Describe how to delete an Order that still has 100,000 events without attempting to delete all events in a single synchronous request.

### Exercise C — N:M Users–Teams

Prepare two Users, two Teams, and three Memberships:

```text
T-3 / U-9 : ADMIN
T-3 / U-8 : MEMBER
T-4 / U-9 : VIEWER
```

1. Store one membership document per pair with a deterministic ID.
2. Create two indexes:

```sql
CREATE INDEX ix_lab_memberships_team
ON `commerce`.`collaboration`.`memberships`(
    `tenantId`, `teamId`, `state`, `joinedAt` DESC
);

CREATE INDEX ix_lab_memberships_user
ON `commerce`.`collaboration`.`memberships`(
    `tenantId`, `userId`, `state`, `joinedAt` DESC
);
```

3. Write SQL++ to list Users of T-3 and Teams of U-9. Run `EXPLAIN` on both and verify the chosen indexes and `spans`.
4. Attempt to recreate membership T-3/U-9 with the same ID using insert-if-absent; document how the application should handle the "already exists" result.
5. Delete User U-8 in a lab environment. Compare inner `JOIN` and `LEFT JOIN` from Membership to User, then design a cleanup policy.
6. Set U-9's `role` to `ADMIN` in T-3 and `VIEWER` in T-4, and explain why a single `role` field cannot live on User.

### Design Evaluation Template

| Relationship | Current/Expected Cardinality | Hot Read Direction | Chosen Storage | Required Indexes | Write/Delete Risks | Consistency Policy |
| --- | --- | --- | --- | --- | --- | --- |
| Customer–Preferences | Fill after design | Fill after design | Embed/reference | KV or index | CAS/retention | Specify |
| Order–Events | Fill after design | Order→events | Child docs | By `orderId` | Fanout cleanup | Specify |
| Users–Teams | Fill after design | Both directions | Membership docs | By `teamId`/`userId` | Duplicate ID/role | Specify |

This table is a template for **the learner to complete**, not benchmark output from a real cluster.

### Self-Check Questions

1. Why might two 1:N relationships require completely different storage designs?
2. When should a 1:1 configuration be embedded in the parent document, and when should it be separated?
3. Why is `customerId` not a Couchbase-enforced foreign key?
4. With embedded `items`, how do `UNNEST` and `ANY` differ in result cardinality?
5. Why does `LIMIT 20` after `UNNEST` not guarantee 20 parent documents?
6. Which index serves `WHERE tenantId = ? AND orderId = ? ORDER BY eventTime DESC` when events live in a separate collection?
7. Why should a membership have a deterministic ID derived from tenant/team/user?
8. Why are two different indexes needed if both "Users of a Team" and "Teams of a User" are hot read paths?
9. Should `role` and `joinedAt` live on User, Team, or Membership? Why?
10. How does `JOIN ... ON KEYS` differ from `JOIN ... ON m.externalCode = t.externalCode`?
11. How can filtering right-side fields in `WHERE` alter the semantics of a `LEFT JOIN`?
12. What different problems do CAS, transactions, and scan consistency solve?
13. Does deleting a User automatically delete all Memberships? Propose a reasonable policy for a very large team.
14. Why can reactive `flatMap(findById)` still cause N+1 lookups?
15. When migrating from two N:M arrays to a membership collection, how do you avoid losing changes occurring during backfill?

## 20. Conclusion

**1:1, 1:N, and N:M are business relationship models, not rules forcing every object into a separate document.** In Spring Data Couchbase:

- **1:1** relationships are usually embedded when small, sharing the same lifecycle, and read with the parent; separate them into distinct documents when independent permissions, TTL, CAS, or access patterns are needed.
- **1:N** relationships that are bounded and managed as an aggregate can embed arrays. Unbounded relationships requiring independent pagination/updates should store child documents with `parentId` and secondary indexes aligned with lookup directions.
- Large or metadata-rich **N:M** relationships should favor **link documents** with deterministic IDs, a single source of truth, and indexes serving each heavily used direction.

During implementation, distinguish KV lookups by document ID from SQL++ `JOIN`/`UNNEST`, read `EXPLAIN` to verify actual index usage, and design CAS, transactions, TTL, cleanup, tenant authorization, and scan consistency around business correctness. A sound relationship design fits **data scale, access direction, consistency needs, and long-term evolution**, rather than merely copying foreign-key diagrams from a relational DBMS.
