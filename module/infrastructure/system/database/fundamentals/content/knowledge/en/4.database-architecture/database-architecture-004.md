# Centralized and Distributed Databases: Scope of Responsibilities

When an application has only one database server, most reads and writes go to the same place. However, when data is stored across multiple machines or geographic regions, the system must answer additional questions: **where does each record live, where are writes allowed, how do replicas synchronize, and what happens if nodes cannot communicate with one another?**

That is the central difference between **centralized database architecture** and **distributed database architecture**. This lesson not only distinguishes server counts, but also clarifies the **scope of responsibilities**: which tasks sit inside a DBMS, which require coordination across nodes, and which the application and operations team must actively handle.

After this lesson, you can:

- Describe how data is stored, accessed, and managed in centralized and distributed architectures.
- Distinguish **replication** from **sharding/partitioning**.
- Identify the scope of transactions, consistency, authorization, backups, and failure handling in each architecture.
- Explain trade-offs in latency, scalability, availability, and operational complexity.
- Analyze real requirements to choose an appropriate architecture rather than assuming "more machines is better."

## 1. Running Example: An Order Service Across Two Regions

A retail system operates in Hanoi and Ho Chi Minh City. Every day, customers browse products, place orders, and track delivery statuses. Staff in both regions update inventory; management needs to view nationwide total revenue.

Suppose initially all services connect to a single relational database in one data center. As traffic grows, operations plans to add servers and place data closer to users in each region.

Key requirements may differ:

| Task | Data Requirement | Architectural Consequence |
|---|---|---|
| Customer views product description | Tolerates a short, controlled update delay | Can use caching or read replicas if business rules allow. |
| Customer orders the last remaining unit | Must never confirm two orders buying the same inventory unit | Must coordinate checks and updates on a write source with proper concurrency control. |
| Customer just updated shipping address | Must see the new address on the next confirmation screen | Needs an appropriate consistency guarantee for *read-your-writes* flows. |
| Management views nationwide revenue | Can tolerate summary reports delayed by a few minutes | Can aggregate data from regions into a reporting warehouse via batch/streaming. |
| Data center experiences an outage | System must have a verified recovery plan | Must define failover capability, backups, restoration, and data-loss limits. |

The decisive point is not just where servers are placed, but **who is responsible for guaranteeing each requirement** when data flows across one or multiple locations.

## 2. Centralized Databases: One Primary Data Management Point

### 2.1. Concept and Operation

In a **centralized database** architecture, data is logically managed at **a central database system**. In its simplest form, one DBMS server stores the primary data, receives queries, and executes transactions; many applications or users can access it over a network.

```mermaid
flowchart TD
    A["Hanoi Website"] --> S["API / Application Services"]
    B["Ho Chi Minh City Website"] --> S
    C["Warehouse Staff"] --> S
    S --> D[("Central Database")]
    D --> K["Backup / Recovery"]
```

**Centralized does not mean all users and applications sit on the same machine.** One DBMS can serve thousands of connections from different hosts while still relying on one primary data source and a relatively unified transaction coordination boundary.

We should also separate **data architecture** from **infrastructure deployment**: a centralized database can be deployed with redundancy, standby servers, and fault-tolerant storage. Thus, saying "centralized always means one machine with no redundancy" is overly simplistic. Still, if all write capability depends on a single site or cluster with no independent recovery path, a shared outage there can affect the entire system.

### 2.2. Scope of Responsibilities in a Centralized Model

When all related data is coordinated by one DBMS, many rules can be enforced directly within **a single transaction scope**:

- **Schema and constraints:** tables, primary keys, foreign keys, `UNIQUE`, `CHECK`, and integrity rules.
- **Concurrency coordination:** locking or multi-version concurrency control (MVCC), depending on the DBMS and isolation level.
- **Transactions:** coordinating multiple changes within the same DBMS to `COMMIT` or `ROLLBACK`.
- **Queries:** planning `JOIN`s, filtering, sorting, aggregation, and index usage.
- **Operations:** technical access permissions, connection management, load monitoring, backups, and restoring the primary data source.

For example, if `orders`, `order_items`, and `products` all live in the same transactional database, the application can **deduct inventory and create the order in a single transaction**. However, calling an external payment API or sending an email does not automatically become part of that DBMS transaction. Transaction boundaries must match the participating systems, not merely the presence of a single "Place Order" button in the UI.

### 2.3. Strengths and Limitations

**Common strengths:**

- Easy to reason about where authoritative data is stored and updated.
- Simpler to execute multi-table transactions, foreign-key constraints, and joins within one DBMS.
- Less need to solve cross-node data routing and multi-replica synchronization.
- Operational control can be simpler at small and medium scales.

**Limitations to account for:**

- The capacity of a central node/cluster is finite; CPU, RAM, and storage cannot scale infinitely.
- Users far from the central site may experience higher network latency.
- An outage at the central location can cause widespread disruption without adequate redundancy and recovery plans.
- Maintenance, upgrades, and recovery must be planned to minimize impact on dependent services.

A centralized architecture is sensible when data is tightly interconnected, transactions require high consistency, scale fits system capacity, and the team can operate it reliably.

## 3. Distributed Databases: Multiple Nodes Managing One Data System

### 3.1. Concept and Structure

A **distributed database** is a data system whose parts or copies are stored across **multiple nodes** and organized so applications can access them as an interconnected system. Nodes can sit in the same data center, across availability zones, or across geographic regions.

```mermaid
flowchart TD
    APP["Order Service / API"] --> G["Routing / Data Coordination Layer"]
    G --> H["Hanoi Node/Cluster"]
    G --> M["Ho Chi Minh City Node/Cluster"]
    H <-->|"sync or coordinate"| M
    H --> BH["Hanoi Regional Backup"]
    M --> BM["HCMC Regional Backup"]
```

This diagram is an **architectural illustration**, not a claim that every distributed DBMS has a central router or direct node-to-node links. Some systems manage data placement automatically and route queries to the right node; others require the application to choose connection endpoints or shard keys.

Ways data is distributed include:

- **Replication:** maintaining multiple copies of the same data, e.g., for read scaling, redundancy, or recovery. Requires mechanisms to decide where writes go and how copies synchronize.
- **Horizontal sharding:** dividing records into separate subsets, e.g., orders for customer group A on shard 1 and group B on shard 2. Each shard holds a subset of the data.
- **Combining sharding and replication:** each shard has multiple replicas for fault tolerance. Common in large-scale systems, though routing and coordination become more complex.

Do not assume **distributed = always splitting every table into pieces**. A system can replicate the full dataset across many nodes; another might shard only large datasets. These choices address different goals and carry distinct trade-offs.

### 3.2. Replication Does Not Automatically Scale Writes

Consider a model with **one primary/leader node** and two **follower/replica** copies:

```mermaid
flowchart LR
    W["Writes"] --> P[("Primary")]
    P -->|"replication"| R1[("Replica 1")]
    P -->|"replication"| R2[("Replica 2")]
    Q["Read requests"] --> R1
```

Replicas can serve read queries, offloading the primary in appropriate cases. Yet if all writes still go through `Primary`, **write capacity does not automatically scale with replica count**. With **asynchronous** replication, replicas can lag behind the write source; reading immediately after a write may temporarily return stale data. With synchronous replication or quorum acknowledgments, write success criteria and latency change; verify the specific DBMS behavior.

Replication is also not an independent backup: accidental deletes or erroneous updates quickly propagate to replicas. **Backups are still essential**, alongside practiced restore procedures.

### 3.3. Sharding Splits Data and Load, but Increases Coordination Cost

Suppose `customer_id` is chosen as the shard key. An illustrative split is:

```text
Shard A: customer_id 1 ... 499999
         customers, orders, order_items for group A

Shard B: customer_id 500000 ... 999999
         customers, orders, order_items for group B
```

In real deployments, designers may use hashing, ranges, region lists, or another strategy; which tables are co-located and how automatic coordination is depends on the technology. The example assumes order data can be **placed near the corresponding customer data** so most single-customer transactions stay within one shard.

When querying orders for `customer_id = 120`, the router only needs Shard A. Conversely, a report for **total revenue across all customers** may have to read multiple shards and aggregate results. If customer traffic is highly uneven, one shard can overload while others stay idle; this is the **skew / hot shard / hot key** problem.

Choosing a **shard key** strongly affects performance and transaction scope. A key ideal for one query pattern may not suit others. Changing the shard key after accumulating large data volumes can require moving data and updating routing logic; a safe migration strategy is needed.

## 4. How Does the "Scope of Responsibilities" Change?

In a centralized architecture, many decisions stay inside one DBMS. In a distributed architecture, several responsibilities must **expand from a single node to multiple nodes**. Automation depends on the product: some distributed DBMSs handle these natively, whereas custom architectures require the application or data platform to handle part of them.

| Scope | Centralized | Distributed | Additional Questions to Solve When Distributed |
|---|---|---|---|
| **Data location** | Primary data lives in one central system. | Data may span multiple shards or have multiple copies. | Which node owns a record, and how is routing metadata updated? |
| **Reads** | Queries usually run inside one DBMS. | May read from nearest node, replica, or multiple shards. | How fresh is the read, and how are cross-shard queries merged? |
| **Writes** | DBMS coordinates writes on data it manages. | Must define where writes are authorized and how replicas receive changes. | What prevents conflicting writes, duplicate writes, or lost updates? |
| **Transactions** | Multi-table transactions typically run inside one DBMS. | One transaction may touch multiple shards or services. | Are distributed transactions supported, and at what cost and limits? |
| **Consistency** | Relies on central system transaction and isolation rules. | Must also account for sync timing and visibility across replicas. | After a write, what values do other readers see and when? |
| **Failures** | Mainly monitors central node/cluster and dependencies. | Individual nodes can fail, links partition, quorum can be lost, or data can diverge. | When to fail over, when to halt writes, and how to recover? |
| **Security** | Manages credentials and secrets for the central system. | Permissions, identities, and transport must be protected across nodes and regions. | Do any nodes or replicas hold data beyond permitted boundaries? |
| **Backup/recovery** | Restores central source to a chosen point. | Restores multiple nodes/shards plus consistent routing metadata. | How to capture and restore a sufficiently consistent global state? |

### 4.1. Separating Responsibilities of DBMS, Application, and Operations

| Component | Example Responsibilities |
|---|---|
| **DBMS or distributed platform** | Store records, maintain supported indexes/constraints, write logs, replicate/route per product capabilities, and provide documented transaction and consistency semantics. |
| **Application** | Authenticate users, check business permissions, choose operations needing strong consistency, handle timeouts/retries/idempotency, guard order workflows, and interpret success or ambiguous outcomes. |
| **Data design & operations team** | Choose models and shard keys, configure replication, monitor lag and load, manage infrastructure permissions, test failovers, run backups and restores, and set RTO/RPO targets. |
| **Business owner** | Decide which operations tolerate staleness, acceptable data-loss risk, and what "successful order" means. |

**There is no universal boundary across all DBMSs.** One distributed DBMS may natively handle cross-shard transactions; a homegrown sharded setup may force the application to coordinate multiple statements and handle partial failures. Therefore, read documentation, test real failure modes, and document the guarantees each layer provides.

## 5. Transactions and Consistency: Where Discrepancies Arise Most Easily

### 5.1. Single-Node vs. Multi-Node Transactions

In an ACID-capable relational database, a single transaction ensures related changes either all succeed or all roll back within the DBMS's coordination scope. For instance, if orders and inventory live on the same shard:

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND warehouse_id = :warehouse_id
  AND available >= :quantity;

-- Application checks affected row count:
-- 0 rows: ROLLBACK and report insufficient stock.
-- 1 row: insert order and order items, then COMMIT.

-- INSERT INTO orders (...);
-- INSERT INTO order_items (...);

COMMIT;
```

This is **illustrative SQL** showing transaction scope; `:parameter` markers and conditional checks are handled by the application/driver. The application must ensure `quantity > 0`, bind parameters safely, and call `ROLLBACK` on error. Inventory deduction must use proper DBMS concurrency semantics, not a stale quantity read from cache earlier.

If `inventory` is on Shard A and `orders` is on Shard B, **two independent `COMMIT`s do not automatically form an atomic transaction**. Inventory deduction could succeed while order creation fails. This marks a major shift in *scope of responsibility*: the system must design coordination or accept and handle intermediate states.

### 5.2. Common Coordination Mechanisms

- **DBMS-supported distributed transactions:** some systems offer transactions across multiple shards or nodes, using coordinators, multi-phase commit protocols, and consensus algorithms to maintain state; network cost, wait times, and failure limits must be evaluated.
- **Two-phase commit (2PC):** a coordinator asks participants to prepare, then issues `COMMIT` or abort. 2PC can coordinate atomic commit when participants and durable logging support it, yet **it does not automatically keep the system always available**; failures or partitions can leave participants blocked awaiting a decision. Also, 2PC is not synonymous with a consensus algorithm.
- **Saga or compensating actions:** splits a workflow into local transactions with compensating steps if a later step fails, such as releasing reserved stock. This achieves **workflow-level consistency**, not atomic ACID rollback; intermediate states can be visible and compensations themselves can fail.
- **Co-locating by data boundary:** placing data frequently updated together in the same shard or transaction boundary to minimize distributed transactions, where queries and real load distribution allow.

In many systems, **reducing cross-node transactions through data design** is simpler than coordinating remote operations everywhere. Still, you cannot force all data into one shard if doing so violates load and partitioning needs.

### 5.3. Replica Consistency and Transaction Isolation Are Different Concepts

Two questions are frequently conflated:

1. **Consistency across replicas:** after a node writes, when do other nodes observe the new value? Systems may provide strong reads/writes (e.g., globally ordered commits for supported operations) or asynchronous replication leading to **eventual consistency** if the system continues operating and updates propagate successfully.
2. **Isolation between transactions:** when two transactions run concurrently, how is one allowed to see or affect the other's changes? Isolation levels such as `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` have definitions and implementation details specific to each DBMS.

A read replica can lag even after a transaction has `COMMIT`ted on the primary. Conversely, running a transaction at a high isolation level does not automatically update distant replicas immediately.

Consider a **read-your-writes** flow: a customer updates their shipping address and opens the confirmation screen. If the app routes the read to a lagging replica, the screen may show the old address. Depending on the DBMS, solutions include reading from the write source, using session/version tokens representing the written state, or waiting for a replica to reach the required log position. Responsibility belongs to **both DBMS mechanisms and how the application selects read sources**.

### 5.4. CAP: Understanding Network Partitions Accurately

In a distributed system experiencing a **network partition**, the CAP theorem states that a system cannot simultaneously guarantee both:

- **Consistency (C in CAP's sense):** operations appear as if executed on a single copy in a valid order, commonly formalized as *linearizability*.
- **Availability (A in CAP's sense):** every request to a non-failing node receives a non-error response without hanging indefinitely.
- **Partition tolerance (P):** the system continues operating despite communication breaks between subsets of nodes.

When links between nodes break, a system prioritizing the prevention of inconsistent writes may **reject or delay** some requests; a system prioritizing continued service may allow operations on multiple sides and **reconcile conflicts** once connectivity returns. Trade-offs depend on the specific operation, configuration, quorum, and design; avoid simply labeling a DBMS "always CP" or "always AP" under all conditions.

In particular, **C in CAP is not the "Consistency" in ACID**. Nor does CAP replace evaluating **latency**, isolation levels, network costs, or data-loss risks. Ask specifically: "during a network outage, will an order placement be accepted, rejected, or blocked?" rather than merely asking "which CAP category" a system falls into.

## 6. Distribution Changes Failure Handling and Operations

### 6.1. Failures to Distinguish

| Failure | Possible Impact | Handling Responsibility |
|---|---|---|
| A read replica goes down | Some read queries fail or route elsewhere. | Routing/DBMS mechanisms and app need appropriate timeouts and retries. |
| Primary write node fails | Writes may pause while determining the new authorized writer. | Election/failover and operations must prevent multiple nodes from writing unlawfully. |
| Inter-region network drops | Nodes stay alive yet cannot communicate. | Consistency policies, quorum, and availability rules determine which operations continue. |
| One shard overloads | Queries for that key group slow down even while other shards have headroom. | Sharding design, load monitoring, rebalancing, or handling *hot keys*. |
| Erroneous business update/delete | Mistake can replicate across multiple nodes. | Independent backups, access controls, audit logs, and recovery procedures. |
| Misrouted data location | Reads miss records or writes hit an unauthorized place. | Sharding metadata, routing update mechanisms, and application checks. |

**A server still running does not mean the service is healthy.** A node may be up yet network-isolated, stripped of write authority, lagging in replication, or unable to satisfy commit conditions. Monitoring must reflect **actual business health** alongside technical node metrics.

### 6.2. Preparing System-Wide Backup and Recovery

Operations and business owners must agree on:

- **RPO (Recovery Point Objective):** how much data loss (measured in time) is acceptable after an outage?
- **RTO (Recovery Time Objective):** how fast must service be restored?
- **Recovery scope:** one shard, one replica, one region, or the entire dataset plus routing metadata?
- **Post-recovery consistency:** do orders, order items, payments, and related events remain aligned?

If each shard is backed up at different times, combining those backups can create an **inconsistent cross-shard state** when cross-shard transactions or references exist. Some DBMSs provide globally consistent snapshots and point-in-time recovery; verify tools and limits per product. Only **restore drills** reveal whether a process truly meets RTO/RPO targets.

### 6.3. Authorization, Sensitive Data, and Regional Boundaries

When data spans multiple regions, specify which replicas are allowed to hold which fields. For instance, warehouse staff should only access delivery information needed for their work; a reporting app should not default to having permissions to edit customer addresses. Beyond SQL or DBMS privileges, the application must verify user authorization for each specific order.

Replication also increases the number of locations holding sensitive data. Data protection, residency, and retention requirements must be assessed within the organization's context and applicable regulations. Never treat "placing a server in another region" as purely a speed optimization.

## 7. Choose Architecture by Needs, Not Server Count

### 7.1. Guidance Comparison Table

| Criterion | Centralized | Distributed |
|---|---|---|
| **Initial complexity** | Usually lower; easier to track one primary source. | Higher due to routing, synchronization, node roles, and network error handling. |
| **Transactions on related data** | Convenient when all data sits in one DBMS transaction scope. | Depends on data placement and cross-node transaction support. |
| **Read scaling** | Can optimize queries, scale hardware up, or add read replicas. | Can scale with replicas, caches, and distributed queries if supported. |
| **Write scaling** | Often bounded by primary write source or central cluster capacity. | Can distribute write load across shards; coordination and skew are risks. |
| **Regional latency** | Distant users may incur higher network latency. | Can place data near users, though cross-region sync writes/reads increase latency. |
| **Fault tolerance** | Needs explicit redundancy and recovery; a central site can be a shared failure point. | Can tolerate individual node or zone failures if configured well; partitions introduce consistency/availability trade-offs. |
| **Data management** | Convenient centralized control and single-system backups. | Must track multiple shards, replicas, and consistent recovery mechanisms. |

There is no universal rule that distributed architectures are safer, faster, or cheaper. More servers improve some fault-tolerance aspects while introducing **coordination latency**, **misconfiguration risks**, and **operational costs**. Placing multiple nodes in the same failure domain also fails to protect against domain-wide outages.

### 7.2. Practical Selection Process

1. **Document business rules:** which operations must be immediately accurate, and which tolerate delayed sync? E.g., never oversell stock, while reports may lag by minutes.
2. **Measure current and projected load:** transactions/sec, read/write ratio, storage size, growth rate, common queries, and regional latency.
3. **Define transaction boundaries:** which objects are regularly updated together? Can they stay in one consistent write scope?
4. **Clarify operational targets:** RTO, RPO, access permissions, data residency, budget, team skills, and incident management costs.
5. **Choose the simplest solution meeting goals:** before sharding, consider indexing, SQL tuning, connection pooling, appropriate caching, vertical scaling, and read replicas where valid.
6. **Test failure scenarios:** network drops, replica lag, duplicate writes, failover, snapshot restore, and cross-shard queries; measure both correctness and latency.

### 7.3. Three Candidate Options for the Retail System

**Option A — One central DBMS with backups and redundancy.** Fits when load stays within bounds, most transactions touch shared data, and read/write speeds are adequate across both regions. Measure inter-region latency and test central recovery plans.

**Option B — Central write source with read replicas.** Fits when read volume surges; reading product catalogs or reports from replicas reduces load. The application must pick read sources matching freshness needs, especially right after writes.

**Option C — Order data sharded by customer group or region, with redundant replicas.** Fits when write scale and latency force load splitting. Must handle customers moving regions, nationwide reporting, shared inventory, and cross-shard transactions. Prefer shard boundaries where most orders execute locally.

These are **architectural options to evaluate**, not a mandatory "A → B → C" roadmap for every company. Real choices must rest on metrics and business constraints.

## 8. Scenario Exercises and Self-Check

**Scenario 1 — Reading stale data after an update.** A customer updates their shipping address, the API returns success, yet the confirmation page shows the old address because it reads from a replica. Is the bug necessarily a failed write transaction?

**Hint:** No. The replica may be lagging. Verify the write on the authoritative source and account for *read-your-writes*. The app can route reads to the write node or wait for the replica to reach the written version, depending on the DBMS.

**Scenario 2 — Writing across two shards.** Orders live on Shard A, inventory records on Shard B. The app runs `COMMIT` on A, then `COMMIT` on B. If B fails, will a subsequent `ROLLBACK` on A undo changes already committed on A?

**Hint:** No. A completed `COMMIT` on A is not undone by rolling back another transaction. You need supported distributed transactions or a compensating workflow that handles intermediate states in a controlled way.

**Scenario 3 — Network partition.** Two regions lose connectivity. Nodes in both regions remain running. Can both safely accept all writes to the same record without conflict risk?

**Hint:** No. You must define write authority, quorum, or conflict-resolution rules according to system design. If strong consistency is prioritized, some requests may be rejected or delayed until commit conditions are met.

**Scenario 4 — Choosing a shard key.** A platform has a few enterprise customers generating most transactions. If you shard by `customer_id`, what is the risk?

**Hint:** Large customers can create *hot shards*; data and load distribute unevenly. Measure per-key load, consider splitting large-tenant key ranges or choosing a different sharding scheme, and assess transaction impact.

**Scenario 5 — Replication and backup.** A system has three replicas, and an erroneous delete replicates to all three. Why can three replicas not be treated as three independent backups?

**Hint:** Replication normally propagates technically valid operations even when business-wise wrong. You need independent backups, version retention policies, proper privileges, and verified point-in-time recovery prior to the deletion.

**Scenario 6 — Defining scope of responsibility.** A team believes "a distributed DBMS will automatically fix all retry errors." After an order-creation request times out, the app does not know if the transaction succeeded. Can it safely resend the order request as a brand-new operation with no checks?

**Hint:** No. A timeout can leave an **indeterminate outcome from the application's viewpoint**. Use unique request IDs, deduplication constraints, status lookups, or idempotency mechanisms; check DBMS guarantees before choosing a retry strategy.

## Summary

In a **centralized database**, one central DBMS typically coordinates tables, queries, and transactions within a unified scope. In a **distributed database**, data and processing responsibilities span multiple nodes: you must route records, replicate or shard data, coordinate transactions, define consistency levels, manage network failures, and recover the system.

Moving from centralized to distributed **changes the system's guarantee boundaries**, not merely its server count. Determine upfront **which data source is authoritative, which operations must be immediately accurate, which nodes transactions traverse, how the app handles uncertain outcomes, and who owns operations during outages**. These questions connect database architecture to foundational topics: relational/non-relational models, keys and integrity constraints, SQL, transactions, concurrency, indexing, and long-term data management.
