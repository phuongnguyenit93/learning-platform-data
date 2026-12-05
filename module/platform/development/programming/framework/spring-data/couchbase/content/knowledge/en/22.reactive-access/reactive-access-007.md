# Backpressure and Limits at the SDK or Query Boundary

In **SPRING_DATA_COUCHBASE**, Project Reactor's `Mono` and `Flux` allow an application to process Couchbase results reactively. When a query returns many rows, downstream can send **backpressure** signals by requesting the number of elements it wants via `request(n)`. However, an important operational reality is: **requesting 10 items in Reactor does not turn into SQL++ `LIMIT 10`, does not force Couchbase Server to scan only 10 documents, and does not guarantee the SDK uses memory for only 10 rows**.

This lesson belongs to the **Reactive Access** chapter and examines the boundaries between the **Reactor pipeline**, **Spring Data Couchbase**, the **Couchbase Java SDK**, the **Query Service**, the **Index Service**, and the **key-value (KV) API**. At each boundary, we must ask: what unit is regulated, how far ahead has data been read or buffered, whether a cancel or timeout actually stops server work, and which layer must enforce a limit to solve the problem.

This topic fits within the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`/`ReactiveCouchbaseTemplate`, and SQL++, with bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs balancing performance, consistency, and operability.

> **Core principle:** Backpressure is **a signal-regulation contract between publishers and subscribers**. Protecting the cluster also requires **server-side query limits**, **in-flight operation caps**, **memory/queue budgets**, **timeouts/admission control**, and **measurements at the SDK/Server**. Never infer guarantees of one layer from an operator placed at another layer.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the `request(n)` signal and the relationship between subscriber, Reactor operators, and Couchbase result sources.
2. Distinguish **backpressure**, **concurrency limits**, **rate limits**, **query-side `LIMIT`**, **batch/fetch**, **buffering**, and **cancellation**.
3. Describe what may already have happened in the SDK and Query Service before a subscriber receives the first row.
4. Avoid assuming `Flux.take(n)`, `limitRate(n)`, or `onBackpressureBuffer(n)` automatically make SQL++ scan fewer documents.
5. Place `WHERE`, `ORDER BY`, `LIMIT`, projections, and suitable indexes on the SQL++ side.
6. Implement pagination with deterministic ordering, weighing offset vs. keyset/cursor on large datasets.
7. Bound KV fan-out or multiple SQL++ queries using `flatMap(..., concurrency)` and a shared budget.
8. Choose how to handle a fast source and slow downstream: wait, reject, bounded buffer, drop (only when permitted), or shrink results at the source.
9. Design timeouts/cancellations/retries without assuming Couchbase work rolled back.
10. Test Reactor signals with `StepVerifier` and separately measure rows/scans/indexes/latency at the Query Service or SDK.

## 2. The Most Important Point: There Are Multiple Boundaries

A customer listing request can pass through:

```mermaid
flowchart TD
    A[HTTP client or batch job] --> B[WebFlux subscriber]
    B --> C[Reactor operators: request, take, map, buffer]
    C --> D[Spring Data reactive repository/template]
    D --> E[Couchbase Java SDK reactive API]
    E --> F[Couchbase Query Service or KV Service]
    F --> G[Index scan / KV fetch / filter / sort]
    G --> E
    E --> C
    C --> B
```

At each boundary, determine **the actual contract**:

| Boundary | What is typically controlled | What must not be assumed automatically |
| --- | --- | --- |
| Subscriber → Reactor | Demand, cancellation, items requested by downstream | That the server processes only that exact item count. |
| Operator → Spring Data | Subscription, publisher coordination, entity transforms | That every operator translates into SQL++. |
| Spring Data → SDK | Statements, query options, KV operations, mapping | That one `Flux` = one network request per `onNext`. |
| SDK → Query Service | Query request, parameters, timeout/consistency | That Query Service starts work only when Java calls `request(1)`. |
| Query Service → Index Service | Index scan, fetch, sort, execution plan | That `LIMIT 10` always scans only 10 index entries. |
| SDK → application | Decoding/emitting/buffering per SDK and network | That buffers are zero or fixed strictly to downstream demand. |

**There is no default 1:1 guarantee** between one `request(1)` signal and one document read from Couchbase disk/index. Buffering, prefetch, transport, and query semantics depend on SDK version, API type, and pipeline.

## 3. What Does Reactive Streams `request(n)` Actually Say?

Reactive Streams allows a subscriber to regulate how many elements it wants to receive. In Project Reactor:

- `onSubscribe` delivers a `Subscription` object.
- `request(n)` expresses demand for more elements; `n` must be positive.
- `onNext` emits elements according to the demand contract.
- `onComplete` signals normal completion.
- `onError` signals an error.
- `cancel` signals that downstream no longer wishes to continue the subscription.

Pure Reactor example:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.just("C001", "C002", "C003"), 0)
    .thenRequest(1)
    .expectNext("C001")
    .thenRequest(2)
    .expectNext("C002", "C003")
    .verifyComplete();
```

`StepVerifier.create(..., 0)` starts with zero demand, then requests 1 and then 2. This test proves a contract of the **Reactor publisher under test**, without Couchbase involved.

### 3.1. Demand Is a Flow-Control Signal, Not a Transaction Boundary

`request(1)` does **not** mean "allow one transaction," "read one document and commit," or "open one connection." Nor does it hold a data snapshot. In large queries, the server may already have computed substantial work before the SDK emits a single row into Java.

### 3.2. `Mono` Also Has a Lifecycle

`Mono<Customer>` emits at most one item, yet still has subscription, empty, error, and cancellation states. Example:

```java
Mono<Customer> customer = repository.findById(documentId);
```

Creating the variable does not prove the document was read; for typical reactive repositories, a subscription is needed for the operation to be consumed. However, Java code constructing objects or validating arguments can execute at assembly time depending on the implementation.

### 3.3. Many Transformations Change Upstream Demand

Several operators must read **more items than downstream requests**:

- `filter` may read 100 items to keep 10 matching ones.
- `distinct` must track seen keys, consuming memory.
- `sort` must collect elements before sorting in memory.
- `collectList` gathers all items before emitting a single list.
- `flatMap` manages multiple inner publishers and prefetching.

Thus **downstream demand does not equal upstream records processed** even before considering the SDK or Query Service.

## 4. Backpressure Differs from Concurrency, Rate, and Query Limits

| Mechanism | Primary effect | Example | Scope |
| --- | --- | --- | --- |
| Backpressure | Regulates items requested by downstream | `request(n)`, `limitRate(n)` | Between publishers/operators. |
| Concurrency limit | Caps operations active simultaneously | `flatMap(mapper, 8)` | Typically one pipeline. |
| Rate limit | Caps operations per time window | Token bucket at gateway/job | Per configured policy. |
| Query-side `LIMIT` | Caps **returned rows** of a SQL++ query | `LIMIT 20` | Query Service. |
| Query-side filter | Shrinks candidate set by predicate | `WHERE tenant_id = ...` | Query Service/index. |
| Projection | Reduces fields/bytes returned | Select code/name instead of whole document | Query/SDK mapping. |
| Bounded queue | Caps waiting tasks | 100-item queue | App/job. |
| Timeout/deadline | Caps wait duration | 5-second timeout | Layer applying the option. |

An API relying solely on `take(20)` can still burn heavy CPU and index scans in Couchbase. Conversely, a SQL++ query with `LIMIT 20` can still scan/sort many candidates before finding the first 20 rows if no suitable index exists.

### 4.1. A Common Mental Trap

```java
Flux<Customer> ten = repository.findByTenantIdAndStatus(
    "tenant-a", "ACTIVE"
).take(10);
```

Accurate conclusion: **downstream of `take(10)` receives at most 10 customers**.

**Unproven** conclusions:

- SQL++ includes `LIMIT 10`.
- Query Service scanned only 10 documents.
- SDK did not buffer extra rows.
- Only 10 JSON documents were decoded across all layers.
- The server-side query stopped immediately when downstream got item 10.
- The app used memory proportional to only 10 documents.

To verify, inspect the executed statement, SDK/Server metrics, and query plan—not just Reactor code.

## 5. Example Entity and Repository

Suppose the CRM stores documents in bucket `app`, scope `crm`, collection `customers`:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "display_name": "Lan Anh",
  "status": "ACTIVE",
  "loyalty_points": 120,
  "created_at_epoch": 1795584000
}
```

Document ID `customer::tenant-a::C001` is Couchbase metadata and does not have to live inside a JSON `id` field.

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_code")
    private String customerCode;

    @Field("display_name")
    private String displayName;

    @Field
    private String status;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Field("created_at_epoch")
    private Long createdAtEpoch;

    @Version
    private Long version;

    protected Customer() {}

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getCustomerCode() { return customerCode; }

    public void setLoyaltyPoints(Integer points) {
        this.loyaltyPoints = points;
    }

    // Business constructors and other accessors omitted.
}
```

`@Id` is the document key; `@Field` maps Java properties to JSON fields. `@Version` is used by Spring Data Couchbase for optimistic locking/CAS when supported by your release and operation path; do not assume it is a regular JSON field.

Repository:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

Examples assume bucket `app`, scope `crm`, collection `customers`, credentials, mappings, and suitable secondary indexes are configured. Verify keyword/query option support against your exact **Spring Data Couchbase, Spring Data Commons, Couchbase Java SDK, and Server** versions.

## 6. KV Lookups and SQL++ Streams Have Different Shapes

`findById(documentId)` typically uses a **KV lookup** by document key; one operation returns at most one entity. `findByTenantIdAndStatus` typically uses the **SQL++ Query Service** and a secondary index to find multiple documents.

```text
findById(documentId)
  -> one KV operation by ID -> Mono<Customer>

findByTenantIdAndStatus(tenantId, status)
  -> SQL++ / index / query result -> Flux<Customer>
```

### 6.1. Returning `Mono` Does Not Mean Overload Is Impossible

An API accepting 5,000 IDs and running `flatMap(repo::findById)` can spawn many active KV operations. Each returns at most one item, yet **total in-flight operations** can still be huge.

Batch limit:

```java
Flux<Customer> customers = Flux.fromIterable(customerIds)
    .flatMap(repository::findById, 8);
```

`8` controls active inner publishers in **this pipeline**. It does not cap the entire app, pod, or cluster at eight KV operations; add a shared bulkhead/admission mechanism for concurrent requests.

### 6.2. One `Flux` Can Represent a Massive Server Query

```java
Flux<Customer> active = repository.findByTenantIdAndStatus(
    "tenant-a", "ACTIVE"
);
```

This may be **one SQL++ statement**, yet that statement can still scan/fetch/sort millions of documents. Never gauge query cost by counting Java publishers.

## 7. What Happens in the SDK/Query Service Does Not Match `request(n)` 1-for-1

The Couchbase Java SDK exposes reactive APIs returning publishers or results consumable as publishers. Depending on API and version:

1. A query request is sent to the Query Service.
2. The Query Service plans and executes index scan/fetch/filter/sort.
3. Result rows stream over transport/SDK.
4. The SDK decodes/emits rows or creates intermediate objects.
5. The Spring Data mapper transforms rows into entities/projections.
6. Application Reactor operators transform/buffer items.
7. The final subscriber receives data per demand and writes the response.

**Exact details** of streaming, row prefetching, buffering, pagination, and cancellation must be verified for your **exact SDK/framework version**. Never claim each `request(1)` issues a separate network round trip or that each row is computed only after one subscriber demand call.

### 7.1. Substantial Work Can Happen Before the First Row Emits

A SQL++ query with `ORDER BY` lacking an index matching the sort order may sort many candidates before producing the first row. Aggregates may process huge datasets. Joins, groupings, `DISTINCT`, or complex projections can also consume significant resources before the first `onNext`.

Example:

```sql
SELECT c.customer_code, c.loyalty_points
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = "tenant-a"
ORDER BY c.loyalty_points DESC
LIMIT 10;
```

`LIMIT 10` bounds returned rows; it **does not automatically ensure the query reads only 10 documents**. If the index lacks the needed keys and a sort is required, the server may process many candidates before determining the top 10.

### 7.2. A Query Can Consume Resources Even If the Client Reads Only Part of It

If the subscriber calls `take(10)` and cancels after receiving 10 items, the Query Service/SDK may already have processed further ahead. Cancellation is generally propagated to stop unnecessary work when feasible, yet it **must not be treated as an absolute guarantee** that all backend work halted instantaneously.

That is why optimizing at the Query Service/Index Service must happen **before** relying on Reactor demand.

## 8. Put Limits in SQL++ Before Calling `take(n)`

Suppose the UI requests 20 ACTIVE customers for the authenticated tenant, sorted by code.

Illustrative SQL++:

```sql
SELECT c.customer_code AS customerCode,
       c.display_name AS displayName,
       c.status AS status
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.status = "ACTIVE"
ORDER BY c.customer_code ASC
LIMIT $pageSize;
```

This is an **illustrative intent query**, not literal generated Spring Data Couchbase SQL++. When mapping `Customer` entities, the framework may need ID/CAS/type discriminator metadata and a specific projection. Read-only DTOs can project fewer fields, provided DTO mapping is verified in your version.

A well-bounded query includes:

1. **Tenant condition** from server-side authentication context, never self-declared client input.
2. **Selective predicates** on standardized fields.
3. **Deterministic ordering** with sort keys and tie-breakers if needed.
4. **Validated `LIMIT`** (for example 1–100 for screen APIs).
5. **Suitable indexes** to minimize scanned, fetched, and sorted candidates.
6. **Lean projections** avoiding unnecessary fields.
7. **Timeouts/consistency** aligned with SLAs.
8. **Verification of executed SQL++** after Spring Data mapping and query options.

### 8.1. Do Not Rely Only on Reactive `take(20)`

```java
Flux<Customer> preview = repository
    .findByTenantIdAndStatus(authenticatedTenant, "ACTIVE")
    .take(20);
```

This remains useful to **cap items emitted downstream**, yet **never replaces** query-side `LIMIT`. If the underlying query lacks `LIMIT`, fix the repository method/`@Query`/template rather than merely appending `take` at the end.

### 8.2. Input Size Limits Are a Separate Layer

An endpoint filtering by 10,000 customer codes can still construct `WHERE customer_code IN $codes LIMIT 20`. Even though output is capped at 20, parsing, binding, and scanning a huge input array can be costly. Alongside output caps, cap **input element counts**, string lengths, HTTP payload sizes, and execution time.

## 9. Indexes Determine Cost Before the SDK Can Stream

For tenant/status filters sorted by customer code:

```sql
CREATE INDEX ix_customers_tenant_status_code
ON `app`.`crm`.`customers`(
    `tenant_id`,
    `status`,
    `customer_code`
);
```

This is an **illustrative index**, not a blanket recommendation. Spring Data Couchbase may add a discriminator like `_class` or metadata projections; the actual query may use different keyspaces, aliases, and predicates. Inspect with:

```sql
EXPLAIN
SELECT c.customer_code, c.display_name
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = "tenant-a"
  AND c.status = "ACTIVE"
ORDER BY c.customer_code ASC
LIMIT 20;
```

Check:

| Plan signal | Operational question |
| --- | --- |
| Chosen index | Does it match the right collection and predicates? |
| Index scan | Is the scan range selective or overly broad? |
| Fetch | Must documents be fetched just for non-indexed fields? |
| Sort | Must a large set be sorted before returning top 20? |
| Limit/offset | At which operator is the limit applied? |
| Filter | Are predicates evaluated only after scanning? |
| Cardinality/metrics | Do candidate and returned row counts fit the data? |

A query returning 20 rows while sorting millions of rows can still occupy server CPU and memory for a long time. Java's `Flux` does not make that server-side sort non-blocking for Couchbase Server resources.

## 10. Pagination: Do Not Turn Large `OFFSET` into a Downstream Problem

With SQL++:

```sql
SELECT c.customer_code, c.display_name
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
ORDER BY c.customer_code ASC
LIMIT 20 OFFSET 100000;
```

This returns at most 20 rows, yet the server may have to skip a vast range of entries to reach a deep page depending on the index/sort plan. Backpressure does not cure `OFFSET` cost.

### 10.1. Keyset Pagination with a Unique Sort Key

Assuming `customer_code` is always **present and unique within a tenant**, a simple cursor example:

```sql
SELECT c.customer_code, c.display_name
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.status = "ACTIVE"
  AND c.customer_code > $afterCustomerCode
ORDER BY c.customer_code ASC
LIMIT $pageSize;
```

For the first page, use a query without the cursor predicate or an explicit convention for `afterCustomerCode`; never pass `NULL` assuming `>` automatically disables the predicate.

Advantage: the query resumes from a key instead of skipping vast numbers of rows. Still verify indexes and behavior when data mutates between pages.

### 10.2. When the Sort Key Is Not Unique

If multiple documents share `customer_code` or timestamps collide, add a **deterministic tie-breaker** such as document ID, and write the cursor predicate over the key pair:

```text
( sortKey > lastSortKey )
OR ( sortKey = lastSortKey AND documentId > lastDocumentId )
```

Verify the actual query/index for document IDs and `META().id` expressions against your version, collection, and plan. Never use single-key keyset pagination on a non-unique key, as documents can be skipped at page boundaries.

### 10.3. Cursors Do Not Create Snapshots

If inserts, updates, deletes, or TTL expirations occur between two requests, the dataset can shift. Keyset pagination avoids deep offset scans and often uses indexes better, yet does not guarantee an immutable cross-request snapshot.

## 11. Projection and Returned Bytes Are Critical Limits

Two queries returning 20 rows can differ dramatically in network cost:

```sql
-- Wide projection; avoid for UIs needing only two fields.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
LIMIT 20;
```

```sql
-- Narrow projection for a read DTO.
SELECT c.customer_code AS customerCode,
       c.display_name AS displayName
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
LIMIT 20;
```

When documents carry large arrays, history logs, or nested objects, narrow projections cut transport bytes and mapping work. However, **never assume a narrow query automatically becomes a covering index**; verify index definitions and `EXPLAIN`.

**Spring Data Couchbase note:** Entity mapping may require document ID/CAS/type metadata in the projection. If you only need a read DTO/projection, use APIs and mappers supported by your version, and never save a partial entity as if it were the complete document.

## 12. Backpressure Operators Commonly Misunderstood

### 12.1. `limitRate(n)` Tunes Upstream Demand

```java
Flux<Customer> controlledDemand = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .limitRate(32);
```

`limitRate` adjusts how the operator requests items from upstream inside the Reactor pipeline. It does **not**:

- Cap SQL++ queries per second app-wide.
- Cap concurrent HTTP requests.
- Append `LIMIT 32` to SQL++.
- Guarantee the SDK never prefetches/buffers more than 32 rows.
- Guarantee the Query Service scans only 32 documents.

It can tune demand within a specific pipeline, but measure its real effect with your SDK and query type.

### 12.2. `take(n)` Caps Downstream Items, Not Server Scans

```java
Flux<Customer> firstTenSeen = source.take(10);
```

`take(10)` can cancel upstream after receiving enough items, yet upstream may already have done extra work. Nor does it select "top 10 by points" if the source lacks `ORDER BY`.

### 12.3. `onBackpressureBuffer` Is a Buffer, Not a Query Optimizer

```java
Flux<Customer> boundedBuffer = source
    .onBackpressureBuffer(128);
```

This operator buffers up to a bounded element count, typically emitting an overflow error per your version's API/semantics when full. However:

- It can **request more items from upstream than downstream asked for** to fill the buffer.
- It does **not** cap query-side rows.
- Large documents mean 128 items can still consume substantial RAM.
- A bounded buffer in one pipeline is not an instance-wide memory cap.
- It only helps when policy tolerates buffering; for overly broad queries, shrink data at the source.

Never attach an unbounded `onBackpressureBuffer()` to a large stream and call that "handling backpressure."

### 12.4. Drop/Latest Only When Business Rules Permit Data Loss

```java
Flux<MetricEvent> sampled = hotMetricEvents
    .onBackpressureDrop();
```

`MetricEvent` and `hotMetricEvents` are illustrative sources. For telemetry or UI status ticks where stale samples can be discarded, drop/latest strategies are sometimes acceptable.

However, **never use drop/latest** for:

- Customer mutations that must all be persisted.
- Payments, inventory, audits, or state-transition events.
- Export records that must be complete.
- ID lists requiring exact per-item checks.

For lossless streams, **throttle the source, use bounded/durable queues, or reject requests**, rather than silently dropping items.

## 13. Slow Downstream and Multi-Layer Buffering

Suppose an endpoint returns `Flux<Customer>` so WebFlux streams JSON incrementally. Downstream can become slow due to:

1. Slow client network reads.
2. CPU-heavy serialization or document-to-DTO mapping.
3. Blocking calls inside Reactor filters/transforms.
4. `buffer`/`collectList` holding many elements in app code.
5. Separate buffers inside the SDK and HTTP response stack.

Even when Reactor honors demand, total RAM can include **multiple buffering layers**. When investigating memory growth, measure:

- Rows per query and average/max row size.
- Concurrent queries.
- Batch and response sizes.
- Operator-level buffering.
- SDK/HTTP buffers per version and configuration.
- Downstream wait time.
- Any `collectList` calls anywhere in the chain.

### 13.1. `collectList` Trades Streaming for an In-Memory List

```java
Mono<java.util.List<Customer>> all = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .collectList();
```

`collectList` collects every item before emitting `Mono<List<Customer>>`. If the query is unbounded and a tenant has hundreds of thousands of documents, this can cause memory exhaustion.

When an endpoint needs only 20 results, put `LIMIT 20` in the query first before deciding whether returning a `List` is even necessary.

## 14. Query Results Are Not Always "Free" Infinite Streaming

Some SQL++ constructs produce large intermediates or must process work before emitting:

| Query type | Risk |
| --- | --- |
| Indexed equality `WHERE` | Typically selective if indexes and data fit. |
| `ORDER BY` without matching index | Can sort many candidates before emitting row one. |
| `GROUP BY`/aggregates | Can process large datasets before producing output. |
| `DISTINCT` | Can require state/memory for deduplication. |
| `JOIN`/`UNNEST` | Can multiply intermediate result sets. |
| `LIKE "%fragment%"` | Cannot use B-tree prefix range scans; evaluate FTS if needed. |
| Large `OFFSET` | Can process/skip huge numbers of rows. |
| Full-document projection | Increases transport/mapping bytes on wide documents. |

**Downstream backpressure does not alter the server algorithm chosen in the query plan.** Verify indexes, cardinality, sorting, and timeouts at the Query Service before tuning Reactor operators.

## 15. Apply SDK Query Options at the Right Boundary

At the SDK/Query Service boundary, you may need to configure:

- Per-operation timeouts and end-to-end deadlines.
- Scan consistency when read-your-own-write is required.
- Limits expressed in query text or parameters.
- Named/positional parameters for SQL++.
- Correct query context/bucket/scope/collection.
- Query metrics/tracing/client context IDs when supported by your version.
- Read-only flags for read queries when supported by the API.

SQL++ example with named parameters (intent pattern):

```sql
SELECT c.customer_code, c.display_name
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.status = $status
ORDER BY c.customer_code
LIMIT $pageSize;
```

When using `@Query`/`ReactiveCouchbaseTemplate` or the Couchbase Java SDK reactive query API, parameter binding syntax and options **must follow your exact release documentation**. Never assume an option used directly in the SDK is automatically forwarded by repositories just because names look similar.

### 15.1. Distinguish Reactor Timeouts from SDK/Server Timeouts

```java
Flux<Customer> response = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .timeout(java.time.Duration.ofSeconds(5));
```

Reactor's `timeout` bounds how long the pipeline waits for signals per operator semantics. It does **not** guarantee the SDK/Query Service received the same query timeout or that the server stops work at that instant.

For consistent deadlines, budget time from the incoming request down to query options (where supported) while monitoring operations upon cancellation. Never set timeouts so aggressively that they trigger retry storms.

### 15.2. Query Metrics/Traces Measure Different Evidence Than `doOnRequest`

`doOnRequest` observes pipeline demand; Query Service metrics/`EXPLAIN` reflect database query work. These two observability lenses answer **different questions** and complement rather than replace each other.

### 15.3. When Using the Reactive SDK Directly

If you need capabilities beyond `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`, you can evaluate reactive SDK APIs for your version. Never mix blocking SDK calls into `map`/`flatMap` on the event loop. Keep error mapping, resource lifecycles, query context, bind parameters, and metadata aligned with Spring Data mapping.

## 16. When to Choose One SQL++ Query Instead of KV Fan-Out?

Suppose you have 1,000 customer IDs. Two approaches exist:

**Approach A — Multiple KV lookups:**

```java
Flux<Customer> rows = Flux.fromIterable(customerIds)
    .flatMap(repository::findById, 12);
```

**Approach B — One SQL++ query over a set of IDs/fields:** using `IN`, `USE KEYS`, or equivalent expressions when supported by SDK/Server with proper binding. Intent pattern:

```sql
SELECT c.customer_code, c.display_name
FROM `app`.`crm`.`customers` AS c
USE KEYS $documentIds;
```

Note: SQL++ `USE KEYS`, projections, and ID/metadata mapping must be verified against your Couchbase Server/SDK versions. Never assume every repository derived query supports an equivalent `USE KEYS`.

| Criterion | KV fan-out | Set-based query |
| --- | --- | --- |
| Input is exact document IDs | Usually natural | Can use `USE KEYS` when appropriate. |
| Small ID set needing per-ID error tracking | Easy to model per-ID outcomes | Must reconcile input list vs. rows for missing IDs. |
| Server-side filtering/sorting/aggregation needed | Difficult; risks fetching too much to filter in Java | SQL++ expresses it directly. |
| Very large input | Needs batching/caps and result handling | Needs caps on key count/parameter size and query cost. |
| Tenant authorization | Must check every document | Query must enforce proper predicates/authorization. |
| Input order | `flatMapSequential`/`concatMap` if needed | `USE KEYS` does not guarantee input-order output. |
| Cost observability | KV latency, in-flight count, retries | Query plan/metrics, rows, bytes, indexes. |

Neither choice always wins. Decide based on ID count, selectivity, ordering requirements, cost/latency, authorization, and measurements.

## 17. Concurrency Is Independent of Backpressure

One request can spawn many child publishers:

```java
Flux<Customer> rows = Flux.fromIterable(ids)
    .flatMap(repository::findById, 8);
```

The `8` caps inner publishers for this pipeline. Yet 100 concurrent requests multiply that load. To protect the cluster, consider an **instance-shared bulkhead** for KV, a separate budget for heavy SQL++ queries, and per-tenant/per-endpoint quotas.

### 17.1. Caps at Multiple Scopes

| Scope | Example | Limitation |
| --- | --- | --- |
| One `flatMap` | Max 8 inner publishers | Does not cap other requests. |
| One HTTP request | Max 50 IDs | Does not cap concurrent HTTP requests. |
| One app instance | Shared 32-subscription query bulkhead | Scaling pods multiplies total budget. |
| One tenant | Quota per authenticated tenant | Needs an overarching instance cap as well. |
| Multiple app instances | Gateway/queue/distributed admission | Requires infrastructure and policy coordination. |

Limiting in-flight operations and limiting emitted items are distinct goals. A multi-row query `Flux` can hold one permit for the entire subscription duration while the Query Service processes heavy work.

### 17.2. `concatMap` Is Not a Universal Fix for Heavy Load

`concatMap` runs inner publishers sequentially, preventing overlap within one pipeline. Yet forcing 10,000 independent KV reads to wait one by one can cripple throughput. Use bounded concurrency greater than one when safe and supported by measurements. Conversely, causally ordered mutations on **the same document** may need `concatMap` paired with CAS/key-level coordination.

## 18. Admission, Queues, and Overflow: Knowing When to Reject

When upstream generates requests faster than the SDK/Server can serve, three basic options exist:

1. **Shrink load at the source:** query limits, pagination, reduced fan-out, client rate limits.
2. **Bounded waiting:** bounded queues, deadlines, clear cancellation, and fairness.
3. **Reject early:** return deliberate overload/quota errors to preserve system stability.

Never create an unbounded buffer just to "avoid dropping requests." Unbounded buffers do not speed up the server; they grow RAM and latency until requests have already timed out before they even start running.

### 18.1. When to Use Drop?

Dropping is only suitable for sampleable data such as UI temperature ticks or telemetry sampling. For customer writes, audits, payments, inventory, or complete exports, use durable/bounded guarantees and business-appropriate backpressure handling—**never drop items**.

### 18.2. Overflow Errors Must Return Meaningful Responses

When a bounded buffer overflows, the API layer must classify the error rather than turning it into "customer not found." Over HTTP, exceeded quotas suit `429 Too Many Requests`, and transient overload suits `503 Service Unavailable`, per contract.

There is no automatic HTTP mapping just because Reactor throws `IllegalStateException` or an overflow exception: the application must define explicit error handling.

## 19. Cancellation: Bounds Cost Without Promising Server Halt

When `take(n)` collects enough items or a client disconnects, the subscriber can send `cancel`. That can stop upstream and free resources per implementation, yet distinguish:

- **Reactor cancel:** downstream wants no more items.
- **Stopping SDK emission:** SDK may stop emitting items to the subscriber.
- **Cancelling Query Service work:** depends on mechanism/capabilities/version and query execution stage.
- **Mutation commit/rollback:** never inferred from a cancel signal.

Example:

```java
Flux<Customer> ten = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .take(10)
    .doFinally(signal ->
        logger.debug("terminal signal: {}", signal)
    );
```

`logger` is an application-provided logger. `doFinally` here observes the terminal signal of **that pipeline segment**; remember `take` can complete downstream while cancelling upstream, so do not treat an `ON_COMPLETE` log as proof SQL++ scanned the entire dataset to completion.

### 19.1. Writes/Deletes Can Still Take Effect After Cancel

For `repository.save(customer)`, a client timeout/cancel can arrive after the mutation request was sent. If the response is lost, the final state is uncertain. Never retry by generating a new ID or incrementing points again without idempotency or final-state verification.

## 20. Scan Consistency Can Keep Resources Held Longer

After a KV write:

```text
repository.save(customer)          -> mutation succeeds
repository.findById(saved.id)      -> KV lookup
repository.findByTenantIdAndStatus -> SQL++ query/index
```

The SQL++ query via a secondary index may not see the new document under normal consistency. When business rules require read-your-own-write, use query scan consistency equivalent to `REQUEST_PLUS` or mutation-state options where supported by your API/SDK version.

This can make queries **wait for index updates**, increasing latency and concurrency/bulkhead hold times. Never trade away consistency arbitrarily just for speed when business logic demands fresh results; instead, classify use cases, measure, and budget accordingly.

### 20.1. `flatMap` After `save` Does Not Force Instant Index Updates

```java
Flux<Customer> afterSave = repository.save(customer)
    .flatMapMany(saved ->
        repository.findByTenantIdAndStatus(
            saved.getTenantId(), "ACTIVE"
        )
    );
```

`flatMapMany` sequences publishers; it **does not** alter query scan consistency. Backpressure does not cure index lag either.

## 21. TTL, CAS, and Transactions: Other Correctness Boundaries

### 21.1. TTL Changes Results Over Time

A document with TTL can expire while a request waits in a queue or during pagination. That is not a `Flux` bug. When a pipeline receives `Mono.empty()` after an ID read, distinguish missing/expired documents from timeouts or authorization errors.

If you cache publishers or buffer results for long periods, emitted data can reflect a stale snapshot relative to Couchbase. Document TTL does not automatically expire a `Mono.cache()` at the same moment.

### 21.2. CAS Conflicts Rise When Fan-Out Mutates the Same Key

```java
Flux<Customer> changed = Flux.fromIterable(commands)
    .flatMap(command ->
        repository.findById(command.customerId())
            .flatMap(c -> {
                c.setLoyaltyPoints(command.newPoints());
                return repository.save(c);
            }),
        8
    );
```

`commands` is an illustrative command list requiring entity setters and real tenant/validation policies. If multiple commands share an ID, `flatMap` can read the same CAS and contend on writes. `@Version`/CAS detects conflicts where supported, yet you still need retry/sequencing/idempotency design.

### 21.3. Transactions Do Not Arise from Demand or Ordering

Neither `Mono.when(saveA, saveB)` nor `concatMap` provides all-or-nothing atomicity. For atomic multi-document writes, use the Couchbase transaction API compatible with your version and reactive context; verify participating operations, timeouts, and transaction retry rules.

Never treat `request(1)`, `concatMap`, or `onBackpressureBuffer` as substitutes for CAS or transactions.

## 22. Avoid Blocking During Mapping/Serialization

A reactive pipeline turns blocking if a mapper calls a blocking SDK or executes blocking work inside an operator:

```java
// Anti-pattern inside a WebFlux pipeline:
Flux<Customer> bad = ids.map(id ->
    blockingCustomerClient.findById(id)
);
```

In this snippet, `blockingCustomerClient` is an illustrative blocking API. Calling blocking code inside `map` can stall Reactor's event-loop/schedulers.

When integrating a mandatory blocking API, isolate the call on an appropriate bounded scheduler:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> legacy = Mono.fromCallable(
        () -> blockingCustomerClient.findById(documentId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

This isolates a blocking source; it is **not a way to make the SDK or queries faster**. Since Spring Data Couchbase reactive already performs non-blocking I/O, do not wrap every `findById` in `boundedElastic`.

### 22.1. Heavy CPU Mapping Also Creates Pressure

Converting every entity into a large PDF or encoding images on the event loop can stall downstream. For heavy CPU work, design dedicated processing with bounded parallelism and memory rather than assuming every `map` is free. That is independent of Couchbase index tuning.

## 23. Observe Reactor, the SDK, and the Server Together

Divide observability metrics into layers:

| Layer | Metrics needed | Interpretation |
| --- | --- | --- |
| Reactor | subscriptions, requests, onNext, cancel, buffer overflow | Understand pipeline signals and pressure. |
| HTTP | active requests, response bytes, client disconnects, p95/p99 | Spot slow downstreams and waiting clients. |
| Application | in-flight KV/queries, queue size, memory, retries/rejections | Enforce resource caps and admission. |
| SDK | operation latency, timeouts, request IDs, tracing if available | Separate SDK waiting from server work. |
| Query Service | query latency, result rows/bytes, query errors, execution plans/metrics | Understand real query cost. |
| Index Service | index scans and related load | Identify broad scans or wrong indexes. |
| KV Service | get/mutation latency, timeouts, CAS conflicts | Distinguish KV fan-out from SQL++ queries. |

Exact metric names, trace fields, and per-query metrics depend on your SDK/Server/monitoring stack. This table describes **what evidence to gather**, not a claim that every release exposes every metric identically.

### 23.1. Questions to Ask When p99 Rises

1. Are there more subscribers/requests than usual?
2. Are `collectList`, `buffer`, or in-memory `sort` being used?
3. Was a new query added without an index or `LIMIT`?
4. Is the Query Service sorting/grouping huge candidate sets?
5. Are SDK timeouts/retries inflating actual operation counts?
6. Are slow downstreams/clients causing response buffers to accumulate?
7. Did scan consistency change and make queries wait for indexes?
8. Is a tenant or job running a large ID fan-out or batch?
9. Is something blocking on the event loop?
10. Are cancelled/timed-out requests still executing on the server?

Investigate along the causal chain rather than blindly bumping `flatMap` concurrency or buffer sizes when the system slows down.

### 23.2. Data Safety When Logging

Never log full customer JSON, tokens, emails, sensitive bind values, or cross-tenant data while debugging backpressure. Log correlation IDs, redacted query templates, operation types, elapsed times, row/byte counts, and classified error codes.

## 24. Testing Reactor Backpressure with `StepVerifier`

### 24.1. Testing Incremental Demand Requests

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemandContractTest {

    @Test
    void subscriberControlsDemand() {
        Flux<String> codes = Flux.just(
            "C001", "C002", "C003"
        );

        StepVerifier.create(codes, 0)
            .thenRequest(1)
            .expectNext("C001")
            .thenRequest(2)
            .expectNext("C002", "C003")
            .verifyComplete();
    }
}
```

This test does not call Couchbase. It confirms a subscriber can regulate signals from a pure Reactor source. **Never** cite a passing result here to claim Couchbase fetches one row at a time only when `thenRequest` is called.

### 24.2. Testing Cancellation

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean();

Flux<Long> never = Flux.<Long>never()
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(never)
    .thenCancel()
    .verify();

org.assertj.core.api.Assertions.assertThat(cancelled.get())
    .isTrue();
```

Here `cancelled` reflects a callback on a pure Reactor publisher; it does **not** measure query cancellation on Couchbase Server.

### 24.3. Testing Bounded Buffer Overflow When Downstream Requests Nothing

Pure Reactor example:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> source = Flux.range(1, 100);

StepVerifier.create(
        source.onBackpressureBuffer(2),
        0 // Downstream has not requested any items yet.
    )
    .expectError()
    .verify();
```

This shows a demand-compliant source can still overflow a buffer operator because that operator pulls upstream before downstream consumes enough. Exact overflow exception types/details depend on Reactor version; here we only assert an error occurs, without inferring Couchbase SDK behavior.

**Note:** If a Reactor version or operator fusion optimizes scheduling differently in a specific scenario, test with controlled `TestPublisher`/`Sinks`. The goal is understanding that **bounded buffers can overflow**, not prescribing a production query setting.

### 24.4. Testing `flatMap` Concurrency

A test allowing two pending inners before downstream receives results:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class InFlightTest {

    @Test
    void capsInnerSubscriptions() {
        AtomicInteger subscriptions = new AtomicInteger();

        java.util.List<Sinks.One<Integer>> gates =
            java.util.stream.IntStream.range(0, 5)
                .mapToObj(i -> Sinks.<Integer>one())
                .toList();

        Flux<Integer> flow = Flux.range(0, 5)
            .flatMap(i -> Mono.defer(() -> {
                subscriptions.incrementAndGet();
                return gates.get(i).asMono();
            }), 2);

        StepVerifier.create(flow)
            .then(() -> assertThat(subscriptions.get())
                .isEqualTo(2))
            .thenCancel()
            .verify();
    }
}
```

This verifies **inner subscriber concurrency within the pipeline**. With the real SDK, also measure operation latency/retries, instance counts, and Query Service load.

## 25. Integration Tests Must Verify Query-Side Limits, Not Just `take`

Suppose a repository query is designed to return at most 20 ACTIVE customers for the authenticated tenant in code order. You can write:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

// Illustrative skeleton: searchService and fixtures must be provided by project.
@Test
void searchPageReturnsAtMostTwentyCustomers() {
    StepVerifier.create(
            searchService.searchFirstPage("tenant-a", 20)
                .map(Customer::getCustomerCode)
                .collectList()
        )
        .assertNext(codes -> {
            assertThat(codes).hasSizeLessThanOrEqualTo(20);
            assertThat(codes).isSorted();
        })
        .verifyComplete();
}
```

**Important:** This test only proves the publisher emits at most 20 codes in order for the fixtures; it **does not prove** actual SQL++ has `LIMIT 20`, uses an index, or scans few candidates. Combine it with:

1. Inspecting the actual SQL++ sent to Couchbase, with sensitive bind values redacted.
2. Verifying `LIMIT`/`ORDER BY` were pushed down into the query.
3. Running `EXPLAIN` on the equivalent statement.
4. Measuring rows/bytes/scans and p95/p99 on representative data.
5. Testing with more than 20 qualifying documents to avoid false passes from tiny fixtures.

### 25.1. Testing "Never Returns Another Tenant's Data"

For paginated queries or KV fan-out, seed multiple tenants and assert the actual **set of IDs** or customer codes. Backpressure/`take` never makes a query missing tenant predicates safe.

### 25.2. Testing with Large Documents and Slow Downstreams

To test RAM, latency, and cancellation, build fixtures with realistic document/array sizes and a controlled slow consumer. Measure heap/GC, network bytes, subscription counts, and server metrics; never run `Flux.range(1,100)` and assume the system handles 100,000 real JSON documents smoothly.

## 26. Practice Scenario A: 20-Customer List for WebFlux

**Requirement:** Endpoint returns at most 20 ACTIVE customers for the authenticated tenant, sorted by code, without loading tens of thousands of documents into Java.

**Recommended design:**

1. Read tenant from security context; validate `pageSize` within allowed bounds.
2. Repository/`@Query`/template uses SQL++ with `WHERE tenant_id/status`, `ORDER BY`, and `LIMIT`.
3. Choose a DTO projection with only UI-needed fields; if returning entities, keep full mapping metadata.
4. Ensure a secondary index supports predicates and sort order.
5. Stream items with reactive `Flux`; avoid `collectList` if the UI supports streaming.
6. Set appropriate SDK/query timeouts, in-flight budgets, and error handling.
7. Verify outcomes with `StepVerifier` and server cost with `EXPLAIN`/metrics.
8. Test slow or cancelling clients without treating `doFinally(ON_COMPLETE)` as proof the server scanned few candidates.

**Avoid:** calling `findAll().filter(...).take(20)` to filter tenants in Java. Filtering must happen at the server to prevent heavy load and avoid accidentally processing other tenants' data in application memory.

## 27. Practice Scenario B: Exporting Hundreds of Thousands of Documents

A bulk export job differs from a small paginated API.

**Never** build an unbounded `Flux`, call `collectList`, and format the whole list into CSV in RAM. Consider:

- Keyset/cursor pagination along a deterministic sort order.
- Writing batches incrementally to an output sink with resource management and backpressure.
- Capping total in-flight queries and rows per batch.
- Persisting checkpoints to resume after failures with idempotency.
- Defining semantics for data mutating or expiring via TTL between pages.
- Throttling batch load so it does not starve user-facing APIs.
- Using query-side projections to shrink payload bytes.
- If a long-lived consistent snapshot is required, design an explicit data strategy; keyset pagination and Reactor alone do not create snapshots.

### 27.1. Never Assume "One Flux = End-to-End Streaming"

An SDK may return a row publisher while buffering still happens in HTTP/file writers and the Query Service. To claim bounded end-to-end memory, **measure** with large datasets, slow consumers, and your real runtime version.

### 27.2. Backpressure Does Not Replace Retention Policies

If documents expire via TTL mid-job, records can vanish between pages. When a historical export must reflect a fixed point in time, design snapshot storage or an appropriate retention mechanism; never rely on `Flux` to keep records alive.

## 28. Symptom Diagnostics Table

| Symptom | Common misconception | What to check |
| --- | --- | --- |
| `take(10)` yet query stays slow | Thinking downstream limit bounds scan | Inspect SQL++, `EXPLAIN`, query-side `LIMIT`/sort/index. |
| `limitRate(16)` yet QPS stays high | Thinking demand is a rate limit | Instance/tenant admission and rate limits. |
| `onBackpressureBuffer` causes OOM | Thinking buffers cure overload | Bound queues, shrink source data, avoid unbounded buffering. |
| `Flux` emits slowly despite non-blocking code | Heavy server scan/sort or slow consumer | Query/SDK metrics, HTTP bytes, mapping CPU. |
| SDK metrics show more rows than client got | Prefetch/buffering or late cancellation | Check version behavior, traces, server-side limits. |
| Query has `LIMIT` yet consumes high CPU | Index lacks filter/sort keys or aggregates | `EXPLAIN` and cardinality/scans. |
| `collectList` spikes RAM | Materializing whole `Flux` in memory | Query limits and explicit paging/streaming contracts. |
| Retries after timeout increase load | Retry storm | Backoff/jitter, retry budgets, deadlines, idempotency. |
| `findById` sees doc while SQL++ misses it | Thinking Reactive Streams dropped an item | Check index lag, scan consistency, discriminator. |
| Request cancelled yet mutation took effect | Thinking cancel rolls back server | Final state, CAS/idempotency/transactions. |
| Good backpressure yet pod overloads | Too many concurrent requests/query subscriptions | Shared bulkheads, rates/quotas, and byte metrics. |
| Query returns wrong count due to TTL | Thinking `request(n)` dropped documents | Check expiration, concurrent writes, snapshot assumptions. |
| One tenant starves shared resources | Missing per-tenant admission | Quotas, shared caps, server-side auth. |

## 29. Practice Exercises

**Exercise A — Demand and SQL++:** Subscriber initially sends `request(5)`, and the query matches 100,000 documents. Can you conclude Couchbase scanned only 5 documents?

**Answer:** No. `request(5)` regulates publisher/downstream delivery; the server may already have scanned/fetched/sorted many candidates, or the SDK may have buffered rows. To bound server work, use `WHERE`/`LIMIT`/indexes and verify with metrics.

**Exercise B — `take(20)`:** The UI uses `findByTenantIdAndStatus(...).take(20)`. Why should `ORDER BY` and `LIMIT` still be defined at the Query Service?

**Answer:** `take` establishes neither business ordering nor server-side scan/transport bounds. The query itself must constrain result set and order.

**Exercise C — `limitRate`:** Does adding `limitRate(10)` restrict the app to at most 10 Couchbase queries per second?

**Answer:** No. It regulates demand between operators, not app-wide QPS.

**Exercise D — Buffering:** A critical customer mutation stream outpaces downstream. Should you use `onBackpressureDrop()` to prevent RAM growth?

**Answer:** No, because it drops mutations that must not be lost. Throttle the source, use bounded durable queues, apply admission control, or checkpoint batches.

**Exercise E — Indexes:** A SQL++ query has `ORDER BY loyalty_points DESC LIMIT 10` without a supporting index. Why can it still be slow?

**Answer:** The server may read and sort many candidates before finding the top 10. `LIMIT` only caps returned rows, not scanned documents.

**Exercise F — Projections:** Why can returning 20 wide documents consume more RAM/network than 200 narrow DTOs with just code and name?

**Answer:** Row count does not reflect payload size. Measure bytes and use narrow projections/mappings.

**Exercise G — OFFSET:** Is page 5,000 with `LIMIT 20 OFFSET 100000` guaranteed cheap because only 20 rows return?

**Answer:** No. The server may scan/skip many rows; consider keyset/cursor pagination when ordering and indexes fit.

**Exercise H — KV Fan-Out:** 50 HTTP requests simultaneously run `flatMap(repo::findById, 8)`. Is the instance capped at 8 KV operations?

**Answer:** No. The cap belongs to each pipeline; add an instance-shared budget and aggregate load policies.

**Exercise I — Cancel:** A client disconnects after the SDK sends a mutation. Can you safely retry with a new ID assuming the mutation definitely never committed?

**Answer:** No. Cancellation does not guarantee rollback; check final state and enforce idempotency.

**Exercise J — Read-After-Write:** `save` finishes yet a SQL++ status query misses the document. Is downstream demand zero?

**Answer:** Not enough evidence. Check subscriptions, SQL++/indexes/discriminators, and scan consistency. An executed query can still miss fresh writes due to index lag.

**Exercise K — Scalar/Aggregate:** A SQL++ `COUNT(1)` returns one row. Does that mean minimal server work?

**Answer:** No. Aggregates may scan large sets even when returning one scalar result; inspect indexes, plans, and metrics.

**Exercise L — Tenant Isolation:** Can you replace `WHERE tenant_id = ...` with `Flux.filter(c -> tenantId.equals(c.getTenantId()))` after `findAll()` for tenant isolation?

**Answer:** Never. The query first reads other tenants' data, is overly broad, and wastes resources. Enforce tenant predicates from trusted auth context at the query source and test authorization.

### Checklist Before Deploying Reactive Queries to Production

| Question | Required evidence |
| --- | --- |
| Do you understand what `request(n)` regulates? | Reactor unit tests, never confused with server scans. |
| Does SQL++ include `WHERE`/`ORDER BY`/`LIMIT`? | Executed statements and bind parameters. |
| Do indexes support filters/sorts/projections? | `EXPLAIN` and scans/metrics on real data. |
| Can the query sort/aggregate before row one? | Execution plans, latency, returned-to-scanned ratios. |
| Are inputs, batch sizes, output rows, and bytes bounded? | Input validation and API contracts. |
| Are `take`/`limitRate` used appropriately? | Never substituted for SQL++ `LIMIT` or QPS caps. |
| Are `collectList`/`buffer` bounded? | Memory bounds review. |
| Are drop/latest avoided on lossless streams? | Used only when business rules allow data loss. |
| Are KV/query fan-outs capped? | `flatMap(..., concurrency)` and shared bulkheads. |
| Are quotas, deadlines, and bounded queues defined for overload? | Admission metrics and HTTP error responses. |
| Are Reactor timeouts aligned with SDK timeouts? | Release-specific config and traces. |
| Is cancel treated as best effort? | Never assumed to roll back mutations/queries. |
| Do retries have budgets and idempotency? | Error taxonomy, backoff, and outcome checks. |
| Are network bytes, p95/p99, retries, and scans measured? | Application + SDK + Server metrics. |
| Tested with slow clients and large documents? | Memory and real streaming benchmarks. |
| Are namespace/mapping/ID/CAS accurate? | Entity/projection query result tests. |
| Are scan consistency and TTL evaluated? | Read-after-write and expiration tests. |
| Are transactions used when atomicity is needed? | Real transaction APIs, never inferred from Reactor. |
| Is tenant authorization enforced at the query source? | Auth context + cross-tenant fixtures. |
| Are SDK/Server versions and plans recorded? | Enables comparisons across upgrades. |

## 30. Summary

**Backpressure in Reactor** is a flow-control contract between publishers and subscribers. It matters when downstream is slow, yet it is **not an automatic optimizer for SQL++ or a limiter of work inside Couchbase Query Service**. `request(n)`, `limitRate`, `take`, `onBackpressureBuffer`, and cancellation must be understood within their exact scope; the SDK can buffer and the Server can scan/sort/aggregate before emitting row one depending on API, version, and execution plan.

In **Spring Data Couchbase**, enforce limits at the right boundaries: **`WHERE`, `ORDER BY`, `LIMIT`, projections, and indexes in queries**; **concurrency caps and admission control in the application**; **deadlines and query options in the SDK/Server where supported**; and **bounded buffering and backpressure in Reactor**. Pair these with secondary-index consistency, TTL, CAS, transactions, and idempotency for writes. Only by measuring **downstream results alongside SDK/Query Service/Index Service costs** on representative data can you verify that a reactive pipeline truly saves resources and protects the cluster.
