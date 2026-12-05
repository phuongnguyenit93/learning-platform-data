# Cluster, Nodes, and Data, Query, and Index Services in Couchbase

> **Chapter:** Couchbase Foundations  
> **Learning context:** Spring Data Couchbase — building the data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Distinguish **cluster**, **node**, and **service** from **bucket**, **scope**, and **collection**, and know which problem each concept solves.
- Explain the execution path of a **key-value (KV)** operation versus a **SQL++** query, and the distinct roles of the Data, Query, and Index Services.
- Read a multi-node cluster configuration and perform a basic assessment of fault tolerance, load distribution, and index requirements.
- Design an initial index for a query, use `EXPLAIN` to verify it, and understand consistency between KV writes and SQL++ reads.
- Map **Spring Data Couchbase** operations to the underlying Couchbase services to handle errors and optimize performance in the right place.

## 2. The Big Picture: Cluster, Nodes, Services, and Data

A **Couchbase cluster** is a group of Couchbase servers that jointly manage a dataset and processing services. A **node** is a server/instance participating in the cluster. Each node can run one or more **services**, such as Data, Query, and Index. Nodes exchange cluster information so applications can access the cluster through the SDK.

At the data organization layer, you will commonly encounter:

| Concept | Meaning | Example |
|---|---|---|
| **Cluster** | A group of nodes operating together and distributing services | Cluster for an e-commerce system |
| **Node** | A member of the cluster with CPU/RAM/disk and assigned services | `cb-1`, `cb-2`, `cb-3` |
| **Service** | A component executing a specific function: storing documents, processing SQL++, managing indexes, etc. | Data, Query, Index |
| **Bucket** | A data storage namespace with bucket-level resource, replica, and policy configurations | `shop` |
| **Scope** | A logical grouping of collections within a bucket | `sales` |
| **Collection** | A set of documents in the same business domain; each document has its own key | `orders`, `customers` |
| **Document** | A JSON record with a unique **document ID** within the collection | ID `order::1001` |

For example, the full path of a collection is `shop.sales.orders`, corresponding to bucket `shop`, scope `sales`, and collection `orders`. A document in this collection might contain:

~~~json
{
  "type": "order",
  "tenantId": "tenant-42",
  "status": "PAID",
  "createdAt": "2026-11-25T02:00:00Z",
  "total": 1490000
}
~~~

**Note:** `order::1001` is the *document ID* stored in metadata; it is not by default a JSON field inside the document. In SQL++, you can retrieve the ID using `META(o).id`.

The bucket/scope/collection hierarchy is how **data is organized**; cluster/node/service is how **processing is deployed**. A collection is not pinned to a single node: partitions of a bucket's data are distributed across the Data nodes.

## 3. The Three Core Services

### 3.1. Data Service — Storing and Accessing Documents by Key

The Data Service manages documents and KV operations such as `get`, `insert`, `upsert`, `replace`, and `remove`. A bucket's data is partitioned into **vBuckets** (logical partitions). At any given time, each vBucket has an **active** copy on one Data node; if the bucket is configured with replicas, replica vBuckets also exist on other nodes.

This enables Couchbase to:

- Distribute documents by key across multiple Data nodes and serve many KV operations in parallel.
- Recover operations when a Data node fails if an appropriate replica is available to take over.
- Move partitions when adding, removing, or rebalancing nodes.

The SDK routes KV requests directly to the node holding the active partition for that key, rather than sending all operations through a central server. The Data Service uses both memory and persistent storage to serve data; **you should not assume every document must reside completely in RAM**.

For example, `repository.findById("order::1001")` or `repository.save(order)` typically uses the KV path. When operating on a known ID, KV is usually much better suited than writing a SQL++ query just to look up that single document.

### 3.2. Query Service — Parsing and Executing SQL++

The Query Service receives **SQL++** statements (previously often referred to as N1QL), parses the syntax, generates an execution plan, accesses indexes/data as needed, and returns result rows. It enables querying by JSON fields, filtering, sorting, grouping, and joining data without knowing document IDs ahead of time.

For example: "Find the 20 most recent paid orders for tenant `tenant-42`" fits SQL++, because you need to filter by `tenantId` and `status`, and sort by `createdAt`.

The Query Service primarily acts as a **query coordinator**. It does not replace the Data Service as the document store, nor does it automatically guarantee a good index exists for every filter condition. A cluster can have multiple Query nodes to share load and improve availability.

### 3.3. Index Service — Organizing Indexes for Queries

The Index Service creates, updates, and serves **Global Secondary Indexes (GSIs)** on collections. It consumes the data mutation stream and builds index structures so the Query Service can locate matching documents without scanning all data.

Three concepts to distinguish:

- **Primary index**: can serve queries that lack a matching secondary index, but is usually resource-intensive if relied upon as a default under heavy load.
- **Secondary index**: indexes specific fields and expressions; should be designed from actual queries.
- **Covering index**: contains all the information needed for a query, avoiding the `Fetch` step of retrieving full documents from the Data Service in the corresponding execution plan.

**The Index Service serves SQL++**, and is not a prerequisite for `get(documentId)` over KV. Conversely, a typical SQL++ query may require a valid index for query planning; lacking a suitable index can cause the query to fail or choose a very expensive plan.

Some Couchbase editions or deployments also include Search, Analytics, or Eventing Services for specialized tasks. **Full-text Search** is not the same as the Index Service used for SQL++ GSIs.

## 4. Two Request Paths from Spring Data Couchbase

~~~mermaid
flowchart LR
    A["Application<br/>Spring Data / Couchbase SDK"]
    D["Data Service<br/>Documents and KV"]
    Q["Query Service<br/>SQL++ and planning"]
    I["Index Service<br/>GSI"]
    A -->|"get / upsert by ID"| D
    D -->|"KV result"| A
    A -->|"SQL++ query"| Q
    Q -->|"Index scan"| I
    I -->|"Indexed keys / values"| Q
    Q -->|"Fetch document if needed"| D
    D -->|"Document"| Q
    Q -->|"Result rows"| A
~~~

**The KV path:** once the document ID is known, the SDK determines the target vBucket and Data node. It does not need to go through the Query or Index Service.

**The SQL++ path:** the Query Service receives the statement and uses the selected index to locate matching data; depending on the plan, it may request full documents from the Data Service. With an appropriate covering index, that extra document fetch step may be unnecessary.

Practical consequence: increased KV latency may point to a Data node, partitioning, I/O, or network issue; whereas slow SQL++ requires inspecting the Query node, the **execution plan**, and Index Service health as well. You should not conclude "Couchbase is slow" from a single generic metric.

## 5. Distributing Services Across Nodes and Fault Tolerance

Couchbase allows placing multiple services together on a node (**multi-dimensional scaling**), or dedicating nodes to specific services when workloads grow. Consider an illustrative three-node cluster:

| Node | Example Services | Role |
|---|---|---|
| `cb-1` | Data, Query | Holds part of the data; handles SQL++ requests |
| `cb-2` | Data, Index | Holds part of the data; builds/serves GSIs |
| `cb-3` | Data, Query, Index | Holds data; adds Query and Index capacity |

This is only an **analytical example**, not a production configuration suitable for every workload. Resource sizing and node counts depend on data volume, query rate, SLAs, replicas, single-node failure tolerance, and other running services.

Scenarios to distinguish:

| Scenario | Potential Impact | Design / Mitigation |
|---|---|---|
| One **Data node** fails | Active vBuckets on that node can no longer be served from the old node | Configure data replicas and appropriate failover/recovery procedures |
| One **Query node** fails | SQL++ requests sent to that node are interrupted | Have other Query nodes so the SDK/application can reroute and retry cleanly |
| One **Index node** fails | Indexes located only on that node may become unavailable; SQL++ is affected | Configure index replicas or appropriate recovery mechanisms and verify takeover capability |
| Adding/removing Data nodes | Partitions may need to migrate; I/O, CPU, and network usage rise during transfer | Plan **rebalance**, monitor load, and maintain sufficient headroom |
| Spike in queries with `ORDER BY`/`JOIN` | Query/Index consume CPU and RAM and may trigger heavy fetches/sorts | Optimize queries, GSIs, covering indexes, service placement, and load limits |

**Data replicas** and **index replicas** are two separate configurations: document replicas do not automatically replace GSI replicas. Likewise, **rebalance** redistributes data/workloads across cluster members; **failover** shifts responsibility when a node can no longer serve requests. The two operations have different purposes and operational risks.

Replicas and failover also **do not replace backups**: accidental deletes, bad writes, or logic bugs propagate to replicas as well. Long-term data protection requires a dedicated backup/restore process and independent recovery testing.

## 6. SQL++ Example and Query-Driven Index Design

Suppose every document in `shop.sales.orders` has `type = "order"`. Business question: retrieve the 20 newest `PAID` orders for a tenant.

~~~sql
SELECT
    META(o).id AS id,
    o.status,
    o.createdAt,
    o.total
FROM `shop`.`sales`.`orders` AS o
WHERE o.type = "order"
  AND o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

The application passes parameters `tenantId = "tenant-42"` and `status = "PAID"`. Parameters separate input data from the statement and avoid manually concatenating SQL++ strings.

An initial index to consider:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `shop`.`sales`.`orders`(tenantId, status, createdAt)
WHERE type = "order";
~~~

How to read this design:

1. `tenantId` and `status` appear in equality predicates (`=`), narrowing the candidate set.
2. `createdAt` supports time-based access and can help reduce sorting overhead depending on the plan.
3. `WHERE type = "order"` creates a **partial index**: only documents matching that predicate are indexed. Queries intending to use this index must satisfy the corresponding predicate.
4. The plan may still require a `Fetch` to read `total` because that field is not in the index keys.

If this query is called very frequently, you can evaluate a broader covering index:

~~~sql
CREATE INDEX ix_orders_tenant_status_created_total
ON `shop`.`sales`.`orders`(tenantId, status, createdAt, total)
WHERE type = "order";
~~~

Do not create both indexes by default. A wider index consumes more storage and incurs higher update cost whenever documents change. Base the decision on read/write volume, statistics, and actual execution plans.

Use `EXPLAIN` to verify the plan:

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status, o.createdAt, o.total
FROM `shop`.`sales`.`orders` AS o
WHERE o.type = "order"
  AND o.tenantId = "tenant-42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

In the output, look for the chosen index name, scan operators, `Fetch`, `Order`, and distribution details if present. `EXPLAIN` shows the **plan**, while latency and resource metrics under realistic load confirm actual effectiveness. A query that runs fast on 100 documents does not prove it will scale to millions of documents.

**Common design mistakes:** creating a primary index just so every query "works" and ignoring scan cost; creating too many secondary indexes that slow down writes; or defining a partial index with `WHERE type = "order"` when the generated query omits the `type` predicate so the optimizer cannot use it.

## 7. Connecting with Spring Data Couchbase

Spring Data Couchbase provides document mapping, `CouchbaseRepository`, and `CouchbaseTemplate` to access Couchbase from Java applications. The Java abstraction layer does not eliminate the underlying service boundaries.

Example mapping a document to the `sales.orders` collection:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String status;

    @Field
    private String createdAt;

    @Field
    private Long total;

    // Constructors and getters/setters omitted to focus on mapping.
}
~~~

Example repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

Mapping to the architecture:

| Application Operation | Typical Execution Path | Key Considerations |
|---|---|---|
| `findById(id)` | KV → Data Service | Correct ID and collection; optimal for single-document lookup |
| `save(document)` / `deleteById(id)` | KV → Data Service | CAS/write durability, update conflicts, and TTL when needed |
| `findByTenantIdAndStatus(...)` | SQL++ → Query, Index, and possibly Data | Must have a GSI matching the query predicates **actually generated by Spring Data** |
| `CouchbaseTemplate` with custom queries | Depends on the API called | Operations by ID can use KV; field-based queries typically use SQL++ |

**Important detail:** Spring Data Couchbase may add a type discriminator predicate, commonly based on a field like `_class`. Therefore, the example index based on `type = "order"` above **may not match** an auto-generated repository query. Inspect the actual SQL++ executed, identify the `_class`/`type` predicates, create the matching index, and verify it with `EXPLAIN`. Field names, mappings, and configuration syntax should be checked against your project's Spring Data Couchbase version.

In a Spring Boot application, connections are typically configured via the cluster connection string, credentials, and bucket; the SDK discovers cluster nodes/services automatically. When using Couchbase Capella or TLS, use the endpoint and connection mechanism provided by your deployment environment. Never hardcode real passwords in source code.

## 8. Consistency: Why a Just-Written Document May Not Appear in SQL++

This is a common source of confusion when moving from relational databases to Couchbase.

- Once a KV write is acknowledged, the data has been processed according to the selected durability level. KV reads by exact document ID read directly through the Data Service.
- GSIs are updated asynchronously from the data mutation stream and can **lag slightly** behind KV writes. Therefore, a SQL++ query using the default consistency mode may not yet return a newly written document.
- The Query Service supports **scan consistency** levels. `not_bounded` prioritizes low latency; `request_plus` waits for indexes to catch up with mutations made before the query request started, usually trading off extra wait time. `at_plus`/mutation-state offers a more targeted option in APIs that support it.

Example with the Couchbase Java SDK illustrating the query option:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

cluster.query(
    "SELECT META(o).id AS id FROM `shop`.`sales`.`orders` AS o " +
    "WHERE o.tenantId = $tenantId",
    queryOptions()
        .parameters(
            com.couchbase.client.java.json.JsonObject.create()
                .put("tenantId", "tenant-42"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS));
~~~

This is an **SDK** example to clarify the consistency property; when using Spring Data, choose the corresponding API/configuration for your version. `request_plus` does not turn a sequence of operations into a transaction, nor does it replace CAS version locking.

Additionally, distinguish these concepts:

- **CAS (Compare-And-Swap)**: a version token used to detect/control concurrent updates on a document.
- **TTL/expiry**: defines document lifetime; expired documents affect Data and subsequently indexes/queries.
- **Durability**: the guarantee level at which writes are acknowledged across replicas/disk according to policy.
- **Transaction**: a mechanism for multi-document operations requiring atomicity; comes with its own requirements and overhead.

These topics relate to data access layer design, not replacement capabilities of the Query or Index Service.

## 9. Operations and Service-by-Service Monitoring

When tuning a system, map symptoms to the right layer:

| Symptom | Where to Check First | Diagnostic Questions |
|---|---|---|
| Slow `get`/`upsert` | Data nodes, network, capacity/I/O, KV queues | Is latency high on one key/vBucket or cluster-wide? Is a rebalance/failover running? |
| Slow SQL++ query | Query Service, `EXPLAIN`, Index Service | Is there an overly broad scan, heavy `Fetch`, heavy sort, or missing index? |
| Write succeeded but query misses it | Scan consistency, GSI catch-up progress | Is the query using `not_bounded` when it needs `request_plus`? |
| Write throughput drops after adding indexes | Index Service and Data resources | Are there too many indexes, overly wide indexes, or mutation backlogs? |
| Query errors after node loss | Query/Index availability, routing, replicas | Are standby Query nodes and active index replicas available? |

Useful metrics include: KV operation latency; CPU/RAM/disk per node type; data and replica sizes; query count, timeouts, and slow queries; per-operator execution time; GSI status/mutation lag; and rebalance progress. Do not blindly scale up resources before identifying which service is the bottleneck.

**Basic configuration rules:**

1. Enforce role-based access control (RBAC): application accounts should only have the read/write or query permissions they need; index creation should use appropriate administrative privileges.
2. Size data replicas, index availability, and Query node counts according to explicit fault-tolerance goals; test single-node unavailability scenarios.
3. Monitor resources during concurrent rebalance, index builds, and live traffic; all of these can be heavy workloads.
4. Prefer KV for ID-based access; use SQL++ and GSIs for attribute-based queries; design indexes from real queries.
5. Use TLS/appropriate endpoints, monitoring, backups, and restore drills as part of your operational design.

## 10. Scenario Exercises

**Scenario A — choosing the access path.** An endpoint `GET /orders/order::1001` receives a specific ID and only needs the document body. Would you choose `findById` or SQL++ `WHERE META().id = ...`? **Hint:** `findById` uses KV, avoiding unnecessary Query/Index planning overhead.

**Scenario B — a slow listing API.** An API filters by `tenantId` and `status`, and sorts by `createdAt`. Use `EXPLAIN` to inspect the selected index and `Fetch`/`Order` operators. Propose an appropriate index, check whether Spring Data's actual query includes `_class`, and benchmark on a sufficiently large dataset.

**Scenario C — read after write.** The application calls `save(order)` successfully, but an immediate `findByTenantIdAndStatus(...)` call does not yet see the order. Explain why this can be caused by GSI update lag; consider `request_plus`/mutation-state for flows requiring immediate visibility, or KV lookup by ID if the ID is already known.

**Scenario D — losing a node.** A cluster has three Data nodes but only one Index node. When the Index node fails, KV operations may continue working while SQL++ queries fail because no index copy is available. Explain why increasing bucket replicas alone does not fix the Index Service outage and propose a way to increase index availability.

## 11. Self-Check Questions

1. **How does a node differ from a bucket?** A node is an infrastructure member running services; a bucket is a logical data space distributed across Data nodes.
2. **Does the Query Service store all documents?** No; the Data Service manages data storage, while the Query Service coordinates queries and fetches documents from Data when needed.
3. **Does every read operation require a GSI?** No; `get` by ID uses KV. SQL++ queries by attributes typically require a matching GSI.
4. **Why doesn't adding an Index node necessarily speed up `get(id)`?** `get(id)` does not use the Index Service.
5. **Why might SQL++ miss a newly written document?** The GSI may not have finished updating yet; you need to understand query scan consistency.
6. **Do vBucket replicas replace index replicas and backups?** No; those are three distinct mechanisms serving different purposes.

Once you understand the distinction between **Data for storage/KV**, **Query for SQL++ execution**, and **Index for narrowing query scope**, you will know whether to tune repositories, queries, indexes, or cluster topology when building a Couchbase data access layer with Spring Data.
