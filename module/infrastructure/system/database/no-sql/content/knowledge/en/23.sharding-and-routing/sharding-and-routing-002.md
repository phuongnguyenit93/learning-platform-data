# Hash-Based, Range-Based, or Directory-Based Sharding

## 1. Why Does a NoSQL Database Need to Split Data into Multiple Shards?

An online learning application initially stores every learner's data on a single node:

~~~text
Node A
  Learner L001 -> courses, progress, events
  Learner L002 -> courses, progress, events
  Learner L003 -> courses, progress, events
  ...
~~~

When the number of learners grows to tens of millions, a single node may no longer suffice:

- **Capacity:** data and indexes exceed safe storage limits.
- **Throughput:** read and write volume exceeds the node's CPU, RAM, or I/O.
- **Latency:** a hot group of keys elongates processing queues.
- **Operations:** maintenance, recovery, backups, and rebalancing take too long.

**Sharding (horizontal partitioning)** splits the set of records into smaller subsets and distributes them across multiple storage resources.

~~~text
             Application
                  |
             Shard Router
              /   |    \
             v    v     v
          Shard A Shard B Shard C
           L001    L002    L003
           L004    L005    L006
~~~

However, the hard question is not merely “split into three groups”, but:

> When receiving a query with key K, how does the system know which shard K belongs to, and how does the placement choice affect queries, load, scalability, and correctness?

This lesson focuses on three common routing models in NoSQL:

1. **Hash-based sharding:** compute a hash value from the shard key and map it to a shard.
2. **Range-based sharding:** divide an ordered key domain into managed ranges.
3. **Directory/lookup-based sharding:** use a metadata table or service to look up which shard currently owns a key or key group.

They can be used individually or combined. For example, a system may use **hashing to pick a logical bucket**, then a **directory to map the bucket to a physical node**; or use **range chunks** while having a **metadata directory** track where each chunk currently lives.

This lesson belongs to the **Sharding and Routing** chapter of the **Database No SQL** module. After completing it, you will be able to select and evaluate a sharding model from **access patterns** rather than assuming that adding shards automatically improves every query.

## 2. Foundational Concepts: Partition, Shard, Replica, and Routing

### 2.1. Partition and Shard

In documentation, partition and shard are sometimes used almost interchangeably, yet they can refer to different layers:

- **Logical partition:** a subset of data grouped by a partition key, such as all events of one learner in one day.
- **Shard:** a unit of data distributed and managed across nodes/resources; it can contain many logical partitions.
- **Physical partition/tablet/chunk:** the unit the storage engine actually allocates or moves; naming varies by system.

Do not assume “one partition key maps to exactly one machine” or “each shard is literally one container”. A shard can have multiple replicas, and one node can hold multiple shards/tablets.

### 2.2. Shard Key

A **shard key** is the field or set of fields that determines which sharding scope a record belongs to.

Example:

~~~json
{
  "tenantId": "T17",
  "learnerId": "L001",
  "courseId": "C101",
  "progressPercent": 80
}
~~~

Options:

- Shard by `tenantId`.
- Shard by `learnerId`.
- Shard by `(tenantId, learnerId)`.
- Shard by a system-generated internal key.

Each choice routes differently and makes some queries easier or harder.

### 2.3. Partition Key vs. Clustering Key

In wide-column databases like Cassandra, the **partition key** typically determines partition placement via hashing/tokens. **Clustering columns** determine row ordering within a partition.

Example:

~~~sql
PRIMARY KEY ((tenant_id, learner_id), occurred_at, event_id)
~~~

Here:

- `(tenant_id, learner_id)` is the partition key.
- `occurred_at` and `event_id` are clustering columns.
- Ranges of `occurred_at` are queried **within a located partition**, which does not mean cluster-wide sharding by `occurred_at`.

### 2.4. Replication vs. Sharding

**Sharding** splits different data across groups; **replication** creates multiple copies of the same data.

~~~text
Sharding:
  Shard A holds keys 1..100.
  Shard B holds keys 101..200.

Replication:
  Shard A has Replicas A1, A2, A3.
  Shard B has Replicas B1, B2, B3.
~~~

A system can use both. Increasing the replication factor from 1 to 3 does not triple usable keyspace, because each copy holds the same logical data.

### 2.5. Routing

**Routing** is the process of deciding where an operation must be sent.

~~~text
Request GET progress(tenant=T17, learner=L001)
    |
    v
Extract routing key (T17,L001)
    |
    v
Find logical partition/bucket
    |
    v
Resolve current shard placement
    |
    v
Contact appropriate replica/leader/coordinator
~~~

The actual path also depends on consistency level, leader placement, failover, and load-balancing mechanisms.

## 3. Before Choosing an Algorithm: Write a Query Matrix

Suppose a learning-progress management system needs:

| Query | Frequency | Filter | Characteristics |
|---|---:|---|---|
| Get one learner's progress | Very high | tenantId + learnerId | Point lookup |
| Get lessons of one learner | High | tenantId + learnerId | Range/collection within learner |
| Get top learners of a course | Medium | tenantId + courseId | Multiple learnerIds |
| Daily statistics | High | tenantId + date | Time range |
| Find learner by email | Medium | tenantId + email | Secondary access path |
| Export all data of a tenant | Low but heavy | tenantId | Large scan |

If sharding by `(tenantId, learnerId)`, the first two queries can be routed cleanly; course/date statistics may need fan-out or dedicated read models/indexes.

If sharding by `tenantId`, per-tenant queries are easy to localize, but a large tenant can run too hot or become impossible to split without changing the model.

If sharding by `date`, daily statistics can be convenient, yet all new writes for the same day risk piling into one key region.

**No shard key is optimal for every access pattern.** The design must prioritize dominant workloads, growth projections, and business invariants.

### 3.1. Questions to Answer

1. Do queries always provide the shard key?
2. Are queries point lookups, range scans, or aggregates?
3. Is load uniform across keys?
4. Is there a particularly hot tenant, user, or date?
5. Could a single owner's data exceed one shard's capacity?
6. Are cross-shard transactions or uniqueness needed?
7. Are there country/Region data residency requirements?
8. Does the system need to grow shard count without code changes/full repartitioning?

## 4. Hash-Based Sharding: The Core Idea

A **stable hash function** turns the shard key into a hash value:

\[
h = H(\text{shardKey}).
\]

The router maps `h` into a sharding unit:

\[
\text{bucket} = h \bmod N
\]

in a simple model with `N` buckets.

Illustrative example with four shards:

~~~text
H(T17,L001) mod 4 = 0 -> Shard 0
H(T17,L002) mod 4 = 3 -> Shard 3
H(T17,L003) mod 4 = 1 -> Shard 1
H(T17,L004) mod 4 = 0 -> Shard 0
~~~

These values are illustrative only. A real hash function must be chosen for stability, have a clear encoding format, and produce identical results across every router.

### 4.1. Benefits

- Spreads distinct shard keys fairly evenly when the hash and key distribution fit.
- Avoids clustering sequential keys onto a single shard just because their values are adjacent.
- For point lookups carrying the full shard key, the router computes the destination quickly.
- Works well when the input key has high cardinality.

### 4.2. Limitations

- Destroys contiguity of the original key: range queries on the original key may need to inspect many shards.
- A **single very hot key** can still overload the shard receiving it; hashing does not split one key across multiple locations.
- Changing the shard count directly from `N` to `N+1` in modulo can remap a huge number of keys to new locations.
- Hashing by `tenantId` may distribute **tenant count** evenly, yet fail to distribute **traffic** if one tenant dominates volume.

### 4.3. Example: Storing Sequential `userId`s

Keys:

~~~text
USER#000001
USER#000002
USER#000003
USER#000004
...
~~~

If using a range on ascending `userId`, new users can land in the trailing range. If hashing `userId`, new users typically spread across buckets, reducing sequential-growth hotspots.

However, if every request repeatedly updates `USER#000001`, hashing still sends them all to **one place**.

## 5. Hashing Does Not Mean Encryption or Absolute Randomness

### 5.1. Hashing Does Not Conceal Sensitive Keys

Shard-key hashing is used for placement distribution. It is neither encryption nor authorization.

An email can be guessed and re-hashed; do not assume hashing an email protects personal data. Routing keys and logs must also handle PII per policy.

### 5.2. Same Input Must Produce Same Output

Routers must agree on:

- Data types: does the number `7` differ from the string `"7"`?
- Unicode normalization.
- Case-sensitivity rules.
- Field order in composite keys.
- Byte encoding and delimiters.
- Hash algorithm/version.

If one router uses UTF-8 while another encodes strings differently, the same key can be routed to two different shards.

### 5.3. Never Swap the Hash Algorithm on Existing Data Without Migration

Changing from `H1` to `H2` without migrating causes:

~~~text
Old router: K -> shard A.
New router: K -> shard B.
~~~

If Shard B lacks the data, requests report a missing item; if new writes go to B, the same business key can exist in two places.

Changing hashes requires a migration plan with versioning/routing metadata.

### 5.4. Using a Stable Hash in Java

The snippet below illustrates SHA-256 hashing to map a key to a **logical bucket**, not a production sharding library:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class HashBucketRouter {
    private final int logicalBucketCount;

    public HashBucketRouter(int logicalBucketCount) {
        if (logicalBucketCount <= 0) {
            throw new IllegalArgumentException("bucket count must be positive");
        }
        this.logicalBucketCount = logicalBucketCount;
    }

    public int bucketFor(String canonicalKey) {
        try {
            byte[] digest = MessageDigest
                    .getInstance("SHA-256")
                    .digest(canonicalKey.getBytes(StandardCharsets.UTF_8));

            // Use only the first four bytes for illustration; all routers
            // must preserve the exact same encoding and hash.
            long unsigned = ((long) (digest[0] & 0xff) << 24)
                    | ((long) (digest[1] & 0xff) << 16)
                    | ((long) (digest[2] & 0xff) << 8)
                    | (long) (digest[3] & 0xff);

            return (int) (unsigned % logicalBucketCount);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
~~~

**Limitations of the example:**

- This calculation uses modulo with a **fixed** bucket count.
- It maps key→bucket, **without** bucket→node mapping or failover.
- SHA-256 is not mandatory for sharding; many engines choose faster hashes suited to their needs.
- Do not replace a database's built-in partitioner/routing with custom code.

## 6. The Problem with Changing Shard Count Under Modulo

Suppose:

\[
\text{shard}(K)=H(K)\bmod4.
\]

Then you scale from 4 to 5:

\[
\text{shard}'(K)=H(K)\bmod5.
\]

Even for an unchanged key, \(H(K)\bmod4\) and \(H(K)\bmod5\) usually differ.

Example:

| Assumed Hash | Modulo 4 | Modulo 5 |
|---:|---:|---:|
| 12 | 0 | 2 |
| 17 | 1 | 2 |
| 26 | 2 | 1 |
| 39 | 3 | 4 |
| 44 | 0 | 4 |

Most keys may need to move shards. If the new router goes live before data is moved, the application may miss reads or write duplicate data in the wrong location.

### 6.1. You Do Not Have to Pick the Physical Shard Directly

A better design in some systems:

~~~text
hash(key) -> logical bucket (0..1023)
logical bucket -> physical shard (lookup table)
~~~

The logical bucket count stays fixed, while the bucket→shard assignment table can change:

~~~text
Bucket 000..299 -> Shard A
Bucket 300..699 -> Shard B
Bucket 700..1023 -> Shard C
~~~

When adding Shard D, move **some buckets** from A/B/C to D instead of rehashing every key.

### 6.2. Beware Too Few Buckets

With only four logical buckets, balancing accurately across 20 physical shards is hard. With enough buckets/tablets, allocation is more flexible at the cost of extra metadata and complexity.

### 6.3. Buckets Do Not Fix a Hot Key Automatically

If a bucket contains an extremely hot key `K`, moving the whole bucket to another node only **relocates the hotspot** without splitting `K`'s workload.

Consider sub-sharding, write aggregation, domain-appropriate key salting, or changing the access pattern.

## 7. Consistent Hashing and Virtual Nodes

### 7.1. The Hash Ring Idea

**Consistent hashing** places keys and nodes/buckets onto a circular hash space:

~~~text
     [Node A] ---- [key x] ---- [Node B]
         \                        /
          [key z] -- [Node C] -- [key y]
~~~

In a common model, a key is assigned to the first node encountered in a chosen direction around the ring, or to a replica set according to system rules.

When adding a node, ideally only keys in adjacent segments change owners, rather than remapping nearly all keys as in `modulo N -> N+1`.

### 7.2. Not Zero Data Movement

Consistent hashing reduces mapping churn in certain topologies. Data in segments whose ownership changed **still must be transferred or streamed**; network I/O, CPU, checksums, replication, and cleanup still incur cost.

### 7.3. Virtual Nodes

A physical node can own multiple **virtual nodes/tokens** distributed around the ring.

~~~text
Physical A owns tokens: A1, A2, A3...
Physical B owns tokens: B1, B2, B3...
~~~

Benefits can include:

- More uniform token-range distribution.
- Flexible rebalancing when adding/removing nodes.
- Load dispersion across multiple hash segments.

In return, there is metadata, streaming, and topology management overhead depending on the implementation. Increasing vnode count indefinitely is not always better.

### 7.4. Rendezvous Hashing

Another technique is **rendezvous / highest-random-weight hashing**:

~~~text
For each candidate shard S:
    score = H(key, S)
Choose shard with highest score
~~~

With a stable hash, when adding or removing a shard, many keys retain their previous owner. Weighted rendezvous can handle shards of differing capacities, provided the score/weight calculation is defined consistently.

### 7.5. Do Not Confuse General Hashing Logic with Specific Products

Cassandra uses its own token/partitioner; Redis Cluster uses hash slots; DynamoDB manages distribution internally; MongoDB has hashed shard keys with chunk metadata. Do not write custom Java hashing to replace those systems' internal routers.

## 8. Range-Based Sharding

Instead of hashing, the router maintains **ordered key ranges**:

~~~text
Shard A: customerId [000000, 099999]
Shard B: customerId [100000, 199999]
Shard C: customerId [200000, 299999]
~~~

A `customerId` of `150123` belongs to Shard B.

### 8.1. How Routing Works

With half-open intervals:

\[
[L,U)
\]

the router selects the range satisfying:

\[
L\le K<U.
\]

Example:

~~~text
Ranges:
  [-∞, 1000) -> A
  [1000, 5000) -> B
  [5000, +∞) -> C

K=3750 -> Shard B.
~~~

The half-open convention avoids boundary overlap as long as ranges are maintained consistently.

### 8.2. Key Benefit: Range Query Locality

For example, fetching all orders with `orderId` from 1200 to 1450: if the whole interval sits inside Shard B, the system can read **one shard**.

For a query `[900, 1500)`, the router only needs to contact shards whose ranges intersect the query, rather than all shards.

### 8.3. Ordering Facilitates Splitting

When Shard B grows too large, it can be split:

~~~text
Before:
  [1000,5000) -> B

After:
  [1000,3000) -> B1
  [3000,5000) -> B2
~~~

However, splitting is a **data-movement and metadata-update procedure**, not just editing a config line.

### 8.4. Limitation: Write Hotspots on Monotonically Increasing Domains

If sharding by timestamp or auto-increment ID:

~~~text
2026-11-12 -> Shard A
2026-11-13 -> Shard B
2026-11-14 -> Shard C
~~~

All new events on Nov 14 may pour into C, creating a **hot tail shard**.

Range sharding is favorable for historical scans, but continuously increasing timestamps can be very hard to balance for writes without adding bucketing or dispersion.

### 8.5. Not Every Range Is Uniform

Splitting alphabetically:

~~~text
A-H -> Shard 1
I-P -> Shard 2
Q-Z -> Shard 3
~~~

does not guarantee the three shards have equal name counts, bytes, or traffic. Name frequencies and workloads can skew heavily.

### 8.6. Splitting by Byte Size vs. Splitting by Traffic

A 100 GB range might receive few requests; a 1 GB range might receive 100,000 reads/second. Splitting only on size misses request-rate hotspots.

You must combine size, QPS, CPU, latency, and key distribution.

## 9. Open Intervals, Boundaries, and Sort Order Issues

### 9.1. Design Non-Overlapping Boundaries

If declared as:

~~~text
Shard A: 0 <= K <= 1000
Shard B: 1000 <= K <= 2000
~~~

then `K=1000` belongs to both. Use a consistent boundary convention such as `[0, 1000)` and `[1000, 2000)`.

### 9.2. Leave No Gaps

If:

~~~text
Shard A: [0,1000)
Shard B: [1001,2000)
~~~

then `K=1000` cannot be routed. Metadata must guarantee ranges cover the entire defined domain, leave no gaps, and have no ambiguous overlaps outside explicit migration protocols.

### 9.3. String Order vs. Numeric Order Differ

In string order:

~~~text
"10" < "2"
~~~

holds lexicographically, whereas numerically:

~~~text
10 > 2.
~~~

If sharding by string `orderId`:

~~~text
ORDER#1
ORDER#10
ORDER#2
~~~

the sort order does not match numeric order unless zero-padded, key-encoded, or stored as an appropriate numeric type.

### 9.4. Collation and Unicode

String comparisons can vary with collation/locale and normalization. The routing layer must use the **exact same comparison rules** as metadata and storage. Never let a Java router compare one way while the database compares another.

### 9.5. Composite Range Keys

Example:

~~~text
(tenantId, occurredAt, eventId)
~~~

Ranges are compared by component order. A query providing only `occurredAt` without `tenantId` may not prune effectively.

Field order in a shard key changes the access path; field combinations are not equivalent permutations.

## 10. Time-Based Ranges and Time-Bucketing

### 10.1. Sharding by Day/Month

For telemetry:

~~~text
2026-11-01..2026-11-07 -> Shard A
2026-11-08..2026-11-14 -> Shard B
2026-11-15..2026-11-21 -> Shard C
~~~

Querying one week of data easily bounds the shard scope. Retention cleanup can also be convenient when data is grouped by time ranges.

### 10.2. Hot Current Bucket

If 90% of incoming events have `occurredAt=today`, all same-day writes may go to one shard.

A hybrid option:

~~~text
Shard key = (dayBucket, hash(deviceId) mod 16)
~~~

Within one day there are 16 logical buckets, spreading writes from many devices.

In return, a full-day query must read all 16 buckets and merge. This is the **write parallelism vs. read fan-out** trade-off.

### 10.3. Late-Arriving Events

An event occurring on Nov 01 that arrives on Nov 14 must be routed per the chosen rule:

- By event time: goes to the older shard/bucket.
- By ingestion time: goes to the current shard.

The choice affects queries, retention, repair, and rebalancing. You cannot switch rules arbitrarily per producer without clearly documenting the time definition.

### 10.4. Timestamp Is Not Automatically the Partition Key

In Cassandra, `occurredAt` can be a clustering column inside a partition keyed by `(deviceId, day)`. That enables time-range scans **within the partition**, not cluster-wide sharding by timestamp.

## 11. Directory-Based Sharding: Routing via a Catalog

Instead of deriving all locations from a hash or range, the system maintains a **directory/routing catalog**:

~~~text
Routing directory
---------------------------------
tenant T17   -> Shard A
tenant T18   -> Shard C
tenant T19   -> Shard B
tenant T20   -> Shard B
---------------------------------
~~~

The router consults the directory to learn which shard currently owns the data.

~~~mermaid
flowchart TD
    C["Client query T17"] --> R["Router"]
    R --> D["Routing directory"]
    D --> R
    R --> S["Shard A"]
~~~

### 11.1. Benefits

- Flexibly move a tenant or key group to another shard without changing the hash formula.
- Assign a large tenant to a dedicated shard.
- Support placement by jurisdiction, Region, or specialized hardware.
- Support routing by business owner rather than a single hash.
- Decouple **logical partition identity** from **current physical location**.

### 11.2. Costs

- The directory must meet required availability and consistency levels.
- Routers may cache stale routes.
- Changing routes while copying data requires a safe ownership-transfer protocol.
- The directory can become a bottleneck if queried directly on every request.
- Must handle failover, metadata versioning, split-brain, and recovery.

### 11.3. Directory Entries Need Not Be Per-Record

Do not assume you need one metadata row per user. You can index by:

- Tenant ID.
- Logical bucket.
- Range chunk ID.
- Partition group.
- Region affinity.

Example:

~~~text
bucket 001 -> Shard B
bucket 002 -> Shard D
bucket 003 -> Shard A
~~~

One entry manages thousands of records, keeping directory size small.

### 11.4. A Directory Can Also Back Range Sharding

Practical range sharding often needs metadata:

~~~text
[0000,2500) -> Shard A
[2500,5000) -> Shard C
[5000,7500) -> Shard B
[7500,MAX)  -> Shard D
~~~

Here **ranges** define data units; the **directory** stores each range's current location. The two concepts are not mutually exclusive.

## 12. What Should a Routing Directory Contain?

A minimal entry with only `tenantId` and `shardId` is insufficient for safe data movement.

Example metadata:

~~~json
{
  "routingKey": "TENANT#T17",
  "logicalPartition": "TENANT#T17",
  "destinationShard": "shard-03",
  "placementEpoch": 42,
  "state": "ACTIVE",
  "region": "ap-southeast-1",
  "updatedAt": "2026-11-14T09:00:00Z"
}
~~~

### 12.1. Important Fields

| Field | Purpose |
|---|---|
| `routingKey` | Logical identifier key for route lookup |
| `destinationShard` | Shard currently holding authority |
| `placementEpoch` | Monotonic version for ownership transfers |
| `state` | `ACTIVE`, `MIGRATING`, `READ_ONLY`, or equivalent state |
| `region` | Deployment region if data residency is required |
| `updatedAt` | For observability and investigation |

`placementEpoch` is especially useful to **prevent stale routers/workers from writing to a shard that has lost ownership**.

### 12.2. Atomic Metadata Transition

If two coordinators edit concurrently:

~~~text
Coordinator A: T17 -> Shard B.
Coordinator B: T17 -> Shard C.
~~~

an appropriate CAS/transaction/consensus mechanism for metadata is needed to establish a single valid owner version.

Merely storing a JSON file on each application instance and letting them update it independently does not yield a shared ownership decision.

### 12.3. Route Caching

Routers can cache directory lookups to avoid reading metadata on every request:

~~~text
Router cache:
  T17 -> Shard A, epoch=41.

Directory:
  T17 -> Shard B, epoch=42.
~~~

When the cache is stale, the router may send requests to A. Shard A must have clear behavior:

- Reject writes carrying an old epoch.
- Return a redirect/stale-route signal.
- Let the client/router refresh the directory.
- Retry on Shard B only with appropriate idempotency/consistency.

A must never silently accept writes after B has become the owner.

### 12.4. TTL Does Not Replace Epochs

Lowering cache TTL to 5 seconds shrinks the stale-route window, but does not eliminate races within those 5 seconds. For single-owner writes, **epochs/fencing** or a cutover protocol is still necessary.

### 12.5. How Available Must the Directory Be?

If the directory fails and a router has an empty cache:

~~~text
New request -> target shard unknown.
~~~

The design must decide:

- Does the metadata service have replication/quorum?
- Can routers use a cached route snapshot?
- Are stale reads allowed on old routes?
- For writes whose owner cannot be verified, should it fail-closed?
- Can metadata bootstrap from a snapshot?

The directory is a **control plane** component; if built poorly, it becomes a single point of failure.

## 13. Java Example: Router Using Logical Buckets and a Directory

This is an illustrative design for application-managed sharding, **not applicable to replace MongoDB/Cassandra/DynamoDB internal routing**.

### 13.1. Defining Routing Data

~~~java
public record RoutingEntry(
        int bucketId,
        String shardId,
        long placementEpoch,
        String state
) {
}
~~~

An interface:

~~~java
public interface RoutingDirectory {
    RoutingEntry getByBucket(int bucketId);
    RoutingEntry refreshByBucket(int bucketId);
}
~~~

### 13.2. Computing the Bucket

Suppose we use `HashBucketRouter` from earlier with 1024 fixed buckets:

~~~java
HashBucketRouter hashRouter = new HashBucketRouter(1024);

int bucketId = hashRouter.bucketFor("TENANT#T17#USER#U101");
RoutingEntry entry = directory.getByBucket(bucketId);

// Send request to entry.shardId()
// with placementEpoch = entry.placementEpoch()
~~~

### 13.3. Cases to Handle

A production router will need:

1. Standardized, consistent hashing/encoding.
2. Validation of directory entries.
3. Connection pools per shard.
4. Deadlines, timeouts, and bounded retries.
5. Stale-route handling and directory refresh.
6. Side-effect protection on retries via idempotency keys.
7. Tracing of route versions.
8. Distinguishing routing errors from missing-record errors.

### 13.4. Pseudocode for Safe Route Transitions

~~~text
routeAndWrite(request):
    bucket = stableHash(request.routingKey) mod BUCKET_COUNT
    entry = directory.read(bucket)

    for attempt in boundedAttempts:
        result = sendToShard(
            entry.shardId,
            request,
            entry.placementEpoch
        )

        if result == SUCCESS:
            return SUCCESS

        if result == STALE_ROUTE:
            entry = directory.refresh(bucket)
            continue

        if result == UNKNOWN_OUTCOME:
            reconcileByRequestId()
            continue only if retry is safe

        return result

    return ROUTING_UNAVAILABLE
~~~

**Do not blindly retry every timeout on the new shard**: the old shard may have committed before the response was lost. Use a durable `operationId` or reconciliation tooling to prevent duplicate writes.

## 14. Query Routing: Single-Shard, Multi-Shard, and Scatter–Gather

### 14.1. Targeted Query

Query with the full shard key:

~~~text
GET learner progress
WHERE tenantId=T17 AND learnerId=L001
~~~

The router can compute one target bucket/shard and send the request directly.

Benefits:

- Fewer network hops.
- Fewer shards involved.
- Predictable latency.
- Facilitates conditional/transactional operations within a shard.

### 14.2. Scatter–Gather

Query without the shard key:

~~~text
GET all learners
WHERE courseId=C101
ORDER BY progressPercent DESC
LIMIT 20
~~~

If data is sharded by `learnerId`, the router may have to:

1. Send the query to many shards.
2. Have each shard run its portion.
3. Collect results.
4. Merge and sort.
5. Return the global top 20.

~~~mermaid
flowchart TD
    Q["Top 20 learners in course C101"] --> R["Query coordinator"]
    R --> A["Shard A: local top 20"]
    R --> B["Shard B: local top 20"]
    R --> C["Shard C: local top 20"]
    A --> M["Merge and global top 20"]
    B --> M
    C --> M
    M --> U["Client"]
~~~

This can consume significant CPU, network, and RAM on the coordinator.

### 14.3. Query Fan-Out Affects Tail Latency

Suppose a request requires responses from 16 shards. It takes only one slow shard to degrade the entire query if results must wait for all.

Do not measure single-shard latency and conclude global queries share the same p99. Fan-out increases the probability of hitting a slow branch.

### 14.4. Fan-Out Multiplies Load

One request hitting 16 shards generates **16 subqueries**. 10,000 requests/second of this type can generate up to 160,000 subquery invocations/second before considering caching or optimization.

These numbers are an illustrative model. Actual per-subquery cost and concurrency depend on the engine, but load multiplication is a risk that must be measured.

### 14.5. Are Partial Results Acceptable?

If a shard times out, different contracts exist:

- Fail the whole query to avoid returning an incomplete dataset.
- Return partial results with clear flags and failed-shard details.
- Drop non-essential portions only in analytics.

**Never silently return an inaccurate top 20** when users were promised complete exact results.

## 15. Query Patterns Benefiting or Suffering Under Each Model

| Access Pattern | Hash | Range | Directory |
|---|---|---|---|
| Point lookup with shard key | Good | Good | Good if metadata lookup is efficient |
| Range scan on original shard key | May fan out | Often good pruning | Depends on grouping/lookup |
| Monotonically increasing keys | Usually avoids hot tail across keys | Prone to hot tail | Depends on placement |
| Single very hot key | Not solved automatically | Not solved automatically | Can isolate owner, does not split key |
| Changing physical shard count | Ring/virtual buckets reduce remapping | Split/move ranges | Reassign metadata owner + move data |
| Per-tenant data residency | Needs extra mapping constraints | Can use tenant ranges by design | Very flexible |
| Large tenant needs dedicated shard | Depends on hash and virtual buckets | Can split if key permits | Easy to assign, needs split support if huge |
| Coordinating metadata | Hash/ring/token map | Range/chunk map | Lookup directory |
| Monotonic time hotspots | Mitigated if hashed on diverse keys | High risk | Depends on grouping/bucketing |
| Cross-shard sort/aggregate | May hit many shards | Prunes if query stays within range | Depends on catalog and access pattern |

These are **design guidelines**, not benchmarks for every database. If a database supports dedicated indexes, query planners, and automatic resharding, actual behavior may differ. Always ground decisions in real cardinality and traffic distributions.

## 16. Hot Shards, Hot Partitions, and Skew

### 16.1. Data-Volume Skew

Suppose:

~~~text
Shard A: 100 GB
Shard B: 100 GB
Shard C: 100 GB
Shard D: 900 GB
~~~

D is nine times larger than the other shards. Without rebalancing, storage capacity is bounded by D even while other nodes have free space.

### 16.2. Request-Rate Skew

~~~text
Shard A: 2,000 QPS
Shard B: 2,100 QPS
Shard C: 1,900 QPS
Shard D: 40,000 QPS
~~~

Shard storage sizes may be equal, yet D still overloads due to request rate.

### 16.3. Write-Byte Skew

If one tenant writes large logs at 1 MB/event while another writes 1 KB, balancing record counts does not balance write bandwidth.

Track:

- QPS per shard and top keys.
- Bytes read/write.
- CPU and disk utilization.
- Compaction/flush backlog.
- Network throughput.
- p50/p95/p99 latency.
- Hot partitions/tenants.

### 16.4. Hashing Balances Keys, Not Heat

100,000 users distribute well across four shards, yet user `U777` generates 70% of all writes. `Hash(U777)` still lands on one shard.

To improve:

- Aggregate writes via an aggregation layer.
- Shard child data by `(userId, bucket)` if invariants allow.
- Use queues and batching to smooth bursts.
- Isolate ultra-hot tenants onto dedicated resources via the directory.
- Change the data model to avoid a single counter/document bottleneck.

### 16.5. Salting

Some systems add a salt/bucket to the shard key:

~~~text
Before: TENANT#T17
After:  TENANT#T17#BUCKET#00..15
~~~

Writes can spread across 16 buckets, but reads/aggregates for `T17` must now query multiple buckets or use another projection.

**Do not salt arbitrarily for data requiring uniqueness or single-key transactions.** If two requests creating the same username land randomly in two buckets, uniqueness can be broken.

## 17. Multi-Tenant Sharding and Data Residency

### 17.1. Shard by Tenant

~~~text
Tenant T17 -> Shard A.
Tenant T18 -> Shard B.
Tenant T19 -> Shard B.
~~~

Pros:

- Easy to scope queries by tenant.
- Easy to manage per-tenant retention/migration.
- Can support data residency or tenant isolation.

Cons:

- A giant tenant can exceed one shard.
- Load across tenants is uneven.
- Requires a policy as tenants grow.

### 17.2. Shard by `(tenantId, userId)`

A composite key allows one tenant's data to span multiple shards.

~~~text
(T17,U001) -> shard A
(T17,U002) -> shard C
(T17,U003) -> shard B
~~~

Pros: distributes load across users.

Cons: exporting all data for a tenant may fan out; cross-user transactions within a tenant can be complex.

### 17.3. Hybrid by Tenant Group

A directory can manage:

~~~text
SMALL_TENANT_GROUP_1 -> Shard A
SMALL_TENANT_GROUP_2 -> Shard B
LARGE_TENANT_T17    -> Shards C,D,E
~~~

Small tenants are packed together; large tenants are split by a secondary key.

This design can optimize cost, at the expense of a more complex catalog and query rules.

### 17.4. Data Residency

If Tenant `T17`'s data must remain in a specific Region, a global random hash across all Regions is unsuitable.

One model:

~~~text
tenantId -> allowed Region
       -> logical partition/bucket in Region
       -> physical shard in Region
~~~

Routing metadata must be protected against authorization/region-transfer bugs. Never let retries send data to a disallowed Region simply because a node has lower latency.

### 17.5. Tenant Isolation Is Not Achieved by Routing Alone

Per-tenant routing does not replace authorization. Every query must still verify tenant identity and access rights at the appropriate boundary.

A client supplying another `tenantId` header must not be allowed to read that tenant's shard simply because the router knows the address.

## 18. MongoDB: Ranged Shard Keys and Hashed Shard Keys

MongoDB provides database/collection-level sharding with system-managed metadata and routing components. In common configurations, chunk/range metadata lets routers identify relevant shards.

### 18.1. Hashed Shard Key

Example using `mongosh` in a properly configured sharded cluster:

~~~javascript
sh.shardCollection(
  "academy.progress",
  { learnerId: "hashed" }
);
~~~

This illustrates the mechanism, omitting full deployment prerequisites, permissions, indexes, and cluster configuration. A hashed shard key spreads sequential/distinct `learnerId` values across the hash space.

**Trade-off:** Queries by `learnerId` are well targeted, while queries for `learnerId` between two original values may not correspond to a contiguous hash range.

### 18.2. Ranged Shard Key

~~~javascript
sh.shardCollection(
  "academy.orders",
  { tenantId: 1, orderId: 1 }
);
~~~

This defines an ordered shard key over those fields. For queries matching a shard-key prefix, the query router can prune chunk ranges.

If `orderId` increases sequentially within a tenant and drives the trailing ordering of writes, evaluate for hot ranges/chunks.

### 18.3. Do Not Confuse a Shard Key with an Arbitrary Index

A collection having an index on `email`, `courseId`, or `createdAt` **does not mean** data is distributed by that index.

An index accelerates queries within a shard; effective routing still depends on shard-key predicates or specific query-routing mechanisms.

### 18.4. Unique Constraints in Sharded Collections

In MongoDB, enforcing unique indexes on sharded collections has constraints tied to the shard key/index shape and configuration. **Do not assume** an arbitrary unique secondary index on `email` is enforced cluster-wide when sharding by another `learnerId`.

If the invariant is unique `(tenantId, emailCanonical)`, verify index capabilities/shard-key design or use a sufficiently strong claim point.

### 18.5. Chunk Movement and the Balancer

When data skews, the system can move chunks/ranges to rebalance. However, routing metadata must update and in-flight requests during migration must follow the product's internal mechanisms.

Applications using `mongos`/standard drivers should not override it with an incompatible modulo hash.

### 18.6. Queries Without the Shard Key

~~~javascript
db.progress.find({ courseId: "C101" });
~~~

If the shard key is `learnerId` and the query omits a routable predicate, it may have to scatter–gather. This is why a secondary index does not always eliminate cross-shard query cost.

## 19. Cassandra/ScyllaDB: Tokens and Partition Keys

### 19.1. Partition Key Determines the Token

In Cassandra with an appropriate partitioner, the partition key is hashed into a token and mapped to token ranges owned by nodes/replicas.

~~~text
partition key -> token -> token owners -> replicas
~~~

A common algorithm in Cassandra is `Murmur3Partitioner`; token assignment, replica placement, and topology are managed by the engine.

### 19.2. Table Design Example

~~~sql
CREATE TABLE activity_by_learner_day (
    tenant_id text,
    learner_id text,
    activity_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY (
        (tenant_id, learner_id, activity_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

Here:

- The partition key is `(tenant_id, learner_id, activity_day)`.
- Records for one learner on one day are grouped into a single logical partition.
- Clustering columns support queries by `occurred_at` within that partition.
- The token from the partition key determines placement, not `occurred_at`.

### 19.3. Querying with the Right Routing Key

~~~sql
SELECT occurred_at, event_id, event_type
FROM activity_by_learner_day
WHERE tenant_id = 'T17'
  AND learner_id = 'L001'
  AND activity_day = '2026-11-14'
  AND occurred_at >= '2026-11-14T08:00:00Z';
~~~

The query provides the full partition key and an appropriate clustering predicate; data is bounded to a single logical partition per the schema.

### 19.4. Do Not Query All Learners by Date Alone

With only:

~~~sql
WHERE activity_day = '2026-11-14'
~~~

most of the partition key is missing, so this query cannot be served efficiently from a single token range under this table design.

You may need another query table, a search/analytics projection, or a different access pattern.

### 19.5. Avoid Unbounded Partitions

If a learner generates millions of events/day, a daily logical partition can still grow too large.

You can bucket by hour or `(day, segment)` and fan out reads when needed. Bucketing must be evaluated against partition size, write rate, TTL, and queries.

### 19.6. Replication and Vnodes

A token range can have multiple replicas; replica count is not range count. When rebalancing or adding nodes, the system streams data and handles ownership via its protocol.

Do not write custom programs to edit token ownership instead of using official operational tools.

## 20. DynamoDB: Hashed Partition Keys, Not an Application Shard Router

### 20.1. DynamoDB Manages Physical Partitions

In DynamoDB, a table has a **partition key** and optionally a **sort key**. The service uses the partition key value and internal placement management to distribute items across storage resources.

The application must not assume it can compute:

~~~text
hash(PK) mod 8 -> physical DynamoDB node 3
~~~

and contact that node directly. This is a managed service whose internal partition placement, capacity, and topology can change.

### 20.2. Primary-Key Access Patterns

Example:

~~~text
PK = TENANT#T17#LEARNER#L001
SK = COURSE#C101
~~~

A `Query` by PK can fetch related items in the same logical partition. To query an SK range, use a sort-key condition matching the API and data type.

~~~text
PK = DEVICE#D17#DAY#2026-11-14
SK = EVENT#2026-11-14T09:01:00Z#EVT001
~~~

This is **access-path modeling**, not cluster-wide physical sharding by timestamp.

### 20.3. Hot Partition Keys

If every request writes to:

~~~text
PK = GLOBAL_COUNTER
~~~

then even if the table spans many physical partitions, concentrated access on the same key can cause throttling or throughput limits per service mechanics.

An option for counters that tolerate aggregation:

~~~text
PK = GLOBAL_COUNTER#BUCKET#00
PK = GLOBAL_COUNTER#BUCKET#01
...
PK = GLOBAL_COUNTER#BUCKET#15
~~~

Each request writes to an appropriate bucket. Reading the total requires querying/getting and summing the buckets; consistency and error bounds must be defined.

### 20.4. Write Sharding Has Trade-Offs

For independent events, you can append a shard suffix to the partition key:

~~~text
PK = EVENT#2026-11-14#B03
~~~

Buckets help spread traffic when there are enough distinct keys. However, querying all events on the 14th must read multiple buckets and merge.

If you need a **unique username** per tenant, never scatter claims for the same username into random buckets and assume uniqueness holds. You need an authoritative claim key with conditional writes/transactions.

### 20.5. GSIs Have Their Own Distribution

A GSI is a separate access path with its own key schema, subject to its own hotspots and capacity costs. Even distribution on the base table does not guarantee even distribution on the GSI.

Example GSI partition key:

~~~text
status = "PENDING"
~~~

If millions of items share `status = "PENDING"`, that is a low-cardinality key. You may need bucketing, a redesigned key schema, or another read model.

### 20.6. Adaptive Capacity and Autoscaling

DynamoDB has internal capacity/distribution mechanisms, but they should not be treated as a guarantee that arbitrarily skewed access patterns will scale without limit.

Partition-key design must still account for **cardinality, bytes, per-key read/write rates**, and current API/resource limits.

## 21. Redis Cluster: Hash Slots and Cluster-Managed Routing

### 21.1. Hash Slots

Redis Cluster uses **16,384 hash slots** in its standard cluster model. A key maps to a hash slot per Redis's hashing rule, and each slot belongs to a node.

~~~text
Key -> hash slot [0..16383] -> cluster node
~~~

Clients should not substitute their own SHA-256 modulo Redis node count for Redis's slot rule.

### 21.2. Hash Tags

Redis supports hash tags via curly braces in keys:

~~~text
user:{T17}:profile
user:{T17}:settings
user:{T17}:preferences
~~~

The `T17` substring inside braces ensures those keys map to the same slot per Redis Cluster rules. This is useful for multi-key commands/scripts requiring a single slot.

**Trade-off:** If all data for a large tenant shares one hash tag, it can create a hot slot. Never attach the same tag across every tenant or every item just for transaction convenience.

### 21.3. `MOVED` and `ASK`

When a slot changes owners or a client hits the wrong node, Redis Cluster uses redirect mechanisms such as **`MOVED`** and **`ASK`**.

A cluster-aware client must understand those responses, refresh its slot map, and follow Redis's resharding protocol.

### 21.4. Stale Routing Cache

~~~text
Client thinks slot 1200 -> Node A.
Cluster already moved slot 1200 -> Node B.
~~~

If the client ignores redirects, requests fail. If handled properly, routes update without the application managing a business-level key→node table.

### 21.5. Multi-Key Operations

In a cluster, multi-key operations can require keys to reside in the same slot depending on the command. Operations spanning two different slots do not become an atomic transaction merely by pipelining them.

### 21.6. Hash Slots Do Not Create Business Isolation

Putting two keys in the same slot satisfies routing constraints for certain atomic Redis operations, but it does not solve durability/replication/failover and does not create transactions across another database.

## 22. Elasticsearch/OpenSearch: Routing to Primary Shards

### 22.1. Document Routing

A search engine shards an index into primary shards and optionally replica shards.

In Elasticsearch/OpenSearch, document routing is normally computed from the document ID or a custom routing key using the engine's algorithm.

~~~text
_routing key -> primary shard -> primary/replicas
~~~

Across versions and configurations, primary shard counts and mapping rules are index properties that must be managed. Do not assume primary shard counts can be changed arbitrarily without split/shrink/reindex operations.

### 22.2. Custom Routing

One planning pattern:

~~~http
PUT /course-events/_doc/EVT001?routing=T17
Content-Type: application/json

{"tenantId":"T17","courseId":"C101","eventType":"START"}
~~~

This illustrates the API; when using custom routing, related `GET`/`UPDATE`/`DELETE` operations must supply matching routing per engine semantics.

### 22.3. Searching with Routing

If a query only needs tenant `T17`, providing the matching routing can reduce the number of shards searched compared to querying every shard in the index.

However, custom routing for a massive tenant sends all of that tenant's data to a single shard, creating a hotspot. Custom routing is not free.

### 22.4. Routing Is Not a Security Boundary

A client knowing `routing=T17` is not automatically authorized to read `T17`'s data. Access control must be enforced separately.

### 22.5. Index Rollover and Migration

If data moves across old/new indices or index aliases, a business key can exist in multiple concrete indices. Never equate `_id` uniqueness within a single index with system-wide uniqueness across rollovers/reindexes.

## 23. Comparison Table of the Three Strategies

| Criterion | Hash-Based | Range-Based | Directory/Lookup-Based |
|---|---|---|---|
| Determines logical unit | Hash of shard key | Ordered key interval | Routing entry |
| Point query lookup | Compute hash + placement | Locate range | Metadata lookup |
| Range query on original key | Usually fans out | Can prune well | Depends on catalog grouping |
| Monotonically increasing keys | Distributes well across keys with good hash | Prone to hot tail | Depends on placement strategy |
| Single ultra-hot key | Cannot split automatically | Cannot split automatically | Can isolate, still needs access-pattern split |
| Changing physical shard count | Ring/virtual buckets reduce remapping | Split/move ranges | Reassign owner and migrate |
| Per-tenant data residency | Needs extra policy | Possible via tenant ranges | Flexible |
| Metadata coordination | Hash/ring/token map | Range map | Directory service/table |
| Operational overhead | Stable hash, rebalancing | Splits/merges and boundary hotspots | Metadata availability, epochs, stale routes |
| Best suited for | Point lookups and wide key distribution | Range scans, time/order locality | Tenant placement, customization, targeted moves |

**Important:** These are **design principles**, not performance guarantees for every database. Real systems often combine techniques: hashing to logical buckets, range chunks in indexes, directory mappings to physical nodes.

## 24. Resharding: Adding or Removing Shards on Live Data

### 24.1. What Is Resharding?

**Resharding** changes how data is distributed across shards, for example:

~~~text
Before:
  Bucket 100 -> Shard A.

After:
  Bucket 100 -> Shard D.
~~~

Or:

~~~text
Before:
  Range [1000,5000) -> Shard B.

After:
  Range [1000,3000) -> Shard B.
  Range [3000,5000) -> Shard D.
~~~

It is not merely editing a routing table: **data, mutations occurring during copy, and write authority** must all be handled.

### 24.2. Reasons to Reshard

- A shard approaches capacity.
- CPU/disk throughput is skewed.
- A tenant grows rapidly.
- Data residency policy changes.
- Need to shrink the blast radius of a large customer.
- Need to upgrade infrastructure for more capacity.
- A failed shard needs replacement/recovery.

### 24.3. Static Data vs. Data Under Active Writes

Copying 100 GB with zero writes is conceptually straightforward. Copying while clients continuously write creates races:

~~~text
t1 Copy K=v1 from A to B.
t2 Client writes K=v2 to A.
t3 B still only has K=v1.
t4 Router switches to B.
~~~

Without syncing mutation `v2` before cutover, clients reading B see stale data or lose the update.

### 24.4. Need an Ordered Source of Changes

Options include:

- WAL/CDC/change streams.
- Log sequence numbers or watermarks.
- Checkpointed snapshot copies.
- Replaying delta mutations after the snapshot.
- Brief write pauses at cutover if business rules permit.

Each approach has its own contract and does not automatically equal a cross-shard transaction.

## 25. Conceptual Safe Online Migration Workflow

A possible design:

~~~mermaid
flowchart TD
    A["Directory: A owns range/bucket"] --> B["Provision destination B"]
    B --> C["Copy snapshot from A"]
    C --> D["Replay changes after watermark"]
    D --> E["Reconcile source and destination"]
    E --> F["Fenced cutover: increment epoch"]
    F --> G["Router refreshes to B"]
    G --> H["Monitor and handle stale routes"]
    H --> I["Keep old source for safe retention"]
    I --> J["Cleanup after verification"]
~~~

### 25.1. Phase 1 — Preparation

- Select the bucket/range to move.
- Verify the destination has enough storage and capacity.
- Snapshot metadata, current owner epoch, and backup prerequisites.
- Define the rollback path and retention window.

### 25.2. Phase 2 — Snapshot Copy

Copy data up to an appropriate consistent point:

~~~text
Snapshot watermark = W1000.
~~~

Without a consistent snapshot, an alternative protocol is needed so mutations during the scan are not missed.

### 25.3. Phase 3 — Delta Catch-Up

Mutations after `W1000` must be applied in proper order/semantics:

~~~text
W1001 PUT K=v2
W1002 DELETE J
W1003 PUT L=v5
~~~

Do not copy only currently existing keys; **`DELETE`/tombstones** are equally critical so deleted records are not resurrected.

### 25.4. Phase 4 — Validation

Reconcile:

- Record counts in the range.
- Last applied change watermark.
- Key/version checksums per segment.
- Whether `DELETE`s have been reflected.
- Uniqueness/ownership constraints.
- Source/destination lag.

### 25.5. Phase 5 — Cutover

Transferring write authority requires a decisive switch point:

~~~text
Before epoch=41: owner A.
After  epoch=42: owner B.
~~~

Shard A must stop committing writes at epoch 41 once B holds epoch 42 under a strong contract. Use fencing, safe leases, consensus, or internal database mechanisms.

### 25.6. Phase 6 — Resolving Stale Routes

An old router hits A:

~~~text
A: STALE_ROUTE owner=B epoch=42.
Router: refresh directory, retry by operationId.
~~~

Do not retry indefinitely or create records on both shards when a timeout leaves the prior commit outcome unknown.

### 25.7. Phase 7 — Cleanup

Delete data on A only when:

- Cutover has stabilized.
- No reader/snapshot/rollback dependency needs the old copy.
- The recovery path is verified.
- Late mutations have been processed.

Deleting the source right after copying can make rollback impossible.

### 25.8. Naive Dual Writes Can Cause Corruption

A naive approach:

~~~text
Application PUT to A.
Application PUT to B.
~~~

does not guarantee both writes succeed together. If A succeeds and B fails, the shards diverge. If retries reorder mutations, B can retain an older value.

**Dual writing is not a transaction**; if used, it requires strict idempotency, ordering, reconciliation, and a cutover protocol.

## 26. Route Caches, Stale Metadata, and Fencing Epochs

### 26.1. Race Between Lookup and Write

~~~text
t1 Router X reads directory: K -> A, epoch 41.
t2 Coordinator moves K -> B, epoch 42.
t3 Router X sends write to A with epoch 41.
~~~

If A still accepts writes, ownership splits.

### 26.2. Fencing

The shard or an authoritative layer must reject writes with invalid epochs:

~~~text
if request.epoch != currentOwnershipEpoch:
    reject STALE_ROUTE
~~~

This is the concept; production implementations must guard the epoch check and write commit as an atomic operation/protocol. If checking the epoch and writing can race, fencing is merely cosmetic.

### 26.3. Bounded Leases

A lease grants an owner authority for a bounded duration. Yet when a lease expires, an old worker may still be executing.

To be safe, the write target must know the new owner version and reject stale requests. Lock TTL alone is insufficient if the target does not enforce fencing.

### 26.4. Reads During Migration

Options:

- Read from source until cutover, then read from destination.
- Use versioned redirects.
- Use shadow reads for verification without returning shadow results directly.
- In some systems, read from both and resolve by version.

Do not assume “reading either shard is fine” if the two sides are unreconciled or snapshots differ.

### 26.5. Do Not Report `NOT_FOUND` Prematurely

A stale router queries the wrong Shard A after cutover; A lacks the key and returns 404. If the application treats 404 as non-existent and creates a new record, duplicates occur.

Distinguish:

- `SHARD_NOT_OWNER`.
- `OBJECT_NOT_FOUND` on the true owner.
- `UNKNOWN_OUTCOME`.
- `STALE_ROUTE`.
- `TRANSIENT_UNAVAILABLE`.

Routing error codes should carry enough detail for safe retries without leaking sensitive topology to public clients.

## 27. Cross-Shard Transactions and Uniqueness

### 27.1. Single-Shard Transactions Are Simpler

Suppose a reservation and payment intent reside on the same logical partition and the engine supports atomic updates within that scope. That reduces participants compared to a transaction spanning three shards.

### 27.2. Do Not Force Every Relationship onto One Shard

If you need:

~~~text
Transfer 100 from Account A on shard 1
               to Account B on shard 9
~~~

and the business requires atomicity, the system needs an appropriate distributed transaction protocol or a ledger/workflow model designed to preserve invariants.

An HTTP batch of two `UPDATE` statements to two shards **is not automatically a transaction**.

### 27.3. Global Unique Keys

Two records:

~~~text
Shard A: user U101, email=an@example.com
Shard B: user U202, email=an@example.com
~~~

If `email` is not part of the shard key and each shard checks only a local unique index, both can be created without a cluster-wide uniqueness mechanism.

Options:

- Choose a shard key capable of enforcing uniqueness per the engine.
- Use a claim directory keyed by `(tenantId, emailCanonical)` with conditional creates.
- Use full-scope transactions if supported.
- Use a single authoritative source for uniqueness decisions.

### 27.4. Managing Claims During Migration

If a claim key transfers ownership from A to B, cutover must prevent A and B from granting claims to two different requests. Fencing epochs and versions play the same role as in a user store: **metadata and business ownership must move safely**.

### 27.5. Foreign Relationships and Joins

NoSQL encourages designing around access patterns. If you must join learners and courses across shards, the application may need fan-out, colocation of related data within reason, or denormalized read models.

Never pick a shard key just to optimize a rare join if it creates a hotspot on the critical write path.

## 28. Cross-Shard Pagination and Sorting

### 28.1. Why Does `OFFSET` Scale Poorly?

Query:

~~~sql
SELECT *
FROM activities
ORDER BY occurred_at DESC
OFFSET 100000 LIMIT 50;
~~~

If data spans multiple shards, each shard/coordinator may have to scan large amounts of data before finding the final 50 rows. Cost grows with offset.

### 28.2. Cursor Pagination

One approach uses a stable sort-key tuple:

~~~text
Cursor = (lastOccurredAt, lastEventId).
~~~

The next request asks for events smaller than the cursor in the defined order.

### 28.3. Total Ordering Needs a Tiebreaker

`ORDER BY occurred_at` alone when two events share a timestamp can cause duplicates or skipped items in pagination. Use a total order, e.g.:

~~~text
ORDER BY occurred_at DESC, eventId DESC
~~~

Across shards, the coordinator must merge streams using the exact same comparator.

### 28.4. A Cursor Is Not Automatically a Snapshot

While a user paginates, records may be inserted or deleted between requests. Cursors avoid large offset scans, but do not automatically provide a **frozen snapshot** of the entire system.

If an export session requires an immutable list, use an explicit snapshot/time boundary/versioning.

### 28.5. Multi-Shard Cursors

A coordinator may need to store:

~~~text
Cursor:
  shardA.position
  shardB.position
  shardC.position
  sortBoundary
  routingEpoch
~~~

If shard ownership changes between pages, the cursor must be translated/forwarded or backed by a defined snapshot mechanism. Do not assume an opaque cursor byte-string stays valid forever across resharding.

## 29. Capacity Planning: Sizing Shard Count by Data and Traffic

### 29.1. Do Not Just Divide Total Storage

Suppose an application has:

~~~text
Live logical data:       6 TB
Replication factor:      3
Growth:                  150 GB/day
Peak write throughput:   50,000 writes/sec
Peak read throughput:   200,000 reads/sec
~~~

You cannot simply divide 6 TB by 3 shards and conclude each shard is 2 TB.

You must also account for:

- Physical replicas and indexes.
- Compression ratio.
- WAL/commit logs, SSTable compaction, or storage-engine overhead.
- Temporary space during resharding.
- Byte and request-rate distribution across keys.
- Headroom for node/AZ loss.
- Workload I/O and tail-latency requirements.

### 29.2. Illustrative Capacity Model

Suppose 6 TB of live data is logical size after normalization, before replication, temporarily omitting compression/overhead for illustration.

With RF=3:

\[
\text{Replica storage} \approx 6\times3=18\text{ TB}.
\]

If target average utilization is at most 60%:

\[
\text{Raw capacity needed}
\approx\frac{18}{0.6}=30\text{ TB}.
\]

30 TB is a **simplified estimate to understand the math**, excluding snapshots, indexes, WAL, temporary resharding headroom, skew, and growth. Never treat it as production sizing.

### 29.3. Per-Shard Write Rate

Suppose 50,000 writes/sec are distributed evenly across 10 physical shards:

\[
50,000/10=5,000\ \text{writes/sec/shard}.
\]

If one shard receives 40% of traffic due to a hot key, it handles:

\[
50,000\times0.4=20,000\ \text{writes/sec}.
\]

That is four times the planned average, even though total shard count did not change.

### 29.4. Size for Peak, Not Just Average

An application averaging 1,000 writes/sec but hitting 100,000 writes/sec during a flash sale cannot be sized for the average if the peak is business-critical.

Understand:

- How long bursts last.
- How much buffering/queuing can absorb.
- Time needed to autoscale or rebalance.
- Whether per-partition/per-shard limits exist.
- Whether remaining capacity suffices if one shard/node fails.

### 29.5. Shard Count Carries Its Own Cost

Increasing shards can increase:

- Metadata.
- Connections/file handles.
- Replication traffic.
- Query fan-out.
- Scheduling/compaction overhead.
- Rebalance time.
- Snapshot/monitoring complexity.

Therefore **the highest shard count is not the best**. Find a balance among shard size, growth headroom, and background overhead.

## 30. Observing Routing and Sharding Effectiveness

### 30.1. Key Metric Groups

| Metric | Meaning |
|---|---|
| Per-shard read/write QPS | Load distribution across shards |
| Bytes read/write per shard | Payload-size skew |
| Live bytes / storage utilization | Proximity to capacity limits |
| Hot keys/partitions | Individual keys consuming outsized resources |
| Query fan-out count | How many shards each query touches |
| Targeted query ratio | Share of queries pinpointing shards |
| Scatter–gather latency p95/p99 | Cost of multi-shard queries |
| Router cache hit/miss | Load sent to the directory |
| Directory lookup latency | Control-plane bottlenecks |
| Stale-route/redirect count | Degree of metadata staleness |
| Routing epoch distribution | Which routers still hold old epochs |
| Rebalance bytes and duration | Cost of moving data |
| Migration lag/watermark | Whether destination has caught up to source |
| Dual-owner/fencing rejection | Detection of writes to wrong owners |
| Cross-shard transaction abort | Contention or coordination failures |
| Replica lag/repair backlog | Convergence after shard moves |
| Data residency violations | Risk of wrong-Region placement |

### 30.2. Targeted Query Ratio

A useful measure:

\[
\text{TargetedQueryRatio}
=\frac{\text{queries directed to intended limited shards}}
{\text{total eligible queries}}.
\]

Clearly define what counts as targeted: a single shard or a bounded set pruned by range. Do not equate a query touching two adjacent range shards with one scattering to 200 shards.

### 30.3. Latency Breakdown by Fan-Out

A dashboard might break down:

~~~text
fanOut=1:      p99 = 15 ms
fanOut=2..4:   p99 = 45 ms
fanOut=5..16:  p99 = 110 ms
fanOut>16:     p99 = 500 ms
~~~

Numbers are illustrative. If many slow endpoint queries fall into `fanOut>16`, revisit the access path or build a query table/read model.

### 30.4. Do Not Judge by Balanced Shard Counts Alone

Suppose shards have equal storage bytes, yet one shard persistently hits a 2-second p99 due to a hot partition key. A storage-only dashboard will miss the incident.

Measure **bytes, operations, latency, CPU/I/O, and access patterns** together.

### 30.5. Metric Cardinality

Never put raw emails or `userId`s into Prometheus labels, causing high cardinality and data leaks. Store top hot keys as hashed/anonymized identifiers in diagnostic systems with access controls and appropriate retention.

## 31. Choosing a Strategy for Three Workloads

### 31.1. Workload A — Learner Profiles

~~~text
100 million learners.
90% GET by learnerId.
8% UPDATE progress by learnerId.
2% analytics by course/date.
~~~

A reasonable choice is **hashing by `learnerId` or `(tenantId, learnerId)`**, keeping point lookups targeted and dispersing growing keys.

For course/date analytics, consider projections/query tables rather than forcing queries to scan every profile shard.

If large tenants require data residency, select the Region by tenant first, then hash by `learnerId` within that Region.

### 31.2. Workload B — Time-Series Telemetry

~~~text
500,000 events/sec.
Queries usually by deviceId and 1-day time range.
30-day retention.
~~~

A timestamp-only shard key risks a hot tail. One option is **hashing by `deviceId`/bucket**, combined with daily time-bucketing/clustering inside the partition to serve queries.

Queries across “all devices in one hour” may need a separate analytics store/projection because that is a different access pattern.

### 31.3. Workload C — SaaS with Uneven Tenant Sizes

~~~text
20,000 small tenants.
10 very large tenants.
Some tenants require dedicated Regions.
~~~

**Directory-based placement** can help:

- Pack small tenants into shared shard groups.
- Isolate massive tenants.
- Map tenants to permitted Regions.
- Use internal buckets for oversized tenants.

Monitor directory availability, epochs, and migrations, as this is critical for correctness.

### 31.4. Choices Are Not Mutually Exclusive

A hybrid architecture is completely valid:

~~~text
tenantId -> Region (directory)
tenantId + userId -> logical bucket (hash)
bucket -> physical shard (directory)
events within partition -> sorted by occurredAt
~~~

Each layer solves one concern:

1. Residency.
2. Load distribution.
3. Rebalancing.
4. Local range scans.

The trade-off is complexity and metadata/observability requirements.

## 32. Common Design Mistakes

| Design Mistake | Consequence | Proper Thinking |
|---|---|---|
| Choosing an ascending ID range key without measuring peak | Hot tail shard | Hash or add appropriate bucketing |
| Hashing by `tenantId` when one tenant is 80% of writes | One shard overloads | Hybrid tenant + sub-bucket or isolate tenant |
| Hashing directly mod physical shard count, then adding nodes | Most keys must remap | Virtual buckets/ring and migration |
| Reading directory from a single node per request | Routing bottleneck/SPOF | Directory HA, caching + epochs |
| Caching routes forever without refresh | Writes hit old owners | Stale-route handling and fencing |
| Switching routes before delta copy completes | Lost updates/stale reads | Snapshot + replay + fenced cutover |
| Dual-writing A/B without ordering/idempotency | Shards diverge | Checkpointed migration protocol |
| Treating a stale router 404 as object non-existent | Creates duplicates | Distinguish `NOT_OWNER` from `NOT_FOUND` |
| Using a random shard key for range-heavy workloads | Constant scatter–gather | Query matrix/read models |
| String range treated as numeric | Wrong boundaries | Align key encoding/comparators |
| Unchecked range overlaps/gaps | Key has two owners or none | Half-open metadata ranges/atomic updates |
| Thinking `RF=3` means three times the logical shards | Confuses capacity and placement | Separate shards from replicas |
| Assuming hashing protects email privacy | Privacy risk | Separate encryption/authorization |
| Using an eventual GSI as a unique constraint | Two claimants can win | Conditional claims/source of truth |
| Using one global Redis hash tag across the system | Hot slot | Selective colocation |
| Query lacking shard key relying on local indexes | Multi-node fan-out | Distinguish local indexes from routing |
| Increasing shard count endlessly to cut latency | Metadata, fan-out, background cost spike | Workload-driven capacity planning |
| Balancing only by bytes, ignoring QPS | Hot shard still bottlenecks | Monitor QPS/bytes/p99 |
| Moving a tenant to another Region for latency, forgetting residency | Violates data policy | Directory placement policy |
| Equating one shard with one machine | Flawed architecture | Separate logical shards, physical units, replicas |
| Computing managed DB physical shards manually | Misrouting or unsupported | Use official SDKs/drivers/routers |
| Deleting source immediately after cutover | Cannot rollback/repair | Retention + reconciliation |
| Assuming eventual migration preserves uniqueness | Split ownership | Epochs/fencing/transactions |

## 33. Exercise 1 — Selecting a Shard Key

A learning platform has the table:

~~~text
Progress(
    tenantId,
    learnerId,
    courseId,
    lessonId,
    progressPercent,
    updatedAt
)
~~~

Workload:

- 75% fetch all progress for a `learnerId`.
- 15% update one lesson for a `learnerId`.
- 8% aggregate statistics by `courseId`.
- 2% export an entire tenant.

Tasks:

1. Propose a hash shard key.
2. Explain which queries are targeted.
3. Which queries risk scatter–gather?
4. If one tenant generates 70% of traffic, is sharding solely by `tenantId` good?
5. Propose a read model for course statistics.

## 34. Exercise 2 — Modulo and Adding Shards

Old router:

\[
\text{shard}(K)=H(K)\bmod4.
\]

New router:

\[
\text{shard}'(K)=H(K)\bmod5.
\]

Given hashes for six keys:

~~~text
K1=12
K2=17
K3=26
K4=39
K5=44
K6=55
~~~

Tasks:

1. Compute old/new shards.
2. Count how many keys change shards.
3. Explain why enabling the new router before migration causes errors.
4. Propose logical buckets or consistent hashing to shrink data movement.

## 35. Exercise 3 — Range Sharding

Directory:

~~~text
[0, 1000)     -> A
[1000, 5000)  -> B
[5000, 9000)  -> C
[9000, +∞)    -> D
~~~

1. Which shard owns `K=1000`?
2. Which shard owns `K=8999`?
3. Which shards must a range query `[800, 1400)` touch?
4. Which shard must query `[5200, 8800)` touch?
5. If B grows too large, propose a split into two ranges with no gap or overlap.

## 36. Exercise 4 — Hash vs. Range in Time-Series

A system stores 10 million sensor events per minute with ascending timestamps. Reads are primarily by `(deviceId, time range)`.

1. Why does cluster-wide range sharding by timestamp risk a hot tail?
2. Why does hashing by `deviceId` help distribution yet fail to optimize cluster-wide hourly queries?
3. Propose a composite partition key and local time ordering.
4. If one device emits 60% of events, what is needed beyond hashing?
5. If you add hourly bucketing, explain the impact on range queries.

## 37. Exercise 5 — Directory-Based Placement

Directory:

~~~text
T17 -> Shard A, epoch 41
T18 -> Shard B, epoch 6
~~~

The coordinator wants to move `T17` to Shard C, epoch 42.

1. What information must the directory retain?
2. Why can a router caching epoch 41 still send writes to A?
3. How does A reject stale writes?
4. Why does a route-cache TTL not replace fencing?
5. If the directory is unreachable, when should it fail-closed?

## 38. Exercise 6 — Online Migration

Timeline:

~~~text
t1: Copy snapshot K=v1 from A to B.
t2: Client PUT K=v2 to A.
t3: Router switches K to B.
~~~

1. Without delta replay, what value does B have?
2. Why does this scenario cause a lost update?
3. Propose snapshot watermarks and CDC replay.
4. Define a cutover epoch and write-blocking point on A.
5. If the PUT response at `t2` was lost, what mechanism does a client retrying on B need?

## 39. Exercise 7 — Hot Key

Four shards see:

~~~text
A: 2,000 writes/s
B: 2,100 writes/s
C: 1,900 writes/s
D: 40,000 writes/s
~~~

1. What is the average writes/s/shard?
2. Why might simply increasing physical shard count fail to relieve D if one key is super hot?
3. Design a method to measure top keys/partitions.
4. Propose appropriate write aggregation or bucket salting.
5. What problem can a counter needing exact write-time accuracy face if split randomly?

## 40. Exercise 8 — Cassandra Tokens and Clustering

Given schema:

~~~sql
CREATE TABLE events_by_device_day (
    device_id text,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((device_id, event_day), occurred_at, event_id)
);
~~~

Identify:

1. Partition key.
2. Clustering columns.
3. Why filtering by `device_id` and `event_day` targets one logical partition.
4. Why filtering only by `event_day` is not a single local partition query.
5. If one device writes 50 million events/day, how should the partition key change?

## 41. Exercise 9 — DynamoDB and GSIs

Event table:

~~~text
PK = DEVICE#D17#DAY#2026-11-14
SK = EVENT#timestamp#eventId
~~~

1. What benefit does querying by PK and an SK range provide?
2. If every event writes to one global PK, what is the risk?
3. Propose multi-bucket write sharding.
4. How does adding buckets affect full-day reads?
5. If a GSI has `PK=status=PENDING` for most items, where might the hotspot shift?

## 42. Exercise 10 — Redis Cluster

Keys:

~~~text
user:{T17}:profile
user:{T17}:settings
user:{T18}:profile
~~~

1. Which keys are designed to map to the same hash slot?
2. Why is that useful for certain multi-key operations?
3. If `T17` is extremely hot, what can packing everything into one slot cause?
4. During resharding, how must the client handle `MOVED`/`ASK`?
5. Why does a Redis slot map differ from a business-tenant directory table?

## 43. Exercise 11 — Scatter–Gather and Fan-Out

A top-20 learners query by `courseId` must touch 16 shards.

1. How many subqueries does one request generate at most if each shard gets one?
2. How many subquery invocations/s can 10,000 requests/s generate in the simple model?
3. Why can global query p99 spike if just one shard slows down?
4. If one shard times out, when can partial results be returned?
5. Propose a `courseId`-keyed read model/query table to reduce fan-out.

## 44. Exercise 12 — Cross-Shard Uniqueness

Two users `U101` and `U202` hash to different shards yet share an email:

~~~text
U101: T17, an@example.com
U202: T17, an@example.com
~~~

1. Is a local unique index on each shard sufficient?
2. Propose a business key for an `IdentityClaims` table.
3. What does a conditional write protect?
4. When a claim transfers from Shard A to B, what fencing is required?
5. Why can an eventual search query by email not serve as the sole uniqueness check?

## 45. Exercise 13 — Capacity Planning

A system has 6 TB live data, RF=3, and a target average utilization of 60% of raw capacity, temporarily ignoring compression/indexes/snapshots for illustration.

1. Compute replica storage.
2. Compute approximate raw capacity.
3. List at least five components to add when sizing for production.
4. If one shard takes 40% of 50,000 writes/s, how many writes/s does it bear?
5. Why is sizing for the average insufficient for a flash sale?

## 46. Exercise 14 — Testing Resharding Under Active Writes

Design a test for migrating a bucket from A to B:

- 1,000 writes/s hitting the bucket.
- `DELETE`, `UPDATE`, and `INSERT` operations.
- Clients holding stale router caches.
- Some requests timing out across cutover.
- A worker receiving late events.

Requirements:

1. Establish the snapshot watermark.
2. Design delta replay.
3. Define the cutover epoch.
4. Classify `stale-route`/`unknown-outcome`.
5. Verify zero lost mutations and zero duplicate logical objects.
6. Verify tombstones are not resurrected.
7. Determine when it is safe to clean up A.

## 47. Exercise 15 — Selecting a Multi-Tenant Strategy

A SaaS platform has:

~~~text
30,000 small tenants.
5 large tenants generating 65% of traffic.
One tenant requires data to remain strictly in the EU.
80% of queries are point lookups by tenantId + userId.
15% of queries are per-tenant dashboards.
5% of queries are system-wide reports.
~~~

Build an architecture combining hash/range/directory:

1. Region-selection layer.
2. Logical-bucketing layer.
3. Bucket/tenant-group-to-physical-shard mapping layer.
4. How to isolate ultra-hot tenants.
5. Read model for dashboards.
6. How to manage cross-shard reports.
7. Migration epoch mechanism.
8. Metrics to monitor over 90 days of growth.

## 48. Summary

**Hash-based, range-based, and directory-based sharding** are three ways to reason about where data lives and where queries are sent:

1. **Hash-based sharding** distributes distinct shard keys fairly evenly when the hash and input distribution fit, making it suitable for point lookups. However, it does not automatically solve a single hot key and typically forces range queries on the original key to fan out.
2. **Range-based sharding** preserves locality for nearby values, favoring range scans and pruning. However, monotonically increasing keys can create a hot tail, and ranges must be split/ordered using consistent comparators and boundary rules.
3. **Directory/lookup-based sharding** decouples logical identity from data placement, enabling intentional tenant/bucket moves and Region control. In return, routing metadata, caching, epochs, HA, and migration become essential parts of correctness.

Key takeaways:

- **A shard key is not just any convenient field to hash.** It is a decision about access paths, locality, load, transactions, and scalability.
- **Partitions differ from replicas.** Multiple copies provide fault tolerance, not automatic splitting of a hot partition.
- **A product can combine strategies.** Hash→bucket, directory→physical shard, and clustering/range within a partition are common multi-layer patterns.
- **Do not write custom physical routers for managed databases** when the engine already manages token/chunk/slot placement and official drivers.
- **Scatter–gather must be measured.** A good local index does not erase the cost of queries missing the shard key across many nodes.
- **Resharding is a stateful migration** requiring snapshots, delta replay, fenced cutovers, stale-route handling, and reconciliation. Simple config edits or dual writes are insufficient.
- **Hotspots are a traffic problem, not just storage bytes.** One super-hot key can bottleneck a shard even if millions of other keys are distributed perfectly.
- **Global uniqueness and cross-shard transactions** require dedicated authoritative mechanisms; do not infer them from hashing, directories, or local unique indexes.
- **Security and data residency do not come automatically from routing.** Authorization, policies, and controlled placement are required.
- **Choose by query and measure in reality:** request QPS, bytes, p99, targeted ratio, fan-out, metadata lag, rebalance backlog, and recovery needs.

The ultimate design question is not merely **“Hash, range, or directory?”**, but:

> **“For our most critical queries and invariants, how does each request identify the right owner, how does data distribute load, do range queries stay within acceptable cost, and when a shard move is needed, how do we avoid losing writes, creating dual owners, or letting stale metadata serve wrong results?”**
