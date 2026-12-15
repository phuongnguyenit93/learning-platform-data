# Early Filtering

In the **Processing Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **early filtering** is the principle of **identifying and eliminating unneeded data as close to the source and as early before processing, copying, transmitting, or exporting steps as possible**. When a task needs only one partner's orders for the current day, the system should not read the entire order warehouse and filter in the browser. When a report needs only order counts by region, the pipeline should not move names, phone numbers, and full addresses across multiple systems before building the report.

Early filtering helps enforce **purpose-driven data minimization**: right record set, right fields, right time window, right recipient. Benefits include smaller leakage surface, fewer sensitive copies, lower network traffic, lower compute cost, and lighter retention/deletion burden. Yet early filtering **does not by itself grant access permissions, does not prove data is anonymous, does not replace masking, and does not replace lifecycle controls**.

> **Core principle:** Decide **which data is needed for an authorized task** first; enforce filters at the **closest trusted boundary to the source possible**; verify what data actually crosses permission, network, memory, log, cache, and downstream boundaries. Never use performance gains as an excuse to skip authorization, auditing, or retention obligations.

This lesson examines early filtering across databases, APIs, ETL, stream processing, message brokers, BI, observability tools, and partner data flows. It ties into classification policy design, masking, collection limits, retention, deletion, and protecting logs, backups, and test data throughout the lifecycle.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **early filtering** at the record, field, time, tenant scope, purpose, and destination levels.
2. Distinguish **business filtering**, **authorization filtering**, **field projection**, **masking**, **aggregation**, **retention**, and **predicate pushdown**.
3. Identify where unneeded data gets processed if filtering occurs too late.
4. Design **deny-by-default** filters without relying on client-asserted permissions.
5. Write SQL queries with appropriate `WHERE`, projection, pagination, and tenant/assignment predicates.
6. Design Spring Boot services/APIs that filter server-side and prevent over-fetch, cross-tenant leaks, and mass assignment.
7. Choose filter placement in ETL/ELT, streaming, events/webhooks, data warehouses, and search.
8. Handle filtering impacts on late-arriving data, joins, aggregates, small groups, and business integrity.
9. Incorporate labels, C/I/A, and obligations into decisions about what data moves forward.
10. Restrict logs, traces, caches, export files, backups, dev/test, and AI pipelines after filtering steps.
11. Test for zero leaks, no omitted required data, and intact calculation accuracy.
12. Track filter enforcement evidence, remaining copies, and policy review triggers.

## 2. What Is Early Filtering and Why Does It Matter?

Consider a task: **operations staff need to view today's delivery orders for the currently signed-in delivery team**. An inappropriate implementation is:

~~~text
Database: 10 million orders across many merchants and partners
     |
     | SELECT * FROM orders
     v
Backend: loads entire dataset
     |
     | sends huge JSON over API
     v
Browser: filters orders by date/partner in JavaScript
     |
     v
UI: renders only 30 in-scope orders
~~~

The **UI output** looks right, yet 10 million records may have passed through application memory, JSON serializers, logs, caches, and the browser. Users may not see them on screen, yet still received unauthorized data.

Early filtering redesigns this:

~~~text
User authenticated with verified assignment
     |
     v
Backend determines tenant, purpose, time window, and record scope
     |
     v
Database query with WHERE and SELECT only needed columns
     |
     v
Backend applies field-level policy and masking
     |
     v
API returns at most the authorized slice of data
~~~

The system may still need to process raw data for other business functions, yet **this flow** avoids creating unneeded wide copies.

### 2.1. Early Filtering Affects Both Security and Performance

| Benefit | Explanation | Prerequisite |
|---|---|---|
| Reduces exposure | Less sensitive data leaves the source zone | Filter genuinely runs before trust boundaries |
| Reduces copies | Fewer fields/records in caches, exports, traces | No alternate path serializing raw payloads |
| Reduces processing cost | Fewer rows/columns, less bandwidth and memory | Appropriate query plan/pushdown |
| Simplifies access control | Scope bound to tenant and assignment | Checked server-side, never trust client |
| Simplifies lifecycle | Less downstream data requiring deletion | Inventory and lineage for remaining copies |
| Reduces vendor risk | Only sends fields partners require | Valid purpose, authority, and contract |
| Improves data quality | Tasks process only valid records | Accurate predicates without accidentally dropping required data |

**Fast filtering with the wrong scope is a security bug; safe filtering that drops data needed for records or reconciliation is a business bug.** Both must hold.

## 3. Distinguishing Minimization Operations

The following operations complement each other, yet are not synonymous.

| Operation | Decision | Example |
|---|---|---|
| **Row filtering** | Which records are included? | Only orders belonging to merchant and delivery assignment |
| **Column projection** | Which fields are read/returned? | Only `order_ref`, `status`, `delivery_region` |
| **Purpose filtering** | Does data serve an authorized task? | Process orders for delivery only, not marketing |
| **Temporal filtering** | Which time window needs processing? | Orders updated within the review window |
| **Event filtering** | Which event types do consumers actually need? | Receive status changes, not full customer updates |
| **Predicate pushdown** | Are filters pushed to source/engine early? | `WHERE` runs in database instead of filtering post-fetch |
| **Masking** | To what detail level may values be viewed? | `******4567` instead of full phone number |
| **Redaction/omission** | Which content is stripped from output? | Do not send customer notes into webhooks |
| **Aggregation** | Replace single values with conditional statistics? | Total orders by day/region |
| **Retention/deletion** | How long are existing records kept/handled? | Delete exports once valid purpose ends |

**Early filtering** is a principle about **when and where data-reduction operations apply**, not the name of a single algorithm.

### 3.1. Limiting Row Count Alone Is Not Enough

A query taking **LIMIT 100** can still return 100 unauthorized profiles or 100 records with dozens of sensitive fields. `LIMIT` is a load-capping tool, not a replacement for tenant, purpose, and column conditions.

### 3.2. Selecting Few Columns Alone Is Not Enough

A query selecting names and phone numbers for exactly 10 orders is still wrong if the user **is not authorized to access those orders**. Projection and row authorization must work together.

### 3.3. Masking After Data Travels Far Is Not Early Filtering

Returning plaintext JSON to the browser and hiding parts in the UI does not reduce transmitted data. For flows with security requirements, field/record decisions must apply **before serialization or before leaving the trust boundary**.

## 4. Choosing Where to Place Filters

"As early as possible" in code order alone is not always sufficient. Identify **trust boundaries** and where actual control over data resides.

A reference architecture:

~~~mermaid
flowchart LR
    A["Source DB / protected store"] --> B["Trusted query with tenant + purpose + time"]
    B --> C["Approved field projection"]
    C --> D["Server authorization + transforms"]
    D --> E["API / partner / event / report"]
    E --> F["Downstream handling + retention"]
    G["Identity / assignment / policy"] --> B
    H["Data catalog / field labels"] --> C
    H --> D
    D --> I["Metadata-only audit"]
~~~

### 4.1. Common Boundaries

- **Database → application:** filter rows and columns directly in queries or views/RLS where appropriate.
- **Application → browser:** check field/record permissions; mask/omit before response.
- **Internal service → external service:** send only payloads approved for purpose and recipient.
- **Raw → staging/analytics:** remove unneeded data before copying into analytics stores where the data model allows.
- **Event producer → broker:** publish minimal event schemas; do not wait for consumers to drop fields.
- **App → log collector:** emit safe diagnostic events at the source; do not send raw payloads for late redaction.
- **Production → test:** transform or generate synthetic data before copying to broader-access environments.

### 4.2. What If Early Filtering Removes Required Processing Data?

For example, an accounting workflow requires complete records under verified obligations; stripping fields before posting entries could destroy evidence. The right approach is **designing separate flows**: mandatory accounting retains fields in a protected store; analytics/operations receive only the needed projection.

**Never apply one global filter blindly** across every function. Minimization decisions must align with each flow's purpose and responsibilities.

## 5. Data Classification Is an Input, Not the Sole Decision

Early filtering can leverage metadata:

- Label tiers: Public, Internal, Confidential, Restricted per organizational rubric.
- Field categories: contact, address, financial, authentication secret, free text.
- C/I/A impact: consequences of disclosure, tampering, or unavailability.
- Obligation tags: legal/contractual obligations in actual scope.
- Purpose and recipient: allowed usage and sharing targets.
- Asset lineage: where the field originated, transformations, and linked sources.
- Retention/deletion state: whether the record remains eligible for processing.

### 5.1. Example Field-by-Purpose Matrix

| Field | Deliver assigned order | Support by ticket | Performance analytics |
|---|---|---|---|
| `order_ref` | Yes | Yes | Only if needed; consider reference code |
| `status` | Yes | Yes | Aggregated |
| `recipient_phone` | Plaintext only when calling is genuinely needed | Masked or task-scoped unmask | Omit |
| `shipping_address` | Exact address of assigned order | Minimal per task | Approved broad region only |
| `order_total` | Only when business flow requires it | Per function | Aggregated |
| `payment_secret` | Omit/deny | Omit/deny | Omit/deny |
| `customer_free_text` | Only needed delivery instructions | Per ticket and review | Omit |

A Confidential label does not mean data must always be dropped; a courier with a valid purpose may need the address. However, one valid task never justifies **granting access to the whole dataset**.

### 5.2. Missing Labels Do Not Mean Public

A field added to a schema without classification must be treated as **unknown**. For sensitive outputs, do not let policies release that field by default. Use field allowlists, quarantine/review, or fail-safe policy behavior.

### 5.3. C/I/A Demands Different Granularity

Fields with high Confidentiality typically need read restrictions; fields with high Integrity may require edit validation and provenance checks, without necessarily masking public reads. Filtering limits exposure, while update permissions and integrity need separate controls.

## 6. Define the Minimal Dataset Before Writing Queries

A workflow should have a **data requirement contract**:

1. **Actor/consumer:** which user or service calls?
2. **Purpose:** which task is being executed?
3. **Resource scope:** which tenant, merchant, assigned orders, or business cases?
4. **Record predicate:** statuses, time windows, validity conditions.
5. **Field allowlist:** attributes genuinely required.
6. **Output transformation:** emit, omit, mask, aggregate, tokenize.
7. **Destination:** UI, API, Kafka, BI, partner, logs, files.
8. **Volume/cadence:** size limits, rates, batches, and timing.
9. **Lifecycle:** whether data is stored further, for how long, and when deleted.
10. **Owner/approval:** accountable party, evidence, and policy version.

### 6.1. Example Contract for a Late Delivery Report

~~~yaml
contract_id: DELIVERY-LATE-REPORT-EXAMPLE
state: illustrative_not_approved
consumer: approved_operations_analytics
purpose: daily_delivery_performance

input_scope:
  tenants: authorized_merchant_scope
  records:
    - delivery_completed_in_approved_period
  fields:
    - delivered_at
    - promised_at
    - delivery_region

processing:
  derive:
    - is_late
  aggregate_by:
    - report_day
    - approved_region
  review_small_groups: true

output:
  fields:
    - report_day
    - approved_region
    - total_deliveries
    - late_deliveries
  prohibit:
    - recipient_name
    - recipient_phone
    - raw_address
    - payment_secret

lifecycle:
  retention_policy_ref: APPROVED-REPORTING-RETENTION
  lineage_tracking: required
~~~

This is an illustrative contract. A report containing only order counts **does not by itself prove anonymity**; small groups or auxiliary data can still allow reverse inference.

## 7. SQL: Conditional WHERE and SELECT at the Source

An approach to avoid:

~~~sql
-- Inappropriate: fetch all rows/columns then filter in the application.
SELECT *
FROM orders;
~~~

The service then filters by tenant, time, or role in code. Even if not all data is returned to the client, the system expanded the data passing through memory, caches, debuggers, and logging.

A better pattern:

~~~sql
-- Conceptual pattern; parameters must be bound by driver/ORM.
SELECT
    order_ref,
    status,
    promised_at,
    delivered_at,
    delivery_region
FROM orders
WHERE merchant_id = :verified_merchant_id
  AND status IN ('IN_DELIVERY', 'DELIVERED')
  AND updated_at >= :from_time
  AND updated_at < :to_time
ORDER BY updated_at DESC, order_ref DESC
LIMIT :approved_limit;
~~~

**`verified_merchant_id` must come from server-verified identity and scope**, never raw from URLs/query strings. Other parameters must likewise be policy-checked. The SQL above illustrates one workflow; each task must choose its own exact fields and record predicates.

### 7.1. Predicate Pushdown

In data processing, **predicate pushdown** is executing filter conditions close to the source or within the storage layer, avoiding reading and transferring discarded data. Database optimizers can push predicates down to table scans or storage engines when semantically safe.

Example:

~~~text
Unoptimized:
  read 1 million rows -> transfer to service -> filter 10 thousand rows

Verified optimization:
  database applies predicate -> returns exact 10 thousand needed rows
~~~

However, **predicate pushdown is an execution optimization, not a security guarantee**. Enforce access controls at trust boundaries; optimizers can change plans while preserving semantics. Never rely on physical evaluation order in SQL `WHERE` to ensure one sensitive expression runs only after another.

### 7.2. Projection Pushdown

**Projection pushdown** lets the engine read/transfer only needed columns. With columnar storage and supporting formats, I/O savings can be large.

Yet a `SELECT` containing only non-sensitive columns does not make a query safe if **filtering, joining, sorting, or `COUNT` on sensitive columns** leaks information by inference.

### 7.3. Inspect Actual Query Plans

Use `EXPLAIN`/`EXPLAIN ANALYZE` per standard workflow to verify plans, indexes, scans, and row counts. Never paste plans containing sensitive SQL bind values into public tickets. **`EXPLAIN ANALYZE` executes the query** on some DBMSs, so weigh impact before running in production.

### 7.4. LIMIT and ORDER BY

A `LIMIT 100` query after proper scope filtering caps output size, yet must address:

- Which records return when multiple rows share the same timestamp?
- Are stable ordering and cursors needed?
- Does applying `LIMIT` before/after a join distort results?
- Do returned row counts or total counts leak out-of-scope data?
- Does pagination keep permission filters consistent across every request?

## 8. Filtering by Tenant and Assignment Must Not Trust the Client

A critical vulnerability is **BOLA/IDOR**: callers swap `order_id`, `merchant_id`, or `tenant_id` to view out-of-scope data.

Unsafe example:

~~~text
GET /orders?merchant_id=merchantB
X-Client-Role: ADMIN
~~~

If the backend queries solely using client-supplied `merchant_id` and `X-Client-Role`, callers can choose unauthorized data.

### 8.1. Scope Resolution Rules

- Authenticate identity using appropriate mechanisms.
- Load tenant/merchant/assignments from trusted sources.
- Verify actor–resource relationships server-side.
- If the UI allows choosing a merchant, verify the selected merchant belongs to the **allowed merchant set**.
- Apply tenant/assignment predicates in queries, views/RLS, or trusted data services.
- Separate `READ`, `EXPORT`, `UPDATE`, `SEARCH`, and `SHARE` permissions.
- Audit decisions with minimal metadata; never log sensitive payloads.

### 8.2. Multi-Tenant Row Filter

~~~sql
SELECT
    order_ref,
    status,
    updated_at
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND order_ref = :requested_order_ref;
~~~

This is better than fetching by `order_ref` and checking tenant after reading and serializing. Under concurrency or high-sensitivity access, ensure **consistent authorization and data reads**, such as checking assignments within the same query/appropriate transaction.

### 8.3. Row-Level Security (RLS)

Some databases support row-level security using session identity or policies. RLS can be an important defense layer, provided you verify:

- The app sets identity/context securely; clients cannot spoof roles.
- Connection pools do not leak tenant context across requests.
- Privileged/owner/bypass accounts may follow different rules.
- Do exports, replicas, and off-path jobs also enforce policies?
- Field-level filtering policies remain necessary after row filtering.

Never treat RLS alone as a replacement for field projection, purpose-based authorization, and auditing.

## 9. Java/Spring Boot: Filter in the Repository Before Returning DTOs

The example below illustrates a minimal order-list API. Code is kept concise for readability; interfaces, authentication, and business rules must be implemented and tested in real applications.

### 9.1. Projection DTO

~~~java
public record DeliveryOrderListItem(
    String orderRef,
    String status,
    String region,
    java.time.Instant updatedAt
) {}
~~~

No phone numbers, addresses, payment credentials, or free-text notes.

### 9.2. Illustrative Spring Data Repository

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface DeliveryOrderReadRepository
        extends Repository<OrderEntity, Long> {

    @Query("""
        select new com.example.delivery.DeliveryOrderListItem(
            o.orderRef, o.status, o.region, o.updatedAt
        )
        from OrderEntity o
        where o.tenantId = :tenantId
          and o.assignedOperatorId = :operatorId
          and o.updatedAt >= :fromTime
          and o.updatedAt < :toTime
        order by o.updatedAt desc, o.orderRef desc
        """)
    List<DeliveryOrderListItem> findAssignedOrders(
        @Param("tenantId") String tenantId,
        @Param("operatorId") String operatorId,
        @Param("fromTime") Instant fromTime,
        @Param("toTime") Instant toTime,
        Pageable pageable
    );
}
~~~

**`OrderEntity`** and package names are examples to define yourself. Production may use `Slice`/`Page`, keyset cursors, or other query APIs; inspect specific plans and semantics. Specifically, binding `operatorId` must rely on **trusted identity and assignment**, not merely a client-chosen parameter.

### 9.3. Scope-Verifying Service

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Service
public class DeliveryQueryService {
    private final DeliveryOrderReadRepository repository;
    private final VerifiedAccessContextService access;

    public DeliveryQueryService(
            DeliveryOrderReadRepository repository,
            VerifiedAccessContextService access) {
        this.repository = repository;
        this.access = access;
    }

    public List<DeliveryOrderListItem> listMyOrders(
            String authenticatedSubject,
            Instant fromTime,
            Instant toTime,
            int requestedLimit) {

        VerifiedDeliveryContext ctx =
            access.resolveForAssignedDelivery(authenticatedSubject);

        if (!fromTime.isBefore(toTime)
                || !access.isApprovedTimeWindow(ctx, fromTime, toTime)) {
            throw new SecurityException("INVALID_TIME_SCOPE");
        }

        int approvedLimit = Math.max(1, Math.min(requestedLimit, 100));
        return repository.findAssignedOrders(
            ctx.tenantId(),
            ctx.operatorId(),
            fromTime,
            toTime,
            PageRequest.of(0, approvedLimit)
        );
    }
}
~~~

**`VerifiedAccessContextService`** and **`VerifiedDeliveryContext`** are contracts to implement. In practice, actor identity comes from the verified security context; handle errors, paging/cursors, policy versions, and function/field authorization. Never let a request-body string masquerade as `authenticatedSubject`.

### 9.4. What Is Missing from the Illustrative Code?

- Authorization on the `LIST` endpoint/action itself.
- Real role/purpose/session checks.
- Timestamp, timezone, and pagination constraint validation.
- Query consistency when assignments change.
- Filtering by genuinely permitted order statuses.
- Audit metadata without raw data logging.
- Blocking exports/bulk queries without entitlement.
- Result retention/cache policies.
- Security tests for cross-tenant and serializers.

**This snippet teaches how to push filters into queries, not a complete production solution.**

## 10. Filtering and Projection Must Coordinate with Field-Level Access

`WHERE` filters select records, yet sensitive fields can still be returned if using `SELECT *` or serializing entities. Design results in three layers:

~~~text
1) Authorized records  -> WHERE / RLS / relationship predicate
2) Authorized fields   -> SELECT projection / DTO allowlist
3) Authorized detail   -> OMIT / MASK / DERIVE / EMIT_RAW
~~~

### 10.1. Example: Same Data, Multiple Outputs

| Flow | Row filter | Field filter | Action |
|---|---|---|---|
| Ticket support | Active ticket linked to order | Ref, status, masked phone | View |
| Delivery | Exact assigned waybill | Needed name, address, phone | Time-bound view |
| Finance | Transactions in reconciliation scope | Ref, amount, financial status | Reconcile |
| BI | Approved set for statistics | Date, region, count | Aggregate |
| Audit | Events belonging to assigned case | Minimal metadata, reference | Investigate |

Never serve one **`fullOrderResponse`** and strip fields on the client for all use cases.

### 10.2. Filtering First Then Masking Does Not Make Raw Steps Harmless

Sometimes plaintext phone numbers must be read from the database to compute masked phone values for support. That must occur inside a **trusted service**, under access controls, without logging raw values or emitting raw values to caches/events. Using an appropriately derived source value reduces risk further.

## 11. Pushing Filters to the Source: ETL and Data Warehouses

Pipelines typically involve extract, staging, transform, analytics, and export. A poor design moves the entire production dataset to a data lake and filters per report afterward.

### 11.1. ETL Should Not Pull Everything "Just in Case"

If the goal is a late-delivery report, the pipeline can read only timestamps, statuses, and regions (within approved scope). There is no need to copy phone numbers/addresses/notes into the data lake only to drop them at the final step.

~~~mermaid
flowchart LR
    A["Operational DB"] --> B["Approved source query: tenant, time, columns"]
    B --> C["Small trusted staging"]
    C --> D["Derive late flag + validate"]
    D --> E["Aggregate and inference review"]
    E --> F["Reporting dataset"]
    F --> G["BI with access controls"]
    H["Raw source stays separately protected"] --- A
~~~

### 11.2. ETL vs. ELT

- **ETL:** Transform before loading into destination; can reduce data before it leaves the source/landing zone.
- **ELT:** Load first then transform inside the data warehouse; convenient for reprocessing, yet **creates raw copies in the destination environment**.

Do not assume ETL is always safe and ELT is always wrong. Where raw landing is permitted with clear purpose, permissions, retention, encryption, and controls, it can be used. However, minimization requires evaluating **whether a raw copy is genuinely necessary** and avoiding out-of-scope copying.

### 11.3. Partition Pruning and Projection

On date-partitioned tables, date filters reduce partitions read. With Parquet or columnar formats, column selection reduces I/O when supported by the engine. However:

- Partition fields must match query predicates.
- Filter/transform order can affect semantics.
- File/path permissions in a data lake may differ from row/column policies.
- Query engine optimizers do not guarantee security policies if services hold raw access paths.

**Performance is measured by query plans; authorization is proved by enforcement and security tests.**

### 11.4. Send Only Needed Data to Each Job

In orchestration, job A may need raw keys to join inside a trusted zone, while job B needs only aggregates. Scope per job; do not let every downstream job read raw staging tables for convenience.

## 12. Filtering Before Joins: Benefits and Semantic Pitfalls

Pushing filters before joins can dramatically reduce data, yet **not every reordering is equivalent**.

Example:

~~~sql
SELECT
    o.order_ref,
    o.status
FROM orders o
JOIN delivery_assignments a
  ON a.order_id = o.id
WHERE o.tenant_id = :verified_tenant_id
  AND a.operator_id = :verified_operator_id
  AND a.active = TRUE;
~~~

When conditions sit properly inside the query, the database optimizes scans and joins. If a developer filters assignments **after** pulling full orders into the app, unauthorized data has already entered the service.

### 12.1. Outer Joins Cannot Arbitrarily Move Filters

~~~sql
-- Illustrative example showing difference in results:
SELECT o.order_ref, a.status
FROM orders o
LEFT JOIN delivery_assignments a
  ON a.order_id = o.id
 AND a.active = TRUE;
~~~

Moving `a.active = TRUE` from `ON` to `WHERE` drops unassigned orders and turns the `LEFT JOIN` effectively into an `INNER JOIN` on that predicate. Therefore, **early filter pushdown must preserve business semantics**, especially for outer joins, nulls, window functions, and aggregations.

### 12.2. Security Rules Must Not Depend on Optimizer Luck

Never rely on "the database will probably filter before reading" to justify granting a principal direct access to out-of-scope tables. Enforce **consistent row/column access policies, views, or service boundaries**, and test every query path.

### 12.3. Joins Can Increase Sensitivity

Two datasets may each be less sensitive alone than when combined. Joining customer IDs with contact info and purchase behaviors can increase Confidentiality impact. After joining, re-evaluate labels/lineage, reverse-inference risk, and output permissions; never take the lowest label among sources.

## 13. Temporal Filtering and Late-Arriving Data

Time filters narrow processing scope, yet you must pick the right timestamp: **event time, update time, or ingestion time**.

### 13.1. Three Different Timestamps

| Timestamp | Example | Risk if confused |
|---|---|---|
| Event time | Order delivered at time T | Late-arriving events may be missed |
| Processing time | Worker processes at T+2h | Does not reflect true business time |
| Ingestion time | Data arrives in warehouse at T+1h | Source outages or retries skew daily reports |

A filter `updated_at >= 00:00` for today's sync can miss records edited yesterday that arrived late, or duplicate records on retries. Do not use date filters solely for speed when business logic demands **exactly-once semantics** or incremental updates.

### 13.2. Watermarks and Lateness

In stream processing, **watermarks** help decide when a window has sufficient data, though they estimate event-time progress depending on engine and config. Establish policies for:

- Allowed lateness acceptance windows.
- How published aggregates get corrected.
- Cases requiring manual inspection.
- Retention for state and late-event stores.
- Never logging raw payloads simply because an event arrived late.

### 13.3. Do Not Delete Source Data Because a Job Filtered It Out

Time filters in queries/reports limit only **data processed in that flow**. They are not deletion commands for source data nor changes to approved retention.

## 14. Batching and Pagination: Small Chunks Do Not Mean Small Totals

When reading in batches, distinguish **batching** from **minimization**. Splitting 10 million records into 10,000 batches still reads all 10 million unless scoped predicates exist.

### 14.1. Pagination Rules

- Queries must include all authorization predicates on every page.
- Use stable ordering to avoid skips/duplicates during mutations.
- Cursors should bind to scope, purpose, and validity windows where needed.
- Never let clients raise limits above approved thresholds.
- Never expose `totalCount` reflecting other tenants.
- When permissions are revoked, the next page must re-check access.
- Bulk export jobs require separate entitlements from UI views.

### 14.2. Offset vs. Keyset Pagination

**OFFSET** is simple yet scales poorly at high offsets and shifts when rows mutate. **Keyset pagination** suits stable sort keys and consistent filters. Choice depends on requirements and database; both require record authorization.

### 14.3. Rate Limiting Does Not Replace Authorization

Capping at 100 requests/minute does not make a cross-tenant API valid. Rate limiting only slows impact; proper scope and field filtering remain independent requirements.

## 15. Early Filtering at API Gateways and BFFs

**API Gateways** and **Backends-for-Frontend (BFFs)** can restrict certain requests/responses, yet responsibilities must be clear.

### 15.1. What Do Gateways Do Well?

- Authenticate tokens or forward verified identities properly.
- Validate routes, request sizes, and general constraints.
- Enforce rate limits and quotas.
- Block unapproved export paths.
- Constrain headers, query params, or payloads to controlled schemas.

However, gateways often **lack domain relationship context** such as which driver is assigned to which order or what a ticket requires. Service/domain authorization remains essential.

### 15.2. BFFs Trim Fields per Screen

A BFF can build view-specific DTOs for UIs. Yet if the BFF calls a downstream service returning a full raw customer object, **raw data has already crossed the boundary between services**. Consider having downstream provide projected endpoints or policies instead of sending everything and trimming at the BFF.

### 15.3. Do Not Trust Client-Supplied Filters

~~~text
Client requests:
  GET /orders?tenant=OTHER&include_sensitive=true

Server must:
  - verify allowed tenant scope
  - verify request/action/recipient
  - reject include_sensitive as an authorization signal
  - produce approved projection
~~~

Clients may request narrowing to a subset, never **widening** beyond server permissions.

## 16. Event Filtering at Producers and Consumers

In event-driven architectures, early filtering appears primarily as **defining minimal events right at the producer**, rather than publishing a fat DTO to all subscribers.

### 16.1. Minimal Event Schema

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "event_ref": "EVT-9012",
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "schema_version": "2"
}
~~~

Consumers needing only status can process this event without receiving phone, address, email, or payment fields. **`order_ref` can still link to a person**, so labels, permissions, and retention remain required.

### 16.2. Avoid Catch-All Topics Carrying Everything

A `customer_changed` topic carrying full customer profiles creates wide copies at every subscribed consumer. Split event types/schemas by need or apply controlled projections before publishing.

### 16.3. Consumer-Side Filtering Is Still Needed

Sometimes an event producer serves multiple authorized tasks. Consumers should still check purpose, record scope, and version before processing/storing. Yet **consumer filtering cannot undo the fact that the producer already sent excess payloads to the broker and all subscribers**.

### 16.4. Dead-Letter Queues (DLQs)

DLQs can hold entire failed messages. If messages contain raw customer objects, the DLQ becomes a sensitive data copy with its own access, retention, and risks. Shrink payloads at the producer whenever possible, while protecting DLQs, retry stores, and replays per policy.

### 16.5. Event Replay and Deletion Requests

When replaying historical events, consumers must check **current** retention/deletion state, permissions, and purpose—never reviving processing of disallowed data simply because the event sits in an archive.

## 17. Streaming Filters: Filter, Map, and State

A stream processing job may combine **filter**, **map/project**, **aggregate**, and **join**. Processing order affects how much data moves forward and sometimes **result semantics**.

~~~text
Wide-payload input
   |
   | authenticate source and verify scope
   v
Filter event type / tenant / purpose
   |
   v
Project allowed fields
   |
   v
Transform / aggregate
   |
   v
Publish minimal output
~~~

### 17.1. Filtering Before Stateful Operators

Dropping irrelevant events before writing keyed state reduces data in state stores, checkpoints, and snapshots. However, filters **must not drop events needed for state accuracy**, such as a `CANCEL` event required to adjust delivered totals.

### 17.2. Event-Time Window Correctness

Filtering "keep only `DELIVERED`" before a job computing cancellation rates destroys the denominator or drops intermediate states. Confirm requirements before optimizing the stream.

### 17.3. Filtering After Deserialization vs. Before

In some brokers, consumers must receive bytes or decrypt envelopes before inspecting fields to filter. That means the data **has already reached the consumer**. If the goal is preventing consumers from receiving sensitive info, split topics/events or filter at a trusted producer/proxy rather than adding a filter post-deserialization.

## 18. Search, Indexing, and Data Discovery

Search indexes are often built from many fields; early filtering applies to both **indexing** and **querying**.

### 18.1. Index Only Needed Fields

If support search only looks up orders by code and status, do not index customer notes, addresses, and phone numbers into a broadly accessible search cluster. Every indexed field creates a **derived copy** with its own retention and permissions.

### 18.2. Query-Time Authorization

A search result can leak snippets or highlights from hidden fields even when the main response shows only order codes. Enforce policy in queries and results:

- Tenant/record scope.
- Field permissions for search/filter/sort.
- Snippet/highlight/aggregation permissions.
- Pagination/counts without leaking out-of-scope totals.
- Rate limits and inference-query detection.

### 18.3. Search Filters and Reverse Inference

Someone forbidden to read `risk_score` yet allowed to search with `risk_score > 80` can infer high-risk profiles. Therefore, **FILTER** permissions must be evaluated separately from **READ** permissions.

### 18.4. Deletion and Reindexing

When source data is legitimately deleted or a field no longer needs indexing, handle indexes, caches, snapshots, and old versions per policy. Early filtering for new data **does not automatically purge previously indexed data**.

## 19. Early Filtering for Dashboards, BI, and Reports

A dashboard may appear minimized because it renders only charts, while underlying queries or materialized views still hold raw data.

### 19.1. Selecting Minimal Reporting Datasets

For daily/regional late-order counts:

~~~sql
SELECT
    CAST(delivered_at AS DATE) AS report_day,
    delivery_region,
    COUNT(*) AS deliveries
FROM approved_delivery_reporting_view
WHERE tenant_id = :verified_tenant_id
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY CAST(delivered_at AS DATE), delivery_region;
~~~

This query illustrates field and time filtering, yet **is not a complete publication safeguard**. Check small groups, linkability, and viewing/drill-down permissions.

### 19.2. Counts and Small Groups Can Disclose Information

A group with a single transaction can be identified if a viewer knows real-world context. Even without `SELECT`ing names, results can relate to individuals. Consider merging regions/time buckets, suppressing groups, restricting queries, or applying statistical controls per approved criteria.

### 19.3. Drill-Down and Exports

Permission to view aggregates does not grant permission to drill down to raw profiles or export raw tables. Field/row authorization must hold at every level; report caches and export files need separate labels, permissions, and retention.

## 20. Early Filtering in Logs, Traces, and Monitoring

Observability is frequently a **source of unnecessary data duplication**. If an application logs raw HTTP bodies and waits for the collector to filter, payloads have already traversed loggers, buffers, stdout, or APM agents.

### 20.1. Emit Only Needed Diagnostic Events

Instead of:

~~~text
LOG: request failed payload={name,phone,address,payment,...}
~~~

Record:

~~~json
{
  "operation": "delivery_update",
  "error_code": "INVALID_DELIVERY_STATE",
  "route_template": "/orders/{orderRef}",
  "status_class": "4xx",
  "duration_ms": 42,
  "trace_ref": "synthetic-safe-trace-ref"
}
~~~

These fields still require permissions/retention because `trace_ref` can be linkable, yet avoid copying plaintext phone/address values.

### 20.2. Filter Before Logging SDKs and Instrumentation

- Never serialize business entities/DTOs directly into logs.
- Never log tokens, cookies, `Authorization` headers, or SQL bind values.
- Never put personal info into trace baggage or metric labels.
- Audit APM auto-capture and error handlers.
- For AI/RAG, never auto-log prompts, retrieved documents, or tool outputs.
- Use enum error codes, schema versions, latency, counts, and safe references.

### 20.3. Sampling Differs from Minimization

Keeping only 1% of traces when each trace carries credentials is still a data leak. Sampling reduces event counts; **source-side field filtering** reduces event content. Both may be required depending on the problem.

## 21. Early Filtering for AI, RAG, and ML APIs

AI systems typically follow **request → retrieval → context assembly → model/provider → output/logs**. Early filtering reduces sensitive documents or fields reaching external models and tools.

### 21.1. Authorized Retrieval Before Context Assembly

A dangerous flaw is vector search returning documents across all tenants, followed by app-side filtering before UI display. If another tenant's passage entered the LLM context, data has already crossed a permission boundary.

Correct flow:

1. Authenticate principal and purpose.
2. Verify accessible sources/collections.
3. Enforce **tenant/ACL/record metadata filters** inside the retrieval engine where supported and trustworthy.
4. Re-verify doc-level permissions when fetching content.
5. Add only necessary passages to context within a data budget.
6. Never send secrets or unneeded info to external providers.
7. Restrict logging/prompt capture and retention in AI tools.
8. Inspect outputs to avoid leaks via answers or tool responses.

### 21.2. Vector Filters Alone Fail If Metadata Is Wrong

If ACL/tenant metadata is indexed incorrectly or lags updates, filters can return unauthorized hits. Verify against authoritative policy sources and handle index updates/deletions.

### 21.3. Minimization Before Model Inference

If a model only needs error type and schema version to suggest remediation, do not send full user prompts, customer profiles, and raw logs. Design field projection or redaction at input preparation per purpose.

### 21.4. Putting Data Into a Model Does Not Alter Purpose

Permission to use data inside the application does not authorize sending it to another model API or using it for training. Verify processing terms, providers, storage locations, and lifecycles.

## 22. Policy-as-Code for Early Filtering

The YAML template below illustrates how filter policies can be expressed. It is **not a mandatory framework format** and not a lesson metadata file.

~~~yaml
policy_id: EARLY-PROCESSING-FILTER-EXAMPLE
version: 1
status: illustrative_not_approved

scope:
  service: delivery-operations
  actions:
    - READ_ASSIGNED_DELIVERIES
    - REPORT_DELIVERY_PERFORMANCE

trusted_context:
  - verified_principal
  - tenant_membership
  - active_assignment
  - approved_purpose
  - approved_recipient
  - source_label_and_field_tags
  - policy_version

defaults:
  unknown_field: deny_and_review
  missing_tenant_scope: deny
  missing_purpose: deny
  unapproved_bulk_export: deny
  source_query_must_apply_record_scope: true
  output_schema: allowlist_only
  raw_payload_logging: prohibit

profiles:
  assigned_delivery:
    purpose: fulfill_assigned_delivery
    required_predicates:
      - tenant_id_from_verified_context
      - operator_assignment_is_active
      - delivery_status_in_approved_set
    source_fields:
      - order_ref
      - status
      - recipient_name
      - recipient_phone
      - shipping_address
    output_fields:
      order_ref: emit
      status: emit
      recipient_name: emit_if_needed
      recipient_phone: emit_if_needed
      shipping_address: emit_if_needed
    prohibit:
      - payment_secret
      - marketing_preferences
      - unrelated_customer_notes

  delivery_performance:
    purpose: approved_operations_reporting
    required_predicates:
      - tenant_scope
      - approved_time_window
    source_fields:
      - delivered_at
      - promised_at
      - delivery_region
    transforms:
      - derive_late_indicator
      - aggregate_by_day_and_region
    output_fields:
      - report_day
      - approved_region
      - delivery_count
      - late_delivery_count
    inference_risk_review: required
    prohibit:
      - recipient_phone
      - shipping_address_raw
      - payment_secret

enforcement:
  do_not_trust_client_scope: true
  apply_before_crossing_trust_boundary: true
  validate_exact_output_schema: true
  check_field_filter_sort_export_permissions: true
  audit_without_raw_values: true

lifecycle:
  track_downstream_copies: true
  retention_policy_reference: approved_by_purpose
  deletion_and_restore_revalidation: required

review_triggers:
  - new_field_or_source_schema
  - new_analytics_join
  - new_recipient_or_purpose
  - classification_label_changed
  - tenant_or_assignment_model_changed
  - added_export_path
  - retention_or_legal_requirement_changed
~~~

### 22.1. Policies Require Enforcement

A YAML file in a repository does not prove queries, APIs, and pipelines filter properly. You need:

- Policy registry, owner, and version.
- Policy schema parser/validator.
- Enforcement points across queries, services, exporters, and event producers.
- Audits of decisions and actual outcomes.
- Integration tests with synthetic data.
- Fail-safe and rollback mechanisms on policy errors.

### 22.2. Field Changes Require Review Before Release

If a source adds `health_note` or `identity_document`, default allowlists must block new fields from reaching downstream until labels, purposes, use cases, and permissions are approved.

## 23. Pseudocode for Early Filtering Decisions and Enforcement

~~~text
function fetchMinimalData(actor, request):
    principal = verifyIdentity(actor)
    purpose = resolveApprovedPurpose(principal, request.workflow)
    policy = loadCurrentPolicy(request.operation)

    if not policy.isAvailable() or not purpose.isApproved():
        return DENY_OR_HOLD

    resource = resolveResourceAndOwnership(request.resourceId)
    authorizedScope = authorization.resolveRecordScope(
        principal,
        resource,
        purpose,
        request.action
    )

    if authorizedScope.isEmptyOrUnknown():
        return DENY

    fieldDecisions = policy.resolveFieldActions(
        principal,
        resource.labels,
        purpose,
        request.action,
        request.recipient
    )

    if fieldDecisions.hasUnknownCriticalFields():
        return HOLD_FOR_REVIEW

    predicates = buildTrustedPredicates(
        authorizedScope,
        policy.approvedBusinessFilters,
        request.validatedTimeRange
    )

    projection = fieldDecisions.minimumSourceFields()
    rows = repository.queryWithBoundParameters(
        predicates,
        projection,
        policy.approvedRowLimit
    )

    output = transformToApprovedSchema(rows, fieldDecisions)
    assert output.fieldsWithinAllowlist()
    assert output.rowsWithinAuthorizedScope()

    auditMetadataOnly(
        principal.role,
        resource.assetRef,
        purpose.code,
        policy.version,
        request.action
    )

    return output
~~~

This pseudocode illustrates concepts, not a complete security framework. Real implementations must address TOCTOU, assignment sync, query-level row scope, policy service failures, pagination, concurrency, injection, logging, caching, and data correctness.

### 23.1. Do Not Base Filters on Untrusted Inputs

Requests may supply **additional narrowing filters**, never **widening** filters:

~~~text
Effective rows =
    rows authorized for principal and purpose
    INTERSECT
    rows requested by validated client filter

Effective fields =
    fields authorized for action and recipient
    INTERSECT
    fields requested by client
~~~

If the client sends no field list, never default to returning everything; use the approved default output profile.

### 23.2. No Guarantee from a Single Check Function

A `hasForbiddenData()` function can miss patterns outside regexes. Primary design must rely on **upfront scope and schema allowlists**, paired with content inspection as defense-in-depth.

## 24. Controlling Performance Without Weakening Security

Early filtering can improve performance, provided the right metrics are measured.

### 24.1. Technical Metrics

- Rows scanned vs. rows returned.
- Columns read and bytes transferred.
- Query latency, CPU, memory, and network egress.
- Partitions/files read.
- Event processing latency, queue backlog, and state store size.
- Batch size, cursor stability, and retry errors.
- Frequency of services fetching raw data and discarding fields.
- Unneeded fields/records crossing trust boundaries.
- Traffic sent to observability, partners, and AI providers.

### 24.2. Trade-Offs with Multiple Queries

Overly narrow projections that force a service to call 20 separate APIs can raise latency and scatter copies. Design **use-case-specific minimal data profiles** to cut round trips without returning unneeded fields.

### 24.3. Indexes and Partitioning

Indexing by tenant, assignment, time, or status aids filtering, yet requires balancing cardinality, write overhead, storage, and real query needs. Never index/search sensitive fields for speed without valid purpose and permissions.

### 24.4. Caches Must Not Bypass Filters

Never cache raw responses by `order_id` shared across actors and filter post-fetch. Cache keys or isolation layers must reflect tenant, scope, view profile, policy version, and permission revocation. Protect sensitive raw caches commensurately with the source.

## 25. Evaluating Data Quality After Filtering

A filter can **leak too much** or **drop too much**. Both matter.

| Error | Consequence |
|---|---|
| Missing tenant filter | Out-of-scope data enters results |
| Wrong-timezone date filter | Transactions missed or double-counted |
| Keeping only `DELIVERED` for cancellation rate | Wrong denominator and reports |
| Filter placed after join | Reads/combines unneeded data; risks leakage |
| Old filter schema when new fields added | Unapproved fields leak |
| Misplaced `LIMIT` before/after sort | Wrong top-N results |
| Late events unhandled | Important updates missed |
| Filtering only after event publish | Broker/consumers still receive excess payloads |
| Overly broad filter under "analytics" purpose | Analytics store fills with unrelated data |
| Overly tight filter drops mandatory audits | Fails reconciliation/evidence obligations |

### 25.1. Metrics for Authorized vs. Retrieved Data

Against a test-verified **expected authorized output**:

~~~text
Over-collection =
    records/fields processed or exported but not required/authorized

Under-inclusion =
    records/fields required by approved task but missing

Policy correctness =
    no unauthorized exposure
    AND
    required business semantics preserved
~~~

Do not mechanically apply ML precision/recall everywhere; these represent two criteria sets covering business correctness and security. When real data cannot be fully verified as an oracle, use synthetic test oracles and scope audits.

### 25.2. Control Datasets

A test suite should include tenants A and B, active/inactive assignments, boundary timestamps, late events, synthetic sensitive fields, and small groups. Inspect query outputs, downstream copies, logs, and export files.

## 26. Label Inheritance and Output Classification After Filtering

Early filtering produces outputs containing **less data than the source**. However, fewer fields or rows do not automatically lower impact.

### 26.1. When Source Labels Remain

If an export holds phone numbers and addresses for 100 orders instead of 1 million, the data remains personal information requiring protection based on content, recipients, scale, and obligations. Never default to Internal merely because row counts shrank.

### 26.2. When Re-Evaluating Outputs

An aggregated report with direct identifiers removed may be a candidate for separate classification. Before downgrading labels:

- Inspect remaining fields and hidden metadata.
- Check small groups, linkability, and reverse inference.
- Confirm recipients and purpose.
- Assess C/I/A and continuing obligations.
- Record evidence and authorized reclassification approval.
- Store new asset ID, lineage, transform version, and review triggers.

### 26.3. Do Not Downgrade the Source Because Output Was Filtered

A raw table may stay Confidential while a reduced report becomes Internal post-approval. Both assets keep **separate labels and retention**, linked via lineage. Raw backups remain protected according to original data and scale.

### 26.4. Filtering Does Not Make Data Anonymous

Even after stripping names and phones, order codes, dates, and small regions can still link to individuals. Hashing/tokenization also is not inherently anonymization; consider lookup tables and recipient capabilities.

## 27. Retention and Data Deletion Related to Early Filtering

Early filtering prevents **creating** unneeded copies. Existing data must still be governed across its lifecycle.

### 27.1. Avoid Confusing Filter with Delete

A query `WHERE created_at >= :from` merely **skips reading** older data in that query. It does not delete old data in the source, caches, indexes, or backups. If retention policy requires deletion after valid milestones, run separate deletion/reduction actions.

### 27.2. Purpose-Driven Retention

| Asset | Illustrative purpose | Decisions required |
|---|---|---|
| Source orders | Transactions, support, recordkeeping obligations | Which fields to retain, deadlines, exceptions |
| Support view/cache | Ticket handling | TTL and revocation upon ticket closure |
| Status events | Workflow synchronization | Broker retention, replay, DLQ |
| Analytics summary | Operations reporting | How long reports stay, permissions, publication |
| Partner export | Executing delivery | Expiry, deletion/return obligations |
| Logs/traces | Error diagnostics | Minimal metadata, expiry, permissions |
| Dev/test | Testing | Synthetic or transformed copies, artifact cleanup |
| Backups | Recovery | Rotation, restore permissions, deletion re-application |

### 27.3. Legal Holds and Mandatory Retention

If a field must be retained under valid obligations, do not blindly filter and delete it at the source. Retain it in an access-controlled archive while exposing only minimal projections to other operational flows. Holds require explicit scope, authority, and periodic review.

### 27.4. Downstream Deletion Requests

On valid data-handling requests, locate where data traveled **before the filter was added**: data lakes, caches, BI, indexes, mail, exports, DLQs, tickets, APM, backups, and partners. New policies do not automatically erase older copies.

### 27.5. Restoring from Backups

After restore, verify current permissions, labels, retention, and deletion states before restored data becomes active. For immutable backups, apply rotation schedules and post-restore reconciliation per practical obligations; never claim immediate deletion everywhere unless verified.

## 28. Data Inventory and Lineage for Filter Points

To prove minimization, know **where data comes from, where it is filtered, which fields advance, who receives it, and what copies exist**.

### 28.1. Recording Transform Metadata

~~~yaml
pipeline_id: delivery-analytics-daily
run_ref: RUN-SYNTHETIC-2048
source_asset: orders.delivery_contact
source_label: CONFIDENTIAL

filters:
  - verified_tenant_scope
  - approved_time_window
  - approved_delivery_status

projection:
  kept:
    - promised_at
    - delivered_at
    - delivery_region
  omitted:
    - recipient_name
    - recipient_phone
    - shipping_address
    - payment_secret

transform:
  - derive_late_flag
  - aggregate_daily

output:
  asset_id: analytics.delivery_daily_summary
  label_state: pending_output_review
  recipient_scope: approved_operations_analytics

governance:
  purpose: delivery_performance_reporting
  policy_version: "example-v1"
  retention_policy_ref: APPROVED-ANALYTICS-RETENTION
  review_triggers:
    - new_source_field
    - change_in_time_granularity
    - new_joins
    - external_publication_request
~~~

Source and output labels are illustrative; **`label_state: pending_output_review`** indicates the report is not yet cleared for downgrading or publication.

### 28.2. Observing Filter Effectiveness Without Logging Raw Data

Log input/output row counts, byte counts, filter policy version, output schema ID, duration, job ID, and status. Never log rejected records in full just to prove the filter ran.

### 28.3. Lineage Must Cover Sharing Points

If an export goes to a partner or a report is downloaded, copies exist outside the source system. Link filter decisions to **issued assets, recipients, deadlines, and processing conditions**.

## 29. Security and Accuracy Testing for Early Filtering

Test suites must inspect both **returned outputs** and **data passing through intermediate points**.

| Test case | Expected result |
|---|---|
| Client swaps `tenant_id` to another tenant | Cannot access other tenant's records |
| Courier swaps `operator_id` | Backend ignores client value; uses verified assignment |
| User requests all fields | Returns only task's field allowlist |
| New `payment_secret` field added to schema | Does not auto-appear in API/exports |
| Query with overly broad FROM/TO | Capped or requires elevated permission |
| Abnormally large LIMIT | Backend caps per policy; does not widen permissions |
| Pagination after permission revocation | Next page denied or scope-reduced |
| Report uses small groups | Not auto-published without inference assessment |
| JOIN two sources on identifying key | Output label and scope evaluated |
| LEFT JOIN + filter on right table | Test verifies semantics are not accidentally altered |
| Late event arrives outside window | Handled per lateness policy, not silently lost |
| Status shifts DELIVERED → CANCELLED | Aggregate results adjusted accurately |
| GraphQL selects sensitive field | Field authorization still applies to dynamic queries |
| Search filter on hidden column | Cannot infer unauthorized data |
| Filter runs after raw payload logging | Test catches synthetic sentinel in logs/APM |
| Consumer needs status only | Does not receive full customer object |
| DLQ stores event | Proper permissions/retention and no excess fields |
| BFF fetches full record then drops fields | Inspect service-to-service boundary |
| Policy/catalog unavailable | Never falls back to returning raw |
| Cache holds high-privilege result | Never served to lower-privilege role |
| Export file contains hidden sheet | Inspect actual contents and metadata |
| Cross-tenant RAG retrieval | Unauthorized docs never enter model context |
| Parser/schema changes | Filters and field allowlists reviewed/tested |
| Test environment copies production | No automatic label downgrade; prefer synthetic |
| Backup restore | Re-applies deletions/permissions/retention before use |
| Valid request needs records/evidence | Filters do not drop mandatory proof |
| Time filter with timezone offset | Test UTC/local boundaries and intervals |
| Filter runs yet logs print dropped rows | No raw data leaks via observability |

### 29.1. Multi-Tenant Synthetic Data Tests

Create tenants A/B, merchants A/B, and distinct sentinel codes to detect cross-leaks. Values must be **synthetic**, containing no real user data. Inspect responses, logs/traces, caches, exports, and event payloads.

### 29.2. Semantics and Coverage Tests

Do not only assert "no tenant B data"; also assert **all valid tenant A orders** appear within the exact time window, statuses, and fields needed for the task. Include nulls, late arrivals, cancellations, duplicates, concurrent updates, and recently unassigned records in test datasets.

### 29.3. Negative Tests

- Missing purpose or verified scope → denied.
- Client passes `include_all=true` or `debug=true` → does not open data.
- Critical classification metadata unreadable → not treated as Public.
- Unexpected field in JSON/output → blocked by serializer/projection.
- Sort/filter on disallowed field → no reverse inference.
- Backend failure during filtering → never falls back to `SELECT *`.
- Policy version changes mid-batch → handled per consistency policy.

## 30. Measuring and Monitoring Minimization in Production

Useful metrics:

| Metric | Meaning |
|---|---|
| Rows scanned / rows returned | Checks data reduction and query performance |
| Source fields fetched vs. approved fields | Detects over-fetch |
| Raw payload bytes crossing boundaries | Measures data reduction across services/networks |
| Output fields per API profile | Detects schema drift |
| Cross-tenant denials | Tracks blocked requests and potential bugs |
| Bulk export volume/counts | Monitors copy demand and scope |
| Unreviewed new columns | Highlights classification blind spots |
| Raw event payloads in DLQs | Measures async copies and permissions/retention |
| Debug sensitive-field findings | Catches leaks in logs/APM |
| Small-group suppression cases | Tracks inference reviews |
| Late-event reconciliation errors | Measures stream-filtering correctness |
| Downstream copy inventory coverage | Evaluates deletion/inventory readiness |
| Policy deployment drift | Compares approved policies against live enforcement |
| Records wrongly excluded in verified tests | Detects under-inclusion dropping needed data |
| Unauthorized records/fields exposed | Detects over-collection and authorization breaches |

Volume metrics **do not replace quality and security reporting**. A pipeline reading very few bytes yet returning unauthorized data still fails requirements.

### 30.1. Monitoring Drift

When new fields, sources, purposes, consumers, or providers are added, re-review filters. A pipeline can run accurately for a year and yet **cease to be minimal** after business changes.

### 30.2. Minimal Auditing

Log asset reference, policy version, actor role, purpose, action, row/field scope, and outcome as needed. Never log raw payloads just to prove a query filtered them.

## 31. Handling Misplaced Filter Incidents

Suppose a BFF previously received full customer profiles and dropped sensitive fields before the response. After an APM upgrade, full objects received from downstream were captured in traces and sent to an external vendor.

Response steps:

1. **Halt further copying:** fix the service policy or block auto-capture, not just UI hiding.
2. **Trace the data path:** source → service → BFF → APM → provider → archive.
3. **Contain scope:** fields, tenants, time range, request count, destinations, accessors.
4. **Restrict access:** revoke exports/search or tighten store permissions where applicable.
5. **Assess impact:** C/I/A, linkability, recipients, applicable obligations.
6. **Remediate collected data:** delete/restrict/rotate at provider, logs, exports, backups per capability and real requirements.
7. **Coordinate authorized leads:** Security, Privacy/Legal, Data owners, and custodians.
8. **Fix architecture:** BFF calls minimal source projection rather than receiving out-of-task raw data.
9. **Regression test:** service boundaries, APM, logs, caches, export files, and error paths.
10. **Close with evidence:** state data remediated and parts still unverified.

**Simply adding `WHERE` for new requests does not erase old traces.** Existing copies and incident obligations must be addressed.

## 32. Anti-Patterns to Avoid

| Anti-pattern | Harm | Remediation |
|---|---|---|
| `SELECT *` then filter in browser | Excess data leaves server | Scoped query and DTO in backend |
| Filter tenant after serializing entity | Leaks via logs/caches/responses | Apply predicates in trusted query |
| Rely solely on `LIMIT 100` | 100 rows can still be unauthorized | Tenant/purpose/field authz first |
| Use query param role to filter | Client spoofs privileges | Verified identity and assignment |
| Filter by status without tenant | Cross-tenant leakage | Combine record scope predicates |
| Filter tenant yet `SELECT` all columns | Over-fetches secrets | Field projection allowlist |
| Copy raw first then drop later | Data lake/logs create excess copies | Reduce before boundaries where possible |
| Treat predicate pushdown as security | Optimizers do not grant access | PDP/PEP, RLS/authz, tests |
| Rewrite `LEFT JOIN` filter into `WHERE` blindly | Alters business results | Test join semantics |
| Filter events only at consumer | Broker still receives full payload | Producer-side event projection |
| Rely solely on sampling | Remaining samples hold secrets | Independent field minimization |
| Allow filter/sort on hidden fields | Infers data via queries | Operation-level permissions |
| Filter only new data | Old copies remain unhandled | Inventory/lineage and lifecycle |
| Hash IDs and assume Public | Remains linkable | Assess outputs and tag obligations |
| Treat aggregation as anonymous | Small groups or differential queries leak | Inference review and publication limits |
| Label test raw copy as Internal | Wrong content and permissions | Synthetic or reviewed transformations |
| Tie retention automatically to label | Kept too long or deleted prematurely | Separate purpose-driven retention |
| Enable debug logging of dropped rows | Turns logs into unneeded data store | Emit stats and error codes only |
| Filter RAG after model saw docs | Context already exposed documents | ACL filter before retrieval/context |
| Lack fail-safe when policy service fails | Falls back to broad queries | Deny/hold or valid cached policy |
| Filter too early dropping needed calc events | Wrong reports, broken business logic | Verify semantics first; test late updates |
| Treat view permission as export permission | Bulk copying | Separate export scope and approval |

## 33. Scenario Exercises

### Scenario A — Frontend Filtering

A delivery app fetches 20,000 orders from the API, then uses JavaScript to filter the 25 orders belonging to the signed-in courier. The UI displays only 25 orders.

**Question:** Where is the security flaw?

**Guidance:** The API transmitted out-of-scope data to the client. Move tenant/assignment filters into source queries and project only needed fields. Inspect caches, logs, and export endpoints.

### Scenario B — SQL Report Semantics Shift

An engineer moves an assignment predicate from `LEFT JOIN ... ON` into `WHERE` to "filter early," causing unassigned orders to vanish from the report.

**Question:** Why is this optimization wrong?

**Guidance:** `WHERE` predicates on the right-hand table drop null-padded rows generated by `LEFT JOIN`. Verify reporting goals and test with unassigned records before rewriting operations.

### Scenario C — Late Filtering in BFF

A Backend-for-Frontend calls a service returning the full customer object and drops phone and address before sending to the browser. A new APM agent auto-captures method arguments.

**Question:** Do users see the extra data, and what risks remain?

**Guidance:** The UI may hide it, yet APM and the service already received raw data. Have the source return an appropriate projection, configure tracing for metadata only, and handle APM copies.

### Scenario D — Wide Events

A producer emits `ORDER_STATUS_CHANGED` with the full customer profile, while most consumers need only `order_ref` and `status`.

**Question:** Where is filtering most effective?

**Guidance:** Define a minimal event schema at the producer; consumers still verify scope. Never filter only after the broker has received full payloads.

### Scenario E — Searching on Hidden Fields

A system forbids staff from reading `internal_risk_score`, yet lets them search orders using `risk_score > X`.

**Question:** How can data still leak?

**Guidance:** Repeated queries and counts/ordering infer values. Enforce separate `FILTER`/`SEARCH` permissions rather than only hiding the field in responses.

### Scenario F — Single-Person Aggregate Group

A data analyst strips names and phones, then computes total orders by tiny region and exact hour; one cell has a single customer.

**Question:** Can this immediately be labeled Public?

**Guidance:** Not yet. Assess linkability, small groups, recipients, repeated queries, and publication rules; keep source labels separate from report labels.

### Scenario G — Post-Retrieval RAG Filtering

A semantic search returns 20 documents across multiple tenants; the app passes all 20 to an LLM and strips other tenants' citations during UI rendering.

**Question:** When must filtering apply?

**Guidance:** Apply ACL/tenant filtering before passing documents into model context, verifying each document at the source. Removing citations post-inference does not recall data already sent to the model.

### Scenario H — Time Filter Dropping Orders

A pipeline reads only events with today's `event_time`; yesterday's delivery arriving two hours late is missed from yesterday's report.

**Question:** What design changes are needed?

**Guidance:** Distinguish event time vs. ingestion/processing time, define watermarks/late-arrival policies, support aggregate updates, and test late cases. Never pick date filters solely for query speed.

### Scenario I — New Data Filtered While Old Data Persists

Operations updated ETL to stop copying addresses into BI. Yet the warehouse still holds old tables and pre-fix backups.

**Question:** Is minimization complete?

**Guidance:** Not for existing copies. Apply inventory, lineage, retention, cleanup/migration, backup checks, and permissions to address no-longer-needed data per applicable obligations.

### Scenario J — Bulk Extraction

An employee permitted to view individual orders calls the API 10,000 times to scrape data into CSV.

**Question:** Are per-request limits enough?

**Guidance:** No. Enforce bulk/export entitlements, rates/quotas, purpose, row/field scope, audits, and retention. Rate limits do not replace authorization.

### Scenario K — Raw Data Lake via ELT

A team proposes ELT storing all raw events in a data lake because "they might be useful later."

**Question:** What questions must be answered first?

**Guidance:** Purpose, necessity, permissions, data types/labels, whether raw copies are genuinely mandatory, storage location, providers, retention/deletion, and protection of logs and copies. Separate mandatory archives from minimal analytics datasets.

### Scenario L — Over-Filtering Breaks Auditing

A system drops all failed status-update events to minimize data, yet business audits must prove rejected changes.

**Question:** How do we minimize while preserving accountability?

**Guidance:** Separate minimal schema-bound audit events (`actor_ref`, `operation`, `status`, `reason_code`, `time`) from raw request payloads. Keep required evidence without logging unneeded data.

## 34. Early Filtering Implementation Checklist

- [ ] Defined purpose, actor/consumer, recipient, and output contract per flow.
- [ ] Maintained inventory, classification labels, C/I/A, and relevant field categories.
- [ ] Enforced server-verified record/tenant/assignment scope.
- [ ] Added scoped `WHERE` and needed-field projections to all sensitive queries.
- [ ] Avoided default `SELECT *` for APIs/exports.
- [ ] Avoided substituting `LIMIT` for authorization and data minimization.
- [ ] Never trusted client-asserted roles/tenants/purposes.
- [ ] Enforced distinct permissions for `SEARCH`, `FILTER`, `SORT`, `AGGREGATE`, `EXPORT`, and `UPDATE`.
- [ ] Placed filters close to sources, before trust boundaries where feasible.
- [ ] Verified query plans, partition pruning, and projection pushdown when optimizing.
- [ ] Never equated query optimizations with security controls.
- [ ] Tested outer joins, windows, aggregates, and semantics when moving filters.
- [ ] Handled late events, retries, idempotency, and timezone boundaries.
- [ ] Enforced stable pagination/cursors with scope checks on every page.
- [ ] Avoided emitting full event payloads when consumers need only a few fields.
- [ ] Set policies for producers, brokers, DLQs, and replays.
- [ ] Indexed only needed fields with query/result authorization in search.
- [ ] Reviewed BI small-group inference, drill-downs, and exports.
- [ ] Enforced RAG/retrieval permissions before documents enter model context.
- [ ] Kept logs/traces/APM free of raw data omitted from outputs.
- [ ] Scoped caches by policy and invalidated upon permission changes.
- [ ] Maintained policy-as-code with owner, version, reviews, and enforcement tests.
- [ ] Defaulted new fields to unknown/deny without automatic release.
- [ ] Never downgraded source labels solely because filtered/aggregated outputs exist.
- [ ] Maintained lineage, permissions, retention, and deletion for all raw/derived copies.
- [ ] Enforced backup/restore re-application of retention and deletion states.
- [ ] Preferred synthetic or reviewed transformed data in dev/test.
- [ ] Tested for both over-collection **and** under-inclusion.
- [ ] Tested cross-tenant, schema drift, search inference, bulk export, and logging.
- [ ] Monitored rows/columns/bytes and policy drift without logging raw data.
- [ ] Established incident procedures when filtering is bypassed or runs too late.

---

**Key takeaway:** **Early filtering** means deciding the **exact records, fields, timing, and purpose** and reducing data **right at the source or before trust boundaries**. It avoids unnecessary processing and copying, yet succeeds only when paired with **record/field authorization, labels, field projections, masking, correctness testing, and downstream controls**. `WHERE`, predicate pushdown, and `LIMIT` do not guarantee security on their own; aggregation does not automatically anonymize; client-side filtering does not recall transmitted data. Data that need not travel should not travel, and data already present in logs, caches, files, BI, backups, and partners must continue to be governed by **retention, deletion, and lineage**.
