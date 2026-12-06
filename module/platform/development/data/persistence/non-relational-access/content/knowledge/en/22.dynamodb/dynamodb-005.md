# Read Consistency Support Limits by Resource Type

## 1. Why Is `ConsistentRead=true` Not a Universal Switch?

A Java application just wrote order `O-101` to Amazon DynamoDB and immediately needs to display its latest status. Knowing about the `ConsistentRead=true` option, a developer considers turning it on for every query. That approach is wrong: **DynamoDB supports strongly consistent reads only on specific resource types and operations**. A query through a global secondary index (GSI) cannot be made into a strong read by flipping a flag; DynamoDB Streams also provides only eventual consistency.

The lesson **"Read Consistency Support Limits by Resource Type"** belongs to the **DynamoDB** chapter in the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores how Java accesses NoSQL document, key-value, wide-column, and graph stores—including MongoDB, Redis, Cassandra, and Neo4j—along with decisions around consistency, transactions, indexes, scaling, and errors. DynamoDB is an especially useful complementary example because consistency depends explicitly on the **table, local secondary index (LSI), global secondary index (GSI), Streams, and global tables mode**.

**Lesson objectives:**

1. Distinguish **eventually consistent read**, **strongly consistent read**, **transactional read**, **cross-Region replication**, and **snapshot**.
2. Identify when `ConsistentRead=true` is valid on a table/LSI, and why it is rejected on a GSI.
3. Understand why DynamoDB Streams, DAX cache, and global tables do not share identical read guarantees by default.
4. Write AWS SDK for Java 2.x code for `GetItem`, `Query`, `Scan`, `BatchGetItem`, and `TransactGetItems` matching their contracts.
5. Design read-after-write, lagged GSI reconciliation, and multi-Region communication without drawing false conclusions.
6. Distinguish **per-item/per-page strong reads** from a **consistent snapshot across multiple items or pages**.
7. Measure read capacity, latency, and throttling, and test concurrent update scenarios.

An important principle: **business freshness requirements must be stated before selecting APIs and resource types**. Turning on strong reads everywhere is neither always possible nor always better; some query types do not support it, and supported ones still carry latency, capacity, or scope trade-offs.

## 2. Consistency Terms to Use Precisely

| Term | Question It Answers | Not Synonymous With |
| --- | --- | --- |
| Eventually consistent read | After a successful write, a read may temporarily see a prior version before converging | Always stale or always wrong |
| Strongly consistent read | A read on a supported resource reflects writes completed prior to the read within its guarantee scope | Snapshot across requests, MREC Regions, or GSIs |
| Read-your-writes | Does the caller see its own write on the next read path? | Available on every index or cache automatically |
| Read-committed isolation | Never reads the state of a transactional write that ultimately rolls back | Snapshot isolated from all subsequent writes |
| Serializable transaction read | A set of transactional operations has a serializable ordering per contract | Any multi-page Query/Scan acting as a snapshot |
| Replication lag | How far behind the source a replica/index/Region lags | Syntax error or permanent item absence |
| Snapshot consistency | Multiple elements are observed as of the same logical state | Setting `ConsistentRead` on `Scan` |
| Durability | How are writes protected against failures? | The strong read option |

Timeline example:

```text
t0: PutItem(order O-101, status=PAID) succeeds on the base table.
t1: GetItem base table, ConsistentRead=true => PAID version.
t2: Query GSI by status=PAID => may not see O-101 yet.
t3: After GSI updates, Query by status=PAID => sees O-101.
```

Requests `t1` and `t2` do not contradict each other: they read **two structures with different consistency contracts**. Reading the base table by primary key offers a strong read path; a GSI is a separate index structure maintained asynchronously.

### 2.1. Strong Consistency Is a Read Guarantee, Not Arbitrary Isolation

A successful strong `GetItem` can return the latest state valid at read time. Yet immediately after the response is built, another writer can update the item; the read value is not locked for the remainder of application processing.

If a business flow requires "confirm order only if status is still PENDING", a strong read followed by an unconditional `PutItem` **still has a race condition**. You need `ConditionExpression`, optimistic versioning, or `TransactWriteItems` per invariant.

### 2.2. Consistency Differs from Finding the Right Items

A newly written base-table item may not yet appear in a GSI; a strong `GetItem` only helps when the application already **knows the primary key**. If the UI needs "find every PAID order" immediately, strongly re-reading each item returned by the GSI **cannot discover items the GSI has not listed yet**. That is a limit on **result-set completeness**, not just the freshness of a single item's attributes.

## 3. Support Matrix by DynamoDB Resource

The table below summarizes common choices; global tables modes MREC/MRSC are examined separately because of major differences.

| Resource or Read Path | Eventually Consistent | Strongly Consistent | Notes |
| --- | --- | --- | --- |
| **Base table** via `GetItem` | Yes, default | Yes, `ConsistentRead=true` | By table key |
| **Base table** via `Query` | Yes, default | Yes | Multi-item results are not a multi-request snapshot |
| **Base table** via `Scan` | Yes, default | Yes | Strong scan **has no snapshot isolation** |
| **Local secondary index (LSI)** via `Query`/`Scan` | Yes | Yes | Shares partition key with table; defined at table creation |
| **Global secondary index (GSI)** via `Query`/`Scan` | Yes | **No** | Enabling `ConsistentRead=true` is rejected |
| **DynamoDB Streams** | Yes | **No** | Reflects changes asynchronously; not a strong read path |
| **`BatchGetItem`** on table keys | Yes per table request | Yes via `KeysAndAttributes.ConsistentRead` | Not an atomic snapshot of the whole batch |
| **`TransactGetItems`** on table keys | No `ConsistentRead` flag | Atomic/serializable per transaction contract | Cannot query indexes directly; has limits and MRSC exclusions |
| **DAX item/query cache** | Can return eventual cached data | No strong consistency from cache | Strong reads pass through to DynamoDB without caching the response |
| **MREC global table replica** | Yes; cross-Region is eventual | Yes on base table in reading Region, **does not guarantee latest from writes in other Regions** | Asynchronous cross-Region replication |
| **MRSC global table replica** | Yes | Yes on base table across MRSC-configured Regions | Synchronous replication; MRSC does not support LSI/TTL/transactions |
| **GSI of a global table** | Yes | **No** | MRSC does not promote GSIs to strong reads |

**Operational rule:** always identify the **actual read path**—which table, index, stream, cache, or replica is touched. A DTO named `OrderView` does not tell you whether it came from a strong table read, an eventual GSI, or a DAX cache.

### 3.1. Quick Decision Flow

```mermaid
flowchart TD
    R[Use case needs latest data?] -->|No, lag acceptable| E[Eventual read if appropriate]
    R -->|Yes| K{Primary key known?}
    K -->|Yes| T[Strong GetItem on base table]
    K -->|No| Q{Queryable on table/LSI?}
    Q -->|Yes| S[Strong Query by key pattern]
    Q -->|GSI only| G[No strong GSI Query]
    G --> D[Change read model/keys or accept lag and reconcile]
    T --> M{Reading cross-Region?}
    S --> M
    M -->|MREC| L[No guarantee of latest from other Regions]
    M -->|Configured MRSC| H[Cross-Region strong table read, mind MRSC limits]
```

This decision tree is an **architectural guide**. For multi-item transactions, evaluate `TransactGetItems` or conditional writes rather than stringing individual strong reads together and calling them a transaction.

## 4. Sample Schema: Orders Table, LSI, and GSI

A Java application manages multi-tenant orders. Read paths:

- Look up **one order** by `(tenantId, orderId)` immediately after payment.
- List a tenant's orders by `createdAt`.
- List orders with `status=PAID` via another index.
- Consume change events to update projections in MongoDB/Neo4j or a Redis cache.

Logical model:

```text
Table: Orders
  PK: tenantId (S)
  SK: orderId  (S)
  Attributes: createdAtEpoch (N), status (S),
              statusPk (S), version (N), totalAmount (N)

LSI: CreatedAtByTenant
  PK: tenantId (S)    [same as base table]
  SK: createdAtEpoch (N)
  Projection: as needed

GSI: StatusByTenant
  PK: statusPk (S)    [e.g. "TENANT#SHOP-A#STATUS#PAID"]
  SK: createdAtEpoch (N)
  Projection: only display fields needed
```

Both LSI and GSI add read paths beyond the table's primary key, yet **have different consistency contracts**. An LSI ties to the table's partition key and supports strong reads; a GSI uses its own partition key to serve broader read patterns, though **eventual only**.

### 4.1. LSIs Must Be Designed at Table Creation Time

An LSI:
- Shares the base table's partition key.
- Has an alternate sort key.
- Typically must be defined at **table creation** time; it cannot be added arbitrarily like a GSI to a live table.
- Carries per-partition-key item collection size limits and projection rules.
- Can trigger extra base-table reads for unprojected attributes during an LSI `Query`, affecting cost and latency.

Therefore, never say "when we need strong queries by status we'll just add an LSI" if the table already exists or the read pattern does not share the partition key.

### 4.2. GSIs Have Different Key Scopes and Propagation Lag

A GSI:
- Can use partition/sort keys distinct from the base table.
- Is maintained asynchronously after base-table changes, **incurring propagation lag**.
- Contains only configured projected attributes.
- Rejects `Query` calls with `ConsistentRead=true`.
- Can act as a **sparse index**: items lacking GSI key attributes are omitted from the index.

If an order just moved PENDING → PAID, `StatusByTenant` may briefly miss its exit from PENDING or entry into PAID. Never use a GSI as a read-your-writes source when business invariants require immediate visibility.

### 4.3. Key Modeling Does Not Protect Tenants by Itself

`statusPk` can encode tenant and status for selective queries, yet the application must still:
- Obtain tenant from the authenticated principal.
- Never trust tenantId inside request bodies or cursors.
- Verify IAM/key access policies and other authorization layers.
- Prevent returning tenant B's data when a user modifies query keys.
- Watch for hotspots when one tenant/status receives heavy writes.

Picking a GSI for convenience must never compromise access boundaries or partition throughput.

## 5. `GetItem` on the Base Table: The Right Place for Read-After-Write

AWS SDK for Java 2.x uses immutable request/response builders. Example:

```java
import java.util.Map;
import java.util.Optional;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

final class StrongOrderLookup {
    private final DynamoDbClient dynamo;
    private final String tableName;

    StrongOrderLookup(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    Optional<Map<String, AttributeValue>> getAfterWrite(
        String authenticatedTenantId,
        String orderId
    ) {
        GetItemRequest request = GetItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "tenantId", AttributeValue.fromS(authenticatedTenantId),
                "orderId", AttributeValue.fromS(orderId)
            ))
            .consistentRead(true)
            .build();

        GetItemResponse response = dynamo.getItem(request);

        if (!response.hasItem() || response.item().isEmpty()) {
            return Optional.empty();
        }
        return Optional.of(response.item());
    }
}
```

`consistentRead(true)` requests a strong read **on the table**, using the table key. Individual successful requests can read committed updates within contract, without automatically refreshing external caches or indexes.

`Optional.empty()` is valid only when the **read succeeds** and returns no item. On throttling, IAM failures, timeouts, or AWS endpoint outages, the SDK throws an exception: **never convert all failures into empty**.

### 5.1. Using Item Versions to Protect Write Invariants

To confirm a status transition from PENDING to PAID only while version is still 7, use a **conditional update** or transaction rather than `GetItem` followed by an unconditional overwrite:

```text
Thread A: strong read order version=7, status=PENDING
Thread B: update status=CANCELLED, version=8
Thread A: blind PutItem(status=PAID)       <-- may overwrite newer state
```

The write path should assert `version = 7 AND status = PENDING` server-side. Strong reads do not replace optimistic concurrency control.

### 5.2. Never Treat "Absent After Write" as Transaction Rollback

When reading through **DAX**, a **GSI**, another **MREC Region**, or an asynchronously updated read model, not seeing an order yet does not prove the prior write failed. When a write request times out, its outcome may be undetermined; rely on operation IDs and reconciliation against the base table or transaction receipts instead of re-executing payment side effects.

## 6. `Query` on a Table: Can Request Strong Consistency

DynamoDB `Query` is not arbitrary SQL `SELECT ... WHERE`. It requires a **partition key condition**, optionally adding a sort-key predicate and post-read filter. Base-table Queries can set `ConsistentRead=true`.

```java
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

final class TableQueryExample {
    static QueryResponse queryTenant(
        DynamoDbClient client,
        String tableName,
        String authenticatedTenantId
    ) {
        QueryRequest request = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression("tenantId = :tenant")
            .expressionAttributeValues(Map.of(
                ":tenant",
                AttributeValue.fromS(authenticatedTenantId)
            ))
            .consistentRead(true)
            .limit(30)
            .build();

        return client.query(request);
    }
}
```

This is a **Query on the base table**, so strong mode is valid. It reads items according to the table's primary key layout; it does not sort by `createdAt` automatically if the table sort key is `orderId`.

### 6.1. Strong `Query` Still Has Page Limits

A `Query` returns at most the data allowed by DynamoDB's response cap (typically 1 MB) or `Limit` per API rules. If the response contains `LastEvaluatedKey`, send it as `ExclusiveStartKey` in the next request.

**Key reminder:** `ConsistentRead=true` applies per executed request/read batch and does not lock the result set across multiple calls. Writers can modify items between page 1 and page 2; the combined pages **do not form a snapshot**.

### 6.2. `FilterExpression` Does Not Save Full Read Cost

If a query uses `FilterExpression` to select only PAID orders in a tenant, DynamoDB still reads candidate items matching the key condition before filtering. `Limit` caps evaluated items per semantics, so a response may return few rows or **0 rows while still carrying `LastEvaluatedKey`**.

If the product needs frequent status queries, revisit keys/indexes; if a GSI is chosen to avoid filtering, accept that the GSI is eventual only.

## 7. LSI: Strong `Query` Within the Same Partition Key

With LSI `CreatedAtByTenant` created alongside the table, a query can fetch orders by timestamp:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

final class LsiStrongQuery {
    static QueryResponse recentOrders(
        DynamoDbClient client,
        String tableName,
        String tenantId,
        long fromEpoch,
        long toEpoch
    ) {
        QueryRequest request = QueryRequest.builder()
            .tableName(tableName)
            .indexName("CreatedAtByTenant")
            .keyConditionExpression(
                "tenantId = :tenant AND " +
                "createdAtEpoch BETWEEN :from AND :to"
            )
            .expressionAttributeValues(Map.of(
                ":tenant", AttributeValue.fromS(tenantId),
                ":from", AttributeValue.fromN(Long.toString(fromEpoch)),
                ":to", AttributeValue.fromN(Long.toString(toEpoch))
            ))
            .consistentRead(true)
            .scanIndexForward(false)
            .limit(30)
            .build();

        return client.query(request);
    }
}
```

Unlike GSIs, **LSIs support `ConsistentRead=true`**. Because an LSI shares the table's partition key, it cannot solve every system-wide query. When projection omits fields, DynamoDB may fetch from the base table for the LSI; measure `ConsumedCapacity` and latency.

### 7.1. Not Every Table Can Add an LSI Now

If `Orders` already exists without `CreatedAtByTenant`, you cannot simply add an LSI without migrating/recreating the table via an approved strategy. Evaluate creating a new table/read model, changing keys, or using a GSI under an eventual contract.

In **MRSC global tables**, LSIs are currently **unsupported**; never copy a single-Region LSI design into MRSC without checking mode constraints.

## 8. GSI: Enabling Strong Read Is an Error, Not a Quality Boost

A valid query on GSI `StatusByTenant`:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

final class GsiEventualQuery {
    static QueryResponse paidOrders(
        DynamoDbClient client,
        String tableName,
        String authenticatedTenantId
    ) {
        String pk =
            "TENANT#" + authenticatedTenantId + "#STATUS#PAID";

        QueryRequest request = QueryRequest.builder()
            .tableName(tableName)
            .indexName("StatusByTenant")
            .keyConditionExpression("statusPk = :pk")
            .expressionAttributeValues(Map.of(
                ":pk", AttributeValue.fromS(pk)
            ))
            // False is intentional. GSI supports eventual reads only.
            .consistentRead(false)
            .limit(30)
            .build();

        return client.query(request);
    }
}
```

Changing `.consistentRead(false)` to `.consistentRead(true)` on a GSI causes DynamoDB to reject the request (e.g., `ValidationException` because GSIs do not support strongly consistent reads). Never catch that exception and silently fall back to eventual while still labeling the endpoint "read latest".

### 8.1. GSI Lag Scenario After a Status Change

```text
t0: Orders[SHOP-A, O-101].status = PENDING
    GSI StatusByTenant holds O-101 under STATUS#PENDING

t1: UpdateItem succeeds:
    status = PAID, statusPk = TENANT#SHOP-A#STATUS#PAID

t2: Strong GetItem from table => PAID
    Query GSI STATUS#PAID => may not include O-101 yet
    Query GSI STATUS#PENDING => may still include O-101

t3: GSI propagation completes
    Query GSI STATUS#PAID => sees O-101
```

If a user just clicked "Payment succeeded" and the PAID list via GSI does not show the order yet, it **may be propagation lag**, not a failed write. Depending on UX requirements, return the write result/primary key from the payment response and re-read the **base table strongly** for that order.

### 8.2. Re-Reading Each Base Item Does Not Fix GSI Completeness

A commonly proposed workaround:

1. Query GSI to get primary keys.
2. Strong `BatchGetItem` or `GetItem` per key on the table.
3. Return the freshest data for those found items.

This updates fields for **keys the GSI already listed**, and re-checks predicates to exclude items that left the set. However, it **cannot discover new items not yet present in the GSI**. Therefore it does not guarantee completeness of a PAID list.

To guarantee an immediate "all PAID orders" set, change the **read model/partition key** or design transactionally maintained lookup items on the same source rather than merely flipping `ConsistentRead` after a GSI lookup.

### 8.3. Rethinking Table Design Instead of Forcing GSIs to Be Strong

Options depending on business needs:

- **Key known:** strong read on base table.
- **Same-partition query:** design table sort key or LSI at table creation time if suitable.
- **Status read pattern must be strong:** maintain **lookup items** in the same table via `TransactWriteItems` and appropriate keys/queries, checking cost and transaction limits.
- **Eventual acceptable:** use a GSI, show sync/pending status, or merge the just-modified item from a strong base read.
- **Dashboards/reports:** use asynchronously updated projections with watermarks and documented lag contracts.

A transaction writing both an order and a lookup item protects atomicity of **the items inside the transaction**; yet if a client subsequently queries a GSI on that lookup item, it still hits GSI eventual consistency. Query a base-table key pattern that supports strongly consistent reads if strong visibility is the goal.

## 9. DynamoDB Streams: Event Order Is Not Strong Current-State Read

DynamoDB Streams captures item changes for event consumers, cache invalidation, and read model synchronization. However, reading from Streams is **eventual**, with no `ConsistentRead=true` flag to force just-written events to appear instantaneously.

Example flow:

```mermaid
sequenceDiagram
    participant API as Java API
    participant T as DynamoDB Orders
    participant S as DynamoDB Streams
    participant C as Consumer
    participant N as Neo4j projection
    API->>T: UpdateItem(O-101, status PAID)
    T-->>API: Write succeeded
    Note over S: Stream record may arrive later
    S-->>C: Event for O-101
    C->>N: Update graph/read model
    N-->>C: Stored
```

`UpdateItem` succeeding does not mean the consumer has received the event or the graph projection is updated. If another API reads Neo4j right after the DynamoDB write, it may observe stale state; this is **pipeline lag**, not solved by turning on `ConsistentRead` on the consumer's base-table reads without redesigning the workflow.

### 9.1. Using Stream Consumers According to Contract

- Record event ID/sequence and process idempotently across retries or redeliveries.
- Monitor iterator age/lag and consumer failures.
- Account for Streams retention and replay/recovery paths.
- Never infer from event emission that all GSIs, caches, and global Regions have converged.
- Avoid requiring synchronous stream delivery inside an HTTP response when the pipeline lacks that guarantee.
- When read-your-writes is required, read the base table in the appropriate Region/mode instead of waiting on Streams synchronously.

**Distinction:** Streams is a **change distribution channel**, not a strongly consistent `Query` returning the latest record. In some global table modes, internal replication behavior around Streams differs as well; never lump all event streams into a single cross-Region transactional snapshot.

## 10. Global Tables: MREC and MRSC Have Different Guarantees

You cannot blanket-claim "global tables are always eventual across Regions" or "enabling strong read in any Region sees the latest version". DynamoDB global tables offer two modes to distinguish:

- **MREC (multi-Region eventual consistency):** cross-Region replication is **asynchronous**; this is the default if another mode is not chosen.
- **MRSC (multi-Region strong consistency):** quorum-synchronized across participating Regions; strong reads on **replica tables** in MRSC-configured Regions can return the latest version under the mode's contract.

The global table mode is chosen at creation time and carries transition constraints; do not assume a populated MREC table can simply be switched to MRSC without migration.

### 10.1. Local Strong Read in MREC Does Not Prove Cross-Region Latest

```text
Region A: Orders global replica
Region B: Orders global replica

t0: Region A: UpdateItem(O-101, status=PAID) => success
t1: Replication A -> B incomplete
t2: Region B: GetItem(O-101, ConsistentRead=true)
    => may still return status=PENDING
t3: Replication reaches B
t4: Region B: strong GetItem => PAID
```

In MREC, a strong table read in B guarantees **the latest data already present in B**, not that every write just committed in A has reached B. MREC uses **last writer wins** by internal timestamp when multiple Regions concurrently update the same item. A multi-item transaction committed in A can even **become partially visible temporarily** in B during replication; intra-Region transaction atomicity does not imply cross-Region atomicity in MREC.

If an application must read its just-written state under MREC, **route reads back to the write Region** or change the architecture/mode as required—do not merely enable `ConsistentRead=true` in another Region.

### 10.2. MRSC Provides Cross-Region Strong Table Reads with Major Limits

MRSC global tables are provisioned with a specific **three-Region** topology (e.g., three replicas, or two replicas plus one witness as supported). Writes synchronize across the required quorum before acknowledging; strong reads on replica tables in MRSC Regions observe the latest version per the mode's contract.

| Property | MREC | MRSC |
| --- | --- | --- |
| Cross-Region updates | Asynchronous | Synchronous via mode quorum |
| Strong table read on another replica immediately sees committed write | **Not guaranteed** | **Yes** when strong read succeeds under mode |
| Concurrent updates on same item | Last-writer-wins | Can return write conflicts |
| LSI | Supported where applicable | **Not supported** |
| GSI | Eventual only | Eventual only |
| TTL deletion | Supported | **Not supported** |
| DynamoDB transaction APIs | Supported within one Region | **Not supported** |
| Witness reads/writes | Not applicable | Witness is not a data replica for `GetItem` |
| Latency | Typically lower write latency | Strong reads/writes can incur cross-Region latency |

Region counts, Region availability, and feature limits must be verified against AWS docs **at deployment time**. A populated MREC table cannot simply toggle into MRSC without reviewing creation/migration procedures.

### 10.3. MRSC Does Not Promote GSIs to Strongly Consistent

```text
MRSC Orders:
  Strongly consistent GetItem on base table in Region B:
    carries MRSC cross-Region strong guarantee.

  Query GSI StatusByTenant in Region B:
    remains eventually consistent only.
```

These are two separate layers: **base-table replication** and **GSI propagation**. If business logic needs a complete PAID set immediately after writes, MRSC does not eliminate GSI membership lag.

### 10.4. Do Not Treat MRSC as a Replacement for `TransactGetItems`

MRSC does not support DynamoDB transaction operations. A workflow using `TransactGetItems` to read multiple items atomically on a single-Region table may **stop working** if moved to MRSC. You must change data modeling, keep invariants inside a single item, or use another suitable store/workflow. Never call a sequence of strong `GetItem` calls a multi-item transaction.

### 10.5. Deciding MREC vs MRSC by Specific Risks

- MREC fits when applications tolerate cross-Region lag and prioritize latency/deployment flexibility.
- MRSC fits when cross-Region strong consistency on the **base table** is required, infrastructure prerequisites are met, and quorum latency is acceptable.
- If use cases require LSI, TTL deletion, or transactions, **verify compatibility before choosing MRSC**.
- If strong search by status is required with only a GSI, neither mode solves it directly.

## 11. DAX: Eventual Caches Do Not Turn Strong via a Flag

**DynamoDB Accelerator (DAX)** caches DynamoDB read paths using an **item cache** and a **query cache**.

- Eventual `GetItem`/`BatchGetItem` can be served from the item cache.
- Eventual `Query`/`Scan` can be served from the query cache.
- Strongly consistent requests are **passed through to DynamoDB** by DAX, never served from cache, and **strong responses are not cached**.
- `TransactGetItems` passes through similarly.
- The query cache is not automatically invalidated on individual item writes/updates, so entries can remain stale until TTL/eviction.

### 11.1. Example of Stale Query Cache Results After a Write

```text
t0: DAX Query(status=PAID) => caches a list.
t1: DynamoDB Orders receives a new PAID order.
t2: DAX Query(status=PAID) => may return the old list from query cache.
t3: Cache TTL expires or entry is evicted.
t4: DAX Query => re-reads source and refreshes cache.
```

When querying a GSI, observed delay can combine **GSI propagation lag** plus cache TTL. DAX can also cache "not found" results (**negative caching**) per policy; therefore a cache hit/miss cannot prove a prior write failed.

### 11.2. A Strong Read Through DAX Is Still a DynamoDB Read

DAX cannot synthesize strong reads from its cache. When an application requests a strong `GetItem`, DAX passes it through to DynamoDB. A subsequent eventual call **may still** hit stale cache entries per DAX semantics.

If an endpoint rarely reads strongly or mostly performs strong reads, consider routing **directly to DynamoDB** instead of via DAX to avoid extra network hops and DAX cost. For GSIs, DAX cannot bypass the server restriction against strong `Query`. For MREC, DAX cannot guarantee cross-Region read-your-writes.

## 12. `BatchGetItem`: Per-Table Strong Reads Without Atomic Snapshots

`BatchGetItem` reads multiple items by **primary keys** across one or more tables. `ConsistentRead` sits inside `KeysAndAttributes` **per table**, not as a transaction-wide consistency flag.

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;

final class BatchStrongRead {
    static BatchGetItemResponse readTwo(
        DynamoDbClient dynamo,
        String tableName,
        String tenantId
    ) {
        List<Map<String, AttributeValue>> keys = List.of(
            Map.of(
                "tenantId", AttributeValue.fromS(tenantId),
                "orderId", AttributeValue.fromS("O-101")
            ),
            Map.of(
                "tenantId", AttributeValue.fromS(tenantId),
                "orderId", AttributeValue.fromS("O-102")
            )
        );

        KeysAndAttributes requested = KeysAndAttributes.builder()
            .keys(keys)
            .consistentRead(true)
            .build();

        return dynamo.batchGetItem(
            BatchGetItemRequest.builder()
                .requestItems(Map.of(tableName, requested))
                .build()
        );
    }
}
```

The command has key-count and response-size limits; the server may return **`UnprocessedKeys`** due to response size, throttling, or capacity. Production code must retry **only unprocessed keys** with backoff, jitter, deadlines, and budgets; never treat missing keys in a partial batch response as "item does not exist".

### 12.1. Per-Item Strong Does Not Mean Whole-Batch Transaction

Suppose a transaction commits items A and B together. A `BatchGetItem` may read A before commit and B after commit, observing states from two different points in time even when each Get uses valid consistency. Under the isolation model, `BatchGetItem` as a unit **does not** have serializable isolation with transactions.

If multiple items must be read as an atomic group, use `TransactGetItems` on supported deployments. Enabling strong reads per Get does not solve atomicity.

### 12.2. Ordering and Missing vs Unprocessed Keys

`BatchGetItem` does not guarantee returned items match request key order. Absent items simply omit entries from results. Applications must:
- Map returned items back by primary key.
- Distinguish **not found** from **unread `UnprocessedKeys`**.
- Never report "complete" while unprocessed keys remain.
- Authorize tenant context before building keys; never let users request keys outside their permissions.

## 13. `TransactGetItems`: Atomic Multi-Item Reads

DynamoDB provides `TransactGetItems` to group multiple Get actions across tables in **the same AWS account and Region** on deployments supporting transaction APIs. This API provides an atomic/serializable contract relative to relevant transactional operations, subject to action count, total byte size, and capacity limits.

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.Get;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItem;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItemsRequest;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItemsResponse;

final class TransactionalOrderReader {
    static TransactGetItemsResponse readAtomically(
        DynamoDbClient dynamo,
        String tableName,
        String tenantId
    ) {
        TransactGetItem first = TransactGetItem.builder()
            .get(Get.builder()
                .tableName(tableName)
                .key(Map.of(
                    "tenantId", AttributeValue.fromS(tenantId),
                    "orderId", AttributeValue.fromS("O-101")
                ))
                .build())
            .build();

        TransactGetItem second = TransactGetItem.builder()
            .get(Get.builder()
                .tableName(tableName)
                .key(Map.of(
                    "tenantId", AttributeValue.fromS(tenantId),
                    "orderId", AttributeValue.fromS("O-102")
                ))
                .build())
            .build();

        return dynamo.transactGetItems(
            TransactGetItemsRequest.builder()
                .transactItems(List.of(first, second))
                .build()
        );
    }
}
```

There is no `IndexName` on a `Get` action to query a GSI. `TransactGetItems` reads **table items by primary key**, not a "strong GSI scan". On **MRSC global tables**, DynamoDB transaction operations are not supported.

### 13.1. Isolation Level Depends on How Operations Combine

| Compared Against a Transaction | Isolation per DynamoDB Contract |
| --- | --- |
| Transactional operation vs individual `GetItem` | Serializable |
| `TransactGetItems` vs `TransactWriteItems` | Serializable |
| `Query` / `Scan` vs transaction | Read-committed, not an atomic query-wide snapshot |
| `BatchGetItem` as a batch vs transaction | Read-committed across batch |
| `BatchWriteItem` as a batch vs transaction | Not an atomic transactional unit |

On conflicts with write transactions, `TransactGetItems` can throw `TransactionCanceledException`. Never return `items=[]` on transaction cancellation; classify conflicts, insufficient capacity, and validation errors separately.

### 13.2. Additional Limits and Costs

In the current AWS model, `TransactGetItems` supports **up to 100 Get actions** and a **4 MB total data limit** per transaction. Transactional reads consume more read capacity than non-transactional reads (e.g., 2 RCUs per item up to 4 KB in the standard model). Never use transactions to export millions of records; pick appropriate partitions, read models, or snapshot workflows.

If a business invariant spans too many items or Regions, revisit data grouping instead of trying to scale transaction size infinitely.

## 14. Strong `Scan` Does Not Provide a Table-Wide Snapshot

`Scan` can read part or all of a table/index. On a **base table** (and LSI where applicable) you can set `ConsistentRead=true`, yet DynamoDB **does not provide snapshot isolation for `Scan`** just because strong consistency is enabled.

Example:

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.ScanRequest;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;

final class StrongScanExample {
    static ScanResponse scanOnePage(
        DynamoDbClient dynamo,
        String tableName
    ) {
        return dynamo.scan(ScanRequest.builder()
            .tableName(tableName)
            .consistentRead(true)
            .limit(100)
            .build());
    }
}
```

If scanning millions of items takes minutes, writers can update items **after** the scan passes them and **before** it reaches others. Combining all pages does not represent a single point in time.

### 14.1. Never Use a Strong Scan to Replace a Missing Index

An API needing "all current PAID orders" could scan the table and filter `status=PAID`, yet reading millions of items causes high cost, throttling, and latency. `FilterExpression` runs **after items are read during the scan**; it does not turn a full Scan into an index-grade status Query.

Choosing the right partition key/LSI/read model is the primary decision. If a snapshot export is truly required, use dedicated snapshot/backup/export mechanisms rather than treating a multi-page strong Scan as an atomic point-in-time capture.

### 14.2. When Can Scan Make Sense?

- Budgeted, concurrency-limited migrations or admin batches.
- Scheduled reconciliations with explicit capacity and retry budgets.
- Small, rarely queried datasets that are load-tested.
- Checkpointed/idempotent jobs aware that underlying data may change.

Never return "0 rows" after a timeout as proof a table is empty.

## 15. Pagination: `LastEvaluatedKey` Is Not a Snapshot ID

`Query` and `Scan` paginate according to DynamoDB's per-request data limit (typically up to **1 MB**). If a continuation point remains, the response includes `LastEvaluatedKey`; the next request supplies it as `ExclusiveStartKey`.

```java
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

final class OrderPageReader {
    static QueryResponse readNext(
        DynamoDbClient dynamo,
        String tableName,
        String tenantId,
        Map<String, AttributeValue> previousKey
    ) {
        QueryRequest.Builder query = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression("tenantId = :tenant")
            .expressionAttributeValues(Map.of(
                ":tenant", AttributeValue.fromS(tenantId)
            ))
            .consistentRead(true)
            .limit(50);

        if (previousKey != null && !previousKey.isEmpty()) {
            query.exclusiveStartKey(previousKey);
        }

        return dynamo.query(query.build());
    }
}
```

After one read:

```java
QueryResponse page = OrderPageReader.readNext(
    dynamo, tableName, tenantId, previousKey
);

for (Map<String, AttributeValue> item : page.items()) {
    process(item);
}

Map<String, AttributeValue> nextKey =
    page.hasLastEvaluatedKey()
        ? page.lastEvaluatedKey()
        : Map.of();
```

`process` is an illustrative handler without implicit idempotency side effects. In real APIs, tokens must be protected and bound to **tenant, query/filter, table/index, sort order, consistency, cursor version, and expiry**; encrypt tokens carrying sensitive info beyond integrity signing.

### 15.1. A Page Returning Zero Items Can Still Have More Data

With `FilterExpression`, DynamoDB can read up to the page boundary and return **0 matching items** while still returning `LastEvaluatedKey`. Therefore:

```text
items.isEmpty()     DOES NOT prove traversal ended.
items.size() < 50   DOES NOT prove traversal ended.
Non-empty LastEvaluatedKey
                    only marks a continuation point,
                    not a promise of matches on later pages.
```

Only when `LastEvaluatedKey` is **absent** can you conclude the current query traversal finished. A client may pass multiple empty pages; the service must set deadlines/max-pages to avoid infinite loops on errors or reused tokens.

### 15.2. Strong Per Page Is Not a Strong Snapshot Across Pages

```text
t0: Page 1 from table, ConsistentRead=true
t1: Writer updates several items
t2: Page 2 from table, ConsistentRead=true
```

Two pages can reflect two different points in time. `LastEvaluatedKey` is a continuation key, not a "table-wide data version". Never treat it as proof a financial report reflects one exact timestamp.

### 15.3. Auto Paginators Can Trigger Unexpected Load

AWS SDK for Java 2.x offers paginators for `Query`/`Scan`. If code iterates **all pages** into a list when the UI only needs 20 items, the application creates excessive reads and heap pressure. Paginators do not cap total data by business intent, do not add strong consistency to GSIs, and do not provide snapshots.

Enforce limits on pages/rows/bytes, timeouts, retry budgets, RCUs, and backpressure.

## 16. Cost: Strong Reads Usually Consume More Read Capacity Than Eventual Reads

DynamoDB bills read capacity based on read item sizes and consistency mode. For an item up to **4 KB**, in the standard RCU consumption model:

| Read Type | Equivalent RCU |
| --- | ---: |
| Eventually consistent | 0.5 RCU |
| Strongly consistent | 1 RCU |
| Transactional | 2 RCU |

These numbers are **illustrative per item up to 4 KB**; actual billing involves size rounding, table/index capacity provisioning, and billing modes. Never compare raw `GetItem` vs `Query` solely by final post-filter item count.

### 16.1. Projecting Fewer Fields Does Not Automatically Reduce Table RCUs

`ProjectionExpression` reduces attributes returned over the network, yet RCUs are charged by **the data DynamoDB reads**, not merely returned JSON bytes. GSIs maintain separate entries, so index projections can reduce index entry sizes and costs; on LSIs, unprojected attributes can trigger extra base-table reads.

For instance, projecting only `status` from a 20 KB item does not shrink strong-read cost down to a 1 KB item. To optimize, review data models, item sizes, GSI projections, and actual `ConsumedCapacity`.

### 16.2. Strong Reads Are Not Always Right for All Traffic

Strong reads make sense when:
- Displaying details immediately after payment confirmation.
- Reading state as input to a sensitive decision backed by conditional writes to guard against races.
- Reading a receipt/version by primary key.

Eventual reads make sense when:
- GSI lists, feeds, recommendations, and dashboards allow contractually bounded lag.
- Caching rebuildable content.
- Asynchronous projections with watermarks and refresh mechanisms.

Never cut RCUs by silently returning eventual reads on an endpoint promising strong consistency, and do not inflate costs where instant freshness is unnecessary.

### 16.3. Operational Metrics

Monitor by table/index/Region and read-path type:

| Signal | Question |
| --- | --- |
| `ConsumedReadCapacityUnits` | How much load/cost do strong reads add? |
| `SuccessfulRequestLatency` | What is AWS latency per operation? |
| `ReadThrottleEvents` and throttles | Are capacity limits or hotspots rejecting reads? |
| Java API `p50/p95/p99` | What end-to-end latency do customers experience? |
| Retry/backoff rate | Is there a retry storm when a GSI/table runs hot? |
| GSI canary lag | How long until a new write appears in the index? |
| `ReplicationLatency` on MREC | How far behind are cross-Region replicas? |
| `TransactionConflict` | Are read/write transactions colliding heavily? |
| `LastEvaluatedKey`/page count | Are endpoints reading too many pages or hitting filter underfill? |
| Missing vs errors | Are absences confused with timeouts/ACLs/throttling? |

Avoid putting raw primary keys, tokens, tenant IDs, or operation IDs into metric labels due to cardinality and leak risks. When investigating a specific order, use secured logs and correlation IDs with retention policies.

## 17. AWS SDK Enhanced Client: Abstractions Do Not Bypass Server Limits

AWS SDK for Java 2.x offers **DynamoDB Enhanced Client** to map POJOs to table schemas. It still sends requests to DynamoDB subject to the consistency contract of the target resource.

```java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.Key;

final class EnhancedOrderLookup {
    static <T> T strongGet(
        DynamoDbTable<T> table,
        String tenantId,
        String orderId
    ) {
        return table.getItem(request -> request
            .key(Key.builder()
                .partitionValue(tenantId)
                .sortValue(orderId)
                .build())
            .consistentRead(true)
        );
    }
}
```

This assumes `DynamoDbTable<T>` has a properly defined schema and compatible SDK release. If using `DynamoDbIndex<T>` to `Query` a GSI, the Java API may expose a consistency option, **yet GSIs do not support strongly consistent reads**: the abstraction does not lift DynamoDB's restriction.

### 17.1. Same DTO Does Not Imply Same Guarantee

An `OrderView` may come from:
- Strong base-table `GetItem`.
- Eventual GSI `Query`.
- Eventual DAX query cache.
- Strong read in an MREC Region that has not yet received a write from another Region.
- Strong read on an MRSC replica under the mode's cross-Region contract.
- A MongoDB/Neo4j read model synced via Streams.

Sharing a Java class name **does not** prove all paths return equal freshness. Adapters should express provenance and guarantees in their contracts and test every read path.

### 17.2. Region and IAM Configuration Are Part of the Contract

`DynamoDbClient` is configured with a Region/endpoint; switching Regions to another MREC replica can change the business read guarantee even though `.consistentRead(true)` stays unchanged in code. IAM must scope table/index access, key scopes, and calls per principal. Never treat `ConsistentRead` as an authorization mechanism.

In multi-tenant APIs, obtain `tenantId` from the security context; never accept client-modified keys or cursors to read across tenants.

## 18. Selection Table by Business Workflow

| Problem | Recommended Read Path | Limits to Document |
| --- | --- | --- |
| Re-read an order just written | Strong base-table `GetItem` by primary key | Same Region in MREC, or MRSC strong per mode |
| List PAID orders by status | Eventual GSI | May miss new items temporarily; immediate completeness not guaranteed |
| Read two records together as a transactional state | `TransactGetItems` if deployment supports | No GSI, no MRSC, limits/cost apply |
| List a tenant's orders by createdAt | Table key pattern or strong LSI | LSI required at table creation; no LSI on MRSC |
| Search across arbitrary fields | Specialized GSI/read model | Eventual index; instant membership not promised |
| Product card cache | Eventual DAX/Redis | Separate TTL and invalidation; can be stale |
| Sync projections | DynamoDB Streams | Consumer lag, retries, watermarks, idempotency |
| Multi-page data export | Checkpointed Query/Scan | Strong per page is not a snapshot |
| Read cross-Region after write | MRSC strong table read or route to MREC write Region | Must know mode, RPO/RTO, and Region routing |
| Payment idempotency receipt | Base table key + conditional writes/transactions as supported | Never decide unrecorded status from GSI membership |

### 18.1. UI Can Support Read-Your-Writes While Lists Stay Eventual

A practical pattern:

1. `UpdateItem` or `TransactWriteItems` returns success with `orderId`/`version`.
2. The detail view uses strong base-table `GetItem` to verify.
3. The eventual GSI list view displays results that may lag; the recently modified item is shown as **pending index visibility** if helpful to UX.
4. Once the GSI converges, the UI reconciles by primary key/version without duplicating items.
5. Operations mutating money/inventory re-verify state on the **base table/conditional write**, never trusting GSI membership alone.

If a product mandates immediate completeness in status lists, redesign the read model or API contract rather than endlessly retrying the GSI.

### 18.2. One Strong Get Does Not Fix Stale External Layers

A strong `GetItem` **does not protect**:
- Multi-item atomicity.
- GSI membership and ordering.
- Data inside DAX caches.
- MongoDB/Neo4j projections lagging behind Streams.
- MREC replication to another Region.
- Write races occurring after the read response.

Guarantees must be designed into the **write path, data model, and system architecture** before choosing read modes.

## 19. Error Handling: Unconverged Data Differs from Failed Requests

A DynamoDB request can:

1. **Succeed and return an item**.
2. **Succeed and return no item**.
3. **Succeed while GSI results have not converged**, missing a just-written item.
4. **Fail due to invalid request**, such as `ConsistentRead=true` on a GSI.
5. **Fail due to throttling/capacity**, IAM, or network error.
6. **Time out after a write executed server-side**, causing an **unknown write outcome**.

Never collapse all of these into `Optional.empty()` or assume "write failed" just because a `Query` missed the item.

### 19.1. Classification Matrix

| Signal | Valid Conclusion | Handling |
| --- | --- | --- |
| Strong table `GetItem` returns empty cleanly | Item absent at key at valid read time | Not-found per permissions; verify key/Region |
| Eventual `Query GSI` misses newly written item | GSI may not have caught up yet | Do not assume write failed; read base by key if known |
| `ValidationException` on strong GSI | Invalid request contract | Fix read path/design; do not retry unchanged |
| `AccessDeniedException` or IAM failure | Principal lacks permission | Fix least-privilege IAM; never fall back to admin |
| Throttling/provisioned throughput exception | Capacity or hot partition issue | Bounded SDK retries with backoff; inspect capacity and hot keys |
| `TransactionCanceledException` | Transaction failed conditions | Classify conflict/capacity/validation; do not fake empty |
| `ResourceNotFoundException` | Target table/index/Region missing or invalid | Check deployment/Region; do not turn into item not-found |
| Network timeout on read | No trustworthy response | Retry within deadline; do not assert item absent |
| Network timeout on write | May or may not have committed | Operation ID/idempotency, reconcile at source |
| `LastEvaluatedKey` remains after empty page | Query not finished per pagination contract | Continue within budget or return cursor |

### 19.2. Adapter Example That Does Not Swallow Infrastructure Errors

```java
import java.util.Optional;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ProvisionedThroughputExceededException;
import software.amazon.awssdk.services.dynamodb.model.ResourceNotFoundException;
import software.amazon.awssdk.services.dynamodb.model.DynamoDbException;

final class OrderStatusService {
    private final DynamoDbClient dynamo;
    private final String tableName;

    OrderStatusService(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    Optional<String> latestStatus(
        String tenantId,
        String orderId
    ) {
        GetItemRequest request = GetItemRequest.builder()
            .tableName(tableName)
            .key(java.util.Map.of(
                "tenantId", AttributeValue.fromS(tenantId),
                "orderId", AttributeValue.fromS(orderId)
            ))
            .consistentRead(true)
            .projectionExpression("#s")
            .expressionAttributeNames(
                java.util.Map.of("#s", "status"))
            .build();

        try {
            GetItemResponse response = dynamo.getItem(request);

            if (response.item().isEmpty()) {
                return Optional.empty(); // Read succeeded, item absent.
            }

            AttributeValue value = response.item().get("status");
            if (value == null || value.s() == null) {
                throw new IllegalStateException(
                    "Order status missing or wrong schema");
            }
            return Optional.of(value.s());

        } catch (ProvisionedThroughputExceededException ex) {
            // Let service boundary classify throttling.
            throw ex;
        } catch (ResourceNotFoundException ex) {
            // Deployment/table configuration problem, not item absence.
            throw ex;
        } catch (DynamoDbException ex) {
            // Never turn transport/server failure into not-found.
            throw ex;
        }
    }
}
```

The `catch` blocks illustrate **not hiding exceptions**; production can map exceptions to structured application errors with clear causes while letting the SDK handle configured retries/budgets. Catching and rethrowing as-is is optional, though it marks semantic boundaries clearly.

Ensure `tenantId` comes from the authenticated principal, never trusting arbitrary user-submitted values.

### 19.3. Write Timeouts Mean Unknown Outcome

```text
t0: Client sends UpdateItem status=PAID.
t1: DynamoDB commits update.
t2: Response lost over network.
t3: Client times out.
t4: Caller retries payment operation with a new operationId.
```

If the write increments counters or triggers payment side effects, retrying can duplicate effects. Use idempotency keys/receipts, conditional writes, or `TransactWriteItems` with client request tokens within API limits. **GSI absence at t3 does not prove the write at t1 never happened.**

## 20. Security, Scale, and Data Contracts

### 20.1. IAM Does Not Replace Consistency, and Consistency Does Not Replace IAM

DynamoDB IAM authorizes tables/indexes/actions and can apply conditions restricting keys/attributes as designed. However:
- IAM permitting `Query` on a GSI does not make the GSI strongly consistent.
- Strong `GetItem` does not allow users to read arbitrary tenants.
- A cursor containing `LastEvaluatedKey` is not an unbounded pass into other tenants.
- A broad table-reading role should not back public APIs when tighter scoping is possible.

For multi-tenancy, place `tenantId` in the partition key or designed key schema, verify identity, validate query parameters, and redact PII from logs.

### 20.2. Unbounded Retries Waiting for GSI Convergence

Some applications poll `Query GSI` until an item appears. If you take this route:
- Enforce a **deadline**, exponential backoff, jitter, and concurrency cap.
- On deadline expiration, return **PENDING_INDEX_PROPAGATION** or an equivalent business status—never pretend "the write rolled back".
- Do not promise a fixed convergence time without dedicated SLAs and measurements.
- Prefer **strong GetItem** when the primary key is known and the goal is verifying a single item.
- Avoid polling GSIs in ways that hold HTTP connections open long or create retry storms.

If search results must be immediately up to date, polling does not substitute for a proper read-model design.

### 20.3. Hot Partitions and Capacity

A key like `statusPk = TENANT#SHOP-A#STATUS#PAID` can create a hot key for a huge tenant. An eventual index does not imply cheap or unlimited throughput. Consider time-based sharding/bucketing or segmented keys, noting that queries must merge partitions and **still do not gain strong GSI support**.

Avoid a global GSI partition key of `status` alone in large systems with few statuses unless hotspots and SLAs are explicitly evaluated. Primary read paths should follow access patterns, not merely convenient Query syntax.

### 20.4. External Read Models Have Their Own Lag

An application can stream DynamoDB Streams changes into Redis, MongoDB, Cassandra, or Neo4j. Each store has its own consistency behavior:
- Redis caches have TTLs, evictions, and invalidation races.
- MongoDB read preference/concern determines what replica reads observe.
- Cassandra applies per-read/write consistency levels and partition semantics.
- Neo4j projections update only after the consumer applies the event.
- Global tables MREC has cross-Region replication lag.

Strongly reading DynamoDB **has no automatic effect across those external stores**. To verify whether a projection has caught up to source version N, track **watermarks/sequences** rather than just comparing record counts.

## 21. Designing a Testable Read Contract

Instead of one generic `findOrders(...)` method obscuring consistency, design ports expressing guarantee levels.

```java
import java.util.List;
import java.util.Optional;

record OrderKey(String tenantId, String orderId) {}
record OrderView(
    String orderId, String status, long version
) {}

interface OrderReadPort {
    // Base table, known key, strong if deployment supports.
    Optional<OrderView> stronglyReadOne(OrderKey key);

    // GSI, permitted to lag; not suitable for instant membership.
    List<OrderView> listByStatusEventually(
        String authenticatedTenantId,
        String status,
        int limit
    );
}
```

In real implementations, `listByStatusEventually` should return a response with `nextCursor` and appropriate staleness metadata instead of a bare `List` when multi-page results occur.

### 21.1. Each Read Path Needs a Capability Matrix

| Read Path | Target | Operation | Guarantee | When Unmet |
| --- | --- | --- | --- | --- |
| Order details | Base table | Strong `GetItem` | Latest committed within table/Region mode | Real error, never fallback to GSI |
| PAID list | GSI | Eventual `Query` | May not reflect recent writes | Support refresh/pending index visibility |
| List by createdAt | LSI (if present) | Strong `Query` | Strong within table partition | Change schema/read model if MRSC/no LSI |
| Read two receipt/order items | Base table | `TransactGetItems` if supported | Transactional atomicity | Unsupported on MRSC, redesign |
| Global status | MRSC base table | Strong read | Cross-Region strong per mode | Check quorum/availability, never silently downgrade |
| Catalog cache | DAX/Redis | Eventual | Bounded staleness per cache policy | Fallback to source within deadline |
| Graph projection | Neo4j from Streams | Eventual | Up to consumer watermark | Never decide unsynced invariants from it |

### 21.2. Attaching Versions to Read Models

An `Orders` item should carry a conditionally incremented `version`. When a GSI or projection returns a view older than `minVersion` known to the client after a write, the application can:
- Re-read the **base table** strongly by primary key.
- Display `PENDING_SYNC`.
- Reject an action requiring the newer version if verification fails.

Never let projections increment versions by arrival order when events can arrive late or duplicate; always carry the source's version and enforce idempotency.

### 21.3. Never Advertise a Strong Contract That the Adapter Cannot Fulfill

A port named `findLatestPaidOrders` backed only by `Query GSI` **breaks its promise**. Rename/document the contract as "eventual search", or design a strong read-model table queryable directly. Misleading API names become business bugs when callers assume completeness and act wrongly.

## 22. Test Matrix: Strong, Eventual, Transactions, and Regions

Use an authorized AWS integration environment or a compatible emulator for supported checks. **An emulator simulating APIs does not prove replication lag, MRSC quorums, DAX behavior, or real AWS capacity.** Separate local contract tests from cloud integration tests.

| ID | Test Case | What to Verify |
| --- | --- | --- |
| D01 | Table eventual `GetItem` post-write | May see new data; no default strong guarantee assumed |
| D02 | Table `GetItem` with `ConsistentRead=true` | Sees committed write per Region/table contract |
| D03 | Table `Query` with strong flag | Valid request, accurate pagination |
| D04 | LSI `Query` with strong flag | Valid when LSI exists and mode supports it |
| D05 | GSI `Query` with `ConsistentRead=false` | Valid request, eventual result |
| D06 | GSI `Query` with `ConsistentRead=true` | Validation error; no silent downgrade |
| D07 | Write item then immediately query GSI | Design does not assume instant GSI convergence |
| D08 | Strong re-read of GSI-returned items | Fields are fresh, yet set completeness is not guaranteed |
| D09 | GSI key changes PENDING → PAID | Lag can affect both old/new sets; missing is not write failure |
| D10 | Strong table `Scan` under concurrent writes | Pages are not treated as a snapshot |
| D11 | GSI `Scan` with strong flag | Request rejected per support matrix |
| D12 | `BatchGetItem` with `ConsistentRead=true` | Per-key strong; not an atomic multi-item snapshot |
| D13 | `BatchGetItem` with `UnprocessedKeys` | Retries only unprocessed subset with backoff |
| D14 | `BatchGetItem` returns items out of request order | Maps back accurately by primary key |
| D15 | `TransactGetItems` reads related items | Serializable per transaction contract |
| D16 | `TransactGetItems` conflicts with writer | Exception classified, not reported as not-found |
| D17 | Transactional read on MRSC | Disallowed APIs are not used under MRSC |
| D18 | LSI in MRSC configuration | Design rejected prior to deployment |
| D19 | TTL deletion in MRSC | DynamoDB TTL feature is not expected to run |
| D20 | MREC write Region A, immediate strong read Region B | Does not claim latest prior to replication |
| D21 | MRSC strong base-table read from another replica | Verified under supported mode, Region, and deployment |
| D22 | MRSC GSI Query after cross-Region write | Remains eventual, not promoted by MRSC base-table mode |
| D23 | MREC transaction read in another Region | Does not assume cross-Region atomic replication |
| D24 | DAX eventual `GetItem` after direct DynamoDB update | May return stale cache |
| D25 | DAX strong `GetItem` | Passes through to DynamoDB, does not cache strong response |
| D26 | DAX query cache after a write | Query cache may retain stale list |
| D27 | DynamoDB Streams consumer lag | Consumer processes post-propagation; no synchronous promise |
| D28 | Query page returns 0 items, `LastEvaluatedKey` present | API does not exit early |
| D29 | Reading multiple Query pages under concurrent writes | Per-page strong is not mistaken for snapshot |
| D30 | Client modifies cursor/tenant in `ExclusiveStartKey` token | HMAC/binding rejects it |
| D31 | Throttling on table or GSI | Bounded retry; strong endpoint does not degrade silently to eventual |
| D32 | IAM denies target table/index | Distinguished from item absence |
| D33 | Read timeout | Not converted into an empty list |
| D34 | Write timeout while GSI lacks item | Does not conclude write failed or retry side effects |
| D35 | `ProjectionExpression` with few fields | Does not assume RCUs scale down with returned JSON bytes |
| D36 | Same DTO from table/GSI/cache | Adapter exposes origin and guarantees clearly |
| D37 | Tenant A sends Tenant B's key | Cross-tenant read blocked |
| D38 | Global failover/Region routing change | Does not unintentionally alter read consistency contract |

### 22.1. A Read-After-Write Test Scenario

Create an item with a unique primary key and explicit `version`:

```text
1. PutItem(tenant=SHOP-A, order=TEST-101, version=1, status=PENDING)
2. GetItem(table, consistentRead=true) => version=1
3. UpdateItem same key => version=2, status=PAID
4. GetItem(table, consistentRead=true) => version=2, status=PAID
5. Query GSI StatusByTenant => do not use timing to assert version=2 immediately
6. Once GSI converges, verify membership and projected attributes
```

Steps (1)–(4) verify strong base-table behavior. Steps (5)–(6) verify **code tolerates GSI lag** rather than forcing an eventual service to be instant for the test to pass. To measure propagation delay, run repeated canaries with separate deadlines/metrics; avoid flaky assertions like "GSI must lag exactly N milliseconds".

### 22.2. Testing Non-Snapshot `Scan` with Concurrent Writers

A thorough test needs:
- A dataset larger than one page.
- A coordinated writer modifying items between read calls.
- `Scan` with `ConsistentRead=true` and `LastEvaluatedKey`.
- Assertions confirming the application **does not** advertise results as a single snapshot.
- If the product requires snapshots, test the dedicated mechanism rather than expecting `Scan` to provide an unpromised snapshot.

### 22.3. Local Tests Differ from Cloud Behavior

DynamoDB Local helps verify request builders, key schemas, conditional writes, and basic API errors, yet cannot reliably emulate **MRSC, MREC propagation, real GSI lag, DAX, production throttling, and cross-Region latency**. Distributed guarantees must be tested in an environment supporting those features; never claim multi-Region correctness solely because mocks or DynamoDB Local passed.

## 23. Hands-on Exercise: Multi-Region Java E-Commerce App

An order system has:
- `Orders` base table keyed by `(tenantId, orderId)`.
- LSI `CreatedAtByTenant` when using a compatible single-Region/MREC schema.
- GSI `StatusByTenant` for PAID lists.
- DynamoDB Streams updating a Redis cache and Neo4j graph projection.
- One customer group in Region A, another in Region B.
- DAX for catalog screens insensitive to slight staleness.
- A payment confirmation API requiring double-charge prevention and read-your-writes.

**Tasks:**

1. Draw a diagram showing base table, LSI, GSI, Streams, DAX, and replicas across two/multi Regions.
2. Fill out the `ConsistentRead` support matrix for `GetItem`, base `Query`, LSI `Query`, GSI `Query`, `Scan`, Streams, DAX, and global tables.
3. Implement AWS SDK for Java 2.x strong `GetItem` by primary key, separating not-found from exceptions.
4. Implement strong LSI `Query` by timestamp and eventual GSI `Query` by status.
5. Send `ConsistentRead=true` to a GSI in a test environment; explain why the resulting error must not be retried unchanged.
6. After `UpdateItem status=PAID` succeeds, explain why the GSI might miss the item and why strongly re-reading GSI keys is insufficient.
7. Design a UI showing the just-modified item while the GSI list may still lag.
8. Implement strong `BatchGetItem` for multiple keys; handle `UnprocessedKeys` and response ordering.
9. Implement `TransactGetItems` to atomically read two items; explain transaction limits under MRSC.
10. Build a comparison table for MREC vs MRSC, covering LSI, GSI, TTL, transactions, and cross-Region reads.
11. Under MREC, illustrate write A / strong read B staleness; describe routing or mode-change solutions.
12. Under MRSC, explain why GSIs remain eventual and why a witness does not serve `GetItem`.
13. With DAX, demonstrate query cache staleness after direct DynamoDB writes and verify strong requests bypass cache.
14. Use paginated `Query` with `LastEvaluatedKey`, testing an empty page that still carries a cursor.
15. Propose metrics for RCU/latency, throttling, replication lag, GSI propagation, and transaction conflicts.
16. Write at least 12 integration tests covering validation errors, lag, multi-item snapshots, multi-Region modes, cursors, and timeouts.
17. Propose how `version`/watermarks determine whether Redis/Neo4j projections have caught up to the source.
18. If a payment request times out after writing, explain why GSI absence must never justify retrying the payment.

**Passing criteria:** the system never applies `ConsistentRead=true` as a blanket flag. Each API explicitly specifies its **read resource**, **Region/mode**, **consistency contract**, **cost**, **error handling**, and **tests**. Item freshness is never conflated with result-set completeness.

## 24. Pre-Release Checklist for DynamoDB Read Paths

1. **Identify resource type:** base table, LSI, GSI, Streams, DAX, or which replica?
2. **Identify requirement:** eventual, per-item strong, transactional snapshot, or cross-Region?
3. **Never strong-read GSIs:** `ConsistentRead=true` on a GSI is unsupported.
4. **Never strong-read Streams:** Streams is an eventual change feed, not a strong read path.
5. **Enable table/LSI strong reads deliberately:** set the flag only on supported operations.
6. **Valid LSI usage:** designed at table creation; never used under MRSC.
7. **Explicit global table mode:** MREC vs MRSC, never guess from the word "global".
8. **MREC local strong is insufficient cross-Region:** write Region A, read Region B can lag.
9. **MRSC has other limits:** no LSI, TTL, or DynamoDB transaction APIs; GSIs remain eventual.
10. **Accurate DAX expectations:** eventual cache with TTL; strong/transactional calls pass through uncached.
11. **Do not confuse multi-item consistency:** per-item strong `BatchGetItem` differs from `TransactGetItems`.
12. **Do not confuse strong Scan with snapshot:** pages can span multiple points in time.
13. **Correct Query/Scan pagination:** `LastEvaluatedKey` differs from row count or page number.
14. **Do not claim GSI completeness post-write:** re-reading the base table only verifies already-known keys.
15. **Conditional writes guard races:** strong reads do not replace version checks/`ConditionExpression`.
16. **Capacity measured:** RCUs, p95/p99, throttling, index lag, and retry rates.
17. **Separate not-found from errors:** timeouts, permissions, validation, and unprocessed keys are distinct states.
18. **Safe retries:** write timeouts have unknown outcomes; idempotency/receipts mandatory for side effects.
19. **Proper tenant/IAM enforcement:** never allow tampered cursors/keys to cross scopes.
20. **Caches/projections carry watermarks:** never assume Redis/Neo4j converged immediately after DynamoDB writes.
21. **Environment-appropriate tests:** DynamoDB Local does not prove MRSC/MREC/DAX production behavior.
22. **Document read contracts in adapters:** callers know when strong is guaranteed vs eventual only.
23. **Schema evolution plan:** if strong queries are needed where a GSI falls short, redesign tables/lookup items.
24. **Failure playbooks:** Region failover, GSI lag, transaction conflicts, throttling, and deadline exhaustion.

### 24.1. Official References

Cross-check AWS sources for your exact SDK version, Region, and table mode:

- [DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html): tables, LSIs, GSIs, Streams, strong and eventual reads.
- [Global tables: How they work](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/V2globaltables_HowItWorks.html): MREC, MRSC, feature restrictions, and cross-Region semantics.
- [DynamoDB transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html): `TransactGetItems`, isolation, conflicts, and capacity.
- [DAX consistency models](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.consistency.html): item/query caches, pass-through strong reads, and stale cache.
- [Query pagination](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html): `LastEvaluatedKey`, `ExclusiveStartKey`, empty pages.
- [Scanning tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Scan.html): `Scan`, pagination, and cost.
- [Secondary indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/SecondaryIndexes.html): LSI vs GSI, key schemas, and propagation.
- [AWS SDK for Java 2.x DynamoDB examples](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/examples-dynamodb.html): request builders, Enhanced Client, and error handling.

AWS documentation evolves over time; do not cite an older blog post stating **global tables only have MREC** to conclude MRSC does not exist, nor borrow Redis/Cassandra consistency rules for DynamoDB. Always check the actual running service mode and capabilities.

**Conclusion:** In DynamoDB, `ConsistentRead` **is not a resource-independent switch**. Base tables and LSIs can support strong reads; GSIs and Streams are eventual only; DAX is an eventual cache passing strong requests through to DynamoDB; and global tables must distinguish MREC from MRSC. A single-item strong read, multi-item `TransactGetItems`, and a multi-page snapshot are **three distinct contracts**. A sound Java application chooses read paths from business invariants, tracks exact targets/indexes/Regions, bounds capacity, handles propagation lag and failures honestly, and validates behavior in an environment that actually provides those guarantees.
