# Evaluating the Cost of REQUEST_PLUS, Durability, and Transactions

## 1. Three Mechanisms Solving Three Different Questions

In a Spring Data Couchbase application, an order write succeeds, yet a SQL++ query immediately filtering by `customerId` might not see that order yet. The team enables `REQUEST_PLUS`, and results meet freshness expectations, though p99 rises. Another team raises durability to guard against lost updates during node failures. Meanwhile, the checkout flow needs to update both order and inventory together, so it uses a transaction.

All three choices add cost, yet they cannot be conflated:

- **Query scan consistency `REQUEST_PLUS`:** the Query service requires **index** freshness aligned with queries at request start time.
- **KV write durability:** Couchbase must satisfy replication/storage acknowledgment conditions before considering the mutation successful at the requested level.
- **Multi-document transaction:** a business unit spanning multiple reads/writes executed under transactional guarantees, with conflict control and commit/rollback.

The lesson **"Evaluating the Cost of REQUEST_PLUS, Durability, and Transactions"** belongs to the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module. The module focuses on document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs to maintain performance, consistency, and operability.

After this lesson, you will be able to:

1. Explain why a key-based KV GET and a secondary-index SQL++ query can observe updates at different times.
2. Distinguish `NOT_BOUNDED`, `REQUEST_PLUS`, and mutation-token query consistency.
3. Choose SDK durability levels based on data-loss risk and cluster capabilities.
4. Understand transaction overhead: extra reads/writes, metadata, conflicts, retries, and commits.
5. Demonstrate why durability, query freshness, and transaction atomicity **do not substitute for one another**.
6. Benchmark latency, goodput, errors, index lag, and resource utilization for each choice.
7. Preserve business contracts while optimizing—never trading correctness for prettier p99 numbers.

Examples target Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, Couchbase Java SDK 3.x, and Couchbase Server supporting synchronous durability and transactions. Exact API syntax, limits, exception names, and version-specific behaviors must be verified against your active dependencies and cluster; nothing here constitutes a guarantee across all server releases.

## 2. Running Scenario: Checkout and Order History

Suppose the system uses:

~~~text
Bucket: commerce
Scope: sales
  Collection: orders
  Collection: inventory
Scope: checkout
  Collection: carts
Scope: finance
  Collection: payments
~~~

An order document:

~~~json
{
  "docType": "order",
  "tenantId": "tenant-a",
  "customerId": "u-42",
  "status": "PAID",
  "createdAtEpochMs": 1795582800000,
  "total": 150000,
  "inventoryReserved": false
}
~~~

Questions:

- "I just wrote an order. Will querying the customer's order list show it immediately?"
- "The server acknowledged the write. If the active node crashes right after, will the record survive?"
- "The order transitioned to CONFIRMED, yet decrementing inventory failed—can the system be left half-updated?"

Three questions require three distinct mechanisms. Define the **required output guarantees** before optimizing processing time.

## 3. Initial Decision Map

~~~mermaid
flowchart TD
    A["Couchbase use case"] --> B{"Read by exact document ID?"}
    B -- "Yes" --> C["KV GET: no GSI wait"]
    B -- "No, SQL++ query" --> D{"Must see recent mutations immediately?"}
    D -- "No" --> E["NOT_BOUNDED or weaker freshness policy"]
    D -- "Yes" --> F{"Have mutation token from own writes?"}
    F -- "Yes" --> G["Evaluate consistentWith(MutationState)"]
    F -- "No" --> H["Evaluate REQUEST_PLUS"]
    A --> I{"What node-failure tolerance do writes need?"}
    I --> J["Choose matching durability"]
    A --> K{"Multiple docs need atomic commit?"}
    K -- "Yes" --> L["Transaction or equivalent business pattern"]
    K -- "No" --> M["KV mutation + CAS where needed"]
~~~

This diagram is a classification guide, not an automatic algorithm for every service. A checkout flow can need **both** transactions and durability; a list API reading post-commit may still need appropriate query consistency.

## 4. Three Guarantee Dimensions: Freshness, Durability, Atomicity

| Question | Primary Mechanism | What It Does Not Guarantee |
| --- | --- | --- |
| Does SQL++ see recent data in GSI yet? | `REQUEST_PLUS` or mutation-state consistency | Does not make writes more durable |
| Does a mutation survive node failures per policy? | Durability level | Does not force instant GSI updates |
| Do multiple documents change together? | Transaction | Does not eliminate external query consistency costs |
| Is a mutation still valid against a read version? | CAS / `@Version` | Does not create a multi-document transaction |
| Does a document expire per policy? | TTL/expiry, `maxTTL` | Neither consistency nor durability |
| Is a request authorized to touch a document? | Authentication/authorization | Not solved by any of the mechanisms above |

**Principle:** performance tuning changes can shift guarantee boundaries, so benchmarks must compare options sharing the same correctness contract.

## 5. Why Can KV GET and SQL++ Return Different Results?

SDK KV operates directly by document key on the Data service. SQL++ queries filtering on fields like `customerId` normally rely on a **secondary index (GSI)** updated asynchronously from mutations.

~~~mermaid
sequenceDiagram
    participant App as Spring Service
    participant Data as Data Service
    participant Index as Index Service
    participant Query as Query Service
    App->>Data: Upsert order::O-1
    Data-->>App: Mutation acknowledged
    Data-->>Index: Index update stream (async)
    App->>Data: KV GET order::O-1
    Data-->>App: Order found
    App->>Query: SELECT WHERE customerId = u-42
    Query->>Index: Scan index
    Note over Query,Index: If index hasn't caught up, row may not appear yet
    Index-->>Query: Current indexed rows
    Query-->>App: Query result
~~~

A SQL++ query missing an order right after an upsert **does not prove the write failed**. It may simply be index update lag. When diagnosing, verify keyspace, index, query plan, and scan consistency.

### 5.1. From One Key to a Predicate

When you already know key `order::O-1`, use `repository.findById` or `collection.get` where appropriate; they do not wait on secondary indexes.

When the requirement is "orders for customer A, status PAID, newest first," the caller does not know the key list upfront: SQL++ and the Index service remain the required access path.

Never enable `REQUEST_PLUS` trying to "fix" latency of a key-based KV GET; those are two completely separate paths.

## 6. `NOT_BOUNDED`: Prioritizing Throughput When Index Lag Is Acceptable

A SQL++ query may choose not to wait for indexes to catch up to the latest mutations:

~~~java
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

var opts = QueryOptions.queryOptions()
        .scanConsistency(QueryScanConsistency.NOT_BOUNDED);
~~~

`NOT_BOUNDED` fits screens, reports, or searches where **brief visibility lag** is acceptable under the contract.

It does not mean queries return arbitrary or permanently stale data; results reflect the index's actual state at scan time. It simply means the application **does not require** Query to wait for the freshness threshold enforced by `REQUEST_PLUS`.

### 6.1. Example Use Cases

- Recently updated product catalogs where a few seconds of lag meet the SLO.
- Analytics dashboards not requiring instant reflection of every mutation.
- Browse/search queries not driving payment decisions.

Do not default to `NOT_BOUNDED` on a flow that must confirm a freshly written order if the business contract mandates read-your-writes via SQL++.

## 7. What Requirement Does `REQUEST_PLUS` Solve?

In Couchbase Java SDK 3.x, the Query API provides:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;

var options = QueryOptions.queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
~~~

The idea: the Query service waits for involved indexes to catch up to mutations existing when the request started (per server/query contract), rather than immediately scanning a potentially lagging index state.

**This is an index-scan freshness requirement.** It does not turn every SQL++ query into a multi-document transactional snapshot, nor does it automatically replicate writes to all replicas.

### 7.1. Where Does the Cost Come From?

If the Index service is slow, heavily backlogged, or absorbing heavy mutation rates, queries **wait** for indexes to catch up, increasing latency. The increase depends on lag, query plans, involved indexes/keyspaces, topology, and live load—there is no universal constant like "`REQUEST_PLUS` always adds 20 ms."

When indexes are fully caught up, `NOT_BOUNDED` and `REQUEST_PLUS` may differ very little. Under write bursts, p99 can diverge markedly.

### 7.2. Timeouts and Stale Results Are Not a Simple Binary Fallback

If freshness cannot be achieved in time, the query times out or fails. Never catch the timeout and silently retry with `NOT_BOUNDED` when the workflow needs fresh data for business decisions.

## 8. Complete SQL++ Query Using `REQUEST_PLUS`

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

public final class RecentOrdersReader {

    private final Cluster cluster;

    public RecentOrdersReader(Cluster cluster) {
        this.cluster = cluster;
    }

    public java.util.List<JsonObject> find(
            String authorizedTenantId,
            String customerId) {

        String sql = """
                SELECT META(o).id AS id,
                       o.status,
                       o.createdAtEpochMs,
                       o.total
                FROM `commerce`.`sales`.`orders` AS o
                WHERE o.tenantId = $tenant
                  AND o.customerId = $customer
                ORDER BY o.createdAtEpochMs DESC
                LIMIT 20
                """;

        return cluster.query(
                sql,
                QueryOptions.queryOptions()
                        .parameters(JsonObject.create()
                                .put("tenant", authorizedTenantId)
                                .put("customer", customerId))
                        .scanConsistency(
                                QueryScanConsistency.REQUEST_PLUS)
        ).rowsAsObject();
    }
}
~~~

`authorizedTenantId` must come from an authenticated context, not blindly from URL inputs. The query is parameterized, limits to 20 rows, and pairs with a matching index, yet **`REQUEST_PLUS` does not replace authorization or index optimization**.

### 8.1. Choose Consistency Only After Locking Requirements

If a list screen tolerates eventual consistency, enabling `REQUEST_PLUS` on every request adds unnecessary cost. If you just confirmed a status change and must immediately display it via SQL++, it is a strong candidate to evaluate.

## 9. Mutation-Token Consistency: Narrowing What Must Be Waited For

The Java SDK provides `MutationState` to bind a query to mutations the client already knows about when mutation tokens are available:

~~~java
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.kv.MutationResult;

MutationResult write = orders.upsert(
        "order::O-2026-001",
        orderJson
);

MutationState state = MutationState.from(write);

var rows = cluster.query(
        LIST_ORDERS_SQL,
        QueryOptions.queryOptions()
                .parameters(parameters)
                .consistentWith(state)
).rowsAsObject();
~~~

`orders`, `orderJson`, `LIST_ORDERS_SQL`, and `parameters` are initialized by the service. This illustrates `AT_PLUS`/mutation-state consistency in the SDK; verify token availability and exact API signatures in your version.

Key differences:

- `REQUEST_PLUS` enforces broader cluster-wide freshness as of request start per Query service contract.
- `consistentWith(state)` requires the index to reflect at least **the specified mutation tokens**, fitting read-your-own-writes when tokens are on hand.
- Queries may wait less than `REQUEST_PLUS` under heavy unrelated writes, **though never assume it is always faster**.

### 9.1. Do Not Use CAS Instead of a Mutation Token

CAS handles optimistic concurrency on a document. `MutationToken`/`MutationState` handles query/index consistency. They are completely different identifiers; you cannot pass a CAS value into `consistentWith`.

### 9.2. Token Lifecycles and Multiple Writes

To read the effects of **multiple mutations** via SQL++, accumulate all required mutation states/tokens per SDK contract. Never capture only Order A's token and assume the query will also observe an independent mutation on Inventory B.

## 10. When `REQUEST_PLUS` Is Unnecessary: Use KV by Key

After creating an order:

~~~java
orders.upsert("order::O-2026-001", orderJson);

var current = orders.get(
        "order::O-2026-001"
).contentAsObject();
~~~

This is a proper key-based lookup if you only need to inspect that order. Do not run:

~~~sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
WHERE META(o).id = "order::O-2026-001";
~~~

just to lean on `REQUEST_PLUS` for consistency. A KV GET needs no GSI; save SQL++ for filtering, sorting, and aggregating across multiple documents.

**Note:** KV behavior still depends on operation success, keyspace, failovers, and transaction visibility. This is not a blanket statement about every replica-read mode or snapshot.

## 11. A SQL++ Query with a Poor Index Remains Slow Even Without Waiting

Two distinct sources of latency:

1. **Index freshness wait** from `REQUEST_PLUS`.
2. **Execution cost** from index scans, `Fetch`, and Sort/Join/Aggregation.

If a query scans millions of entries, switching from `REQUEST_PLUS` to `NOT_BOUNDED` only trims index-wait time without fixing the plan. Inspect:

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status, o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-a"
  AND o.customerId = "u-42"
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Check leading index keys, spans, `Fetch`, `Order`, `Limit` pushdowns, and cardinality. **Proper indexes and narrow projections are structural optimizations**, whereas scan consistency is a freshness choice.

## 12. Monitor Index Lag Instead of Blaming Every p99 Spike on `REQUEST_PLUS`

If p99 rises when `REQUEST_PLUS` is enabled:

- Measure Query duration, queue time, and timeout rates segmented by consistency level.
- Check Index service CPU, memory, disk, scan latency, and lag/backlog metrics exposed by your version.
- Inspect KV mutations/sec and index update rates in the same time window.
- Correlate index builds, rebalances, failovers, or rolling upgrades.
- Keep query plans and parameters fixed across comparative runs.
- Monitor client network and GC so bottlenecks at other layers aren't misattributed.

Do not claim a single fixed metric name exists for "index lag" across all Couchbase releases. Use actual metrics present on your deployed cluster and cite their exact source.

## 13. Durability: A Completely Different Dimension from Query Freshness

When the SDK calls `collection.upsert` or `replace`, it receives acknowledgment per mutation semantics. Unless a stronger durability level is requested, success does not imply the same replication or disk persistence guarantees as synchronous durability writes.

**Durability** answers:

> "If a node or portion of the cluster fails immediately after acknowledgment, to what degree has the data been replicated/persisted as promised?"

It **does not answer** "Has the Query index updated so `SELECT` by `customerId` sees it yet?"

An application might have:

- High durability, yet SQL++ `NOT_BOUNDED` still misses the new mutation.
- Default durability plus `REQUEST_PLUS`, making queries see the write without raising post-failover survival guarantees.
- Durability + transactions for multi-document commits, while query consistency handles visibility outside transactions.

## 14. Synchronous Durability and SDK Levels

Couchbase Java SDK 3.x exposes `DurabilityLevel`, typically including:

| Level | Conceptual Requirement | Typical Cost |
| --- | --- | --- |
| `NONE` | No extra synchronous durability requested | Generally lower latency, weaker fault tolerance |
| `MAJORITY` | Mutation reaches a majority of relevant replicas | Waits for replication acknowledgments |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Majority replication plus persistence on active node | Adds active-node disk persistence wait |
| `PERSIST_TO_MAJORITY` | Persisted to disk across majority per cluster contract | Can wait on disk I/O across multiple nodes |

This table describes the **nature of each choice**, not fixed latencies. Higher durability ties p99 to replica and disk tail latency. Replica configuration, bucket type, and server version dictate which levels are supported.

### 14.1. Choose Levels by Consequence, Not Slogans

- A view-count metric event might tolerate losing one update in a crash.
- An order marked "paid" demands serious evaluation of mutation-loss risk.
- An idempotent job checkpoint can be replayed; its durability contract differs from financial ledgers.
- An order having a short TTL does not automatically require higher durability solely due to its TTL.

**Never turn examples into universal mandates.** Align choices with RPO, RTO, recovery workflows, and organizational requirements.

## 15. Java SDK: Setting Durability on KV Mutations

Example with `upsert`:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.kv.UpsertOptions;

var result = orders.upsert(
        "order::O-2026-001",
        orderJson,
        UpsertOptions.upsertOptions()
                .durability(DurabilityLevel.MAJORITY)
);
~~~

If business rules also require active persistence and the server supports it:

~~~java
var result = orders.upsert(
        "order::O-2026-002",
        anotherOrder,
        UpsertOptions.upsertOptions()
                .durability(
                        DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
);
~~~

These are SDK snippets; `orders` is a `Collection` in the right keyspace, and `orderJson`/`anotherOrder` are pre-validated JSON. In production, avoid unconditional `upsert` when updates require CAS or insert-only semantics.

### 15.1. `replace` with CAS and Durability

~~~java
import com.couchbase.client.java.kv.ReplaceOptions;

var existing = orders.get(id);

var newJson = existing.contentAsObject();
newJson.put("status", "PACKED");

orders.replace(
        id,
        newJson,
        ReplaceOptions.replaceOptions()
                .cas(existing.cas())
                .preserveExpiry(true)
                .durability(DurabilityLevel.MAJORITY)
);
~~~

CAS protects **concurrency**, `preserveExpiry` protects **TTL policy**, and durability protects **write survival guarantees**. None of the three substitutes for the others.

## 16. Sub-Document Mutations Also Pay Durability Costs

An update modifying a single path:

~~~java
import java.util.List;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.StoreSemantics;

orders.mutateIn(
        id,
        List.of(
                MutateInSpec.replace("status", "SHIPPED"),
                MutateInSpec.upsert("updatedAtEpochMs", now)
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
                .durability(DurabilityLevel.MAJORITY)
);
~~~

`mutateIn` saves payload bytes when editing a few paths, **yet it does not skip** replication, persistence, or index maintenance dictated by durability and collection indexes. Never compare a full `replace` with strong durability against a `mutateIn` with weak durability and credit the speedup to sub-document operations.

## 17. Durability Depends on Cluster Topology and Bucket Type

Durable writes require sufficient replicas/nodes and compatible storage engines. When replicas are insufficient, nodes disconnect, disks stall, or the bucket type lacks persistence support for the requested level, operations fail or time out.

Verify before enabling at scale:

1. Bucket replica count and node distribution.
2. Failover and rebalance scenarios.
3. Data service disk IOPS, latency, and capacity.
4. Bucket engine/type (persistent vs. memory-oriented per version).
5. SDK and server version support for synchronous durability.
6. Timeout budgets and ambiguous-outcome handling.
7. Peak write throughput, not just a single passing smoke request.

**Never enable `PERSIST_TO_MAJORITY` blindly** if the cluster configuration cannot satisfy it; durability errors are real failures that must surface properly.

## 18. Durability and Latency: Where Does the Extra Wait Come From?

A basic KV mutation waits for active Data service acknowledgment. Higher durability levels add conditions from replicas and/or disk storage.

~~~mermaid
sequenceDiagram
    participant App as Java Service
    participant Active as Active Data Node
    participant Replica as Replica Data Node
    participant Disk as Persistence
    App->>Active: UPSERT with durability
    Active->>Replica: Replicate mutation
    Active->>Disk: Persist when level requires
    Replica-->>Active: Replication/durability progress
    Disk-->>Active: Persistence status
    Active-->>App: Acknowledge after requested conditions
~~~

This diagram is **conceptual**. Exact replica counts and disk conditions depend on durability level and server contract; not every operation waits on every arrow shown.

Observed costs appear in p95/p99, write goodput, Data service CPU/I/O, timeouts, and memory pressure. The gap may look tiny under light traffic yet widen sharply when disks or replicas saturate.

## 19. Durability Timeouts and Ambiguous Outcomes

If the SDK throws a timeout or an **ambiguous durability outcome**, the client must never assume "the write definitely did not happen."

In certain failures, the server applied the mutation while the client never received full confirmation. For non-idempotent operations like `increment` or `arrayAppend`, immediate blind retries can apply the change a second time.

Workflow:

1. Classify exceptions per SDK version and operation semantics.
2. When an outcome is ambiguous, reconcile document state using appropriate keys/idempotency markers.
3. Never loop infinitely on retries when the cluster is overloaded.
4. For payment flows, use idempotency keys or a ledger/outbox per design.
5. Emit metrics and traces so operations see ambiguous-outcome rates.

**Strong durability does not make network timeouts impossible.** Error handling remains part of correctness.

## 20. CAS, Durability, and TTL Must Be Kept Separate

Suppose two writers edit an order concurrently:

~~~text
Writer A: GET order + CAS c1
Writer B: GET order + CAS c1
Writer A: REPLACE CAS c1 -> success, CAS becomes c2
Writer B: REPLACE CAS c1 -> conflict
~~~

`@Version` in Spring Data Couchbase connects optimistic locking to CAS in supported mapper APIs. However, `MAJORITY` durability **does not prevent lost updates if CAS is omitted**.

Likewise, `@Document(expiry)` or SDK expiry options do not set durability. Durable writes do not extend documents past their TTL, and long-lived documents are not automatically failure-durable.

### 20.1. Never Accidentally Reset Expiry When Raising Durability

When moving from `repository.save` to SDK `replace`/`mutateIn` to control durability, verify that expiry metadata is preserved. `preserveExpiry(true)` applies only when supported by server/options and when business policy forbids renewing the deadline.

## 21. What Problem Do Transactions Solve?

Suppose order confirmation requires two Couchbase updates:

~~~text
orders/order::O-2026-001:
  status: PAID -> CONFIRMED

inventory/stock::SKU-A:
  available: 10 -> 8
~~~

If executed as two independent mutations:

~~~text
1) order confirmed -> succeeds
2) stock decrement -> fails due to conflict/timeout
~~~

business state becomes inconsistent. **Couchbase Transactions** group operations across multiple documents into a single commit unit under guarantees provided by the server and SDK.

Transactions are a **correctness choice** before a performance choice. They add overhead relative to an independent KV mutation, yet dropping transactions to shave latency is invalid when business rules require an atomic commit.

## 22. Transaction Model and Overhead

A transaction typically involves:

- Reading involved documents and versions.
- Staging mutations and required metadata.
- Conflict checking and commit protocol execution.
- Committing or rolling back/cleaning up.
- Retrying transaction logic on retryable errors.
- Durability to protect committed state per contract.

Couchbase transactions use internal mechanisms such as transaction metadata and mutation-state management. Implementation internals (such as ATR/xattrs in certain versions) should not be treated as application-manipulable APIs.

~~~mermaid
flowchart TD
    A["Start transaction"] --> B["Read order + inventory"]
    B --> C{"Business invariants valid?"}
    C -- "No" --> D["Abort / reject"]
    C -- "Yes" --> E["Stage order + stock changes"]
    E --> F{"Conflict/commit succeeded?"}
    F -- "Yes" --> G["Committed"]
    F -- "Retryable" --> H["SDK retries transaction attempt"]
    H --> B
    F -- "Non-retryable failure" --> I["Report error / reconcile outcome"]
~~~

**Never estimate transaction cost by counting lines of Java inside a lambda.** A transaction can generate extra round trips, metadata writes, and conflict retries.

## 23. Java SDK: Multi-Document Transaction Example

SDK Java Transactions API example in a compatible version:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class CheckoutCommitter {

    private final Cluster cluster;
    private final Collection orders;
    private final Collection inventory;

    public CheckoutCommitter(
            Cluster cluster,
            Collection orders,
            Collection inventory) {
        this.cluster = cluster;
        this.orders = orders;
        this.inventory = inventory;
    }

    public void confirm(
            String orderId, String stockId, int reserved) {

        if (reserved <= 0) {
            throw new IllegalArgumentException(
                    "Reservation amount must be positive");
        }

        cluster.transactions().run(ctx -> {
            var orderRead = ctx.get(orders, orderId);
            var stockRead = ctx.get(inventory, stockId);

            JsonObject order = orderRead.contentAsObject();
            JsonObject stock = stockRead.contentAsObject();

            if (!"PAID".equals(order.getString("status"))) {
                throw new IllegalStateException(
                        "Invalid order transition");
            }

            int available = stock.getInt("available");
            if (available < reserved) {
                throw new IllegalStateException(
                        "Insufficient inventory");
            }

            order.put("status", "CONFIRMED");
            stock.put("available", available - reserved);

            ctx.replace(orderRead, order);
            ctx.replace(stockRead, stock);
        });
    }
}
~~~

This shows multiple documents modified via the **transaction context**, rather than calling `orders.replace` and `inventory.replace` outside and hoping they commit atomically.

Production code still requires tenant/ownership checks, lock/counter policies, deadlines, idempotency, and coordination with external payment outcomes. Verify exact API signatures and transaction options against your SDK version.

### 23.1. Never Execute Non-Rollbackable Side Effects Inside the Transaction Lambda

The transaction engine can **retry the lambda**. Never send emails, call payment gateways, publish external events, or write non-idempotent once-only audit logs **inside the lambda** assuming it executes only once.

A common pattern writes an outbox event **inside the same transactional data unit** and dispatches external side effects idempotently post-commit. Across systems outside Couchbase, use appropriate saga or outbox patterns.

## 24. Transactions and Durability: Do Not Lower Levels Arbitrarily

Transactions have dedicated durability/configuration rules per SDK and server version. Do not treat `ctx.replace` inside a transaction like a standalone KV replace accepting arbitrary external `ReplaceOptions`.

When evaluating:

- Identify the transaction API's durability level for your version and configuration.
- Do not assume defaults match optionless `Collection.upsert`.
- Choose a level sufficient for the data-loss risk of **the entire transaction**.
- Verify cluster and topology support.
- Measure commit times, retries, and failure rates.

Saying "a transaction is slower than two upserts" may be true for latency yet meaningless if two upserts **lack the atomicity** the transaction provides.

## 25. Isolation and Visibility Are Not Equivalent to Query `REQUEST_PLUS`

A transaction defines pre-/post-commit read/write and conflict semantics. `REQUEST_PLUS` is a SQL++ scan consistency option **outside transactions**.

Never claim:

- Enabling `REQUEST_PLUS` turns two UPSERTs into a transaction.
- Once a transaction commits, any `NOT_BOUNDED` SQL++ query immediately sees every change via GSI.
- `MAJORITY` durability alone makes all rows immediately visible in Query indexes.
- A client issuing separate KV GETs across multiple documents automatically receives a point-in-time snapshot.

When reading results **inside a transaction**, use the supported transaction context API. When running external SQL++ queries post-commit, evaluate scan consistency separately per contract.

### 25.1. Where Overpromised Claims Originate

"Strong consistency" gets overloaded to mean read-your-writes, index freshness, atomic visibility, crash durability, or CAS concurrency. Always ask **strong along which dimension?** before enabling an option.

## 26. Transaction Retries: Cost and Correctness

The transaction SDK retries attempts on conflicts or recoverable errors per API rules. During retries, code inside the transaction function re-executes, increasing:

- KV reads and staged writes.
- Business invariant checks.
- End-to-end elapsed latency.
- Metadata and Data service load.
- Pressure on hot keys and CAS contention.

However, **do not stack unbounded external retries around the transaction** when the SDK already manages retries; you risk retry storms or duplicate side effects.

Measure at two levels:

1. **Business transaction attempts:** how many checkout requests were accepted, succeeded, or failed.
2. **Internal transaction attempts/operations:** how many times the SDK re-ran attempts, per supported telemetry.

Never count one checkout transaction that succeeded after three attempts as three completed checkouts.

## 27. Hot Documents and Transaction Contention

If many concurrent checkouts modify the same `stock::global` document, concurrency conflicts drive up retries. Adding HTTP threads or reactive `flatMap` concurrency will not raise goodput.

Consider:

- Partitioning/sharding inventory by SKU or warehouse where business rules allow.
- Reducing concurrent writers to the same key.
- Using atomic counters / sub-document increments for independent fields when semantics permit.
- Separating reservation records or event/outbox patterns by design.
- Monitoring transaction conflict rates, retry attempts, and p99.
- Adding backoff and admission control when the cluster nears saturation.

**Never replace a required multi-document transaction with unconditional mutations just to dodge conflicts** if it breaks atomicity guarantees.

## 28. Cost Comparison: Three Independent Axes

Decision table:

| Use Case | Query Freshness | Durability | Transaction |
| --- | --- | --- | --- |
| Viewing rarely changing catalog list | Can use `NOT_BOUNDED` | Per catalog ingestion pipeline | Usually unnecessary for reads |
| Temporary shopping cart | KV GET by ID, no GSI needed | Per cart-loss tolerance | Single doc usually needs none |
| Durable order creation | Query consistency per downstream reads | Evaluate `MAJORITY` or higher | Single doc may not need one |
| Confirm order + reserve inventory | Post-commit SQL++ may need freshness | Per transaction/API level | Yes if atomic multi-doc needed |
| Recording view-count metrics | Eventual acceptable | Low durability acceptable | Usually unnecessary |
| End-of-day batch reporting | Per data SLA | Source data per policy | Not necessarily |
| OTP/session deadline | KV key, avoid Query if ID known | Per security/business rules | Not by default |
| External payment integration | Per UI queries | Needs durable audit/idempotency | Couchbase transactions don't span external systems |

This table is a **requirements analysis guide**, not a mandatory policy for every organization. Every choice needs an owner, acceptable failure criteria, and tests.

## 29. What Should You Optimize Before Weakening Consistency?

If `REQUEST_PLUS` causes high p99:

1. Check whether the use case truly requires SQL++ right after a write.
2. If the document ID is known, use KV GET for **that** document.
3. If mutation tokens exist, evaluate `consistentWith(MutationState)` to narrow what must be awaited.
4. Optimize indexes for `WHERE`/`ORDER BY` and projections.
5. Check index backlog, Data/Index CPU, disk, and topology.
6. Evaluate write pacing/batching to smooth bursts where business allows.
7. Consider caching or async view updates only if consistency and authorization stay intact.
8. If `REQUEST_PLUS` remains mandatory, budget its cost and set realistic SLOs.

**Never switch to `NOT_BOUNDED` solely to hit a latency SLO** when the product contract demands reflecting recent mutations.

## 30. Durability Costs Can Be Reduced Through Design

If write p99 climbs under `PERSIST_TO_MAJORITY`:

- Verify whether the workload genuinely requires majority disk persistence.
- Inspect replica counts, disk IOPS/latency, and inter-node networking.
- Confirm the bottleneck is actually durability waits rather than JSON serialization or mappers.
- Trim document sizes or redundant operations.
- Combine path edits on **one document** using `mutateIn` when semantics match.
- Avoid hammering a single hot document unnecessarily.
- Tune timeouts and cluster resources using telemetry—never hide failures behind infinite timeouts.

Never downgrade financial audit durability just because a staging benchmark showed higher p95. Revisit the failure model and RPO, and budget operational resources appropriately.

## 31. Transaction Costs Can Be Reduced Through Data Modeling

If a business action only modifies two fields on **the same document**, a multi-spec `mutateIn` is atomic without needing a multi-document transaction.

Conversely, if it modifies order and inventory **across two separate keys**, calling `mutateIn` on each key does not create shared atomicity.

Example:

~~~java
// Single document: multiple specs atomically in one KV mutation.
orders.mutateIn(
        orderId,
        java.util.List.of(
                MutateInSpec.replace("status", "CONFIRMED"),
                MutateInSpec.upsert(
                        "inventoryReserved", true)
        )
);
~~~

This is valid only if the business invariant **truly lives entirely inside the order document**. It does not update a separate inventory document.

Architectural question: can you design aggregate/document boundaries so an invariant fits in one document without creating a hot key or giant document? If yes, you cut transaction overhead. If no, prioritize correctness.

## 32. Spring Data Repositories and Durability: Verify the Real API

A `CouchbaseRepository<OrderDocument, String>` gives you `save`, `findById`, and mapper-backed `@Version` optimistic locking. Never assume every repository method exposes SDK options like:

~~~java
UpsertOptions.upsertOptions()
        .durability(DurabilityLevel.MAJORITY);
~~~

Or consistency options:

~~~java
QueryOptions.queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
~~~

Spring Data abstractions and signatures evolve across releases. If a use case needs precise durability or scan-consistency control not directly exposed by public repository/template APIs:

1. Use the supported public configuration in your current version if available.
2. Otherwise, build a custom SDK gateway for that hot path.
3. Preserve converters/type metadata, `@Version`, TTL, validation, and authorization.
4. Integration-test both repository and SDK paths after refactoring.
5. Never use unsupported reflection or hacks assuming nonexistent methods.

### 32.1. `save` and Transaction Differences

Never call `repository.save` inside an SDK transaction lambda assuming it automatically becomes a staged write in the transaction context. When transactions are required, use APIs explicitly supported by the transaction framework for those documents.

## 33. Reactive/Async Changes Concurrency, Not Underlying Cost

A reactive query with consistency:

~~~java
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

var result =
        cluster.reactive().query(
                LIST_ORDERS_SQL,
                QueryOptions.queryOptions()
                        .parameters(params)
                        .scanConsistency(
                                QueryScanConsistency.REQUEST_PLUS)
        );
~~~

`cluster.reactive().query` returns a reactive result publisher per SDK version; `var` avoids confusing blocking `QueryResult` with the reactive result type. Execution begins upon subscription per Reactor semantics.

Reactive APIs do not make the Index service update faster or reduce required durability acknowledgments. They help manage non-blocking I/O and concurrency. Yet if `flatMap` launches too many concurrent `REQUEST_PLUS` queries at once, the Query and Index services can still saturate.

### 33.1. Never Block the Event Loop

Never call `block()` on a reactive query inside a WebFlux handler. Compose with `map`, `flatMap`, and `onErrorResume` per contract, classify timeouts and invalid states, bound in-flight concurrency, and never swallow errors.

## 34. Measurement Design: Three Test Variables You Must Not Mix

To evaluate each mechanism independently, create three experiment groups:

**Group Q — Query freshness:**

~~~text
Q1: SQL++ query with NOT_BOUNDED
Q2: SQL++ query with REQUEST_PLUS
Q3: SQL++ consistentWith(MutationState) when tokens exist

Hold statement, parameters, indexes, dataset, and traffic constant.
Also record index lag, read-after-write assertions, and query errors.
~~~

**Group D — Write durability:**

~~~text
D1: KV UPSERT/REPLACE with NONE/default
D2: KV write with MAJORITY
D3: KV write with MAJORITY_AND_PERSIST_TO_ACTIVE
D4: KV write with PERSIST_TO_MAJORITY

Hold payload, key distribution, CAS/expiry, and offered load constant.
Record replicas/disk/topology, ambiguous errors, and write p99.
~~~

**Group T — Atomicity / transaction cost:**

~~~text
T1: Single KV mutation on one document
T2: Single transaction across two documents
T3: Single transaction under high contention

Do not treat T1 as functionally equivalent to T2.
The goal is isolating overhead required for atomicity.
~~~

To study combined Q+D+T effects, run a controlled factorial matrix; never change all three variables at once and blame a single factor for the cost.

## 35. Latency, Throughput, Errors, and Bytes: Defining the Baseline

A report needs at minimum:

| Metric | Q: Query | D: Durable Write | T: Transaction |
| --- | --- | --- | --- |
| p50/p95/p99 elapsed | Yes | Yes | Yes |
| Completed business goodput/s | Yes | Yes | Yes |
| Timeouts / ambiguous errors | Yes | Yes | Yes |
| Retry attempts | Yes | Yes | Yes |
| Server CPU/IO/queues | Query/Index/Data | Data/replica/disk | Data/transaction metadata |
| Network request/response bytes | Yes | Yes | Yes |
| Index lag / scan cost | Critical | Measure downstream impact | Critical if queried post-commit |
| CAS / transaction conflicts | Where relevant | CAS writes | Especially critical |
| Document correctness | Query freshness | Durable result | Atomic result |
| TTL / expiry behavior | Reads valid deadlines | Writes preserve TTL | Transactions preserve expiry |

**Goodput** is useful business requests completed per second—distinct from raw SDK operation counts, especially when transactions retry.

### 35.1. Latency Must Have Clear Boundaries

Measure HTTP end-to-end and repository/SDK separately. Query service metrics exclude full Java deserialization/serialization and browser network latency. For durable writes, elapsed client time includes waiting for durability acknowledgments; for transactions, measure from transaction invocation through commit or exception.

## 36. Reproducible Load Test Scenario

~~~text
Dataset:
  1 million orders, 100 thousand inventory documents
  Payload sizes 2 KiB, 20 KiB, 100 KiB
  Production-like hot/cold key distribution

Workload:
  Read list by customer/status
  KV update order status
  Transaction confirm order + reserve stock

Load steps:
  100, 300, 600 requests/s
  Warm-up followed by steady-state measurement
  Identical cluster, TLS, SDK, retries, timeouts

Record:
  p50/p95/p99 latency
  offered/completed/goodput
  unexpected errors/timeouts/retries
  index visibility lag / wait indicators
  Data/Query/Index CPU, disk, network
  correctness and TTL metadata
~~~

Document counts and offered rates are **scenario-design suggestions**, not measured baselines. Avoid running destructive load tests on production. Use a test environment resembling production topology with synthetic data.

### 36.1. Data Distribution Matters

If 1% of inventory keys absorb 70% of writes, transaction conflicts will be far higher than on a uniform dataset. Similarly, a batch write creating index lag can spike `REQUEST_PLUS` p99. Benchmarks must reflect real skew, not artificially uniform keys.

## 37. Illustrative Results Table — Not Actual Measured Data

| Workload | p50 | p95 | p99 | Goodput/s | Unexpected Errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| SQL++ `NOT_BOUNDED` | 18 ms | 55 ms | 120 ms | 300 | 0.1% |
| SQL++ `REQUEST_PLUS` | 23 ms | 95 ms | 230 ms | 291 | 0.3% |
| KV write `NONE` | 5 ms | 17 ms | 44 ms | 650 | 0.1% |
| KV write `MAJORITY` | 8 ms | 30 ms | 78 ms | 610 | 0.2% |
| Transaction 2 docs | 38 ms | 140 ms | 310 ms | 210 | 0.6% |

**All figures are simulated solely to practice reading tables**, not real Couchbase benchmarks. Never use them as product promises or SLOs.

Do not compare a 2-document transaction against a 1-document KV write and claim transactions are "X times slower" for the same task; the workloads, document counts, and correctness contracts differ.

### 37.1. Proper Interpretation

- `REQUEST_PLUS` queries can see higher p99 when the Index service is catching up with writes. Measure actual lag and achieved freshness.
- `MAJORITY` durability can raise latency while waiting on replica acknowledgments. Weigh against reliability and failure requirements.
- Transactions add round trips, metadata, and potential retries. That cost buys **multi-document atomicity**.
- Error rates must be compared under identical classification, timeouts, and load; success-only p99 can mask the slowest failing requests.

## 38. Correctness Tests for Query Freshness

Test sequentially without arbitrary `Thread.sleep` calls:

1. Generate a unique test key and insert a document via KV.
2. Confirm the SDK write returned a clean result or explicit exception.
3. Run KV GET by key to verify the document exists.
4. Execute a `REQUEST_PLUS` query against an online index on that field.
5. Assert the query returns the newly written ID within a valid timeout budget.
6. Repeat using mutation-state consistency where mutation tokens are supported.
7. Test `NOT_BOUNDED` for **eventual contract correctness**, never asserting it must return stale results.
8. Clean up test keys and verify exact index/collection namespaces.

Never write tests expecting `NOT_BOUNDED` to **always miss** a recent write; in practice, indexes often catch up very quickly.

### 38.1. When Index Builds Are Still In Progress

A query failing because an index is not yet online is a test-environment setup error, not a `REQUEST_PLUS` defect. Provision indexes and wait until online before steady-state tests; document build state explicitly if testing behavior *during* index builds is the actual goal.

## 39. Durability and Failure Tests Must Control the Environment

Minimum checks:

- Write with each durability level supported by the cluster.
- Read back content, CAS, and expiry metadata per policy.
- Classify errors such as durability impossible/unavailable, timeouts, and ambiguous outcomes.
- Test insufficient-replica or unsatisfied configurations in an isolated environment.
- Where feasible, run node/failover fault injection on a dedicated test cluster following operational procedures.

**Immediately reading back a document after writing does not prove survival across node crashes.** Verifying real durability requires structured failure testing with statistics, without disrupting production.

Never use `Thread.sleep(1000)` to assume a record is durable; elapsed time does not substitute for durability acknowledgments.

## 40. Testing Transaction Atomicity and Retries

A multi-document transaction test:

~~~text
Arrange:
  order status = PAID
  stock available = 5

Transaction case A:
  Reserve 2 units
  Expect commit: order CONFIRMED, stock = 3

Transaction case B:
  Reserve 7 units
  Expect reject: order remains PAID, stock remains 5

Concurrent case:
  Two requests concurrently try reserving from same stock
  Expect: no oversell, proper conflict/retry handling

Failure case:
  One attempt fails retryably
  Expect: email/payment side effects never fire twice
~~~

Do not merely assert the transaction threw an exception without reading both documents afterward to confirm state. Never test "atomicity" using two independent `collection.upsert` calls—that tests something else entirely.

### 40.1. Ambiguous Transaction Results

When the client is unsure whether a commit succeeded, the application needs reconciliation by business ID or idempotency record. Never declare checkout succeeded or failed solely because a client socket dropped.

## 41. Common Anti-Patterns

| Anti-Pattern | Risk | Fix |
| --- | --- | --- |
| Using SQL++ to GET a known key | Unnecessary Query/index overhead | Use KV GET |
| Enabling `REQUEST_PLUS` on every browse query | Needless latency and Index wait | Choose per freshness SLA |
| Downgrading consistency when queries time out | Serves stale data violating contract | Fix index/capacity, keep semantics |
| Believing durability makes Query see writes instantly | Confuses durability with index freshness | Configure query consistency separately |
| Believing `REQUEST_PLUS` prevents data loss | Confuses freshness with durability | Set proper durability level |
| Setting `PERSIST_TO_MAJORITY` on unsupported topology | Durability errors and timeouts | Verify replicas and bucket type |
| Blindly retrying ambiguous increments | Duplicate side effects | Idempotency + reconciliation |
| Removing CAS to lower p99 | Lost updates | Keep CAS/`@Version` where needed |
| Calling two KV writes a "transaction" | Partial updates | Use SDK transactions / saga |
| External side effects inside transaction lambda | Duplicated on retries | Outbox / idempotency |
| One global hot inventory key for all checkouts | High transaction conflict rate | Redesign / shard data model |
| Calling `repository.save` inside SDK transaction wrongly | Not staged in transaction | Use transaction context APIs |
| Comparing benchmarks with different durability levels | Invalid performance conclusions | Lock correctness contract |
| Reporting only success p99 while hiding timeouts | Misleading results | Report errors and ambiguous outcomes |
| Blaming all Query latency on `REQUEST_PLUS` | Might be index scan or Fetch | Inspect `EXPLAIN` and metrics |
| Testing failovers directly on production | High outage risk | Run fault injection in isolated cluster |
| Dropping tenant filter for speed | Cross-tenant data leak | Keep auth filters and tenant indexes |
| Ignoring TTL when switching SDK options | Unintended expiry resets/renewals | Validate `preserveExpiry`/deadlines |

## 42. Practice Scenario: Multi-Layer Checkout System

An application exposes:

~~~text
POST /orders
GET /orders/{id}
GET /customers/{customerId}/orders
POST /orders/{id}/confirm
POST /orders/{id}/reserve-stock
GET /reports/daily-revenue
~~~

Context:

- Orders live in `commerce.sales.orders`.
- Inventory lives in `commerce.sales.inventory`.
- Some flows require read-your-writes by `customerId`.
- 10% of keys are very hot during peak hours.
- Query/Index and Data services run on a measured topology.

**Tasks:**

1. For `GET /orders/{id}`, why does KV GET normally not need `REQUEST_PLUS`?
2. For listing orders right after `POST`, when is `REQUEST_PLUS` appropriate?
3. If `POST` returns a `MutationResult`/mutation token, evaluate using `consistentWith(MutationState)`.
4. Distinguish a query waiting on the Index service from a query performing a poor index scan.
5. When is `NOT_BOUNDED` appropriate for reports?
6. Why does `MAJORITY` durability not guarantee `NOT_BOUNDED` SQL++ sees the order immediately?
7. Build a data-loss risk table across durability levels.
8. Why can `PERSIST_TO_MAJORITY` fail if cluster conditions are not met?
9. On an ambiguous mutation timeout, why must you never blind-retry an increment?
10. Why might confirming an order and decrementing stock across two documents require a transaction?
11. Since a transaction lambda can retry, where should email/notification dispatch live?
12. If a hot stock key drives up transaction p99, which design changes help?
13. Why does CAS not replace a multi-document transaction?
14. When raising durability, how must you preserve TTL/`preserveExpiry`?
15. Design a Q/D/T matrix holding workload, consistency, and durability constant per test.
16. Which metrics measure business goodput rather than raw SDK operation counts?
17. Why does a lower success p99 paired with rising errors fail to prove improvement?
18. After committing a transaction, could a `NOT_BOUNDED` query still miss some mutations?
19. In which environment must node-failure tests run?
20. When using Spring Data repositories, how can you control SDK options not exposed by the abstraction?

**Guidance:** separate **freshness**, **crash durability**, and **atomicity** cleanly; pick KV for keys, Query consistency for predicates, durability per RPO/risk, and transactions for multi-document invariants. Only then optimize using indexes, data modeling, metrics, and benchmarks.

## 43. Production Pre-Flight Checklist

- [ ] Query freshness requirements explicitly defined per use case.
- [ ] Key-based KV lookups distinguished from secondary-index SQL++ queries.
- [ ] `REQUEST_PLUS` enabled only where required by freshness contracts.
- [ ] Evaluated `MutationState` where applications hold mutation tokens.
- [ ] Never confused CAS tokens with mutation tokens.
- [ ] Statements, indexes, and selectivity checked via `EXPLAIN`.
- [ ] Monitoring in place for Query/Index lag, backlogs, or version-equivalent metrics.
- [ ] Freshness timeouts never silently fall back to stale reads when forbidden by contract.
- [ ] Durability levels selected based on RPO, failure model, and data criticality.
- [ ] Replica counts, bucket types, and server versions verified for chosen durability.
- [ ] Data/replica/disk/network bottlenecks measured when raising durability.
- [ ] Error handling covers unavailable, impossible, and ambiguous writes.
- [ ] Non-idempotent mutations never retried unconditionally.
- [ ] CAS or `@Version` preserved wherever optimistic locking is required.
- [ ] TTL/`maxTTL`/`preserveExpiry` verified when switching SDK options.
- [ ] Multi-document invariants backed by transactions, sagas, or outboxes.
- [ ] Multi-spec `mutateIn` never mistaken for a multi-document transaction.
- [ ] Transaction code uses transaction context APIs without mixing external writes.
- [ ] Transaction lambdas contain zero non-idempotent external side effects.
- [ ] Bounded retries/timeouts and monitoring for transaction conflicts configured.
- [ ] Hot keys and skew represented in load tests.
- [ ] Post-commit external SQL++ scan consistency handled explicitly where needed.
- [ ] Spring Data repository/template and SDK settings verified for exact version.
- [ ] Tenant filters, validation, and authorization never stripped for lower latency.
- [ ] Q/D/T benchmarks isolated before testing combinations.
- [ ] Dataset, node topology, TLS, indexes, and load generators held consistent.
- [ ] p50/p95/p99 recorded across HTTP, Query/KV, and Transactions.
- [ ] Goodput, offered/completed rates, retries, errors, and ambiguous outcomes tracked separately.
- [ ] Logical/network bytes, Query/Index/Data CPU, and disk latency measured.
- [ ] Query freshness tests do not rely on `Thread.sleep`.
- [ ] Durability failure tests run on test clusters, never production.
- [ ] Transaction tests assert both commits and rejections/rollbacks plus concurrent races.
- [ ] Results archived with run ID, versions, options, and correctness assertions.
- [ ] Conclusions backed by real measurements, never a single local run or hypothetical tables.

## 44. Summary

`REQUEST_PLUS`, **durability**, and **transactions** in Spring Data Couchbase solve three distinct problems: **index freshness for SQL++ results**, **mutation survival across failures**, and **atomicity across multi-document operations**. They can work together in one business workflow, yet none serves as a generic substitute for the other two.

`REQUEST_PLUS` cost typically shows up as waiting for the Index service to catch up and higher query p95/p99; durability cost shows up in replica/persistence acknowledgments and disk/network tail latency; transaction cost shows up in staging, commit metadata, conflicts, and retries. Actual cost depends on indexes, data models, consistency/durability levels, topology, load, and hot-key skew.

The right optimization discipline locks down the **correctness contract**, selects KV vs. SQL++ appropriately, designs indexes and transactions around business invariants, and **measures each axis independently** via latency, goodput, errors, retries, network/disk metrics, and correctness tests. A lower p99 is not a win if it sacrifices required freshness, durability, or atomic commits.
