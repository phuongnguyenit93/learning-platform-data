# Association Fetch Scope and Version-Dependent Options in Spring Data Couchbase

An e-commerce application may need to retrieve an order alongside its customer, list of shipments, status timeline, and product details. In a document model, the question is not just **what relationships exist** but **when and how each relationship is loaded**. Loading too much upfront slows list APIs down; deferring every link until field access can generate hundreds of extra queries; and attaching version-incompatible join hints can break queries or fail to deliver expected performance.

In **Spring Data Couchbase**, `@N1qlJoin` provides a way to declare field-based relationships and control load timing via `FetchType.IMMEDIATE` or `FetchType.LAZY`. Yet association fetch scope goes well beyond a single enum. It also depends on the **repository method**, number of root entities read, which fields are actually accessed, target keyspaces, filter rules, index readiness, Couchbase Server/SDK/Spring Data versions, and Couchbase edition.

This lesson belongs to the **Relationships and JOINs** chapter of the **SPRING_DATA_COUCHBASE** module—the Couchbase access layer built on document mapping, repositories, `CouchbaseTemplate`, and SQL++, tied to bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs to preserve performance, consistency, and operability.

**Core principle:** Choose the smallest fetch scope that satisfies the API contract, then verify with evidence from **actual SQL++, `EXPLAIN`, Query Profile, and metrics** rather than guessing from annotation names alone.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **root entity set**, **declared associations**, **load timing**, **relationship depth**, and **returned projections**.
2. Use `@N1qlJoin` with `on`, `where`, and `fetchType`, understanding the `lks`/`rks` aliases.
3. Compare `FetchType.IMMEDIATE` and `FetchType.LAZY` by query/round-trip count, document count, and response size, identifying N+1 issues.
4. Understand the scope and limits of `index`, `rightIndex`, `hashside`, and `keys` hints across Couchbase Server/edition and Spring Data versions.
5. Determine the exact versions of Spring Data Couchbase, Java SDK, Couchbase Server, edition, and schema before adopting an option.
6. Choose DTOs/projections, explicit queries, KV lookups, or reactive pipelines when annotations do not give the desired fetch scope.
7. Control tenant authorization, missing data, CAS, transactions, TTL, and scan consistency when loading across multiple documents.
8. Build compatibility and performance verification tests before upgrading versions or rolling out to production.

## 2. What Dimensions Actually Make Up "Association Fetch Scope"?

When saying "load Order with Customer and Shipments," lock down at least five dimensions:

| Dimension | Required Question | Example |
| --- | --- | --- |
| **Root set** | How many Orders are fetched? By ID or query? | One Order by ID; or 50 Orders by tenant |
| **Relationships** | Which extra fields must be read? | Customer; Shipments; or both |
| **Timing** | Load with the Order or upon field access? | `IMMEDIATE` or `LAZY` |
| **Depth** | Must Customer/Shipment associations load too? | Customer → preferences; Shipment → events |
| **Data width** | Need the full entity or a few DTO fields? | `customerName` instead of email/full Customer |

Choosing `LAZY` only affects **when an association loads**; it does not turn a 1:N relation into a paginated query, does not produce a slim projection, and does not govern whether deeper relationships get touched.

### 2.1. One Root Entity Does Not Mean One Document Read

Suppose:

```java
SalesOrder order = repository.findById("order::1001").orElseThrow();
```

`findById` by ID typically starts with a KV lookup. However, if the entity declares framework-managed associations, total access cost at the mapping/service layer can exceed a single KV read. Conversely, a repository query using SQL++ to locate **many** Orders can produce a large root set and scale association-loading cost with Order count.

Never count round trips by looking at a single Java method call.

### 2.2. Fetch Scope Is Also a Product Decision

An **Order List** page may only need `orderId`, `status`, `createdAt`, and total. An **Order Detail** page needs Customer, shipping address, and 3 Shipments. A **Shipment Timeline** page needs to paginate 50 events out of tens of thousands.

Using one object graph that loads every relationship for all three screens forces the list API to pay the detail and timeline costs for zero benefit. Sound design defines **dedicated read models per endpoint class**, even though entities share underlying storage.

## 3. Running Dataset and Collection Boundaries

Assume the `commerce` bucket:

```text
commerce
├── crm
│   └── customers
└── sales
    ├── orders
    ├── shipments
    └── shipment_events
```

Order in `commerce.sales.orders`, ID `order::TENANT-A::1001`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "customerCode": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000,
  "deleted": false
}
```

Customer in `commerce.crm.customers`, ID `customer::TENANT-A::42`:

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "customerCode": "C-42",
  "displayName": "Nguyen An",
  "accountStatus": "ACTIVE"
}
```

Two Shipments belonging to the Order, stored separately in `commerce.sales.shipments`:

```json
{
  "_class": "shipment",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "trackingNumber": "TRACK-7001",
  "state": "IN_TRANSIT",
  "shippedAt": "2026-11-21T08:00:00Z"
}
```

```json
{
  "_class": "shipment",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "trackingNumber": "TRACK-7002",
  "state": "PREPARING",
  "shippedAt": null
}
```

A Shipment can have thousands of `shipment_events` referencing `trackingNumber` or `shipmentId`. **Never** load all events by default when only two Shipment lines are needed on the Order detail page.

The examples use `tenantId` as the logical boundary. Two tenants can share `customerCode` or `orderNumber`; link conditions **must** enforce matching tenants per business rules. `_class` names, `Instant` representation, and aliases must be checked against runtime JSON.

## 4. Version-Based Capability Boundaries: Check Server, Framework, and Edition

Official Spring Data Couchbase documentation describes ANSI JOIN starting in Couchbase Server **5.5**, enabling document joins across fields. Earlier Server versions offered different index/lookup join mechanisms, so `@N1qlJoin` using ANSI JOIN should not be assumed to behave identically there. Note that this is a **Server capability milestone**, not a Spring Data version number.

### 4.1. Three Layers You Must Not Conflate

| Layer | What to Verify | Why |
| --- | --- | --- |
| **Couchbase Server** | Version, edition, SQL++/Query Service, Index Service | Governs ANSI JOIN syntax, join algorithms, hints, scopes/collections, and permissions |
| **Spring Data Couchbase** | Exact dependency version used by the application | Governs annotation/API availability, field names, mapping, and immediate/lazy mechanics |
| **Java SDK and Spring Boot** | SDK version managed by BOM/Boot, Java runtime | Governs query options, reactive/sync APIs, timeouts, serializers, and integration behavior |

Never conclude from "the app uses a recent Spring Boot" that every JOIN style, collection mapping, or query hint works against an older Couchbase Server.

### 4.2. Version Verification Matrix

| Capability | What Docs Confirm | What Must Be Tested in Your Project |
| --- | --- | --- |
| Field-based ANSI JOIN | Couchbase docs describe from Server 5.5+ | Run SQL++ on the real Server and inspect the plan |
| `@N1qlJoin(on = "...")` | Present in older and newer Spring Data Couchbase Javadocs | Verify package/API in your exact dependency |
| `FetchType.IMMEDIATE` / `LAZY` | `IMMEDIATE` is default; `LAZY` loads on access | Measure queries during `findById`, derived queries, and getters |
| `where`, `index`, `rightIndex`, `keys` | Elements documented in Javadoc | Verify generated SQL++ and hint acceptance |
| `hashside` | Javadoc notes Enterprise Edition requirement | Verify license/edition and `EXPLAIN` |
| Scope/collection mapping | APIs available in Spring Data/Server lines supporting collections | Verify exact bucket/scope/collection at runtime |
| Reactive queries | Reactive APIs vary by framework/SDK line | Verify return types and ensure lazy getters do not accidentally block |

This table **does not promise** a feature exists in every patch release or version combination. To stay safe, build a *version-specific compatibility matrix* before rollout. Javadocs for your exact dependency version beat extrapolating from articles written for another release.

### 4.3. How to Determine Exact Versions Without Guessing

In a real project, operators should:

1. Inspect the build's dependency graph/lockfile/BOM for actual **Spring Data Couchbase** and **Java SDK** versions.
2. Check the Spring Boot version and any explicit overrides, not just high-level configuration.
3. Check the connected **Couchbase Server** version and edition.
4. Confirm active Query Service, Index Service, and bucket/scope/collection setup.
5. Open Javadocs and Reference docs for **that exact version branch**; build a minimal example and run integration tests.

This lesson does not inspect a live project config or assert a single version. Code snippets illustrate APIs on supporting versions; the verification method is designed for your real environment.

## 5. `@N1qlJoin` Is an Association Declaration, Not a Foreign Key

### 5.1. Annotation, Aliases, and Conditions

Per Spring Data Couchbase docs, `@N1qlJoin` resides in package:

```java
import org.springframework.data.couchbase.core.query.N1qlJoin;
```

It is placed on the related field:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode"
)
private Customer customer;
```

`lks` is the **left keyspace** (the entity holding the annotation); `rks` is the **right keyspace** (the target entity). `on` is the boolean expression defining match criteria.

When referencing field names, rely on **actual JSON keys**—never assume `@Field` or converters in a given version always transform Java names into SQL++ names the way you guess.

### 5.2. It Does Not Materialize Links Into the Source JSON

`@N1qlJoin` describes **how to load related data**; it does not rewrite Order JSON to embed Customer/Shipment inside the document. An association field materialized in Java by the framework differs from a real embedded object array under `order.items`.

| Concept | Where Is Data Stored? | How Is It Read? |
| --- | --- | --- |
| Embedded `shippingAddress` object | Inside Order JSON | Typically returned by one Order KV read |
| `customerCode` | String on Order; Customer separate | Field-based ANSI JOIN or equivalent query |
| `customerId` | Reference document ID on Order | KV lookup or lookup `JOIN ... ON KEYS` |
| `@N1qlJoin Customer customer` | Java-mapping-level association | Framework loads via query per criteria/fetch policy |
| `customerName` DTO | Response/read model or denormalized field only | Explicit SQL++/service projection |

Thus, `@N1qlJoin` does not enforce cascade save/delete, business-key uniqueness, or multi-document transactions.

### 5.3. Fetch Scope Flowchart

```mermaid
flowchart TD
    A["HTTP Order List / Detail"] --> B["Repository reads root Order set"]
    B --> C{"Is association needed on endpoint?"}
    C -->|"No"| D["Lightweight Order DTO"]
    C -->|"Yes"| E{"Load timing"}
    E -->|"IMMEDIATE"| F["Load link per framework mechanism"]
    E -->|"LAZY"| G["First field access"]
    G --> F
    F --> H["Customer / Shipments"]
    H --> I{"Large child count or pagination needed?"}
    I -->|"Yes"| J["Separate child query + LIMIT/cursor"]
    I -->|"No"| K["Assemble DTO and return API"]
```

Arrows in the diagram show decision flow, **not a guarantee of SQL++ query count**. The same annotation may execute through different mapping paths; observe runtime behavior.

## 6. Spring Data Example: One Customer and Many Shipments

### 6.1. Right-Side Entities

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("customer")
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id private String id;
    private String tenantId;
    private String customerCode;
    private String displayName;
    // Constructors, getters, and setters omitted.
}
```

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("shipment")
@Scope("sales")
@Collection("shipments")
public class Shipment {
    @Id private String id;
    private String tenantId;
    private String orderNumber;
    private String trackingNumber;
    private String state;
    private Instant shippedAt;
    // Constructors, getters, and setters omitted.
}
```

### 6.2. Root Entity with Two Associations of Different Scope

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.query.FetchType;
import org.springframework.data.couchbase.core.query.N1qlJoin;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id private String id;
    @Version private Long version;
    private String tenantId;
    private String orderNumber;
    private String customerCode;
    private String status;
    private Instant createdAt;
    private long total;

    @N1qlJoin(
        on = "lks.tenantId = rks.tenantId " +
             "AND lks.customerCode = rks.customerCode",
        fetchType = FetchType.LAZY
    )
    private Customer customer;

    @N1qlJoin(
        on = "lks.tenantId = rks.tenantId " +
             "AND lks.orderNumber = rks.orderNumber",
        fetchType = FetchType.LAZY
    )
    private List<Shipment> shipments;

    // Constructors, getters, and setters omitted.
}
```

Using `LAZY` here intentionally avoids **loading Customer/Shipments across every list endpoint**. If the Order Detail page always needs both and cardinality is small, you can test `IMMEDIATE`; decide based on endpoint profiling.

The `customer` field expects 0..1 or 1:1; `shipments` expects 0..N. If `customers` holds two documents sharing `(tenantId,customerCode)`, declaring a single Java field `Customer` **does not create uniqueness in Couchbase**; handle duplicate data explicitly.

### 6.3. Repository Reading Root Orders

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    List<SalesOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId, String status
    );
}
```

`findBy...` queries entities by attributes, typically via SQL++ on supporting versions. Conversely, `findById` with a known ID usually runs over KV. However, **association loading cost must be accounted for separately from Order lookup cost**, especially when mapping/fetch policies trigger extra queries.

The `commerce` bucket comes from operations configuration; `@Scope` and `@Collection` alone do not select the bucket. When running the example, confirm right-side entities actually map to `crm.customers` and `sales.shipments` at runtime.

## 7. `FetchType.IMMEDIATE`: Loaded Upfront, but How Immediately?

### 7.1. Annotation Default

Per Spring Data Couchbase Javadocs, `FetchType.IMMEDIATE` is the default on `@N1qlJoin`:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode",
    fetchType = FetchType.IMMEDIATE
)
private Customer customer;
```

API-level meaning: the framework **loads the associated entity upfront** rather than deferring until association access. Still, never assume every load uses **a single SQL++ JOIN** or one round trip: materialization depends on repository path, mapping, and version. Log and trace actual queries on the exact call path.

### 7.2. Example Cost for an Order List Page

Suppose `/orders` returns 50 Orders, each with one Customer and 3 Shipments:

| Fetch Scope | Logical Volume If Fully Populated |
| --- | --- |
| Order only | 50 Orders |
| Order + Customer | 50 Orders + up to 50 Customers |
| Order + Customer + Shipment | 50 Orders + up to 50 Customers + roughly 150 Shipments |

These are **hypothetical logical object counts**, not guaranteed SQL++ query or KV round-trip counts. Multiple Orders may share a Customer; the framework/SDK may batch or issue separate queries. Measure to know for sure.

If the endpoint returns only `orderNumber`, `status`, and `total`, loading 150 Shipments adds zero value. `IMMEDIATE` bloats the read path even when the client ignores those fields.

### 7.3. When Immediate Makes Sense

- A detail page **always requires** a small association.
- Cardinality has a tight upper bound and data usually exists.
- Accessing each relationship immediately follows in the endpoint, and profiling confirms acceptable cost.
- Simpler object mapping outweighs custom queries, verified for your version.

Immediate is not inherently "bad"; it is simply an **eager data-loading commitment** that must be justified by the workload.

## 8. `FetchType.LAZY`: Loaded on First Access, Not Automatic Pagination

### 8.1. Lazy Configuration

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.LAZY
)
private List<Shipment> shipments;
```

Per the `FetchType` Javadoc, `LAZY` loads associated entities **when accessed**, and the association fetch is documented as occurring **only once** on the managed object under API semantics. That does not mean the whole HTTP request issues only one query.

### 8.2. One Request Can Touch Many Different Objects

```java
List<SalesOrder> orders = repository
    .findByTenantIdAndStatusOrderByCreatedAtDesc(
        "TENANT-A", "PAID"
    );

for (SalesOrder order : orders) {
    int count = order.getShipments().size();
    // Build display row for each Order.
}
```

With 100 Orders, the loop touches 100 associations. Each proxy/association fetches once, **yet 100 logical fetches still occur**. This is a variant of **N+1**: one query for the parent list plus many queries/lookups per parent.

You cannot look at `fetchType = LAZY` and claim an API avoids N+1. It only **defers** work that may still happen.

### 8.3. Serialization, `toString()`, and DTO Mapping Can Trigger Loading

Seemingly innocent lines:

```java
logger.debug("order={}", order);  // toString() may invoke getters
return objectMapper.writeValueAsString(order); // serializer may read getters
```

can invoke `getCustomer()` or `getShipments()` depending on class and serializer definitions. Therefore:

1. Never expose entities with lazy associations directly as large API responses.
2. Never call association getters inside `toString()`, `equals()`, or hash logic that accidentally triggers I/O.
3. Use explicit DTOs/projections listing only needed fields.
4. Measure query counts across the **entire request**, including response serialization—not just the repository call.

### 8.4. Lazy Does Not Create an Immutable Snapshot

Suppose an Order loads at 10:00, and Shipments are lazily fetched at 10:01 after a staff member adds a new shipment. The Order and Shipments can reflect **different points in time**. That is fine if the UI wants "latest info," yet unacceptable as an atomic accounting snapshot when multi-document consistency is required.

Once an association is loaded, later changes to right-side documents **do not automatically refresh the Java field**. `FetchType.LAZY` documents loading on first access, not a live subscription or watch stream.

### 8.5. Lazy Does Not Bound Child Count

An Order with 30,000 Shipments or Events still pulls an enormous collection once the getter triggers materialization. If you need the 20 latest records, build a dedicated child query with `WHERE`, `ORDER BY`, `LIMIT`, and matching indexes.

## 9. Fetch Scope Across Different Access Paths

Do not assume all of the following paths behave identically:

| Read Path | What to Verify | Risk |
| --- | --- | --- |
| `repository.findById(id)` | Root KV lookup, whether and when associations load | Undercounting queries if looking only at KV |
| Derived query `findByTenantId...` | Root SQL++, discriminator, projection, association fetch | Fan-out when returning many roots |
| Repository `@Query` returning entity | Whether custom query provides metadata to map entity | Unexpected mapping behavior |
| Repository `@Query` returning projection | Whether full entity/associations are materialized | Projection may differ from root entity |
| `CouchbaseTemplate` | Version-specific entity conversion and query APIs | Different mapping/fetch paths than repositories |
| Java SDK `Cluster.query(...)` | Returns raw JSON/rows mapped manually | Does not apply Spring Data's `@N1qlJoin` |
| Reactive repository/template | Return types, mapping, non-blocking lazy behavior | Blocking getters, concurrency, N+1 |

### 9.1. Two Distinct Loading Phases

Keep a clear boundary between:

- **Root acquisition:** finding or reading Order documents via KV or SQL++.
- **Association materialization:** loading Customer/Shipments based on join conditions and fetch policy.

A fast `EXPLAIN` on the root query does not prove the overall request is fast if materializing associations afterward dominates runtime.

### 9.2. Do Not Assume Custom Projections Load Entity Associations

`@N1qlJoin` belongs to entity mapping; a query returning a slim DTO such as:

```sql
SELECT META(o).id AS orderId, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A";
```

does not magically turn into "DTO with Customer and Shipments" merely because the Java entity defines two annotated fields. The projection and result-mapping path determine which fields are populated. When an API needs fields from multiple collections, query them explicitly or verify association-loading support.

## 10. `on`, `where`, and Filter Boundaries

### 10.1. `on` Defines the Relationship

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber"
)
private List<Shipment> shipments;
```

The join condition specifies which Shipments belong to which Order. Omitting `tenantId` in systems with overlapping order numbers across tenants causes wrong results and data leaks.

### 10.2. `where` Is an Additional Filter

The annotation API includes `where`:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    where = "rks.state = 'IN_TRANSIT'"
)
private List<Shipment> inTransitShipments;
```

Within the annotation, `on` and `where` use `lks`/`rks` aliases; verify how they combine into SQL++ on your running version. This snippet alone does not guarantee the framework preserves the root Order when no Shipment matches.

### 10.3. `LEFT JOIN` Warning: Predicate Placement Changes Semantics

Query preserving Orders without Shipments:

```sql
SELECT META(o).id AS orderId, s.trackingNumber
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`sales`.`shipments` AS s
  ON o.tenantId = s.tenantId
 AND o.orderNumber = s.orderNumber
 AND s.state = "IN_TRANSIT"
WHERE o.tenantId = "TENANT-A";
```

Moving `s.state = "IN_TRANSIT"` from `ON` to `WHERE` can **drop Orders lacking a matching Shipment**. That is a SQL++ semantic difference, not merely a performance tweak.

With `@N1qlJoin(where=...)`, inspect generated SQL++ and test unmatched roots; never assume it equals placing the condition in `ON`.

### 10.4. Annotation Filters Do Not Replace Pagination

`where = "rks.state = 'IN_TRANSIT'"` narrows Shipments by state, but cannot express "20 newest Shipments by `shippedAt` per Order." For per-parent sorted and limited child queries, use a dedicated API on the Shipment collection:

```sql
SELECT META(s).id AS shipmentId,
       s.trackingNumber, s.shippedAt, s.state
FROM `commerce`.`sales`.`shipments` AS s
WHERE s.tenantId = "TENANT-A"
  AND s.orderNumber = "ORD-1001"
ORDER BY s.shippedAt DESC, META(s).id DESC
LIMIT 20;
```

When child pagination is required, explicit queries offer a far clearer contract than an unbounded association list.

## 11. Version-Dependent Annotation Options

According to the `N1qlJoin` Javadoc, beyond `on`, optional elements include `fetchType`, `where`, `index`, `rightIndex`, `hashside`, and `keys`. Treat them as a **conditional toolkit**, not a checklist to "enable everything for speed."

| Option | Scope of Effect | Javadoc Default | Notes |
| --- | --- | --- | --- |
| `on` | Join criteria between `lks` and `rks` | Required | Must match real JSON fields, tenant, and cardinality |
| `fetchType` | Association load timing | `IMMEDIATE` | `LAZY` defers loading; does not batch or paginate |
| `where` | Additional filter condition | Empty string | Can change outer-join semantics |
| `index` | Index hint for **`lks`**, the current entity side | Empty string | Effective only when planner supports it and index is valid |
| `rightIndex` | Index hint for **`rks`**, the associated entity side | Empty string | Must be maintained across DDL changes |
| `hashside` | Hint for `rks` side in hash joins | `NONE` | Has edition requirements per docs |
| `keys` | Document-key hint narrowing keyspace | Empty array | Does not replace foreign keys or make `on` into `ON KEYS` |

### 11.1. `index` and `rightIndex` Do Not Create Indexes

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode",
    index = "ix_orders_tenant_status_created",
    rightIndex = "ix_customers_tenant_code"
)
private Customer customer;
```

This is a **hint example**, not mandatory advice for every entity. Both indexes must:

1. Exist on the **exact target collections**; matching names in another scope do not count.
2. Be built and online to serve queries.
3. Align with the predicates and join algorithm chosen by the optimizer.
4. Be benchmarked on representative workloads before and after adding hints.
5. Have a maintenance plan whenever index names or query schemas change.

Without evidence, **omit hints first** and let the optimizer choose. Hardcoded hints make queries brittle as statistics and data distributions shift.

### 11.2. `hashside` and Edition: Do Not Assume Community Support

The API exposes `HashSide.BUILD`, `HashSide.PROBE`, and `HashSide.NONE`. Spring Data Couchbase docs note **hash join hints require Couchbase Enterprise Edition** support in applicable version combinations.

A hash join builds a hash table on the build side and probes from the probe side; efficiency depends on both set sizes, available memory, and selectivity. Never slap `hashside = HashSide.BUILD` onto every query just after seeing `BUILD`. Check plans and edition requirements first.

Java syntax illustration **for verified environments only**:

```java
import org.springframework.data.couchbase.core.query.HashSide;

@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode",
    hashside = HashSide.BUILD
)
private Customer customer;
```

In an unsupported environment, hints may be ignored or fail to produce the expected plan depending on version. Trust only **actual SQL++ and `EXPLAIN`**, not the mere fact that Java compiles.

### 11.3. `keys` Narrows Keyspace, Not Automatic Key Referencing

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode",
    keys = {"customer::TENANT-A::42"}
)
private Customer customer;
```

This illustrates the `String[] keys` element in supporting versions. **Never copy this static key into a multi-tenant production model**: it restricts the keyspace to the literal keys written in the annotation rather than dynamically reading each Order's reference ID.

If an Order already holds Customer's document ID, **KV lookups by ID** or SQL++ `JOIN ... ON KEYS` are much cleaner than forcing static `keys`. Whenever using a key hint, verify how it translates into SQL++ and what happens when keys are missing.

### 11.4. Do Not Mix API Capabilities Across Versions

Compiling an import of `N1qlJoin` does not prove every `hashside`/`rightIndex`/`keys` feature from newer docs works on your running cluster. Always:

- Check annotation elements at compile time against the real dependency.
- Inspect the exact SQL++/hints sent to the Server.
- Verify Server version and edition.
- Compare `EXPLAIN`, row counts, and latency after enabling hints.
- Include these checks in version-upgrade pipelines.

## 12. Resources and Indexes: Broad Fetch Scopes Quickly Become Query Service Bottlenecks

### 12.1. Order-Side Index

For list queries by tenant/status/time:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

This is a **candidate** index for selecting input Orders. A root query lacking selective predicates scans more documents and amplifies downstream association fan-out.

### 12.2. Customer- and Shipment-Side Indexes

```sql
CREATE INDEX ix_customers_tenant_code
ON `commerce`.`crm`.`customers`(
    `tenantId`, `customerCode`
);

CREATE INDEX ix_shipments_tenant_order_time
ON `commerce`.`sales`.`shipments`(
    `tenantId`, `orderNumber`, `shippedAt` DESC
);
```

The Customer index supports matching on `tenantId/customerCode`; the Shipment index supports child lookups by `tenantId/orderNumber` and time-ordered queries. Check actual SQL++ because an association query does not implicitly add `ORDER BY shippedAt`.

Every index adds build, storage, and mutation-maintenance overhead. Do not create a shorter `ix_shipments_tenant_order` unless benchmarks show substantial gains over the existing index.

### 12.3. Verify on the Exact Keyspaces

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND (
       (scope_id = "sales" AND keyspace_id IN ["orders", "shipments"])
    OR (scope_id = "crm"   AND keyspace_id = "customers")
  );
```

An index on `commerce.sales.orders` does not index JSON fields of `commerce.crm.customers`. Wait for indexes to become available (typically `online`), verify exact definitions, and only then enable dependent queries.

### 12.4. Root Query `EXPLAIN` Does Not Capture Full Lazy Cost

Root example:

```sql
EXPLAIN
SELECT META(o).id AS orderId, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 50;
```

If the service subsequently calls `getShipments()` on 50 Orders, this root plan no longer reflects the full workload. Run `EXPLAIN` and Query Profile on **all association-loading queries** as well, and count how many times they execute.

### 12.5. Metrics You Must Measure

| Layer | Metric | What to Diagnose |
| --- | --- | --- |
| HTTP/API | p50/p95/p99, response bytes, timeouts | Are associations bloating payloads? |
| Java | Repository calls, getter accesses, DTO/serialization time | When is lazy loading triggered? |
| SQL++ | Total query count, total/avg duration, rows returned | N+1 or one oversized query? |
| Operator | IndexScan, spans, Fetch, join, Order, Limit | How many documents are scanned/fetched? |
| Index Service | CPU, memory, disk, and index state | Capacity shortage or lag? |
| KV | Lookups by ID, write latency | Can load shift from Query to KV? |
| Consistency | Index wait time by scan mode | Waiting on freshness or slow scans? |

Exact metric names vary by version and observability tooling. Never declare an endpoint "definitely N+1" without counting actual queries.

## 13. When an Association Has High Cardinality: Choose Dedicated APIs

### 13.1. Distinguish Small vs. Unbounded Relationships

| Relationship | Assumed Cardinality | Reasonable Strategy to Test |
| --- | --- | --- |
| Order → Customer | 0 or 1 | `@N1qlJoin`/KV |
| Order → Shipments | 0–5 | Association list or explicit query |
| Shipment → Events | 0–100,000 | Separate paginated child query |
| Team → Members | 0–1,000,000 | Edge collection + index/cursor |

A lazily loaded `List<Shipment>` still loads **the entire list** once the getter triggers materialization. It does not magically become a `Page<Shipment>` with limits and cursors.

### 13.2. Paginated Child Queries

```sql
SELECT META(e).id AS eventId,
       e.eventTime, e.eventType
FROM `commerce`.`sales`.`shipment_events` AS e
WHERE e.tenantId = "TENANT-A"
  AND e.trackingNumber = "TRACK-7001"
ORDER BY e.eventTime DESC, META(e).id DESC
LIMIT 50;
```

Candidate index:

```sql
CREATE INDEX ix_events_tenant_tracking_time
ON `commerce`.`sales`.`shipment_events`(
    `tenantId`, `trackingNumber`, `eventTime` DESC
);
```

For cursors using an ID tie-breaker, verify how the optimizer handles ordering and page predicates. Never claim a three-field index guarantees avoiding `Order` for `META(e).id`; confirm with `EXPLAIN`.

### 13.3. Paginate at the Parent Level Before Joining Many Children

A query:

```sql
SELECT META(o).id AS orderId, s.trackingNumber
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`sales`.`shipments` AS s
  ON o.tenantId = s.tenantId
 AND o.orderNumber = s.orderNumber
WHERE o.tenantId = "TENANT-A"
LIMIT 50;
```

returns up to 50 **post-join rows**, not 50 **distinct Orders**. When an endpoint requires a page of Orders, select the Orders first and decide how to fetch child data per page; never slap `LIMIT` onto a join and call pagination done.

## 14. DTOs, `@Query`, and KV: Avoid Pulling Unnecessary Object Graphs

### 14.1. DTO for an Order List

A lightweight DTO:

```java
import java.time.Instant;

public record OrderListRow(
    String orderId,
    String orderNumber,
    String status,
    Instant createdAt,
    long total
) {}
```

A SQL++ query can project only those fields:

```sql
SELECT META(o).id AS orderId,
       o.orderNumber, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
ORDER BY o.createdAt DESC
LIMIT $limit;
```

The DTO has no `Customer customer` or `List<Shipment> shipments` fields, so the API avoids materializing associations for list pages. Specific mapping behavior must match your Spring Data version; when full control is needed, use Java SDK queries and map JSON rows explicitly.

### 14.2. Single-Entity `@Query` vs. Multi-Source SQL++

Repositories support `@Query` and entity-mapping macros:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND tenantId = $1 AND status = $2")
List<SalesOrder> findOrdersForTenant(
    String tenantId, String status
);
```

Macros support single-entity mapping, not an automatic multi-relationship "fetch plan" for an arbitrary DTO. When you need Customer alongside Order, write explicit SQL++:

```sql
SELECT META(o).id AS orderId,
       o.status,
       c.displayName AS customerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
WHERE o.tenantId = $tenantId
  AND o.status = $status
LIMIT $limit;
```

To populate the DTO accurately, handle aliases and `NULL`/`MISSING` explicitly. Never assume matching field names across two Java classes trigger automatic framework JOINs.

### 14.3. KV by ID vs. Field-Based SQL++

If Order stores Customer's document ID:

```json
{
  "customerId": "customer::TENANT-A::42"
}
```

and the API already knows that ID, `customerRepository.findById(customerId)` uses KV without needing a secondary index on `customerCode` just to fetch one document.

In SQL++, you can write a lookup join:

```sql
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";
```

This is a **different join mechanism** from `@N1qlJoin` declaring a field-based ANSI match. Whenever a model has stable target IDs, weigh the benefits of KV/lookup joins against maintaining business-key links.

## 15. Reactive: Version Limits and Non-Blocking Contracts

Reactive queries enable asynchronous I/O in Java, yet **lazy entity getters do not magically turn into a `Flux` or `Mono`**.

### 15.1. Why Caution Is Essential

```java
Flux<SalesOrder> orders = reactiveOrderRepository
    .findByTenantId("TENANT-A");

Flux<Integer> shipmentCounts = orders.map(
    order -> order.getShipments().size()
);
```

This is a **conceptual illustration**; repository methods, getters, and types must be defined in your project. Calling `getShipments()` can invoke a dedicated association-loading mechanism, and must never be assumed non-blocking merely because it runs inside `map`.

In a reactive pipeline, calling blocking code on a sensitive scheduler thread reduces throughput and violates latency guarantees. Verify on your actual Spring Data Couchbase version and inspect thread/I/O behavior when needed.

### 15.2. Explicit Reactive Queries Are Usually Easier to Control

Reactive repository example for Shipment:

```java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveShipmentRepository
        extends ReactiveCouchbaseRepository<Shipment, String> {

    Flux<Shipment> findByTenantIdAndOrderNumber(
        String tenantId, String orderNumber
    );
}
```

The service explicitly calls this query only on detail screens needing Shipments, bounding request counts and timeouts. Across a 50-Order list, calling the repository inside `flatMap` per Order still creates N+1; bound concurrency, batch keys where appropriate, or use a page-level SQL++ query instead.

### 15.3. Required Reactive Tests

1. Verify you are on a Spring Data/SDK version with the corresponding reactive APIs.
2. Profile threads and I/O time when associations are accessed.
3. Test timeouts, cancellation, and endpoint backpressure.
4. Measure concurrent queries and Query/KV Service pool usage.
5. Ensure serialization cannot trigger uncontrolled lazy getter calls.
6. Verify associations cannot leak cross-tenant or expired-TTL data.

Never raise concurrency merely to hide an overly broad association-fetching design.

## 16. Correctness and Security: Fetch Scope Must Never Exceed Authorization Scope

### 16.1. Multi-Tenant Joins

This relationship:

```java
@N1qlJoin(on = "lks.customerCode = rks.customerCode")
private Customer customer;
```

is insufficient if `C-42` appears in multiple tenants. At minimum, use:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode"
)
private Customer customer;
```

Join conditions only enforce data matching; **authorization** must still rely on authenticated identity, roles, and trusted context. Never allow clients to supply arbitrary tenants or inspect all Customer fields just because codes match.

### 16.2. `NULL`, `MISSING`, and Duplicate Keys

If Order's `customerCode` is string `"42"` while Customer's is number `42`, never assume equality normalizes types. If multiple Customers share a business key, a single-valued Java field `Customer customer` **cannot fix broken uniqueness**.

You need:

- Consistent JSON types and canonicalization at write time.
- Verification of `NULL`/`MISSING`, empty keys, soft deletes, and `_class` discriminators.
- Explicit handling of 0/1/many matches.
- Deterministic IDs with KV insert-if-absent or domain uniqueness checks when strict uniqueness is required.
- Legacy data reconciliation before enabling associations on endpoints.

### 16.3. TTL and Deletion Rights

Customer expiration/retention deletion does not clear Order or `customerCode`. Shipment expiration does not automatically refresh a Java `order.shipments` field. Once a lazy association loads, it keeps the state from fetch time until the entity is reloaded.

Enforce personal-data policies, snapshot/copy retention, and target-collection permissions. Loading full Customer objects into public DTOs can leak emails or addresses unnecessarily.

### 16.4. CAS and Transactions Are Separate Write Mechanisms

`@Version`/CAS detects concurrent overwrites on a single document; it does not synchronize Customer code changes across both Order and Customer. Transactions (within SDK/Couchbase support boundaries) provide multi-operation atomicity; `@N1qlJoin` never creates transactions or cascades during `save`.

An association-reading model must have an explicit **freshness contract**:

- Historical Order snapshots may stay unchanged when Customer updates.
- Current Customer names may need re-reading when opening a page.
- Sensitive authorization decisions may need fresher data than an association cache.

### 16.5. GSI Consistency and Multiple Read Timestamps

GSIs are maintained asynchronously from KV mutations. Index-backed SQL++ queries have two common scan consistency modes:

| Level | Behavior |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for indexes to catch up; may observe temporarily stale state |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations at query time; may raise latency |

If the root entity loads first and Customer/Shipments lazy-load afterward, the data can come from **different timestamps**. `REQUEST_PLUS` does not create an atomic snapshot across multiple reads, nor does it replace CAS/transactions.

## 17. Decision Table: Choosing Fetch Scope per Endpoint

| Read Path | Cardinality | Suitable Starting Scope | Why |
| --- | --- | --- | --- |
| `GET /orders/{id}` | 1 Order, 1 Customer, few Shipments | Small IMMEDIATE or explicit DTO | Detail view needs associations, though still benchmark |
| `GET /orders?status=PAID` | 50 Orders/page | DTO without associations; or LAZY without field access | Avoids redundant data |
| `GET /orders/{id}/shipments` | 0–5 Shipments | Dedicated query or field association | Separates lifecycle and permissions |
| `GET /shipments/{id}/events` | 0–100,000 Events | Paginated/cursor child query | Never materialize the entire list |
| Dashboard showing Customer names for thousands of Orders | Repeated Customer IDs/codes | SQL++ JOIN/DTO, batching, or read model | Avoids N+1, tuned to workload |
| Payment / accounting reconciliation | Requires exact snapshot | Domain snapshot/transaction | Lazy does not guarantee a consistent snapshot |
| Reactive API loading many Orders | High concurrency | Bounded explicit reactive queries | Never assume LAZY getters are non-blocking |

### 17.1. Recommended Rule of Thumb

**List screens should use a list read model**, rather than serializing full entities. **Detail screens can use a detail read model**, loading small associations genuinely needed. Unbounded relationships deserve dedicated paginated endpoints.

This is a design guideline, not a ban on `@N1qlJoin`. When framework support fits and workloads are small, annotations keep code concise; when complex queries, cursors, or DTOs are required, explicit SQL++ is often easier to tune.

## 18. Version Upgrade and Rollout Checklist

### 18.1. Before Upgrading Dependencies

| Verification Gate | What to Confirm |
| --- | --- |
| API presence | `N1qlJoin`, `FetchType`, `HashSide`, and annotation elements in that version's Javadoc |
| Server compatibility | Server ANSI JOIN support, scope/collection mapping, Query Service |
| Edition | Is hash join/`hashside` supported? |
| JSON mapping | `@TypeAlias`, `@Field`, discriminators, `Instant` converters |
| Repository paths | Do `findById`, derived queries, `@Query`, and reactive change generated SQL++? |
| Fetch semantics | Do IMMEDIATE/LAZY load at the expected time and query count? |
| Error behavior | 0/1/many matches, `NULL`/`MISSING`, timeouts, missing indexes |
| Performance | Query p95/p99, N+1, response bytes, Index Service load |

### 18.2. When Adding a Hint

Suppose you want to test `rightIndex = "ix_customers_tenant_code"`:

1. Confirm the index matches the exact keyspace/definition and is `online`.
2. Run the query without the hint and record the plan and Query Profile.
3. Enable the hint in a test environment and inspect the **generated SQL++**.
4. Rerun on the same workload; measure latency, entries scanned, Fetch, and Join rows.
5. Evaluate across large and small tenants and skewed data.
6. If gains are unclear, drop the hint to avoid coupling to DDL changes.
7. Re-test after Server/Spring Data upgrades since optimizers and APIs evolve.

### 18.3. Expand → Verify → Switch → Observe → Contract

```text
Keep existing read path
   |
   v
Create needed indexes and wait for online
   |
   v
Test @N1qlJoin / DTO / explicit query in staging
   |
   v
Verify actual SQL++, outputs, N+1, and performance
   |
   v
Canary / feature flag for the new endpoint
   |
   v
Monitor Query/Index/KV, verify permissions and rollback
   |
   v
Retire old indexes/read path once dependencies are gone
```

When shifting code across Spring Data versions, **keep schemas and indexes compatible during rolling deployments**. Never drop an old index merely because the new annotation builds; older instances or batch jobs may still execute different queries.

## 19. Quick Diagnostics for Loading and Version Issues

| Symptom | Possible Cause | Inspection / Fix |
| --- | --- | --- |
| Java compiles yet hint has no effect | Server/edition/plan unsupported or optimizer ignores it | Read generated SQL++, `EXPLAIN`, check edition |
| `hashside`/`rightIndex` fails to compile | Dependency API differs from docs read | Check actual dependency version and matching Javadoc |
| One `findById` triggers multiple requests | IMMEDIATE associations or extra mapping loads | Trace full request, compare IMMEDIATE/LAZY |
| `getShipments()` is very slow | LAZY triggered loading a huge list | Query Shipments separately with pagination and indexes |
| List endpoint suddenly slows down | Serializer invoked lazy getter or IMMEDIATE added | Switch to DTOs, count queries and response bytes |
| Reactive migration still blocks | Lazy getters are not guaranteed non-blocking | Use explicit reactive repository/SDK queries |
| Tenant B Customer appears | `on` lacks tenant filter or broken filtering | Verify matching and dual-side authorization |
| Association holds one Customer despite duplicates | Uniqueness invariant violated, unpredictable mapping | Reconcile data, deterministic IDs, version testing |
| `where` drops Orders altogether | Right-side filter after outer join | Compare `ON`/`WHERE` in runtime SQL++ |
| Association field is always empty | Wrong JSON name, data type, `_class`, or scope | Inspect raw documents and `lks`/`rks` aliases |
| Index is `online` yet API stays slow | Index not selected, heavy fan-out/Fetch | `EXPLAIN` and Query Profile across all queries |
| Subsequent LAZY call returns stale info | Association was already fetched; does not auto-refresh | Define reload/refresh and appropriate consistency |
| Query breaks after index rename | Hint hardcodes old index name | Phased migration, update or remove hint |
| Timeouts occur only when Shipments exist | Heavy child load or skewed distribution | Check cardinality, limits, pagination |
| Newly written Shipment missing | GSI lagging or lazy timing | Choose scan consistency or KV lookup |
| Deleted Customer leaves code on Order | No automatic FK/cascade | Fallback snapshot, retention, cleanup |
| Version upgrade changes query count | Materialization/mapping changed | Integration regression suite on the target version |

## 20. Hands-On Exercise: Measuring Association Fetch Scope Across Versions

**Environment:** A lab with a Spring Data Couchbase version actually providing `@N1qlJoin`, a Couchbase Server supporting ANSI JOIN, and collections `commerce.sales.orders`, `commerce.sales.shipments`, and `commerce.crm.customers`. Run DDL and deletions only on authorized test data.

### Step 1 — Record the Capability Matrix

Fill in:

| Component | Actual Recorded Value | Evidence |
| --- | --- | --- |
| Spring Boot | Not determined | Build/dependency report |
| Spring Data Couchbase | Not determined | Dependency tree + matching Javadoc |
| Java SDK | Not determined | Dependency tree |
| Couchbase Server | Not determined | Cluster metadata |
| Server edition | Not determined | Cluster/enterprise licensing |
| Does `@N1qlJoin` have `rightIndex`? | Not determined | Compile/Javadoc |
| Is `hashside` supported? | Not determined | Edition + generated SQL++/`EXPLAIN` |

Do not fill from memory. The goal is recognizing that **two environments running identical Java code can have different Server versions, editions, and execution plans**.

### Step 2 — Prepare Baseline and Edge Data

Create test cases:

1. Order A with one Customer and three Shipments.
2. Order B with no Customer and no Shipments.
3. Order C whose customer code matches a Customer in another tenant.
4. Order D with 100 Shipments to simulate a larger relationship.
5. One Shipment with `state = "IN_TRANSIT"`, another with `state = "CANCELLED"`.
6. A Customer whose `displayName` changes after an Order has already been loaded.

Ensure documents have clear IDs and `tenantId`; avoid production data.

### Step 3 — Compare IMMEDIATE and LAZY on a Single Order

Variant A:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.IMMEDIATE
)
private List<Shipment> shipments;
```

Variant B:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.LAZY
)
private List<Shipment> shipments;
```

Measure:

- SQL++ query count on `findById` before touching the getter.
- Query count after the first `getShipments()` call.
- Query count on a second getter access on the **same entity instance**.
- Latency and bytes for Order B (zero Shipments).
- Impact of serializing the entity to JSON.

Report figures only after measuring; never assume one configuration always runs exactly one query.

### Step 4 — Reproduce N+1 on a List

Load 50 Orders, each with 1–3 Shipments:

```java
List<SalesOrder> orders = repository
    .findByTenantIdAndStatusOrderByCreatedAtDesc(
        "TENANT-A", "PAID"
    );

for (SalesOrder order : orders) {
    int numberOfShipments = order.getShipments().size();
    // Record query count and elapsed time after each iteration.
}
```

Compare `LAZY` with getter access, `LAZY` without getter access, and a DTO list. Measure all SQL++/KV queries from start until the response finishes serializing.

### Step 5 — Test `where` and Missing Data

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    where = "rks.state = 'IN_TRANSIT'",
    fetchType = FetchType.LAZY
)
private List<Shipment> inTransitShipments;
```

For an Order with zero Shipments, check whether the root Order survives and what the association returns. Compare generated SQL++ against two `LEFT JOIN` queries placing `s.state` in `ON` vs. `WHERE` to see the effective semantics.

### Step 6 — Benchmark Indexes and Test Hints in Staging

Create Customer and Shipment indexes in the lab:

```sql
CREATE INDEX ix_lab_customers_tenant_code
ON `commerce`.`crm`.`customers`(
    `tenantId`, `customerCode`
);

CREATE INDEX ix_lab_shipments_tenant_order
ON `commerce`.`sales`.`shipments`(
    `tenantId`, `orderNumber`
);
```

Wait until indexes are `online`, run `EXPLAIN` on the real association query, and save the plan. Next, test `rightIndex` with the lab index name **only if supported by your version**, comparing plans and latency. For `hashside`, test only after verifying edition and Server support; never force it regardless of environment.

### Step 7 — Verify Timing and Consistency

Load an Order, then update the Customer or add a Shipment. Compare:

- An unfetched `LAZY` association accessed for the first time after the mutation.
- An already-fetched association on **the same Java object**.
- Reloading the entity from the repository and fetching again.
- SQL++ `NOT_BOUNDED` vs. `REQUEST_PLUS` when an endpoint must observe fresh writes.

Explain why differences are not necessarily annotation bugs: they involve **already-materialized Java state**, **GSI freshness**, and **multiple reads without a shared transaction snapshot**.

### Measurement Recording Template

| Case | SQL++/KV Queries | p95 Latency | Documents/Rows Returned | Consistency | Conclusion |
| --- | --- | --- | --- | --- | --- |
| IMMEDIATE 1 Order | Not measured | Not measured | Not measured | Not determined | |
| LAZY, getter untouched | Not measured | Not measured | Not measured | Not determined | |
| LAZY, first getter call | Not measured | Not measured | Not measured | Not determined | |
| LAZY, second getter call | Not measured | Not measured | Not measured | Not determined | |
| List 50 Orders + getter | Not measured | Not measured | Not measured | Not determined | |
| Order list DTO | Not measured | Not measured | Not measured | Not determined | |
| `rightIndex` hint | Not measured | Not measured | Not measured | Not determined | |

This template is an **evidence-gathering worksheet**, not pre-measured cluster output.

### Self-Check Questions

1. Which dimensions make up association fetch scope beyond `IMMEDIATE`/`LAZY`?
2. Why does a KV `findById` not guarantee the whole request executes only one read?
3. Where is `@N1qlJoin` placed, and what do `lks` and `rks` represent?
4. What is the default `fetchType` according to the Javadoc?
5. Does "lazy fetch once" prevent N+1 when 100 entities each have their association accessed?
6. How can serializers or `toString()` affect lazy-loading performance?
7. Why might an already-fetched association not update when the right-side document changes?
8. How does `where` differ from `on` when unmatched roots must be kept?
9. Which sides do `index` and `rightIndex` apply to?
10. What edition, plan, and resource dependencies govern `hashside`?
11. Does `keys` replace foreign keys or act as dynamic `ON KEYS`?
12. Why must Spring Data and Couchbase Server versions be verified independently?
13. Should a list of 50 Orders needing only status load `List<Shipment>`? What are the alternatives?
14. Why is `LAZY` not a pagination API for 100,000 events?
15. Does a reactive repository guarantee lazy getters are non-blocking?
16. Does `REQUEST_PLUS` create an atomic snapshot across two reads one minute apart?
17. When upgrading framework versions, what evidence should you capture to confirm zero regressions?
18. If JSON uses field `customer_code` instead of `customerCode`, what must you verify in the annotation condition?

## 21. Version-Specific Reference Documentation

Official sources to consult for your exact version:

1. [Spring Data Couchbase — ANSI Joins](https://docs.spring.io/spring-data/couchbase/reference/couchbase/ansijoins.html): describes `@N1qlJoin`, `lks`/`rks`, `LAZY`, and join hints.
2. [Spring Data Couchbase — Javadoc `N1qlJoin`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/N1qlJoin.html): required/optional elements and defaults.
3. [Spring Data Couchbase — Javadoc `FetchType`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/FetchType.html): definitions of `IMMEDIATE`, `LAZY`, and fetch-on-access semantics.
4. [Couchbase Server — ANSI JOIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html): join types, predicates, index/nested-loop/hash hints, and edition limitations.
5. [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repositories, queries, and data access options.

In real projects, swap generic doc links for the **exact version branch** of your verified framework and Server. Only once dependencies and cluster configuration are known can you make firm claims about a specific hint or fetch behavior.

## 22. Conclusion

**Association fetch scope is a design contract, not just an enum value.** `@N1qlJoin` lets you declare field-based associations, `IMMEDIATE` loads eagerly, `LAZY` defers until access, and `where` plus hints tune queries within supported feature limits. Yet no option automatically solves N+1, large-relationship pagination, uniqueness, cascades, transactions, or access control.

In **Spring Data Couchbase**, tailor fetched data per endpoint: use lightweight DTOs for lists, small eager/lazy associations only when genuinely needed, separate child queries for large collections, or explicit KV/SQL++ when precise control matters. Before rolling out or upgrading versions, verify **Spring Data/SDK/Server/edition**, inspect generated SQL++, read `EXPLAIN` and Query Profile, and test missing/duplicate data, tenants, TTL, CAS, transactions, and scan consistency. Doing so keeps your application **fetching the right relationships, at the right time, at the right size, and stable as the system scales**.
