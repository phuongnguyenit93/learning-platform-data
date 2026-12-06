# Starting from Business Questions and Read/Write Patterns Instead of Product Names

## 1. Why Start from the Business Domain?

When building a Java application, a common question is: *"Should we use MongoDB, Redis, Cassandra, or Neo4j?"* This question comes too early. Product names do not tell us how data will be used, how long users can wait for results, what must be correct immediately after a write, or how the system behaves when a node fails.

A more useful starting point is: **"What does the user need to do, and to complete that action, what data must the application read or write?"** Only from that answer can we determine the data model, indexes, partitioning strategy, transactions, consistency level, latency limits, and finally the storage technology.

Within the scope of **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, we examine how Java accesses document, key-value, wide-column, and graph NoSQL stores. This lesson focuses on the *selection methodology*: turning business requirements into measurable read/write patterns, then matching them against the characteristics of each store type. Learning drivers, connection configuration, and specific operations becomes much easier once we know why those operations are needed.

After this lesson, you will be able to:

- Translate a business requirement into clear data questions and access patterns.
- Identify operations that require key lookups, filtering and sorting, atomic updates, time-based scans, or relationship traversals.
- Distinguish **mandatory constraints** (correctness, security, recoverability) from **optimization goals** (latency, throughput, cost).
- Form a hypothesis for choosing MongoDB, Redis, Cassandra, Neo4j, or a relational store, and then validate that hypothesis with data and measurements.

## 2. From Business Questions to a Data Access Contract

Consider an e-commerce platform with the following features: viewing products, adding items to a cart, placing orders, tracking orders, recording access events, and recommending products based on user relationships. Saying "the system needs to store products and orders" is not enough to design storage.

Ask questions per **business action**:

1. **Who** performs the action and what data are they allowed to view or modify?
2. **What is the input data**: product ID, customer ID, time range, filter criteria, or a set of relationships?
3. **What is the result** to return: which fields, in what order, and with what record limit?
4. **Does the write operation** modify one entity or multiple entities? Are there rules that must hold simultaneously?
5. **When must changes become visible**: immediately after the write, after a few seconds, or can they be delayed longer?
6. **What are the load and data distribution**: read/write frequency, size per record, growth rate, or traffic concentrated on a few popular keys?
7. **When failures occur**, what is allowed to happen: retry, read stale data, handle duplicate events, pause the feature, or reject the transaction?

An *access pattern* can be described as a contract:

> **Input** → **filter/access key** → **ordering and limit** → **returned or modified data** → **correctness, latency, load, and failure-behavior requirements**.

For example, "customer views order history" should be written more concretely:

> Given a `customerId`, return at most the 20 most recent orders for that specific customer, sorted descending by `createdAt` with a cursor to fetch the next page. The result includes only order ID, timestamp, total amount, and status. Access permissions must be authenticated against the customer. Newly updated statuses must be visible within a timeframe aligned with the product commitment.

The description above surfaces multiple technical decisions: lookup by `customerId` is needed, an index supporting chronological order is needed, result limiting is needed, stable pagination is needed, and data freshness must be clarified. If we only write "list of orders", we can easily end up with a query that scans the entire dataset and filters in the application.

### 2.1. Access Pattern Table for a Hypothetical System

The numbers below are **assumptions for design practice only**, not default performance guarantees of any database.

| Code | Business Question or Action | Dominant Read/Write Pattern | Constraints to Clarify |
| --- | --- | --- | --- |
| P1 | View product details | Read one object by `productId`; popular products are read repeatedly | Price/inventory freshness, hot keys, read latency |
| P2 | View customer's 20 most recent orders | Filter by `customerId`, sort by `createdAt`, paginate | Access control, index, latest status update |
| P3 | Add a product to the cart | Read–modify–write cart data by `customerId`, optionally with expiration | Concurrent writes, session loss, failure recovery |
| P4 | Confirm order and reserve inventory | Write order, check and reserve stock quantity, prevent duplicate writes | **No overselling**, atomicity or transaction coordination |
| P5 | Record page/access hits | High-throughput append of events, read by user or time range | Storage capacity, retention period, acceptable lag, duplicate writes |
| P6 | Find connections across multiple hops | Start from a user, traverse edges by direction and conditions | Traversal depth, branching factor, privacy permissions |

One system can have multiple access patterns against the same entity. For example, an "order" is created by `orderId`, listed by `customerId` and timestamp, and looked up for reconciliation by `paymentReference`. **A design optimized solely for writing orders can make the other two reads very expensive.**

### 2.2. Document Unknown Assumptions

Do not turn estimates into facts. In design documents, separate three categories of information:

| Category | Example | How to Handle |
| --- | --- | --- |
| Confirmed | Each customer can only view their own orders | Include in query conditions and authorization checks |
| Assumption | 95% of product views read the same set of popular products | Measure from logs or use test data with corresponding skew |
| Undecided | After payment, can the history page lag by 3 seconds? | Ask the product owner; define the commitment before choosing a consistency strategy |

When you have metrics, record the measurement window and latency percentiles (`p95`, `p99`) instead of simply writing "fast". A low average can still hide a poor experience for a subset of users.

## 3. Read Patterns Determine Lookup Structures

A data store can only answer query shapes efficiently if its storage model and lookup mechanisms support them. To evaluate a read pattern, you must identify at minimum:

- **Entry point**: unique key, set of values, attribute to filter, time range, or starting node in a graph.
- **Filter conditions**: equality, range, multiple combined conditions, or text search.
- **Sorting and pagination**: which field, ascending or descending, limit, cursor, and how to handle new records appearing between two reads.
- **Result shape**: single object, short list, large set, aggregation, or a path/subgraph.
- **Distribution scope**: whether the query touches one partition key, multiple partitions, or the entire dataset.

For example, `GET /customers/{id}/orders?limit=20` sounds simple, but if data is randomly partitioned by `orderId`, finding orders by `customerId` may require querying many partitions. Conversely, when co-locating orders by customer, you must also consider customers with unusually large order volumes and partition size limits.

An index is an **intentional cost**: it speeds up certain reads but consumes storage space and adds extra work at write time. Do not index every field "just in case"; tie each index to specific queries and measure selectivity alongside maintenance cost.

### Example: Querying Order History on a Document Store

If using MongoDB, a hypothetical design might store each order as a document with `customerId`, `createdAt`, `status`, and `totalAmount`. Read pattern P2 suggests a compound index:

```javascript
db.orders.createIndex({ customerId: 1, createdAt: -1, _id: -1 });

db.orders.find(
  { customerId: "c-101" },
  { _id: 1, createdAt: 1, status: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
```

This is an example of the **relationship between a query and an index**, not a recommendation to choose MongoDB. In a real environment, use `explain` to verify the query plan, the amount of data read, and index effectiveness. To paginate across multiple calls, use the `(createdAt, _id)` pair of the last record as a cursor and add a "less than this pair" condition matching the descending order. Records with identical creation timestamps and changes occurring between pages must be handled explicitly.

If the business requirement is instead "list all failed orders across the entire system by priority", the index above is not enough. That is **a different access pattern** and needs to be analyzed separately.

## 4. Write Patterns Determine Atomic Boundaries and Error Handling

A write pattern must describe **preconditions before writing**, **mutations**, **post-write invariants**, and **retry behavior**.

For example: "Reserve 2 units of a product from inventory" has the invariant `availableStock >= 0`. If two customers place orders concurrently, a "read stock → subtract in Java → write back" operation can cause lost updates without synchronization. A conditional update operation or appropriate transaction is required at the authoritative inventory store.

Similarly, "create order" often involves multiple records: order, inventory, payment, and business history. The fact that a store supports atomic updates on **a single object** does not automatically guarantee that a workflow spanning **multiple objects and multiple services** executes atomically.

Classify write requirements:

| Question | Example | Design Consequence |
| --- | --- | --- |
| Mutate one object or multiple objects? | Updating one order's status vs. updating order and inventory | Examine actual atomicity and transaction boundaries |
| Is a check-and-write condition needed? | Deduct inventory only if sufficient quantity remains | Use atomic conditional update, transaction, or equivalent mechanism |
| Can the command be re-sent? | Client timeout after the order was already created | Use `idempotencyKey`, unique constraints, and store processed results |
| Are asynchronous updates acceptable? | Updating view counters | Queues or batch writes may be appropriate |
| Is data loss during an incident acceptable? | Temporary cart vs. confirmed payment | Define durability, backup, and recovery requirements |

**Distinguish three concepts:**

- *Atomicity*: a scope of operations is executed completely or not executed at all.
- *Consistency*: can refer to business data integrity, or the consistency level of reads/writes in a distributed system; always specify which meaning is being used.
- *Durability*: acknowledged written data survives failures as committed by the configuration and system guarantees.

A success response from an API cannot be treated as proof of all three properties without defining the commit point, write acknowledgement mechanism, replication configuration, and retry handling.

## 5. Mapping Access Patterns to Data Store Models

The product names below are **candidates for testing**, not an absolute ranking.

| Model / Example | When the Access Pattern Suggests Investigating | Questions to Verify |
| --- | --- | --- |
| **Document – MongoDB** | Reading/writing objects with nested structure; often fetching the whole object; querying by fields and indexes; schema needs controlled evolution | Are document boundaries appropriate? Do indexes serve all read paths? Are multi-document transactions needed and costly? |
| **Key-value – Redis** | Key lookups, ephemeral data, sessions, caches, counters, and simple operations requiring low latency | Are expired/stale values acceptable? What persistence mechanism is needed? How are cache misses, eviction, hot keys, and syncing with the primary source handled? |
| **Wide-column – Cassandra** | High write volume, predictable access by partition key and clustering order, multi-node distributed deployment | Are partition keys evenly distributed? Are queries designed around partitions? What consistency level is needed, and how does it handle tombstones and data repair? |
| **Graph – Neo4j** | Queries depend on relationships, paths, or multi-hop traversals; relationship structure carries business meaning | Are traversal depth and branching factor bounded? Where do queries start? Does traversing high-degree nodes exceed the latency budget? |
| **Relational – e.g., PostgreSQL** | Structured relationships, multi-table transactions, and strong integrity constraints; SQL satisfies read/write patterns well | Is there actually a problem requiring a storage model change? Can indexing, partitioning, or query redesign already solve it? |

Do not assume that document stores lack transactions, Redis always loses data, Cassandra is always eventually consistent, or graph databases are only for social networks. Systems have different features, configurations, and trade-offs; **actual capabilities must be verified against the specific version, deployment configuration, and workload**.

### 5.1. Three Traps of Premature Selection

**Trap 1: Choosing the store first and forcing the business domain to fit it.** For instance, putting every query onto a key-value store can force the application to build its own secondary indexes and joins with no one responsible for maintaining consistency.

**Trap 2: Optimizing only write operations.** A system that ingests events very fast, yet requires scanning all data for a per-user lookup screen, does not meet access requirements.

**Trap 3: Assuming using multiple stores is always better.** Every new store brings data synchronization, backups, operations, access control, failure observability, and recovery complexity. Split across multiple stores only when measurable benefits outweigh coordination costs.

## 6. Design Scenario: One Business Domain, Multiple Access Patterns

Suppose a Java development team has the following requirements:

**A. Per-customer shopping cart.** Read by `customerId`, partial cart edits occur frequently, and data may expire after some time. Redis is worth testing if the cart model allows ephemeral data and the team has defined synchronization/recovery. If losing a cart after an outage is unacceptable, an appropriate durability model and recovery policy are needed; the label "cache" cannot substitute for a business decision.

**B. Order record and order history.** Screens typically fetch an order document with finalized line items, shipping address at purchase time, and status. MongoDB may fit object-level reads if document data has a bounded lifecycle and size. However, a customer's orders should not grow unboundedly inside *a single* customer document: the order list needs pagination and likely a separate collection of documents. If checkout requires tight multi-entity constraints, evaluate transactions as well as a relational database option.

**C. Access event stream.** The system continuously receives events; most queries ask for "recent events for device X" or "events on day D". Cassandra is worth investigating if queries can be modeled around a partition key such as `(deviceId, dayBucket)` and a clustering column ordered by time. Partition sizes must be forecasted, late-arriving events handled, and hot partitions avoided. Ad-hoc analytical queries across the whole system may require a pipeline or dedicated analytical store.

**D. Detecting suspiciously linked accounts.** If the main question is "starting from this account, find accounts sharing a device or payment method within at most three hops", Neo4j is worth testing because relationship structure is central. Traversal depth, traversed relationship types, and access control must be bounded, because traversing from a node with very many edges can still be expensive.

These conclusions remain **architectural hypotheses**. Real load, recovery requirements, operations, and cost may lead to different choices. It is not necessary to deploy four stores in the same product.

### 6.1. Java Example: Defining Business Contracts Before Storage Adapters

At the application layer, describe the queries the business needs without tying calling code to a specific driver:

```java
import java.time.Instant;
import java.util.List;

record OrderSummary(
    String orderId,
    Instant createdAt,
    String status,
    long totalAmountMinorUnits
) {}

record OrderPage(List<OrderSummary> items, String nextCursor) {}

interface OrderHistoryQuery {
    // customerId must be authenticated and authorized at the application boundary.
    OrderPage latestForCustomer(String customerId, String cursor, int limit);
}

interface InventoryReservation {
    // Implementation must prevent overselling and handle duplicate requests.
    boolean tryReserve(String sku, int quantity, String idempotencyKey);
}
```

`OrderHistoryQuery` emphasizes the **filter by customer + fetch latest + paginate** pattern. `InventoryReservation` emphasizes **conditional write + idempotency**. The two needs may lead to different storage mechanisms; the interface itself does not guarantee atomicity or idempotency. Adapters using MongoDB, Redis, Cassandra, Neo4j, or SQL must implement the contract accurately and be tested under concurrent access, timeouts, and retries.

On the Java application side, `cursor` needs a controlled format (which can be encoded and signed to prevent tampering), `limit` must be capped, and `customerId` must be verified against the authenticated identity. Never trust that having a `customerId` parameter means the user is authorized to view that data.

### 6.2. Reading and Writing the Same Data with Different Shapes

For an order, the write flow may need to check limits, inventory, and payment; the history read flow only needs 4 fields to display a list. We can consider:

```mermaid
flowchart LR
    U[User action] --> S[Java service]
    S --> W[Write: protect invariants]
    W --> D[(Authoritative data source)]
    D --> P[Controlled sync]
    P --> R[(Read model / cache if needed)]
    S --> Q[Read: filter, sort, paginate]
    Q --> R
```

The diagram depicts **an optional approach**: separating read and write models when there is a clear reason. If a single store already handles both well, adding a separate read model may not be worth it. If separated, you must specify which data is the authoritative source, how changes are emitted, re-synchronization capability, update lag, and behavior when replicas have not caught up. An outbox mechanism along with idempotent event processing may be needed in workflows coordinating multiple systems.

## 7. Set Measurable Limits Before Choosing Technology

A data store is considered suitable when it satisfies **all mandatory conditions** and meets operational targets at an acceptable cost.

| Aspect | Verification Question | Example Acceptance Criteria Set by the Team |
| --- | --- | --- |
| Correctness | Are invariants preserved when two write requests occur concurrently? | No order placement drives stock negative in concurrency tests |
| Latency | How long do users wait at normal and peak load? | Order history read `p95` under 100 ms at target load |
| Throughput | How many requests/sec does the system serve? | Meets forecasted write volume and short-term peaks with defined headroom |
| Data freshness | How soon after a write must readers see the result? | Re-reading an order after confirmation displays the committed status |
| Availability | How does the system behave when losing a node or hitting a network error? | Operations are clearly defined: succeed, reject, or safely retry |
| Recovery | How much data is lost on storage failure, accidental deletion, or app bug? | Defined RPO/RTO targets, backups, and successful restore drills |
| Security | Who can read/write, and where is sensitive data stored? | Authorization, encryption, audit logging, and retention periods verified |
| Operations | Can the team monitor, upgrade, and recover it? | Metrics, alerts, incident runbooks, and designated owners exist |

The values in the example column only illustrate how to write criteria; do not apply them by default to every application.

### 7.1. Testing with Representative Data and Load

Benchmarks on a few thousand uniformly distributed records do not reflect a system with hundreds of millions of records and a few extremely popular customers or products. The test dataset must simulate:

- **Realistic scale**: object counts, average and maximum sizes, relationship/edge counts, growth rate, and retention period.
- **Skewed distribution**: best-selling products, hot keys, customers with long histories, high-degree graph nodes.
- **Mixed reads/writes**: reads while background writes are running, indexes are updating, TTL/expiration is occurring, or compaction/garbage collection is active.
- **Failure paths**: timeout after write succeeded, duplicate retries, node restarts, lagging replicas, network interruptions, cache misses, running out of headroom.
- **Query characteristics**: fetching the first page and deep pages, time-range scans, number of relationship traversals, returned fields.

For each test, record machine specs, deployment topology, replication factor, input dataset, query/driver, `p50/p95/p99` results, error rate, and CPU, memory, disk, and network utilization. Results without deployment context are difficult to compare.

### 7.2. Prove with Queries, Not Just Feature Labels

For a candidate, run an evaluation cycle:

1. Write the actual query or write operation for each applicable pattern P1–P6.
2. Identify the access key, index, or partition used and pagination limitations.
3. Inspect the query plan, number of records/partitions scanned, and generated network round-trips.
4. Test with expected load and data distribution, including outlier cases.
5. Simulate concurrent writes, timeouts, retries, connection drops, and recovery.
6. Account for operational cost and the team's ability to maintain the system.

For example, with Cassandra, fast queries by `(deviceId, dayBucket)` do not prove that an arbitrary query "filter all events with `type = 'ERROR'` across the entire cluster" is also fast. With Redis, low key-read latency does not prove durability of written data. With MongoDB, the ability to create indexes does not mean every filter/sort combination is efficient. With Neo4j, a two-hop query on a small graph does not represent traversing from a node with millions of relationships.

## 8. Record the Decision in a Short Architecture Record

To avoid decisions based on product preference, the team can create an *Architecture Decision Record* (ADR) for each critical data group:

```text
Decision: Store serving customer order history

Business requirements:
  - Customers view their 20 most recent orders and open details for one order.
  - Confirmed orders must not disappear after an incident within the committed scope.

Access patterns:
  - Q1: customerId -> 20 most recent orders, paginated by timestamp + ID.
  - Q2: orderId -> single order; verify ownership.
  - W1: create order; W2: controlled status transitions.

Invariants:
  - Cannot view another customer's orders.
  - Do not write duplicate orders when the API is retried with the same idempotencyKey.

Hypothesis:
  - Use one document per order and indexes for Q1, Q2.
  - Also evaluate a relational database if multi-entity transactions
    are central to the business domain.

Verification:
  - Do queries use indexes when data is large and skewed?
  - Does mixed read/write load meet the target p95?
  - On timeout/disconnect, do retries create duplicate orders?
  - Do backup and restore meet RPO/RTO?

Final decision: Not selected until verification results are obtained.
```

The ADR should also record the decision date, owner, evaluated alternatives, and reasons for rejecting each alternative. When business requirements change, update both the access patterns and the decision; do not merely add an index or a new store to treat symptoms.

## 9. Practice Exercise: Choosing a Store for a New Feature

A Java shipping management application requires three screens:

- Screen A: enter `shipmentId`, display current status and the 10 most recent shipping milestones.
- Screen B: enter `warehouseId` and date, list package scan events in chronological order with pagination; devices push events continuously.
- Screen C: find forwarding chains from one warehouse to another, potentially passing through multiple intermediate hubs, while excluding blocked routes.

**Instructions:** Before mentioning product names, write separately for A, B, and C: input key, output, filters, sorting, read/write frequency, required freshness, business invariants, and failure scenarios. Then propose *at most two candidates* for each screen and how to prove suitability.

**Reference guidance:**

- A is primarily a key lookup plus recent milestones; a durable data source plus a cache can be used if the benefit is measured. You must explain how stale the current status is allowed to be.
- B is a continuous write and read-by-`warehouseId`/time-range problem; partition design and retention may matter more than the store name. Load tests must include warehouses with unusually high traffic.
- C is primarily a relationship/path problem; a graph store is worth testing, but you must measure depth, traversed edge count, and performance when routes are densely connected.

No single product name can be deduced from these three descriptions alone. A good answer must prove that the model and actual operations satisfy the stated constraints.

## 10. What to Carry into the Next Design Step

Before implementing a Java driver or repository, the store selection document should cover: a prioritized list of read/write patterns, dominant query paths, correctness boundaries, retry and deduplication mechanisms, consistency/durability expectations, data distribution, load test metrics, recovery strategy, and reasons for accepting operational trade-offs.

**Core principle:** start from *what the business asks and writes*; define *what the system must answer and protect*; only then choose *a storage model and product capable of proving those guarantees*. A technology name is the output of the design process, not an input that replaces it.
