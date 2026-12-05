# Token, Partitioner, and Data Distribution

Apache Cassandra is a distributed database in which data is divided into **partitions** and stored across multiple nodes. To work effectively with Spring Data Cassandra, you need to understand how Cassandra determines where a partition lives, why copies are placed across multiple nodes, and why partition key design governs both performance and scalability.

This lesson belongs to the **Cassandra Architecture** chapter and focuses on three links in the chain: **partition key → partitioner/token → data distribution and replication**. These fundamentals serve as the foundation before designing entities, repositories, CQL queries, paging, or choosing consistency levels in a Spring application.

## 1. Looking from a Query to Data Location

In Cassandra's model, the **partition key** belongs to the table schema, while the **partitioner** belongs to the cluster's distribution configuration:

1. The application sends a query or write operation along with partition key values.
2. Cassandra encodes the partition key into bytes and uses the partitioner to compute a **token**.
3. The token is placed onto the **token ring**, which identifies the token ranges owned by each node.
4. The **replication strategy** and replication factor (RF) determine the set of nodes holding copies of the partition.
5. The **coordinator** node accepts the request and contacts the required replicas according to the consistency level.

```mermaid
flowchart TD
    A["Record's partition key"] --> B["Partitioner: compute token"]
    B --> C["Token ring: determine token range"]
    C --> D["Replication strategy + RF: select replicas"]
    D --> E["Nodes storing partition copies"]
    F["Coordinator receives request"] --> G["Read/write with replicas per consistency level"]
    E --> G
```

**Distinguishing Four Concepts:**

| Concept | Role | What Not to Confuse It With |
| --- | --- | --- |
| Partition key | Identifies rows belonging to the same partition | Not synonymous with the full primary key |
| Token | Value computed from the **entire** partition key by the partitioner | Not a row ID or node ID |
| Token ring | Token space used to divide ownership of token ranges | Not a physical network topology diagram |
| Replica | A node storing a copy of a partition per the replication strategy | One token does not mean only one copy of data |

Within a partition, rows are organized by **clustering columns**. These columns affect ordering and queryability *inside* the partition; they **do not participate in token calculation**.

## 2. How Does a Partition Key Differ from a Clustering Key?

Consider a tenant event table that groups data by tenant and date:

```sql
CREATE TABLE tenant_events_by_day (
    tenant_id uuid,
    event_day date,
    event_time timestamp,
    event_id timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
```

This structure includes:

- **Composite partition key**: `(tenant_id, event_day)`, declared inside the inner parentheses `((...))` of `PRIMARY KEY`.
- **Clustering columns**: `event_time` and `event_id`. They sort data within the same partition.
- **Full primary key**: the combination of partition key and clustering columns, used to uniquely identify a row.

Suppose two events share the same `tenant_id` and `event_day` but have different `event_time` values: they have the **same token** because they share the same partition key, regardless of timestamp or event ID. Changing the day or tenant produces a different partition key and typically results in a different token.

This practical model fits the query: *Fetch the 20 latest events for tenant T on day D*. It also caps partition growth per day. However, if one tenant emits too many events in a single day, that partition can still become a hotspot.

### Key Rule

Cassandra distributes data **by partition**, rather than automatically splitting individual rows of the same partition across independent nodes to share write load. Copies of the same partition may live on multiple nodes due to replication, but each replica holds that partition's data under the same key.

## 3. What Does the Partitioner Do?

The **partitioner** is a function that converts an encoded partition key into a token. Given the same partition key bytes and the same partitioner algorithm, the result must be deterministic so the system identifies the right token range regardless of which node receives the request.

Modern Cassandra typically uses `Murmur3Partitioner`:

- Uses the MurmurHash3 hash function to produce tokens in a **signed 64-bit integer** space (typically expressed from `-2^63` to `2^63 - 1`).
- Aims to distribute distinct partition keys relatively evenly across the token space when key values are sufficiently diverse.
- Tokens do not increase monotonically by time, alphabetical order, or UUID order.
- Hash collisions are theoretically possible, so a token **must not be used as a substitute for a unique identifier**.

For example, partition keys `(tenant-A, 2026-11-25)` and `(tenant-A, 2026-11-26)` can fall into two distant token regions, even though their dates are consecutive. Cassandra does not guarantee that adjacent keys remain adjacent on the ring.

Older partitioners such as `RandomPartitioner` or `ByteOrderedPartitioner` may appear in legacy systems; their token behavior differs from Murmur3. You cannot assume every cluster uses the same algorithm. **The partitioner is a cluster-level architectural choice**; do not change it arbitrarily on a cluster that already contains data, because doing so alters how partitions map to tokens and requires a proper data migration plan.

## 4. Token Ring and Ownership Ranges

Imagine the token space as an ordered circle. Each token is assigned to a node (or a *virtual node*, covered next). In a **simplified illustrative** example using tokens from `0` to `99`, there are four nodes:

| Node | Representative Token | Clockwise Owned Token Range |
| --- | ---: | --- |
| A | 10 | `(90, 10]` — wraps around the ring boundary |
| B | 40 | `(10, 40]` |
| C | 70 | `(40, 70]` |
| D | 90 | `(70, 90]` |

The notation `(40, 70]` means **greater than 40 and less than or equal to 70**. Because it is a ring, token 90 wraps back around to token 10.

Suppose the partitioner returns token **53** for tenant T's partition on day D. This token falls in the interval `(40, 70]`, so **C** is the node owning that token range. With a simple replication example of RF = 2 picking the next replica clockwise around the ring, the two copies reside on **C** and **D**. If the token is **95**, the wrap-around starts at **A** and the next replica is **B**.

This is only a ring-modeling illustration, **not** real Murmur3 tokens. In production, the replica-selection algorithm also depends on the replication strategy, datacenter, rack, and how tokens are allocated.

### What Happens When Nodes Are Added or Lost?

- **Adding a node / changing token assignments**: some token ranges are transferred to the new node; Cassandra streams the necessary data to the new replicas. A partition key still produces the **same token** while the partitioner is unchanged, but **the nodes holding the data may change**.
- **Node temporarily unavailable**: the partition's token does not change; the coordinator operates according to replica status, consistency level, and corresponding recovery mechanisms.
- **Removing a node**: topology and ownership ranges are adjusted, and data is redistributed to satisfy the replication factor.

Therefore, never hardcode assumptions like "token 53 is always on server C" in application code.

## 5. How Do Virtual Nodes (vnodes) Help Distribution?

In deployments using **vnodes**, a physical node can be assigned **multiple tokens**, thereby managing multiple non-contiguous token ranges. When adding nodes or rebalancing, the cluster can transfer smaller ranges instead of forcing each machine to hold a single large contiguous span.

Simple example:

```text
Node A: token 10, 50, 90
Node B: token 20, 60, 95
Node C: token 35, 70, 99
```

Three physical nodes appear multiple times around the ring. The number of tokens per node depends on the Cassandra version, configuration, and token allocation method; do not assume a single default number applies to every cluster.

**Benefits:** breaks ownership into smaller slices, aiding data balancing and making cluster scaling more flexible.

**Limitations:** more vnodes do not automatically fix hot partitions, low-cardinality partition keys, or poorly matched queries. Vnode configuration can also affect metadata size, streaming, and maintenance operations; choose it based on cluster size and the Cassandra version in use.

## 6. Token Placement and Replication Are Two Separate Steps

**The partitioner determines the token; the replication strategy determines the replica set.** These two layers are related but not identical.

Consider a keyspace configured with **NetworkTopologyStrategy** and RF = 3 in datacenter `dc1`. For each partition, Cassandra picks three replicas matching the token layout and topology within that datacenter. When rack information is present and enough nodes are available, the strategy prioritizes spreading replicas across racks to reduce correlated failure risk.

| Mechanism | Question It Answers |
| --- | --- |
| Partitioner | Which token does this partition key receive? |
| Token ring / token map | Which nodes own that token range in the current topology? |
| Replication strategy + RF | Which nodes must store copies of the partition? |
| Consistency level | How many replicas must respond for the request to count as successful? |
| Coordinator | Which node receives the request and orchestrates the read/write? |

For example, in **one datacenter with RF = 3**, an operation using `QUORUM` needs a majority, meaning **2 replicas** responding to satisfy consistency; with `LOCAL_QUORUM`, the required replica count is computed from the RF in the local datacenter. These consistency levels **do not change the partition's token**.

The coordinator can be a node other than the replicas. Cassandra drivers supporting **token-aware routing** use topology metadata and routing keys to preferentially send requests to an appropriate replica, reducing extra network hops. To optimize routing, the driver must be able to identify the **full partition key** of the operation; if a query lacks the key or metadata is incomplete, this benefit diminishes.

## 7. Hands-On with CQL

Run the following commands in an existing keyspace in your learning environment. If the table does not exist yet, create it as shown in section 2.

### 7.1. Writing an Event

```sql
INSERT INTO tenant_events_by_day (
    tenant_id, event_day, event_time, event_id, event_type, payload
) VALUES (
    8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae,
    '2026-11-25',
    '2026-11-25T02:00:00Z',
    now(),
    'checkout',
    '{"source":"mobile"}'
);
```

`now()` generates a `timeuuid` value to serve as the row-differentiating key part. Use this example only to observe storage and querying; real production data needs an appropriate ID policy to control idempotency.

### 7.2. Querying by Full Partition Key

```sql
SELECT event_time, event_id, event_type
FROM tenant_events_by_day
WHERE tenant_id = 8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae
  AND event_day = '2026-11-25'
ORDER BY event_time DESC
LIMIT 20;
```

This is a query path aligned with the table design: knowing both **tenant and day**, Cassandra can locate the partition and read rows in clustering order. To browse multiple pages of data, the application can use the driver's / Spring Data Cassandra's paging state instead of simulating pagination with large offsets.

### 7.3. Observing the Token

```sql
SELECT token(tenant_id, event_day) AS partition_token,
       tenant_id, event_day
FROM tenant_events_by_day
WHERE tenant_id = 8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae
  AND event_day = '2026-11-25'
LIMIT 1;
```

The `token(...)` function accepts **the exact partition key columns, in exact order**. The query above only returns a row when the partition contains data; it is for inspecting tokens, not for generating business identifiers.

CQL also supports token-range conditions in certain data-scanning contexts, but scanning many partitions with `token(...)` can be I/O-intensive and does not replace queries designed around a partition key. Do not use `ALLOW FILTERING` to mask an unsuitable data model.

### 7.4. Observing Distribution at the Cluster Level

Depending on your version and operational permissions, useful `nodetool` commands include:

```bash
nodetool status
nodetool ring <keyspace_name>
nodetool tablestats <keyspace_name>.<table_name>
```

- `status` gives an overview of node status, data volume, and token counts.
- `ring` displays the mapping of token ranges along with ownership info.
- `tablestats` helps assess partition sizes and related table metrics.

These aggregate metrics alone are **not enough** to conclude that data or live traffic is balanced. A node may own many tokens yet still suffer heavy pressure due to a few constantly accessed partitions.

## 8. Designing Partition Keys for Good Distribution

In Cassandra, table design begins with **the queries it must serve**. A good partition key both locates the needed data and spreads partitions and read/write load.

| Design | Pros | Risks |
| --- | --- | --- |
| `PRIMARY KEY (event_id)` | Highly diverse key, usually distributes well with suitable IDs | Hard to fetch a tenant/day event list via direct query |
| `PRIMARY KEY ((tenant_id), event_time)` | Fetches a tenant's entire history in one partition | Large tenants can create overly wide partitions and hotspots |
| `PRIMARY KEY ((tenant_id, event_day), event_time, event_id)` | Reads by tenant/day; bounds partition size by time | A tenant experiencing a daily spike can still overload |
| `PRIMARY KEY ((tenant_id, event_day, shard), event_time, event_id)` | Splits very high traffic for the same tenant/day across multiple partitions | Reading a full day requires querying and merging across multiple shards |

When adding `shard`, you must decide the shard count, event assignment rule, and aggregation query strategy. For instance, setting `shard = hash(event_id) mod N` spreads writes, but querying a full day's history requires reading multiple partitions and merging results chronologically. This is an **intentional trade-off**, not a default optimization.

**Signs you should revisit the data model:**

1. A few partitions have vastly higher write or read rates than the rest (hot partitions).
2. Partitions grow without bound due to missing bucketing or retention rules.
3. A query frequently omits a column of a composite partition key.
4. The application must scan token ranges, rely on `ALLOW FILTERING`, or query multiple partitions just to render a single screen of data.
5. Latency rises, timeouts spike, or too many rows/tombstones are scanned even though nodes still have free disk space.

**Note:** even token distribution by key count does not mean even traffic. One partition read a million times creates very different load from one million partitions read once each. Data distribution and workload distribution must be measured separately.

## 9. Connecting to Spring Data Cassandra

In Spring Data Cassandra, the key model above must be represented consistently across the **CQL schema**, entity mapping, and repositories:

- For a multi-part key, use `@PrimaryKeyClass` and `@PrimaryKeyColumn`; mark `tenant_id` and `event_day` with `PrimaryKeyType.PARTITIONED`, and `event_time` and `event_id` with `PrimaryKeyType.CLUSTERED`.
- The entity uses `@PrimaryKey` to hold the key class; `ordinal` ordering in the mapping must match the column order in the schema. If using `timeuuid`, ensure the column type and Java property mapping are compatible.
- Repositories or `CassandraTemplate` should query by the **full partition key**, then leverage clustering order and result limits. This usually matters more than choosing between the two APIs.
- If you need to query along another dimension—such as "find all events by type across all tenants"—consider a **dedicated query-driven table** and a corresponding data-sync flow. Do not assume a repository can automatically create indexes or joins to alter how data is distributed.

Syntactically correct mapping with the wrong partition key still causes cluster-level performance issues. Therefore, verify actual query paths, data volume per partition, and load distribution before finalizing entities and repositories.

## 10. Common Misconceptions

| Claim | Accurate Assessment |
| --- | --- |
| "A token is an IP address or node ID." | False. A token is computed from the partition key; a node owns **token ranges** under the current topology. |
| "Every row has its own token." | False. Rows within the same partition share the **same token**. |
| "Adding a clustering column spreads data to other nodes." | False. Changing only clustering columns does not change the partition key or token. |
| "Adding a node changes the partition key's hash." | False if the partitioner and key value stay the same. What changes is token range ownership and where replicas live. |
| "RF = 3 means three different partitions." | False. RF = 3 means three copies of **one partition** per the replication strategy. |
| "Murmur3 guarantees the system will never have hotspots." | False. Fairly uniform hashing does not prevent overly hot keys or oversized partitions. |
| "Knowing the token is enough to identify all replicas." | Insufficient. You also need topology, keyspace replication strategy, RF, and cluster state. |

## 11. Self-Check

**Question 1.** A table has `PRIMARY KEY ((account_id, month_bucket), created_at, txn_id)`. Do two transactions for the same account and month with different `txn_id` values have the same token?

<details>
<summary>Answer</summary>

Yes. The token depends only on `(account_id, month_bucket)`. `created_at` and `txn_id` only distinguish and order rows inside the partition.
</details>

**Question 2.** Partition P's token does not change when a node is added. Why might a request go to a different replica than before?

<details>
<summary>Answer</summary>

Because adding a node alters the token map, token range ownership, and potentially the replica set under the replication strategy. The partition key's hash remains stable.
</details>

**Question 3.** One tenant generates millions of events in an hour, even though the table buckets by day. Is increasing the vnode count enough to solve the hotspot?

<details>
<summary>Answer</summary>

No. Events for the same tenant and day still belong to the same partition. You need to reconsider the bucket unit or introduce controlled sharding, factoring in read/merge cost and data consistency.
</details>

**Question 4.** With RF = 3 in a single datacenter, how many replicas must respond for a `LOCAL_QUORUM` read? Does this requirement change how the partitioner computes tokens?

<details>
<summary>Answer</summary>

2 replicas in the local datacenter are required. The consistency level does not alter tokens; it determines how many replica responses are needed for the operation.
</details>

## 12. System Design Takeaways

- **Partition keys govern distribution placement**; clustering columns govern row organization within a partition.
- **The partitioner produces a deterministic token** from the entire partition key; the token ring maps tokens into ranges owned by nodes.
- **Replication strategy and RF** place copies; **consistency level** defines read/write acknowledgment requirements.
- **Vnodes** help assign multiple token ranges per node, but cannot cure a partition key that creates hotspots.
- With **Spring Data Cassandra**, build CQL tables and entities/repositories around the queries you need to serve; measure both partition size and access frequency before optimizing.

Once you understand the path from partition key to replica, you can explain why two queries on the same table can have vastly different costs, why partition size must be bounded, and why a distributed data model must be query-driven from the start.
