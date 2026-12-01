# NoSQL Glossary Map: Key, Record, Document, Partition, Replica, and Cluster

When working with NoSQL, the same piece of data can be viewed at multiple levels: the application identifies an entity by a **key**, stores the entity's content as a **record** or **document**, the system places data into a **partition**, creates **replicas** for fault tolerance, and operates nodes within a **cluster**. These six concepts are closely related yet answer six distinct questions.

After this lesson, you will be able to read a NoSQL architecture description and identify: which entity is being stored, which key is used for identification or routing, where the data resides, how it is replicated, and which machines cooperate to operate the database.

## 1. Seeing the Whole Picture Before Diving Into Each Term

Suppose an e-commerce application stores an order with ID **order-1001**, belonging to customer **customer-07**. From a logical perspective, it is an order. From a distributed systems perspective, this order must be routed to a storage location and may then be replicated to other nodes.

~~~text
Application
  |
  | Write order: orderId = order-1001, customerId = customer-07
  v
Record identifier key: orderId
  |
  v
Record / document: order content
  |
  | Use partition key: customerId
  v
Partition P1: data group the system routes to
  |
  +--> Replica of P1 on node B
  |
  +--> Replica of P1 on node C

        CLUSTER = nodes and coordination mechanisms operating the data
~~~

This diagram is one **illustrative** deployment, not a mandatory architecture for every NoSQL engine. A system may store all data on one machine, partition data differently, or avoid a leader/follower model altogether.

| Term | Question the Term Answers | Thinking Level |
| --- | --- | --- |
| **Key** | How do we identify or locate the right data? | Identification and access |
| **Record** | What information does a single logical unit of data hold? | Data model |
| **Document** | How is a record represented as a structure of fields, nested objects, and arrays? | Document model |
| **Partition / Shard** | Into which parts is data divided, and which part receives a request? | Data distribution |
| **Replica** | What additional copies of the same data exist to serve reads and tolerate faults? | Data replication |
| **Cluster** | Which nodes coordinate to provide a single database system? | Deployment and operations |

A helpful principle: **key and record** describe how the application views data; **partition, replica, and cluster** mainly describe how the system organizes and operates data. **Document** is a common record representation in NoSQL.

## 2. Key: Identification Differs from Routing

The word *key* appears in many places. Not every key performs the same job.

### 2.1. Identifier Keys and Primary Keys

An **identifier key** is a value used to look up an entity, such as order ID **order-1001**. In the key–value model, the system maps a key to a value; in a document database, each document typically has an identifier field.

~~~text
Key:   order:1001
Value: { customerId: "customer-07", total: 350000, status: "PAID" }
~~~

A **primary key** is the set of fields used by the DBMS as a unique identifier within a defined scope. Depending on the product and declaration, that scope can be a collection, table, partition, or another boundary. A primary key is sometimes a single field and sometimes a **composite key** made of multiple fields.

Example of a composite key:

~~~text
Primary key of an order line = (orderId, lineNumber)

(order-1001, 1) -> product A
(order-1001, 2) -> product B
~~~

Here **orderId** can repeat because the pair **(orderId, lineNumber)** forms the complete identifier.

### 2.2. Partition Keys and Sort Keys

A **partition key** is used to determine which distributed portion data belongs to. For example, the system can use **customerId** so that orders from the same customer are routed to the same partition in this illustrative model. A partition key is **not automatically a unique identifier**: one customer can have many orders.

A **sort key (or clustering key/column, depending on the engine)** helps distinguish or order items *within* the same partition key group. For example, grouping by **customerId** and sorting by **createdAt** to fetch recent orders. Naming and uniqueness rules for key pairs depend on the specific DBMS.

| Key Role | Example | Meaning |
| --- | --- | --- |
| Order identifier key | **orderId = order-1001** | Points to the order the application wants to process |
| Single-field primary key | **orderId** | Can enforce uniqueness within the configured scope |
| Composite primary key | **(orderId, lineNumber)** | Distinguishes individual product lines of an order |
| Partition key | **customerId = customer-07** | Determines the data group / routing target |
| Sort key | **createdAt** | Enables ordering or range queries within a group, if supported |
| Secondary-indexed field | **status** | Supports lookup by an attribute; not inherently a primary or partition key |

**An index is not synonymous with a key.** An index is a structure that assists queries. A field can be indexed without participating in identification or partitioning. Conversely, an engine may automatically index the primary key. Always check the product's specific mechanism.

### 2.3. Key Selection Must Follow Query Operations

Suppose two common operations are:

1. Fetch details of a single order by **orderId**.
2. List a customer's orders by **customerId** and time.

The design needs to support both order uniqueness and an efficient path for customer queries. Using only **orderId** as the partition key may distribute writes well, but does not automatically help list all orders for one customer. Using only **customerId** groups a customer's orders conveniently, yet a very large customer risks creating a **hot partition**. Sometimes you need a secondary index, a separate query-specific table/document representation, or a finer-grained grouping strategy.

Never assume that simply having a field named **id** means a distributed system partitions data by that field.

## 3. Record: A Logical Unit of Data

**Record** is a general term for a unit of information that an application stores and processes. For example, an order record contains the order ID, buyer, status, item list, and total amount. It is a logical concept; which machine it resides on is a separate matter.

Across database families, equivalent units have different names and shapes:

| Data Model Family | Common Unit | Mental Image |
| --- | --- | --- |
| Key–value | **key → value** pair | A cart key pointing to cart contents |
| Document | **Document** | An order object with nested fields and arrays |
| Wide-column | **Row**, **partition**, and associated cells/columns | Data organized by partition key and clustering keys |
| Graph | **Node**, **edge** with properties | A customer linked to orders or products |

Not every NoSQL engine calls its data unit a **record**. We use this term for conceptual discussion, then adopt the exact terminology when reading product documentation.

**One record does not necessarily correspond to one file, one disk page, one partition, or one machine node.** Many records typically live together inside a single partition, while one partition may reside on multiple nodes because it is replicated.

## 4. Document: A Flexibly Structured Record

In a **document database**, the central storage unit is a **document**. Documents are commonly represented as JSON-like structures: field name–value pairs, nested objects, and arrays. Some systems store them in dedicated binary formats like BSON; JSON is used here for readability.

~~~json
{
  "_id": "order-1001",
  "customerId": "customer-07",
  "createdAt": "2026-11-14T08:00:00Z",
  "status": "PAID",
  "shippingAddress": {
    "city": "Da Nang",
    "country": "VN"
  },
  "items": [
    { "sku": "book-01", "quantity": 2, "unitPrice": 100000 },
    { "sku": "pen-02", "quantity": 3, "unitPrice": 50000 }
  ],
  "total": 350000
}
~~~

In this example, both shipping details and line items are represented inside **a single order document**. This is advantageous if the UI mainly loads complete order details together.

Documents have several traits worth remembering:

- **Entity-oriented organization:** related fields sit close together, including arrays and nested objects.
- **Structure can vary across documents:** another order might include an extra **discountCode** field, yet the application still needs a data contract, type validation, and version-compatibility rules.
- **Has an identifier:** the **_id** field in the example is the document identifier key; field names and uniqueness scopes depend on the product.
- **Has design limits:** oversized documents or unbounded growing arrays can make reads/writes expensive; embedding everything into one document is not always wise.

**Relationship between record and document:** a document is one form of record in the document model. The converse is not true: a record in key–value, wide-column, or graph stores is not necessarily a document.

### When to Embed and When to Reference?

To properly grasp the meaning of *document*, distinguish **document structure** from **relationships between documents**.

| Representation | Example | Suitable When |
| --- | --- | --- |
| **Embed** | The **items** array inside the order | Components are usually read together and have bounded size |
| **Reference** | **customerId** pointing to a customer document | The entity is reused or updated independently |

This is a data modeling decision, not a partitioning or replication decision. An embedded document still lives inside a partition that may be replicated multiple times.

## 5. Partition / Shard: Splitting Data for Distribution

As data grows, a system can split a dataset into **partitions** to place, manage, or process across multiple resources. In distributed contexts, **sharding** typically refers to splitting data into parts distributed across nodes; a **shard** is one such part. The term **partition** can be used at either a logical or physical level depending on the engine.

Hypothetical routing example by **customerId**:

~~~text
customer-01, customer-05, customer-09  -> P0
customer-02, customer-07, customer-11  -> P1
customer-03, customer-08, customer-12  -> P2
~~~

The IDs in the diagram merely illustrate routing outcomes. In reality, the algorithm and number of partitions are determined by the DBMS.

### Two Common Strategies

| Strategy | Idea | Advantages | Things to Watch |
| --- | --- | --- | --- |
| **Hash-based** | Compute a hash from the partition key, then map to a partition | Can distribute keys fairly evenly if input distribution cooperates | Range queries on the key may have to visit many partitions |
| **Range-based** | Split data into contiguous key ranges | Range queries can be efficient | Continuous writes at the start/end of the key range can create hot spots |

A product may use another approach or combine mechanisms. For example, **hash(key) mod N** only helps explain routing principles; do not treat it as a general production formula because changing **N** alters data mappings. Real systems may use dynamic routing, virtual nodes, partition splits/merges, or other balancing mechanisms.

### Three Very Easy Mistakes

1. **One partition key value does not equal one physical partition.** Many key values can be placed in the same partition.
2. **One partition does not equal one node.** One node can hold many partitions; one partition can be replicated onto many nodes.
3. **Partition differs from replica.** Splitting data creates parts with different contents; replicating creates extra copies of the same data part.

Partitioning improves scalability when load is properly distributed. In return, queries or transactions spanning multiple partitions may require network coordination. Transaction, indexing, and cross-partition query mechanics vary significantly among NoSQL systems.

### Hot Partition

If **customer-07** generates the majority of requests, routing all data by **customerId** can pile load onto one spot, even when the cluster has idle nodes. This is **load skew**, not necessarily a lack of nodes.

Mitigations depending on goals include picking a different partition key, adding a time component or bucket suffix to the key, adjusting the query model, or leveraging the product's partition-splitting/balancing features. Each option carries a cost: for instance, adding buckets may force a single-customer query to aggregate across multiple places.

## 6. Replica: Multiple Stored Copies of the Same Data

A **replica** is a stored copy of data maintained for availability, fault tolerance, or read scaling. If partition **P1** is replicated onto two nodes, both hold the data belonging to **P1** according to the system's replication policy.

~~~text
Logical partition P1
  |
  +--> Node B: replica of P1
  |
  +--> Node C: replica of P1
~~~

**Replication factor (RF)** usually denotes the desired number of data copies according to the product's unit and counting rules. In the diagram above, counting each stored copy once gives **RF = 2**. RF is not the number of partitions, and does not automatically equal the total node count of the cluster.

### Common Replication Models

- **Leader-based:** one replica acting as leader/primary accepts writes or coordinates writes; followers/secondaries receive changes from the leader. Some engines allow reading from followers depending on configuration.
- **Leaderless or multi-replica coordination:** requests can go to multiple replicas; the engine uses versioning, write acknowledgments, read repair, or consensus mechanisms depending on design.
- **Synchronous vs. asynchronous:** the engine may wait for a number of replicas to acknowledge before reporting write success, or acknowledge first and propagate changes afterward. This policy affects latency, consistency, and risk of lost updates during failures.

You cannot infer that **reads always return the latest value** just because multiple replicas exist. You must know the consistency model and acknowledgment guarantees the system provides, along with the active read/write settings.

### How Does a Replica Differ from a Backup?

| Replica | Backup |
| --- | --- |
| Live copy of data, typically updated continuously or near real-time | Point-in-time snapshot or archive according to a retention policy |
| Primarily serves availability, fault tolerance, and sometimes read scaling | Primarily serves data recovery from accidental deletion, corruption, or wide-scale outages |
| Accidental deletes can propagate to replicas | Can restore older versions if backups are valid and usable |
| Does not replace a recovery strategy | Not inherently a live copy ready to serve direct queries |

A system with **RF = 3** still needs backups, a recovery plan, and restore testing. Three replicas placed in the same location can all be affected by a power outage at that site; you must account for **failure domains** such as machines, racks, or availability zones.

## 7. Cluster: Nodes Operating One Data System Together

A **cluster** is a set of **nodes** coordinating to provide a single database system under a shared management mechanism. Nodes can be physical machines, virtual machines, or processes/instances matching the product's architecture. A cluster can handle routing, storage, replication, leader election, failure detection, and load balancing; not all products organize these roles identically.

In a simple example, a cluster has three data nodes **A**, **B**, **C**. Each node holds different partitions and may simultaneously hold replicas of partitions led by other nodes.

~~~text
                      ORDERS CLUSTER
  +----------------+ +----------------+ +----------------+
  | Node A         | | Node B         | | Node C         |
  | P0: leader     | | P1: leader     | | P2: leader     |
  | P2: follower   | | P0: follower   | | P1: follower   |
  +----------------+ +----------------+ +----------------+

  P0: A + B          P1: B + C          P2: C + A
  Each partition has two replicas (illustrative RF = 2 model).
~~~

In this hypothetical leader-based diagram:

- **Three logical partitions P0, P1, P2** divide the dataset into distinct parts.
- **Each partition has two replicas** placed on two nodes.
- **Each node holds two data parts:** one partition in the leader role and one partition in the follower role.
- **The cluster has three nodes**, which does not mean RF must be 3.

If node **B** goes down, the copies of **P0** on **A** and **P1** on **C** still exist. However, continuing to serve reads/writes depends on failover mechanisms, quorum/consensus, replica freshness, and system policy. Never promise that every node failure causes zero downtime or zero data loss.

**Horizontal scaling (scale out)** means adding nodes and redistributing load/data appropriately. Adding nodes does not automatically speed up every query: a query hitting a hot key or needing to gather data from many partitions can still become a bottleneck.

## 8. Following One Order Through All Six Concepts

Consider the order document system below. This is an instructional design for connecting terms together, not a production configuration for a specific DBMS.

**Input data:**

~~~json
[
  { "_id": "order-1001", "customerId": "customer-07", "status": "PAID", "total": 350000 },
  { "_id": "order-1002", "customerId": "customer-07", "status": "NEW",  "total": 120000 },
  { "_id": "order-1003", "customerId": "customer-08", "status": "PAID", "total": 98000 }
]
~~~

**Design conventions:**

- One **document** represents one order; at the application level, each document is also a **record**.
- **_id** holds the order ID, designed by the application to be unique across orders.
- **customerId** is the **partition key**, not the unique identifier of an order.
- Suppose the router maps **customer-07 → P1** and **customer-08 → P2**.
- The cluster uses the exact three-node, three-partition, two-replicas-per-partition diagram from the previous section.

When writing **order-1001**, the conceptual path is:

1. The application creates an order **record** and represents it as a **document**.
2. The system receives the **identifier key _id = order-1001** to distinguish this order from others.
3. The system reads the **partition key customerId = customer-07**, routing it to **P1**.
4. In the hypothetical diagram, **B** holds the leader replica of **P1** and **C** holds the follower replica; the system writes and replicates per the configured acknowledgment policy.
5. Nodes **A, B, C** belong to the same **cluster** and coordinate to serve data.

**order-1002** has a different identifier key yet the same partition key **customer-07**, so in this model it also goes to **P1**. **order-1003** has a different partition key and maps to **P2**. This makes it clear: **two different records can share the same partition**, and **one partition can have multiple replicas**.

### Which Queries Align with the Data Path?

~~~text
Request A: List orders for customer-07
  -> Partition key customerId is known
  -> The router can target P1 in this example

Request B: Find all orders with status = PAID
  -> No partition key in the filter
  -> May require a secondary index, a dedicated data model,
     or a multi-partition query, depending on the product

Request C: Fetch order-1003 by _id
  -> Has identifier key, though not necessarily the partition key
  -> Path depends on how the system indexes and routes
~~~

The example shows that **identifying a document** and **immediately knowing where the document lives** are two different capabilities. In some engines, querying by primary key suffices to locate the right partition because the primary key includes the partition key; in others, the identifier and shard key are separate fields.

## 9. Mapping Terms Across NoSQL Families

NoSQL is an umbrella term covering diverse database families; no single implementation dictionary applies verbatim to every product. The table below is solely for **orienting concepts** when reading documentation.

| Model / Example System | Key and Record Concepts | Distribution Concepts |
| --- | --- | --- |
| **Key–value**, e.g., Redis | **Key** maps to **value**; values can belong to multiple data types | Distributing keys across nodes and replicas depends on deployment mode |
| **Document**, e.g., MongoDB | **Document** identified by **_id**; data can contain nested fields | **Shard key** used for sharding if enabled; replicas and node sets have dedicated mechanisms |
| **Managed key–value/document**, e.g., DynamoDB | Unit is an **item**; primary key has a **partition key** and optionally a **sort key** | Service manages physical partitions and replicas behind the scenes |
| **Wide-column**, e.g., Cassandra | **Partition key** determines the partition; **clustering columns** organize rows inside a partition | Nodes in the **cluster** store distributed and replicated data ranges |
| **Graph database** | **Node/vertex**, **edge/relation**, and properties are central | Graph splitting and replication depend on the specific engine; cannot be inferred from the document model |

When examining a new system, open its official documentation to check three points: key uniqueness scope, the unit used for partitioning/sharding, and the replication/consistency policy. Never take one product's behavior as the universal definition of NoSQL.

## 10. Common Misconceptions

| Common Misconception | Accurate Understanding |
| --- | --- |
| "The primary key is always the partition key." | Some systems combine them, others separate them; check the specific key model. |
| "Every partition key value gets its own machine." | Many key values can share a partition; one node can hold many partitions. |
| "One record equals one document in all NoSQL systems." | A document is the record form of the document model; other models use different units. |
| "A shard is a replica." | Sharding **splits distinct data**; replication **copies the same data**. |
| "Three nodes means three copies of every record." | Node count, partition count, and replication factor are three conceptually independent quantities. |
| "Having replicas means having backups." | Errors/accidental deletes can be replicated; backups restore to an earlier point in time. |
| "With replicas, every read sees the latest write." | Consistency depends on replication mechanics and read/write policies. |
| "NoSQL means unstructured or schemaless." | Many engines have schemas, constraints, or data validation; flexibility does not mean anything goes. |
| "Adding nodes will definitely fix slow queries." | Hot spots, missing indexes, cross-partition queries, and key design can still bottleneck performance. |

### Three Questions for Reading Any NoSQL Diagram

1. **Logical data:** is each entity a key–value pair, document, row, or node/edge? Which key identifies the entity?
2. **Routing:** which field selects the partition? Does a given query know that field, and must filters traverse many partitions?
3. **Availability:** how many replicas does each partition have, on which nodes/failure domains do they sit, and how does the system handle read/write acknowledgments and role transitions?

These three questions prevent confusing **data modeling** issues with **distribution** or **fault tolerance** issues.

## 11. Self-Check on Using the Terminology

**Scenario 1.** A store has 10,000 orders, 200 of which belong to the same customer. The system uses **customerId** as the partition key and **orderId** as the unique identifier. Are these 200 orders a single record?

**Answer:** No. They are **200 separate records/documents**, each with its own **orderId**. Under the illustrative customerId routing model, they may land in the same partition. One partition can hold many records.

**Scenario 2.** A partition has two replicas on two nodes. Someone accidentally deletes a document and the delete replicates to both nodes. Can the second replica serve as a backup to restore the document before deletion?

**Answer:** No. Replicas track the current state and can receive delete commands too. Restoring a prior state requires backups, snapshots, version history, or point-in-time recovery, if supported and configured.

**Scenario 3.** A cluster has six nodes and twelve partitions, each partition having three replicas. Is there a contradiction because there are more partitions than nodes?

**Answer:** No. One node can hold multiple partitions. Assuming three replicas per partition, there are **12 × 3 = 36 partition replica placements** distributed across six nodes. That is a logical placement count in the example; it does not tell us actual sizes or distribution and does not guarantee all fault-tolerance requirements are met.

**Scenario 4.** An API querying by **status = PAID** is slow even after adding nodes to the cluster. Should we simply increase the replication factor?

**Answer:** Not enough basis. Check whether **status** has an index or suitable query model, how many partitions the query must scan, whether load is hitting a hot key, and whether replicas can even serve reads. Increasing the replication factor does not by itself create an efficient query path.

## 12. Remember with a Six-Sentence Chain

A **key** identifies or routes data. A **record** is a logical unit of information. A **document** is a record structured with nested fields and objects. A **partition** is how data is split for distribution. A **replica** is an extra stored copy of the same data managed via replication. A **cluster** is the set of nodes coordinating to store, route, and serve data.

When designing with NoSQL, start from the data and the queries your application genuinely needs, and only then determine keys, partitions, replica counts, and cluster layout. This order of thinking avoids mixing up "**what to store?**", "**how to look it up?**", "**where to place it?**", and "**how to keep running during failures?**".
