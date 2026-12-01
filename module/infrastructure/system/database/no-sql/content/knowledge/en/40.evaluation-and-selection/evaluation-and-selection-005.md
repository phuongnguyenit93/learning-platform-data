# Evaluating Record, Partition, and Operation Size Limits

When choosing a NoSQL database management system, asking "can it scale?" is usually insufficient. A service can hold billions of records yet still fail when **one large record exceeds the document limit**, **one partition key turns into a hotspot**, or **a scan/transaction/batch operation processes too much data at once**. Conversely, a system with a small hard item-size limit can still perform very well when the data model splits records sensibly, uses stable identifiers, stores blobs externally, and designs operations around access patterns.

For example, a rental system stores:

```text
listingId = L-1001

Listing:
    title, location, status
    amenities (array)
    description (rich text)
    photo metadata (array)
    review previews (array)
    availability by day (array)
```

Initially the document is a few KB. Three years later, the application appends thousands of reviews, multi-year availability, and change history directly into the same document. Beyond a certain point, updating a tiny status field requires sending/reading a huge document, driving up latency, write amplification, and contention, and potentially hitting the engine's size ceiling. If all bookings for an apartment sit in the same partition, a single popular listing can create a hot key while the rest of the cluster sits mostly idle.

This lesson in **Database NoSQL → Evaluation and Selection → Evaluating Record, Partition, and Operation Size Limits** shows how to:

1. Build a table of **hard limits** for records, partitions, and operations by product and version.
2. Set **soft thresholds** for latency, throughput, query size, cost, and recovery based on real workloads.
3. Use sample data, estimation formulas, and tests to decide data models, partition keys, batch operations, queries, and alternative storage paths.
4. Create a **decision record** comparing NoSQL engines without confusing "cluster-wide capacity" with "capacity of one key/partition/operation".

> **Note on numbers:** NoSQL limits vary by edition, version, configuration, API, Region, table/resource type, and managed vs self-managed characteristics. Product numbers in this lesson are common reference examples to illustrate verification methods, **not guarantees for your current deployment**. Before production decisions, verify official vendor docs for your exact version, actual account quotas, and test on your own workload.

---

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **logical record size**, wire serialized size, stored size, and post-index/replication size.
- Distinguish **hard limits**, **soft operating limits**, **service quotas**, and **business SLOs**.
- Explain why a small total dataset can still overload a single partition/hot key.
- Evaluate document growth, array/map growth, field-name overhead, encryption/compression, and schema evolution.
- Size partitions around data skew, access patterns, paging, compaction, repairs, backups, and TTL.
- Budget **queries, scans, batches, transactions, aggregations, CDC events, stream messages, imports/exports, and restore jobs**.
- Distinguish raw requests per second from verified completed business operations.
- Design safe limits across API, driver, database, and workers without silently truncating data.
- Construct tests with P50/P95/P99/max distributions and datasets containing extreme cases.
- Build a selection matrix across MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and read-model systems using **verified limits**.
- Document design decisions with escape plans when growth exceeds forecasts.

## 2. Three Distinct Limit Axes

```text
                  NoSQL capacity evaluation
                            |
       +--------------------+--------------------+
       |                    |                    |
  Record size          Partition/key size     Operation size
       |                    |                    |
   Document/item        Bytes and records       One read/write
   Fields/arrays        Hot key throughput      Query/scan page
   Value encoding       Routing/skew            Batch/transaction
   Codec/metadata       Repair/migration        Aggregation/CDC
```

**Record limits:** how many bytes and fields can a single item carry?

**Partition limits:** how much can a single key/group be stored, read, written, modified, moved, and recovered?

**Operation/job limits:** how many bytes, items, partitions, time, memory, and retries can a command or workflow process before being rejected or violating SLOs?

A system with a few-MB document limit can still handle multi-TB datasets when partitioned properly. Conversely, thousands of tiny documents contending on one partition can bottleneck even though each document is tiny.

## 3. Hard Limits vs Soft Limits

| Category | Definition | Example |
| --- | --- | --- |
| **Hard limit** | Engine/API rejects requests exceeding threshold | Maximum BSON document/item size |
| **Configurable limit** | Adjustable within vendor boundaries | Max request body, memory limit |
| **Service quota** | Account/resource/Region allowance, sometimes increasable | Table throughput/account quotas |
| **Operational soft limit** | Threshold to avoid so SLOs and recovery headroom hold | Oversized partition causing timeouts/slow repair |
| **Business limit** | Domain rule or product contract | Max N line items per order |
| **Safety limit** | Guardrail to protect data or prevent overload | Max unverified replay batch |

Do not wait until hitting a **hard limit** to act. A document may sit below the hard limit yet still carry 4 MB on every update, breaking API p99. A syntactically valid partition may take hours to rebuild, breaching RTO.

## 4. Evaluate Limits by Scope, Not Just by Product

A technology stack spans multiple layers:

```text
API gateway
  -> HTTP body / timeout
      -> Java serializer / driver
          -> DB wire protocol
              -> service API / DB server
                  -> collection/table
                      -> partition/shard/replica
                          -> disk/index/CDC
```

The **effective limit of a request path** is typically the tightest limit in the chain:

\[
L_{\text{effective}} \le \min(L_{\text{gateway}},L_{\text{driver}},L_{\text{DB API}},L_{\text{business}})
\]

This formula only compares **the same quantity**, such as payload bytes; never take the minimum of bytes and requests/s. Add time, policy, and authorization constraints for the complete set.

For instance, if the database permits large documents while the API gateway rejects smaller bodies, requests still fail. Uploading via object storage with metadata in NoSQL may be a better architecture.

## 5. Logical, Wire, and Physical Sizes Differ

For a single item:

```text
Logical content:
    1,000 characters of description

Serialized:
    field names + type tags + value bytes + lengths

Network:
    protocol headers + retries + TLS overhead

Stored:
    internal metadata + indexes + compression/encryption

Replicated:
    copies across nodes/failure domains
```

Never use:

```java
description.length()
```

as UTF-8 payload size. `String.length()` in Java counts **UTF-16 code units**, which differs from UTF-8 bytes and from Unicode code points.

Example:

```text
"A"       -> 1 UTF-8 byte
"á"       -> typically 2 UTF-8 bytes when NFC
"😀"      -> 4 UTF-8 bytes, Java String.length() = 2
```

A long field name repeated across millions of items affects size and cost; a record with many tiny fields is not automatically as cheap as summing raw text values.

## 6. Approximate Record Size Formula

For an object with \(n\) fields:

\[
S_{\text{serialized}} \approx
S_{\text{envelope}} +
\sum_{i=1}^{n}
\big(S_{\text{fieldName},i}
+ S_{\text{type},i}
+ S_{\text{value},i}
+ S_{\text{length/metadata},i}\big)
\]

Components depend on codec and protocol:

- UTF-8 encoding of keys/values.
- BSON type tags, element names, document length, and terminators.
- JSON punctuation/escaping.
- DynamoDB AttributeValue representations and item-size accounting.
- CQL binary protocol and collection/value framing.
- Redis key/value encodings and internal data structures.
- Client-side encryption nonces/authentication tags.
- Compression/encryption envelopes.
- Internal index and storage metadata.

**Measure with the real serializer** on representative data when accuracy is needed. Never equate HTTP JSON size with BSON document size or DynamoDB item-size accounting.

## 7. Build Distributions Instead of Measuring Only Averages

Do not design around:

```text
Average document = 8 KB.
```

Measure instead:

| Cohort | Count | P50 | P95 | P99 | Max | Growth |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| New listings | ... | ... | ... | ... | ... | ... |
| Old listings | ... | ... | ... | ... | ... | ... |
| Premium listing | ... | ... | ... | ... | ... | ... |
| Imported data | ... | ... | ... | ... | ... | ... |
| One listing with many photos | ... | ... | ... | ... | ... | ... |

P99 record size **does not replace max**, because hard limits constrain every individual object. Even a rare 2% outlier can break critical workflows despite a small average.

Report all of:

- **Current** distributions.
- Growth per entity/tenant.
- Worst-case legally allowed inputs.
- Historical outliers.
- Future feature expansion.
- Payload value counts and field counts.
- Max depth/nesting.
- Data imported from external partners.

## 8. Unbounded Document Growth Is Architectural Debt

Model:

```json
{
  "listingId": "L-1001",
  "status": "ACTIVE",
  "photos": [ "... thousands of entries ..." ],
  "reviews": [ "... millions of entries over time ..." ]
}
```

Three issues arise:

1. **Size:** the record can exceed hard limits.
2. **Concurrency:** many reviewers concurrently update the same aggregate.
3. **Access cost:** fetching status reads/serializes a massive object unless efficient projections/partial reads exist.

Commonly considered design:

```text
listings:
    identity + current metadata + summary counters

listing_photos:
    listingId + photoId + metadata

listing_reviews:
    listingId + reviewId + rating + text

listing_availability:
    listingId + bounded time bucket
```

When splitting, evaluate **cross-record invariants**, read amplification, and summary maintenance. Splitting every tiny field is also suboptimal if operations require atomicity over a local aggregate.

## 9. When to Embed and When to Reference?

**Embedding** works well when:

- Fields are always read together.
- Sizes have clear bounds.
- Atomic updates within the same object are needed.
- There is no large fan-out/array growth.
- Relationship cardinality is low and stable.

**Referencing / splitting collections/tables** works well when:

- One-to-many relationships grow unboundedly.
- Child records have independent lifecycles and TTLs.
- Queried/paged independently.
- Children experience hot concurrent writes.
- Media/blobs are too large.
- Independent partitioning/retention is needed.

Do not pick embed vs reference solely from hard size limits; weigh atomicity, query counts, caching, read/write amplification, and RTO.

## 10. Blobs, Images, and Media Files Should Not Default Inside Records

Common pattern:

```text
Object storage:
    image/video/file bytes

NoSQL:
    object key, content type, length,
    checksum, ownership, state, reference
```

Benefits:

- Prevents records from breaching limits.
- Streaming and CDN-friendly uploads/downloads.
- Independent lifecycle/retention.
- Metadata indexes avoid binary-payload bloat.

Risks:

- DB write succeeds while object upload fails, or vice versa.
- DB record deleted while the object remains orphaned.
- Misconfigured private URLs/ACLs leak data.
- Signed URL expiration and idempotency.
- Backups must cover both DB and object store.
- Integrity checksums may need verification across two systems.

Needs an upload-state + reconciliation workflow and object-store authorization. **Offloading blobs does not make cross-system state naturally atomic.**

## 11. Field, Nesting, and Collection-Type Limits

Beyond total bytes, check:

- Field/attribute counts.
- Restricted characters in field names.
- Nesting depth.
- Individual field/value size.
- Key/partition-key length.
- Array/map/set lengths.
- Index-entry lengths.
- Fan-out of nested updates.
- Empty/null/missing semantics.
- Schema validation thresholds.

An object well under the byte limit can still trip **naming, nesting, key-length, expression-size, or API constraints**. Test with edge-case data generators, not only ordinary samples.

## 12. Encryption and Compression Alter Sizes

An encrypted field may carry:

```text
nonce + authentication tag + key/version metadata + ciphertext
```

which usually expands payload size relative to plaintext. Base64-encoding binary inside JSON also increases size.

Compression can shrink payloads, yet:

- Compression ratios depend on data.
- Encrypted ciphertext rarely compresses well.
- CPU/GC overhead rises.
- Random access to a single field can become costlier.
- Debugging/restores require codec versions.
- Never rely on best-case compression ratios to stay under hard limits.

**Budget against the exact size metric the engine/API enforces**, not assumed plaintext or compressed sizes.

## 13. Record Size and Write Amplification

A 1 MB stored document where each `status` change alters a few bytes:

```text
logical change: 5 bytes
wire/DB/internal write: could be substantially larger
```

Depending on engine and update operators, partial updates may be optimized, yet you must still examine:

- Replication logs / change streams.
- Index maintenance.
- Storage rewrites / WAL.
- Cache invalidation.
- Backup sizes.
- Conflicts/concurrency.
- Compression CPU.
- Network retries.

Do not assume every engine rewrites the whole document for one patch; nor assume every patch is cheap. Measure **bytes written and I/O per logical mutation**.

## 14. Record Size and Read Amplification

Approximate formula:

\[
A_{\mathrm{read}} =
\frac{\text{bytes examined or fetched internally}}
{\text{bytes actually needed by user}}
\]

If an API needs only `listing.status`, yet the query fetches/decodes a huge document, amplification can be high.

Check:

- Projection support.
- Covering indexes or access-pattern tables.
- Partial field retrieval.
- Number of network round trips.
- Storage pages/SSTables touched.
- JSON/BSON decoding and object allocation.
- Serializer backpressure.

**Returning fewer fields** cuts network payloads yet does not necessarily reduce all storage I/O; measure per engine.

## 15. Defining "Partition" by Technology

The word "partition" often refers to different entities:

| Technology | Related Concept | Key Point |
| --- | --- | --- |
| MongoDB sharded cluster | Shard key range/hashed chunks, shard placement | A chunk is not a document; shard keys and jumbo ranges affect migration |
| DynamoDB | Partition key and internal physical partitions | One hot logical key can hit localized limits even on a huge table |
| Cassandra/ScyllaDB | CQL partition of a partition key + many clustering rows | Can grow enormous even if each row is tiny |
| Redis Cluster | Hash slots, keys, and slot ownership | One large/hot key is not split by having many slots |
| Search engines | Index shards/segments | A fan-out query can hit many shards |
| Graph stores | Supernodes/adjacency fan-out and placement | One heavily connected node creates query/hotspot spikes |

Never take Cassandra's "partition size" guideline and apply it to a DynamoDB physical partition or MongoDB chunk. **Define the exact technical unit being measured.**

## 16. Cluster-Wide Capacity Differs from Single-Partition Capacity

Suppose:

```text
Cluster capacity:      10 TB
Tenant T1 data:       500 GB
Tenant T2 data:       500 GB
Hot key K of T1:      100 GB worth of related rows
```

Even with only 1 TB total, workload around K can:

- Concentrate onto a single physical partition/range.
- Cause high p99.
- Take hours to stream/repair.
- Exceed memory/paging budgets.
- Unbalance a token range/shard.
- Cause failed/timed-out queries on K.

**The ability to add nodes does not automatically split one logical partition key** if the data model places all rows under that key.

## 17. Partition Size Is More Than Bytes

Evaluate at minimum:

```text
partition bytes
row/item count
key cardinality
per-key read/write throughput
number of clients/concurrent writers
partition time-span
update/delete rate
tombstone count
read fan-out and result-page count
repair/stream/recovery time
```

A few-MB partition receiving thousands of conditional updates/s on the same item can be far hotter than a huge cold partition. "Large" and "hot" are related yet distinct.

## 18. Partition Growth Estimation Formula

With a time-bucket design:

\[
S_{\mathrm{partition}}\approx
N_{\mathrm{eventsPerBucket}}\times S_{\mathrm{eventAvg}}
+ S_{\mathrm{partitionOverhead}}
\]

Example:

```text
tenant T1:
    30,000 events/day
    average event item 2 KiB
    monthly bucket with 30 days
```

Estimated payload portion:

\[
30000\times 30\times 2\,\mathrm{KiB}
= 1\,800\,000\,\mathrm{KiB}
\approx 1.72\,\mathrm{GiB}
\]

Before adding metadata and storage amplification.

If one month per entity creates a partition too large relative to **proven operational thresholds**, switch to daily/hourly buckets or sub-buckets, provided the query path is redesigned accordingly.

Never size buckets from averages alone: peak days can be 20× higher.

## 19. Bucket Size Trades Off Against Read Fan-Out

Splitting by day:

```text
partitionKey = tenantId + day
```

bounds partition size and writes, yet a query:

```text
Get last 12 months of history
```

may touch ~365 partitions instead of 12.

Thus the trade-off:

- Smaller buckets → fewer large partitions/hotspots; higher fan-out/metadata.
- Larger buckets → lower fan-out; larger sizes, contention, restore times.
- Hash sub-buckets → spreads writes; single-entity queries must read multiple buckets.
- Hierarchical indexes → require extra summaries/access patterns.
- Separate read models → raise storage and synchronization complexity.

**Choose bucket granularity by queries**, not storage alone.

## 20. Hot Keys and Hot Partitions Must Be Measured at P99/Key

A dataset has:

```text
1 million partition keys.
Average = 20 RPS/key.
One key = 50,000 RPS.
```

The average hides the hot key.

Collect:

- RPS/WPS per logical key or anonymized buckets.
- P50/P95/P99/max across the key distribution.
- Hot-key concentration and top-N share.
- Per-key mutation contention.
- Retry/throttle rates.
- In-flight operations.
- Physical partition placement where telemetry exposes it.
- Per-tenant concurrency/fairness.
- Peak-hour skew.

Never put raw PII or tenant IDs into unbounded-cardinality metric labels; use controlled aggregation/sampling.

## 21. Skew Index and Noisy-Neighbor Risk

A simple indicator:

\[
H_{k} =
\frac{\text{ops/s of the hottest key}}
{\text{mean ops/s across active keys}}
\]

If \(H_k\gg1\), the key distribution is skewed; yet there is no universal threshold across all engines.

Check further:

- Physical placement: do two hot logical keys land on the same resource?
- Peak burst duration.
- CPU/IO/transaction locks.
- Tenant budgets, quotas, and scheduler fairness.
- Capacity reservations for critical workloads.
- Auto-throttling and backpressure.
- Failover when one node/Region loses capacity.

One noisy tenant can spike everyone else's latency even before cluster-wide throughput hits quota.

## 22. Never Hash Partition Keys Without Understanding Queries

Suppose a frequent query is:

```text
Find all bookings of listing L1 between dates D1 and D2.
```

A natural key:

```text
listingId + month
```

supports range-oriented access yet can run hot for a popular listing.

Adding a hash suffix:

```text
listingId + month + randomBucket
```

spreads writes yet forces queries to fan out across buckets. If bookings must prevent double-booking a date, scattering keys can **break the atomicity boundary** and require a separate reservation/slot-owner mechanism.

Questions:

1. Which invariants must hold within the same key/partition?
2. Are queries mostly point lookups or range scans?
3. What is the read/write ratio on hot entities?
4. Can deterministic hashing on stable `bookingId` be used?
5. Is global sorting/aggregation required?
6. Can a materialized read model with an eventual contract work?

**Never solve hot keys with random sharding if doing so breaks correctness.**

## 23. Large Partitions Affect Repair/Backup/Restore

An oversized partition can cause:

- Prolonged streaming/repair.
- Snapshot/backup chunk skew.
- Disk temp-space pressure.
- Compaction/tombstone overhead.
- Query timeouts or OOMs.
- Unbalanced token/shard movement.
- Longer mean time to recover.
- Retries with partial results/paging.
- Range reconciliation missing RTO.

Build a table:

| Unit | Size | Processing Time | Risk |
| --- | --- | --- | --- |
| Median partition | ... | ... | ... |
| P99 partition | ... | ... | ... |
| Max partition | ... | ... | ... |
| Single hottest partition | ... | ... | ... |

Do not just ask "can the system store a 5 GB partition?". Ask "how long do repair, failover, range queries, backup, and restore of that partition take?".

## 24. Operation Limits Are a Multi-Dimensional Vector

An operation has at least:

```text
maximum request bytes
maximum response bytes
maximum items/actions
maximum partitions touched
maximum execution time
maximum read/write capacity
maximum memory/temp/disk budget
maximum retries
maximum concurrency
maximum consistency/transaction scope
```

For instance, a 500-item batch might:

- Exceed API max actions.
- Exceed aggregate payload limits.
- Exceed transaction scope.
- Contain one item exceeding a hard limit.
- Hit multiple hot partitions.
- Time out despite being under byte limits.
- Produce partial success requiring retries on unprocessed items.

**There is no optimal "batch size" defined by item count alone.**

## 25. Difference Between One Request and One Business Operation

Example order-creation workflow:

```text
Create order
Reserve inventory
Write payment intent
Append outbox event
```

One **business operation** may require multiple DB commands. If attempting to fit everything into one database transaction, check:

- Does the engine support atomicity across those records/partitions?
- Are there action-count, byte, or duration limits?
- Does the workflow involve an external payment provider?
- Should you use saga/outbox or aggregate redesign?
- Are retry/timeout outcomes idempotent?

An API returning `200` for order creation does not prove all four effects committed per contract.

## 26. Single-Record Atomicity Does Not Equal Cross-Partition Transactions

NoSQL engines typically optimize single-document/item/partition operations, while transaction scopes vary by engine.

Trade-off:

```text
One giant document:
    simpler atomic update
    higher size/contention

Many documents:
    better growth and query structure
    possible cross-document invariant/transaction cost
```

Balance:

- Record size.
- Transaction scope.
- Write conflicts.
- Read paths.
- Data consistency.
- Stream/outbox behavior.
- Failure recovery.
- Cost.

Do not pick "one giant document for atomicity" if it soon hits hard limits, and do not split without preserving the invariant that atomic updates protected.

## 27. Query/Scan Page and Result-Set Limits

`Query`/`Scan` operations typically have:

- Pagination.
- Response-size caps.
- Per-page internal work caps.
- Timeouts.
- Read capacity costs.
- Token/cursor validity.
- Consistency scope.
- Sort/fan-out constraints.

A client issuing a single call:

```text
query(limit=1000)
```

does not necessarily receive 1,000 logical results. Possible reasons:

- The API hits a byte cap before 1,000 results.
- Filters discard most scanned entries.
- A continuation token is returned.
- A page contains fewer records.
- The cursor expires.
- Total results shift under concurrent writes.

**Tests must keep following valid continuation tokens until the proper termination condition**, never assuming `items.length < limit` means end of data if a token remains.

## 28. Pagination Must Never Drop Results

An anti-pattern:

```java
var response = query(...);
return response.items(); // ignore continuation token
```

On small test data it passes; in multi-partition production it returns only the first page.

A contract:

```text
Expected logical key set at snapshot W.
Read all pages using supported cursor.
Deduplicate only under defined semantics.
Preserve sort tie-breaker.
Verify no missing/extra keys.
```

With non-snapshot cursors, concurrent inserts/deletes can prevent traversal from reflecting a clean cut. If exact exports are required, use snapshots/frozen data or proper versioning.

## 29. Batch Operations: Fewer Round Trips, Larger Blast Radius

Benefits:

- Lower network overhead.
- Higher throughput for suitable workloads.
- Can leverage engine batch APIs.

Risks:

- Oversized payloads.
- One invalid item failing the entire request.
- Partial success.
- Hot keys/hot partitions.
- Retries duplicating effects.
- Higher driver buffer memory.
- Increased transaction locks and contention.
- Larger failure domain.
- Harder UNKNOWN classification after timeouts.

Never assume a batch is an atomic transaction. **Batch APIs and transaction APIs have different semantics.**

## 30. Bounded Batching by Item Count and Bytes

A method:

```text
Take next item.
Compute serialized-size estimate or exact encoded size.
If adding item would exceed item-count cap or byte cap:
    flush current batch.
Start next batch.
```

Additional bounds may apply:

- Max transaction actions.
- Max single item size.
- Per-key grouping.
- Source-order requirements.
- Rate budgets.
- Deadlines.
- Batch retry budgets.
- Maximum in-flight batches.

When estimating, maintain safety headroom because service size accounting differs from JSON wire size. When precision is required, use an encoder matching the exact API/schema.

## 31. Transaction Size and Time Budgets

An oversized transaction can:

- Exceed request/action/byte limits.
- Hold locks/versions too long.
- Increase conflict retries.
- Consume excessive memory.
- Trigger timeouts / UNKNOWN commits.
- Increase replication overhead.
- Restrict idempotent retryability.

For example, when importing 1 million events, do not try to wrap all million records into **one cross-system transaction**. Usually you need:

```text
Chunked import
Durable checkpoint
Idempotent chunks
Per-chunk verification
Final reconciliation
Atomic publication of generation pointer when safe
```

Still, chunking **does not make the whole workflow atomic by itself**; you need a mechanism exposing data only once all chunks validate.

## 32. Aggregations and Memory/Temp Disk

An aggregation:

```text
Group 500 million events by a high-cardinality key.
Sort all groups.
Return top 100.
```

may return only 100 results while processing massive data volumes.

Costs:

- Multi-partition scans.
- In-memory hash tables/sorting.
- Spill to disk if supported by the engine.
- Network shuffle across shards.
- Intermediate result sizes.
- Query timeouts.
- Resource throttling.

Measure `examined`, `processed`, `spilled`, `intermediate bytes`, `fan-out`, and `peak memory`, not just response bytes.

An accurate global aggregation taking hours does not belong directly behind a synchronous API with a few-hundred-millisecond SLO.

## 33. CDC Events Are Also Bounded Payloads

One mutation can produce:

```text
source log entry
CDC envelope
schema metadata
before/after image
broker message
consumer event object
read-model update
```

For large records:

- CDC messages may exceed broker/connector limits.
- Consumers need large buffers.
- Retries/replays consume heavy network bandwidth.
- Full-document lookups may be slow.
- Log retention may expire before consumers catch up.
- Outbox entries may exceed transaction/payload limits.
- One stuck event drives up lag.

Design:
- References to blobs or chunk protocols with integrity checks.
- Versioned event schemas.
- Bounded envelopes.
- End-to-end idempotency.
- Checkpoints and gap handling.
- Delete/tombstone semantics.
- Backfill paths when events exceed limits or streams gap.

**A database accepting a record does not mean the downstream messaging pipeline accepts the corresponding event.**

## 34. Backup/Restore and Export/Import Are Also Bounded Operations

Evaluate:

```text
backup unit/chunk size
parallelism
I/O and network bandwidth
disk headroom
restore concurrency
checkpoint and resumption
data encryption
snapshot consistency
replay/log retention
verification time
```

A cluster can store 50 TB, yet if it restores at 1 TB/hour, a **30-minute RTO** cannot be met when recovering all 50 TB from a snapshot without an alternative strategy.

Measure restores on **comparable data and topology**, including:
- Index rebuilds.
- Replication catch-up.
- TTL/tombstones.
- Schemas/roles/KMS.
- CDC replay.
- Business reconciliation.
- Warm-up and user-facing SLOs.

"Backup job succeeded" does not prove "recovery objective met".

## 35. Estimating Time Budgets for an Operation

With \(N\) items and steady processing rate \(r\) items/s:

\[
T_{\mathrm{minimum}}\approx \frac{N}{r}
\]

Example:

```text
500,000 items
2,000 verified items/s
```

Minimum pure processing time:

\[
T \approx 250s \approx 4.17\text{ minutes}
\]

Excluding:
- Discovery/pagination.
- DB throttling.
- Retries/duplicates.
- Network and queuing.
- Checkpoint overhead.
- Verification.
- Contention with production traffic.
- Failure/recovery.

If task timeout is 60 seconds, use chunking, worker orchestration, backpressure, or asynchronous jobs rather than raising max timeout indefinitely.

## 36. Operation Limits Must Protect Against Overload

An API:

```text
GET /reports?tenantId=T1&from=2000&to=2026
```

could accidentally request decades of data and touch millions of partitions. Limit:

- Time-range windows.
- Max result counts/payload bytes.
- Per-tenant concurrency.
- Cursor pagination.
- Scanned bytes/estimated cost.
- Deadlines.
- Read capacity budgets.
- Async exports for large reports.
- Abort/cancel semantics.
- Explicit partial-result contracts.

Never silently return the first page and mark "report complete". If full results are needed, switch to an async export with a manifest/coverage check.
## 37. Orientation Table Across NoSQL Engines

The following table only points out **where to look up and measure**, not a final limit sheet:

| System | Record Limits to Verify | Partition/Key Risks | Commonly Critical Operation Limits |
| --- | --- | --- | --- |
| **MongoDB** | BSON document size; nesting, index keys | Shard key skew, unbounded arrays, jumbo data ranges | Aggregation memory/result docs, bulk writes, transaction time/resources, cursors |
| **DynamoDB** | Item size, key/attribute sizing | Hot partition keys, physical partition capacity, GSI hot keys | Query/Scan pages, BatchGet/BatchWrite, Transactions, throttling/quotas |
| **Cassandra/ScyllaDB** | Cell/value sizes and encoding | CQL partitions holding too many clustering rows/tombstones | Large read partitions, range scans, LWT, batches, repair/compaction |
| **Redis** | Key/value/aggregate data types, memory | Single hot keys, hash slot skew | Multi-key commands, Lua/Functions blocking time, pipelines, Streams trimming |
| **Search engines** | Document/source sizes and index mappings | Shard skew, high-cardinality fields | Query fan-out, result windows, aggregations, reindex, scroll/export |
| **Graph databases** | Property payloads and adjacency | Supernodes/high-degree vertices | Traversal breadth/depth, path explosion, transaction size |

One technology can have multiple deployment modes. Never copy numbers from outdated docs and treat them as default SLOs.

## 38. MongoDB: BSON Document Limits

A well-known MongoDB reference point is the **roughly 16 MiB BSON document limit** for standard documents. Verify exact limits and exceptions for your deployment rather than comparing HTTP JSON size directly.

Example:

```javascript
// Measure BSON size of one document in mongosh only.
// Does not mutate data.
const doc = db.listings.findOne({ listingId: "L-1001" });
if (doc) {
  print(Object.bsonsize(doc));
}
```

In mongosh, `Object.bsonsize` helps inspect sample records yet does not prove all documents sit below the limit. Run budgeted scans/aggregations to inspect distributions and largest records appropriately.

Ask:

- What are measured BSON bytes at P50/P99/max?
- Which arrays/embedded documents grow unboundedly?
- Could an update push a document over the hard limit?
- Do index keys/nested fields have separate limits?
- Do `updateOne`/`findOneAndUpdate` contend on hot documents?
- Could schema changes make codecs produce larger objects?
- Should historical data split by time?

**GridFS** is one option for large files in MongoDB's ecosystem, though object storage may fit better depending on architecture, cost, security, and backup needs.

## 39. MongoDB: Documents Under the Hard Limit Can Still Run Hot

Model:

```json
{
  "listingId": "L1",
  "availableUnits": 1,
  "reservations": [
    "... growing records ..."
  ]
}
```

Every booking updates the same document. Even at only a few MB, concurrency can:

- Cause write conflicts.
- Raise retries/lock contention.
- Inflate oplog/change-stream traffic.
- Make reads/serialization expensive.
- Trigger hotspots and high p99.

Reservations can move to separate records with business operation IDs while keeping a counter/slot owner guarded by conditional updates.

However, **never split in a way that breaks the no-oversell invariant**. If bookings span multiple documents, use appropriate transactions/protocols or a single-key availability authority paired with a reconciliation ledger.

## 40. MongoDB: Shard Keys and Hard-to-Move Data Ranges

A shard key:

```text
tenantId
```

with one giant tenant can distribute poorly or create hot workloads. Choosing:

```text
(tenantId, hashed entityId)
```

can improve spread yet complicates range queries per tenant.

When comparing shard key candidates, check:

- Cardinality and distribution.
- Monotonic insertions / hot trailing ranges.
- Targeted queries vs scatter-gather.
- Unique constraint scope.
- Chunk/data-range sizes.
- Migration/balancer pressure.
- Resharding feasibility.
- Shard-aware transaction needs.
- Tenant isolation, co-location, and multi-Region.

Do not assume **sharding automatically fixes oversized documents**: a single BSON document still cannot be split across shards to bypass the document size limit.

## 41. MongoDB: Aggregations and Result-Size Limits

An aggregation:

```javascript
db.bookings.aggregate([
  { $match: { tenantId: "T1" } },
  { $group: { _id: "$listingId", bookings: { $push: "$$ROOT" } } }
]);
```

can produce a group result holding hundreds of thousands of documents, making **one output BSON document** oversized even when every input document is small.

Distinguish:

- Single output document size.
- Internal aggregation stage memory.
- External spill-to-disk support/config.
- Cursor batch behavior.
- Transaction execution windows.
- Index usage.
- Number of shards involved.
- Disk headroom and temp files.

Different server versions handle aggregation memory limits and disk spill differently; check docs for your exact version. **Enabling disk spill does not let a single output document exceed the hard BSON document limit.**

Alternative design:

```text
Count/group into bounded summary records.
Stream detailed results by cursor/page.
Use separate offline job for full exports.
```

## 42. MongoDB: Bulk Write Differs from Transaction

A `bulkWrite` sends multiple operations to cut round trips. However:

- Bulk writes are not automatically an ACID transaction across all operations.
- Ordered vs unordered modes handle errors differently.
- Driver/server internal/API batching limits apply.
- One operation can fail after prior operations already applied.
- Retries require stable business operation IDs.
- Multi-document transactions carry separate lifetime/lock/resource constraints.

An import needs:

```text
chunkId
idempotency marker
batch outcome
per-record error map
source and target checkpoint
```

instead of "send 100k writes at once and assume success if the final response is 200".

## 43. DynamoDB: Item Size

A common DynamoDB reference point is the **400 KB item size limit**, measured by the service's item-size accounting rules. Never use `JSON.stringify(item)` to claim an item is under 400 KB, since DynamoDB counts attribute names and data encodings under its own rules.

Unsafe model:

```text
PK=USER#U1
item stores all notifications ever sent to user U1
```

Unbounded growth leads to hard-limit failures.

Bounded model:

```text
PK=USER#U1
SK=PROFILE
    current profile fields

PK=USER#U1
SK=NOTIFICATION#timestamp#notificationId
    one notification per item
```

Yet the same logical partition key `USER#U1` can still overheat if that user's notifications drive heavy traffic. Evaluate distributions, query access, and physical partition behavior; splitting into multiple items **does not automatically solve hot partitions**.

## 44. DynamoDB: Query/Scan Page Limits and Pagination

A critical milestone is that each `Query`/`Scan` typically processes up to around **1 MB of data before requiring pagination**, per API semantics, alongside `Limit`, filters, and `LastEvaluatedKey`.

Java pseudo-code example:

```java
String lastKey = null;
do {
    Page page = queryWithExclusiveStartKey(lastKey);
    consume(page.items());
    lastKey = page.lastEvaluatedKey();
} while (lastKey != null);
```

`Page` and methods here are abstractions, **not runnable AWS Java SDK code**.

Notes:

- `Limit` bounds items read/evaluated, not guaranteed post-filter results.
- `Count` and `ScannedCount` can differ.
- Filters do not reduce read cost the way key conditions do.
- GSI reads have consistency restrictions distinct from the base table.
- Multi-page pagination under concurrent writes does not form a single consistent snapshot.
- `LastEvaluatedKey` must be protected for resource/query scope and security.
- Never infer "small page" means end of results while a continuation key exists.

## 45. DynamoDB: Batches and Transactions Have Different Limits

Commonly cited limits to verify against current API/versions:

```text
BatchWriteItem:
    maximum number of write requests per API call is limited
    (commonly 25 requests per call).

BatchGetItem:
    item-count and overall response-size constraints apply
    (commonly up to 100 requested items, subject to size limits).

TransactWriteItems:
    transaction action count and aggregate item payload limits apply
    (commonly up to 100 actions with a 4 MB aggregate limit).
```

Not all batch types are atomic like transactions:

- `BatchWriteItem` can return `UnprocessedItems`; clients must retry them with backoff.
- `BatchGetItem` can return `UnprocessedKeys`; continue until complete or report partial results.
- Transactions carry their own preconditions, conflict, size, and Region/account constraints.
- The 400 KB per-item limit still applies even if the aggregate request is small.
- Throttling can stem from hot partitions, indexes, or quotas—not just total table capacity.

Separate **API request size**, **logical transaction size**, **individual item size**, and **capacity consumption** into distinct columns in the selection sheet.

## 46. DynamoDB: Partition Key Modeling with Hot Writes

Example:

```text
PK = POPULAR_LISTING#L1
SK = BOOKING#<bookingId>
```

If listing L1 receives thousands of bookings/s, writes concentrate on one partition key.

A hash-sharding approach:

```text
PK = LISTING#L1#BUCKET#00...15
```

spreads bookings, yet listing queries must read multiple buckets. If checking **availability of a single date slot**, you need a source of truth / conditional write protecting the slot rather than scattering conflicting room/date decisions across uncoordinated buckets.

Measure:

- Consumed/provisioned read/write capacity.
- Throttled requests.
- Per-key/skew telemetry where collectible.
- GSI update/index heat.
- Transaction conflicts.
- SDK retry amplification.
- Read/write consistency cost.

Auto-scaling total capacity does not guarantee fixing every hot-key bottleneck.

## 47. DynamoDB: Item Collections and Secondary Indexes

When using local secondary indexes (LSIs), **item collection** limits per partition key can constrain designs; inspect exact feature specs and quotas rather than applying LSI limits to tables without LSIs.

Additionally:

- GSIs carry projected fields and extra write costs.
- Each item update can fan out writes across multiple indexes.
- Index key attributes have size/type rules.
- Query shapes determine whether a partition key becomes a hot path.
- Sparse indexes/TTLs can make index counts differ from the authoritative base table.
- Index key schemas do not necessarily enforce business uniqueness.

If business requires unbounded per-customer/listing history, evaluate shared logical keys alongside item-collection limits, query paging, and eventual read models.

## 48. Cassandra/ScyllaDB: A Partition Is Many Rows, Not One Row

A CQL table:

```sql
CREATE TABLE bookings_by_listing (
    listing_id text,
    month_bucket text,
    created_at timestamp,
    booking_id uuid,
    state text,
    PRIMARY KEY ((listing_id, month_bucket), created_at, booking_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC, booking_id DESC
);
```

All rows sharing `(listing_id, month_bucket)` reside in one **CQL partition**; queries by partition key + clustering range can be efficient if partitions stay reasonably bounded.

An unbucketed design:

```sql
PRIMARY KEY ((listing_id), created_at, booking_id)
```

can accumulate years of a listing's history in one partition. Latency/compaction/repair issues may surface **well before hitting any fixed hard limit**.

## 49. Cassandra/ScyllaDB: Evaluating Large Partitions with Real Metrics

Measure:

```text
partition bytes distribution
rows per partition
tombstones per partition/read
cell/value sizes
compaction backlog
SSTables examined
read latency by large/hot partition
paging and coordinator memory
stream/repair times
```

Do not treat a universal rule like "max 100 MB partition" as an absolute law for every workload. Operational guides give **soft size recommendations** that depend on engine, compaction strategy, storage medium, TTL, consistency, repair, and version.

Test worst-case partitions on near-production configs, not just metadata estimates.

## 50. Cassandra/ScyllaDB: Operation Types Have Different Scopes

Common patterns:

```text
Point read by full partition key.
Range read by partition key + clustering range.
Full table scan with token-range iteration.
LWT/CAS conditional write.
Batch statement across partitions.
Repair/rebuild/stream token ranges.
```

Risks differ:

- Queries lacking proper partition keys may not execute efficiently.
- Batches are not the default bulk-import optimization tool.
- Cross-partition logged batches carry different overhead from single-partition grouping.
- LWT raises latency/contention.
- Loading a huge partition into memory can OOM.
- Paging state can expire/invalidate under certain conditions.
- Counters and TTLs/tombstones have distinct semantics.
- Repairs impose heavy network/disk load.

A CQL batch **does not turn cross-partition operations into general relational ACID transactions**. Separate throughput mechanisms from semantic guarantees.

## 51. Cassandra/ScyllaDB: Write-Heavy + TTL

A table storing TTL events:

```text
insert rate = 10,000 events/s
TTL = 30 days
```

Estimated live logical events:

\[
N_{\mathrm{live}}\approx 10000 \times 30 \times 86400
=25{,}920{,}000{,}000
\]

This is the cluster-wide logical record count at steady rate, **not** one partition's size. Multiply by bytes/event and allocate across keys and buckets. Compaction also needs headroom because tombstones, SSTables, and space reclamation are not instantaneous.

Evaluate:

- Traffic bursts above average.
- TTL expiration waves.
- Anti-entropy/repair windows.
- Tombstone GC policies.
- Legal retention.
- Hot keys.
- Per-node disk and write amplification.

Never look at `TTL=30d` and assume disk usage equals live items × serialized size.

## 52. Redis: Single-Key and Total Memory Limits

Redis is more than a string cache. Data types include:

```text
String
Hash
List
Set
Sorted set
Stream
HyperLogLog / probabilistic structures
Module-defined types
```

Each type has specific limits/encodings, and some operations scale in complexity with member count or bytes.

A key:

```text
listing_reviews:L1 -> list of all reviews ever created
```

can cause:
- Hot-key contention.
- Memory spikes.
- Long-running reads/writes.
- Huge network payloads.
- RDB/AOF fork/copy-on-write overhead.
- Replication/recovery pressure.
- Undesired eviction behavior.

Low Redis key count does not imply low memory or latency. Monitor `MEMORY USAGE` within permitted scope alongside `INFO memory`, `SLOWLOG`, and persistence/replication metrics per your permissions and version.

## 53. Redis: String Size vs Aggregate Structures

Redis versions vary in limits for strings/values and container structures; never assume one universal cap across the entire keyspace.

On large structures:

```text
HGETALL bigHash
LRANGE list 0 -1
SMEMBERS giantSet
ZRANGE hugeSortedSet 0 -1
```

can return huge payloads or bloat client memory. Use bounded patterns:

- `HSCAN`/`SSCAN`/`ZSCAN`/`SCAN` per semantics.
- `LRANGE` by page ranges.
- Incremental iteration.
- Capped histories.
- Time-bucketed keys.
- Partial field retrieval.
- Application rate limits.

**SCAN does not provide a transactionally consistent snapshot of a mutating keyspace**; exact exports need an appropriate mechanism rather than looping SCAN and counting.

## 54. Redis: Synchronous Operations Can Block the Event Loop

Redis processes many commands on an event loop; one slow command, Lua script, or function can stall other requests behind it.

Evaluate:

```text
worst-case runtime of Lua/function
number of keys accessed
data structure cardinality
server CPU
slowlog
latency spikes
script timeout/interruption semantics
```

Do not confuse "single atomic command" with "zero impact on other clients".

In Redis Cluster, multi-key operations must also check **hash slots** and compatibility across multiple slots. Sharding across slots does not split **a single large key**.

## 55. Redis Streams: Stream Length and Consumer Workload Limits

A stream grows forever without a retention policy.

Track:

- Stream length/bytes over time.
- Max entry payload size.
- Trimming strategy.
- Consumer groups / Pending Entries Lists.
- Oldest unprocessed entry age.
- Recovery/replay window.
- `XREADGROUP` count/block budgets.
- Connections and client memory.
- Deduplication receipt retention.
- RDB/AOF persistence durability.

Never run `XTRIM` solely to keep memory tidy if unprocessed events must be preserved. Retention must cover **maximum outage + retry + replay** per business contract.

## 56. Search Engines: Document, Query, and Shard Limits

In systems like Elasticsearch/OpenSearch, limits appear at:

- Maximum request body/transport message.
- Source documents and mappings.
- Field counts/depth.
- Index shard sizes.
- Result windows / deep pagination.
- Aggregation bucket limits.
- Script execution/resources.
- Reindex/scroll/PIT contexts.
- Search fan-out and heap/circuit breakers.

A query:

```text
from=1,000,000
size=100
```

may be poorly supported via deep `from/size` because it must rank so many prior hits. Use `search_after`/PIT or an export strategy suited to the engine/version.

Never treat a fast search response from a stale index as proof of source-of-truth correctness; indexing/refresh lag is its own gate.

## 57. Graph Databases: Supernodes and Traversal Explosion

A vertex:

```text
user U1 follows 10,000,000 accounts
```

can act as a supernode. A traversal:

```text
friends-of-friends-of-friends
```

can explode in fan-out even if every node/property is tiny.

Evaluate:

- Degree distribution.
- Hops/depth.
- Paths per step.
- Duplicate path counts.
- Memory/temporary intermediate results.
- Hot node locality.
- Query timeouts.
- Traversal limits.
- Edge-level permission filters.
- Transaction/update granularity.

Set traversal budgets and paginate, yet **never silently truncate graph results** if business promises complete results. Precomputed rankings/summaries with explicit approximation contracts can help.

## 58. Multi-Tenant Data: Per-Tenant Limits

A design must answer:

```text
What if one tenant is 1,000x larger?
What if one tenant sends 90% of traffic?
Can one tenant block backups or repairs?
Can a tenant cause another tenant to time out?
```

Options:

- Tenant-isolated databases/collections/tables when appropriate.
- Tenant + bucket keys.
- Per-tenant concurrency/cost quotas.
- Priority pools.
- Workload isolation.
- Per-tenant restore/export boundaries.
- Hot-key protection.
- Differentiated consistency classes.

Also evaluate the **management cost of thousands of per-tenant resources**; giving every tenant a separate database/table is not automatically optimal.

## 59. Key Size Affects Indexes and Routing

A composite key:

```text
tenantId + region + listingId + date + version
```

can be long and gets repeated across indexes, replica logs, CDC, cursors, and cache keys.

Check:

- Max partition/range/sort key length.
- UTF-8 bytes/encoding.
- Index prefix/compression.
- Query selectivity.
- Collisions/uniqueness.
- Stable key format versions.
- Hot-key distribution.
- Avoiding PII in keys/logs.
- Does hashing affect range queries?
- Composite serialization avoiding delimiter ambiguity.

Hashing keys to shorten them does not automatically solve collisions or security. Keep mappings or domain identities where verification is needed.

## 60. Index Size and Write Amplification

A 2 KB entity may appear in:
- Primary index.
- Several secondary indexes.
- Full-text index.
- Reverse lookup table.
- Materialized views.
- CDC/outbox stream.

Total storage/work can be many times 2 KB.

Estimate:

\[
S_{\mathrm{total}}\approx
S_{\mathrm{primary}}\times \mathrm{replicationFactor}
+S_{\mathrm{indexes}}
+S_{\mathrm{views}}
+S_{\mathrm{logs}}
+S_{\mathrm{backup/temporary}}
\]

This formula is a **cost model**—avoid double-counting replication factor if index/view storage is already modeled as replicated. Document assumptions explicitly in the worksheet.

A system that saves document bytes yet multiplies data across numerous GSIs/views may not be as cheap or fast to recover as it first appears.

## 61. Large Operations Often Amplify Failures

A batch receiving 10,000 operations where one operation is invalid may:

- Be rejected entirely if run as an atomic transaction.
- Partially succeed if using a non-transactional batch API.
- Time out, leaving the caller unsure which subset committed.
- Duplicate effects on full-batch retry if non-idempotent.
- Produce oversized log events.
- Cause lock/partition contention.
- Be unrollbackable without a journal.

Therefore, **the API's maximum allowed batch size is rarely the batch size you should use**.

Soft limits must reflect:
- Acceptable failure scope.
- Idempotent replay.
- Per-operation error classification.
- Memory pressure.
- Deadlines/SLIs.
- Retry budgets.
- Progress checkpoints.

## 62. Asynchronous Operations and Backpressure

For a 10-million-record import, typically use:

```text
HTTP request -> validate -> enqueue durable job
    -> bounded workers
    -> idempotent chunks
    -> checkpoint
    -> verify
    -> publish completion
```

Design needs:

- Stable `jobId`.
- Work units with item/byte budgets.
- Durable queues/leases.
- Bounded concurrency per tenant.
- Timeouts and retry limits.
- Idempotency markers/receipts.
- Checkpoints advancing only after durable effects.
- Progress/status APIs.
- Cancellation semantics.
- DLQ/quarantine for invalid data.
- Final counts/digests/business invariants.

A fast 202 API response **does not mean the job completed correctly**. Measure `accepted latency`, `time to business completion`, and `recovery/retry` separately.

## 63. Worker Memory and Java Heap

A Java service pulling a batch of 10,000 items × 400 KB:

\[
10{,}000\times 400\,\mathrm{KB}
\approx 4\,\mathrm{GB}
\]

in nominal payload alone, before counting:
- Java objects.
- `String`/byte arrays.
- Decoded JSON/BSON structures.
- Driver buffers.
- Compression/decompression.
- Retries and copies.
- Concurrent batches.
- GC overhead.

With a 2 GB heap, the workload cannot run safely even if the DB accepts every item.

Use streaming/pagination, bounded queues, and limits in **bytes**, not item counts alone.

## 64. Concurrency Multiplies Memory Footprint

An estimate:

\[
M_{\mathrm{inflight}}\approx
C\times B\times S_{\mathrm{item}}\times A_{\mathrm{object}}
\]

where:

- \(C\): concurrent batches.
- \(B\): items per batch.
- \(S_{\mathrm{item}}\): average payload bytes.
- \(A_{\mathrm{object}}\): JVM/buffer overhead and duplication factor.

Illustrative example:

```text
C = 8 concurrent batches
B = 100 items
S = 50 KiB
A = 3x
```

\[
M\approx 8\times100\times50\,\mathrm{KiB}\times3
\approx 117.2\,\mathrm{MiB}
\]

Covers batch buffers only, excluding the rest of the heap and worst-case outliers. When P99 item size dwarfs the average, memory spikes can exceed estimates.

## 65. Operations Need Time Budgets and Timeout Semantics

A request involves multiple deadlines:

```text
API request deadline
driver server-selection timeout
connection pool acquire timeout
socket/read timeout
database operation timeout
queue/job processing deadline
```

If API deadline is 500 ms while a scan query takes 60 seconds:

- The caller times out.
- The DB operation may keep running depending on engine/cancellation.
- Connections/resources remain occupied.
- Retries amplify work.
- Users may submit duplicate requests.

You need:
- Bounded operation budgets.
- Verified cancellation/interrupt behavior.
- Stable idempotency keys for writes.
- Async workflows for long jobs.
- Separating UNKNOWN timeouts from definite FAILED outcomes.
- Measuring accepted vs completed effects.

Never raise timeouts indefinitely just to hide error rates; it worsens queuing and p99.

## 66. Size Limits Do Not Replace Security/Data Limits

A client sends:

```json
{
  "tenantId": "T2",
  "filter": {},
  "limit": 10000000
}
```

Even if the query is tiny under DB request-size rules, a broken auth guard could let tenant T1 scan T2's data.

Require:

- Tenant extracted from verified identity, never trusted from client input.
- Maximum permitted query scope.
- Per-tenant pagination/rate budgets.
- No unrestricted debug exports.
- Query templates and allowlisted sorts/projections.
- Bounded aggregation and script complexity.
- No raw PII in instrumentation.
- Secret protection in backups/exports.
- TTL/retention constraints.

An **operation limit** is also a control protecting multi-tenant isolation and availability, not merely tuning.

## 67. Testing Hard Limits Without Breaking Production

A test sending oversized items, over-quota batches, or full-table scans can:

- Generate unnecessary load.
- Fill disks/stream logs.
- Block the Redis event loop.
- Run up cloud charges.
- Disrupt other tenants.
- Exhaust API rate limits.
- Leak data in logs.

Test design:

1. Isolated account/cluster.
2. Representative engine version/config.
3. Synthetic data without PII.
4. Explicit budgets and cleanup.
5. Stop conditions.
6. Boundary negative cases.
7. Read-only probes before destructive/fault tests.
8. Record expected error codes/retry behavior.
9. Verify zero unexpected partial writes.
10. Never run unapproved destructive tests in production.

## 68. Leave Headroom Between Soft Limits and Hard Limits

If an item hard limit is \(L\), set an alert at:

\[
S_{\mathrm{item}} \ge \alpha L,\qquad 0<\alpha<1
\]

For instance, \(\alpha=0.75\) **is only an illustrative policy**, not a universal constant. Choose based on:

- Growth rate.
- Batch/transaction composition.
- Schema/codec overhead.
- Encryption expansion.
- Data imports.
- Outlier distribution.
- Traffic until the next migration window.
- Contracts and failure consequences.

Item-size headroom differs from disk/CPU/quota headroom. Using 75% for items does not imply disk must also use 75%.

## 69. Why "Max Size" Does Not Capture the Growth Path

A record is currently 250 KB against a 400 KB hard limit:

```text
Current = 250 KB
Recent growth = 10 KB/month
```

Assuming linear growth leaves 150 KB, or ~15 months. Yet that is only an **estimate**:

- Growth can be exponential.
- A new feature can add a large field overnight.
- Outlier power users may grow 50× faster.
- Migrations can bloat payloads.
- TTL/deletions may shrink sizes.
- Compression/encoders change.
- An update may append unbounded arrays.

Evaluate by **cohort and worst case**, adding triggers well before the limit.

## 70. P99 Entity Growth Forecast Template

A worksheet:

```text
Entity type:
Current P99 encoded size:
Current max encoded size:
P99 monthly growth:
Growth confidence/assumptions:
Planned fields/features:
Hard limit:
Operational soft limit:
Time to soft limit:
Current usage by tenant:
Escape hatch:
```

If business logic lets a record grow unboundedly, do not use a "18 months remaining" forecast to delay splitting. Choose bounded schemas/child collections before hitting the hard limit forces an emergency migration.

## 71. Assessing RTO Impact Under Skewed Data Distributions

Two cases both at 10 TB:

```text
A: 10 TB across many balanced partitions.
B: 10 TB with one oversized/hot partition.
```

In B, backup/repair/streaming can hit a **straggler partition** that dictates total job duration. Cluster-wide average speed misses the longest wait.

Estimate:

\[
T_{\mathrm{job}} \gtrsim
\max_{p\in\mathrm{partitions}}T_p
\]

when partitions run in parallel and the job waits for all of them. If sequential/constrained, total time can be even longer. Measure P99/max chunk durations and tail retries.

## 72. Design Limits for Recovery, Not Just Real-Time Traffic

When picking max partition size or max batch size, factor in:

- Normal API SLOs.
- Failover.
- Repair/rebuild.
- Region migration.
- Snapshots/exports.
- Restores.
- Data validation.
- Tenant offboarding/deletion.
- Security incidents.
- Reindexing.
- Schema migrations.
- Disaster recovery.

A partition that "reads in 10 ms" yet "restores in 10 hours" may fail a product's 30-minute RTO despite great online latency.

## 73. Managing Execution Order When Splitting Operations

Chunking enables:
- Per-chunk retries.
- Advancing checkpoints.
- Higher concurrency.

Yet it can break causal order:

```text
Chunk A: create order.
Chunk B: mark order paid.
```

If B runs before A, it can be rejected or corrupt state.

Design:
- Per-entity ordering or predecessor revisions.
- Concurrency across disjoint key ranges.
- Idempotency receipts.
- Transaction grouping.
- Gap handling.
- Failure quarantine.
- Final invariant reconciliation.

Do not toss dependent operations into random worker queues without tracking dependencies.
## 74. Java 17: Measuring UTF-8 Payloads Instead of Character Counts

Small program:

```java
import java.nio.charset.StandardCharsets;

public final class Utf8BudgetExample {
    public static void main(String[] args) {
        String value = "Apartment 🏠 in Da Nang";
        int chars = value.length();
        int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;

        System.out.println("UTF-16 code units=" + chars);
        System.out.println("UTF-8 bytes=" + utf8Bytes);
    }
}
```

The two numbers can differ—that is intentional. Still:

- `utf8Bytes` covers only the **string value's bytes**, excluding field names/headers/types.
- JSON has its own escaping and punctuation.
- BSON, DynamoDB AttributeValue, CQL, and Redis protocols each have distinct accounting.
- Encryption/compression and driver buffers can grow or shrink sizes.

Production systems must **measure/estimate** per the real API and handle server hard-limit errors properly rather than guessing from `String.length()`.

## 75. Java 17: Runnable Example for Record and Batch Budgets

The following sample is a **standalone size-budget demo**, using no NoSQL SDK. It binary-encodes a record with a `UTF-8 id`, length prefixes, and payload to illustrate enforcing size budgets on both **single records** and **batches**.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public final class BoundedNoSqlBatchDemo {

    record DataItem(String id, byte[] payload) {
        DataItem {
            if (id == null || payload == null) {
                throw new IllegalArgumentException("Null input");
            }
        }
    }

    static byte[] encode(DataItem item) {
        try {
            byte[] id = item.id().getBytes(StandardCharsets.UTF_8);
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);

            out.writeInt(1); // Codec version.
            out.writeInt(id.length);
            out.write(id);
            out.writeInt(item.payload().length);
            out.write(item.payload());
            out.flush();

            return bytes.toByteArray();
        } catch (IOException impossibleForMemoryStream) {
            throw new IllegalStateException(impossibleForMemoryStream);
        }
    }

    static List<List<DataItem>> makeBatches(
            List<DataItem> items,
            int maxRecordBytes,
            int maxItemsPerBatch,
            int maxBatchBytes) {

        if (maxRecordBytes <= 0
                || maxItemsPerBatch <= 0
                || maxBatchBytes <= 0) {
            throw new IllegalArgumentException(
                    "All budgets must be positive");
        }

        List<List<DataItem>> batches = new ArrayList<>();
        List<DataItem> current = new ArrayList<>();
        long usedBytes = 0;

        for (DataItem item : items) {
            int itemBytes = encode(item).length;

            if (itemBytes > maxRecordBytes) {
                throw new IllegalArgumentException(
                    "Record exceeds budget: " + item.id());
            }

            if (itemBytes > maxBatchBytes) {
                throw new IllegalArgumentException(
                    "Single record exceeds batch budget");
            }

            boolean countExceeded =
                    current.size() >= maxItemsPerBatch;

            boolean byteExceeded =
                    usedBytes > (long) maxBatchBytes - itemBytes;

            if (!current.isEmpty()
                    && (countExceeded || byteExceeded)) {
                batches.add(List.copyOf(current));
                current.clear();
                usedBytes = 0;
            }

            current.add(item);
            usedBytes += itemBytes;
        }

        if (!current.isEmpty()) {
            batches.add(List.copyOf(current));
        }
        return batches;
    }

    static DataItem item(String id, int bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("Negative length");
        }
        return new DataItem(id, new byte[bytes]);
    }

    public static void main(String[] args) {
        List<DataItem> input = List.of(
            item("listing-1", 900),
            item("listing-2", 1200),
            item("listing-3", 1500),
            item("listing-4", 600),
            item("listing-5", 1700)
        );

        // Synthetic budgets only, NOT real database limits.
        int maxRecordBytes = 2048;
        int maxItemsPerBatch = 3;
        int maxBatchBytes = 3000;

        List<List<DataItem>> batches = makeBatches(
            input, maxRecordBytes, maxItemsPerBatch, maxBatchBytes);

        for (int i = 0; i < batches.size(); i++) {
            List<DataItem> batch = batches.get(i);
            long encodedBytes = batch.stream()
                .mapToLong(x -> encode(x).length).sum();

            System.out.println(
                "batch=" + (i + 1)
                + " items=" + batch.size()
                + " bytes=" + encodedBytes);
        }
    }
}
```

**Principles illustrated:**

- A single record has its own budget.
- A batch caps both **item count** and **total bytes**.
- Never squeeze in another record if it breaches a cap.
- Oversized items must be rejected or routed to another architecture; never arbitrarily "slice bytes" across logical records without a contract.
- Both size checks use a **consistent codec in the demo**.

**Limitations:**

- The numbers 2048, 3, and 3000 are **simulated limits**, not MongoDB/DynamoDB/CQL quotas.
- Code holds inputs and batches in memory; unsuitable for huge streams.
- Omits request envelopes, API overhead, compression, encryption, server item-size rules, transaction action caps, and hot-key targets.
- `encode(item)` allocates a new byte array; production should use a calibrated codec/size estimator avoiding repeated large allocations.
- No network calls, DB persistence, retries/idempotency, or throttling.
- A batch request can still partially succeed or return `UNKNOWN`; protocols in earlier/following sections are needed.

## 76. Bounded Batch Planning Does Not Guarantee Correctness

A size-valid batch can still corrupt data.

Example:

```text
Batch 1:
    create booking B1
    reserve unit U1

Batch 2:
    publish booking-confirmed event B1
```

If Batch 1 partially fails or Batch 2 runs early:

```text
Event says CONFIRMED but reservation not committed.
```

Required:

- Business operationId / idempotency.
- Transaction boundary or saga.
- Durable outbox/receipts.
- Expected revision / conditional writes.
- Ordering/gaps handling.
- Per-item partial failure handling.
- Final invariants.
- Checkpoint only after durable effects.

**Size budgeting is a prerequisite for an operation, not a guarantee of data correctness.**

## 77. Java 17: Simulating Partition Skew

A tiny generator illustrates why average key counts hide hot keys.

```java
import java.util.HashMap;
import java.util.Map;

public final class HotKeyDistributionDemo {

    static String partitionKey(int requestNumber) {
        // Synthetic distribution: 60% hit the same key.
        if (requestNumber % 10 < 6) {
            return "LISTING#HOT";
        }

        return "LISTING#"
                + (requestNumber % 200);
    }

    public static void main(String[] args) {
        int total = 100_000;
        Map<String, Integer> counts = new HashMap<>();

        for (int i = 0; i < total; i++) {
            counts.merge(partitionKey(i), 1, Integer::sum);
        }

        int max = counts.values().stream()
                .mapToInt(Integer::intValue)
                .max()
                .orElse(0);

        double mean = (double) total / counts.size();

        System.out.println("totalOperations=" + total);
        System.out.println("activeKeys=" + counts.size());
        System.out.println("averagePerKey=" + mean);
        System.out.println("hottestKeyOperations=" + max);
        System.out.println("skewRatio=" + max / mean);
    }
}
```

In this simulation, `LISTING#HOT` takes 60% of requests, completely masked by the average. Yet this simulation **does not reflect physical partition mapping** of a specific DB; collect real skew, throttling, and partition placement in experiments.

## 78. API Limits Should Be Enforced Across Multiple Layers

An ideal pipeline:

```text
Client input
    |
    v
API validation:
    maximum request bytes and semantic cardinality
    |
    v
Business layer:
    maximum line items / time span / ownership
    |
    v
Driver adapter:
    exact/estimated encoded size,
    batch and transaction budgets
    |
    v
NoSQL service:
    hard limits, capacity and consistency
```

Do not rely solely on the database throwing `RequestTooLarge` to protect app memory/latency. Conversely, do not enforce only an HTTP input byte cap while ignoring tiny requests that **query back millions of results**.

Return explicit errors:

```text
400/413/422 depending API contract and semantics
operation rejected before persistence
```

Avoid turning a validation failure into a retryable 500 that triggers a retry storm.

## 79. Query and Job Budgets Should Be Pre-Estimated

Before running a heavy report query, estimate:

```text
Estimated rows to scan
Estimated bytes to scan
Expected partitions touched
Required consistency
Estimated execution time
Tenant quota
Priority
```

Options:

- Reject synchronous execution and route to async export.
- Require a smaller time range.
- Use precomputed summaries.
- Lower concurrency.
- Use read replicas/analytics stores if the contract permits.
- Split the job into time buckets.

Estimates can be wrong; enforce **runtime guards** and stop conditions rather than checking only at request entry.

## 80. Business Logic Limits Matter More Than Engine Hard Caps

Suppose the engine permits huge items, yet the business decides:

```text
One booking may include at most 20 guests.
One report may cover at most 31 days synchronously.
One cart can have at most 200 line items.
One API page may contain at most 100 results.
```

These are product contracts to enforce and communicate to users, **not numbers borrowed from server max payloads**.

Benefits:

- Stable SLOs.
- Clear error handling.
- Abuse prevention.
- Easy worst-case measurement.
- Protected write invariants.
- Predictable costs.

If larger cases must be supported, provide a dedicated workflow instead of silently truncating data.

## 81. Design Keyset Paging Instead of Offset for Large Datasets

For an ordered list:

```text
ORDER BY createdAt DESC, listingId DESC
```

A cursor carrying `(createdAt,listingId)` enables pagination. However:

- Needs a stable tie-breaker.
- Cursor must be scoped to tenant/filters/index generation.
- Protect tokens against tampering.
- Concurrent writes/deletes can shift items between pages.
- Exact exports may require a snapshot cut.
- Cursor TTL/expiration is an operational constraint.
- Never store raw PII/secrets inside tokens.

An `OFFSET 1,000,000` on search/NoSQL queries carries different costs/limits from keyset pagination; pick based on engine and access patterns.

## 82. Query Fan-Out Budget

A request:

```text
Get all bookings in 2 years
    -> 24 monthly partitions
```

Switching to daily buckets:

```text
-> about 730 daily partitions
```

Each partition is smaller, yet fan-out multiplies.

Set budgets:

```text
maxPartitionsPerInteractiveQuery
maxParallelReads
maxTotalScannedBytes
maxOutputRecords
maxExecutionDeadline
```

For broad queries, offload to async jobs or an aggregated read model. Never allow unbounded fan-out merely because each partition is small.

## 83. Distributed Transactions and Contention Queues

A transaction with 100 actions may sit within action limits yet still:
- Touch too many hot keys.
- Hit heavy conditional conflicts.
- Abort/retry frequently.
- Breach time budgets.
- Spike tail latency.
- Load many replicas.

Measure:

```text
transaction abort/conflict rate
p95/p99 commit latency
retries and UNKNOWN outcomes
per-partition contention
logical business invariant results
```

**Transaction size limits** and **transaction contention limits** are distinct. Size batches/transactions against both.

## 84. Import/Export: Manifests and Progress Coverage

An export:

```yaml
jobId: "EXPORT-EXAMPLE"
sourceSnapshot: "W"
keyRanges:
  - "range-001"
  - "range-002"
  - "range-003"
status: "IN_PROGRESS"
```

A manifest needs:
- Total expected ranges/chunks.
- Completed ranges and checksums.
- Item counts / unique IDs.
- Retried/skipped/failed chunks.
- Source logical cut.
- Schema/codec version.
- Destination location/encryption.
- Hash/provenance.
- Data-owner approval.
- Final completeness gate.

Do not rely solely on total exported bytes if a key range was skipped. Two datasets with identical counts can differ in logical keys/values, so verification needs canonical digests and business invariants where needed.

## 85. Async Job Retries Must Never Duplicate Side Effects

An import worker:

```text
Read chunk 5.
Write chunk 5 to target.
Crash before recording completion.
```

Upon resume, chunk 5 replays.

Require:

- Stable chunkIds/operationIds.
- Idempotent writes or deduplication ledgers.
- Atomic effect/marker within engine capabilities.
- Durable checkpoints updated after effects.
- Reconciliation on UNKNOWN outcomes.
- Proper delete/tombstone handling.
- Schema/version mapping.
- Halt on conflict instead of silently overwriting.

A high-throughput pipeline that duplicates transactions on replay **fails the correctness gate**.

## 86. Concurrency, Batch Size, and Queueing Trade-Offs

Throughput often scales with batch size up to a knee, after which p99 and memory spike sharply.

Test matrix:

```text
Batch sizes: 1, 10, 25, 50, 100, 200
Concurrent workers: 1, 4, 8, 16
Item sizes: P50, P95, P99, maximum
```

Pick values **within hard limits** of the engine/API and real workload. With DynamoDB `BatchWriteItem`, never test 50 or 100 actions in a single request if the API caps lower; split into multiple requests/batches and tune concurrency.

Measure:

- Confirmed correct business effects/s.
- p95/p99 completion latency.
- API throttling.
- Unprocessed items.
- Retry amplification.
- JVM memory/GC.
- DB CPU/IO/network.
- CDC/replication lag.
- Repair/backup impact.

Do not pick solely by raw `physicalOps/s`.

## 87. Latency Tied to Each Size Tier

Small test payloads can hide nonlinear scaling:

```text
Item 1 KiB -> p99 8ms
Item 10 KiB -> p99 10ms
Item 100 KiB -> p99 40ms
Item 300 KiB -> p99 200ms
```

Illustrative numbers, not real benchmarks.

Plot **latency vs size curves** by:
- Key class/tenant.
- Read vs write.
- Cache hit/miss.
- Partition hotness.
- Query result bytes.
- Index count.
- Consistency level.
- Concurrent operations.

Saying "overall p99 is 20 ms" is meaningless if P99-sized requests timed out and got dropped from the histogram.

## 88. Benchmarks Must Hold Semantics Constant

A candidate that is "faster" because it:
- Weakened durability acknowledgments.
- Dropped CAS/transactions.
- Returned only the first page.
- Read stale caches.
- Removed tenant filters.
- Dropped large CDC events.
- Skipped tombstones.
- Disabled audits.

is not an equivalent performance improvement.

In the evaluation report, separate:

```text
CORRECTNESS_GATE: PASS/FAIL/INCONCLUSIVE
PERFORMANCE_GATE: PASS/FAIL/INCONCLUSIVE
LIMITS_GATE: PASS/FAIL/INCONCLUSIVE
OPERATIONS_AND_RECOVERY_GATE: PASS/FAIL/INCONCLUSIVE
```

Never average these gates into one score that masks a critical failure.

## 89. Estimating Cost per Correct Business Operation

Formula:

\[
C_{\mathrm{correctOp}} =
\frac{\text{total operating cost in window}}
{\text{verified correct business effects}}
\]

Include:
- Primary/index/view storage.
- Replication/backups.
- Read/write capacity.
- Network egress.
- Compute/worker memory.
- CDC/streaming.
- Operations and recovery.
- Data reconciliation.
- Tenant isolation costs.

Focus on **correct confirmed effects**, not raw database attempts, because retry storms inflate request counts without completing more business work.

## 90. Concrete Sizing Table

**Hypothetical** example for a booking system:

| Data | P99 Encoded Item | Max Expected | Growth | Operations | Suggested Approach |
| --- | ---: | ---: | --- | --- | --- |
| Listing summary | 12 KiB | 40 KiB | Slow | Point read/update | Single bounded record |
| Photo metadata | 1 KiB | 2 KiB/photo | Per upload | Page list | Child items, external blobs |
| Review | 3 KiB | 15 KiB/review | Monthly | Time-range list | Child records/time bucket |
| Booking | 4 KiB | 12 KiB | Stable | Conditional write | Per-booking record + receipt |
| Availability aggregate | 8 KiB | Depends on horizon | Over time | Date lookup/CAS | Bounded date buckets |
| Audit event | 2 KiB | 8 KiB | Very fast | Append/scan/export | Time/tenant buckets |
| Search projection | 5 KiB | 20 KiB | Tracks source | Search/read | Async derived view |

**Do not treat these hypothetical numbers as production data.** Measure against your exact version and business contracts. Add columns for hard limits/operating targets, per-partition throughput, latency, RTO, consistency, and cost.

## 91. Scenario 1: One Listing with 100,000 Photos

A JSON document holding metadata for 100,000 photos:

```text
photoCount = 100,000
metadataPerPhoto = 500 bytes
```

Metadata alone nears:

\[
100000\times500=50{,}000{,}000\text{ bytes}
\]

before field names and wrappers; exceeds many common document/item limits.

Design:

```text
Listing record: summary/photoCount/mainPhotoId.
Photo records: (listingId, photoId) -> metadata.
Blob storage: actual photo bytes.
```

Operations:
- Fast `GET listing` returning summary.
- `GET photos` via pagination.
- `POST photo` with idempotent upload transaction/saga.
- `DELETE photo` with retention, object cleanup, and reconciliation.

Solving size is not enough; also enforce blob access controls and prevent orphan objects.

## 92. Scenario 2: Bookings on a Hot Listing

A listing gets 5,000 booking requests for one date range in 1 minute. If all try to update:

```text
availableUnits on one item
```

distinguish:
- 5,000 attempts.
- Actual valid reservations.
- Expected CAS conflicts.
- UNKNOWN timeouts.
- Retry amplification.
- Unique booking IDs.
- Double-booking invariant.

Do not solve this by randomly splitting keys so each bucket returns `available=true`. A model can use a **slot owner/conditional decision** with an append-only ledger per booking ID, or a booking protocol upholding invariants across partitions.

Benchmarks of **requests/s** must accompany **correctly confirmed reservations/s**.

## 93. Scenario 3: Monthly Events Table Grows Too Large

One tenant ingests 50 million events/month at 1 KiB average:

```text
Monthly logical payload ~ 50,000,000 KiB
                       ~ 47.7 GiB
```

If every event shares **one CQL partition key of tenant+month**, the partition becomes very hard to query/repair/stream.

Options:
- Daily/hourly buckets.
- Appropriate secondary shard suffix.
- Query-by-time read model.
- Hot-tenant quotas.
- Retention/TTL.
- Archive/object storage.
- Range-scan/export workflow.

Compare:
- Max partition bytes.
- Query fan-out.
- Repair/restore times.
- Writer rate per bucket.
- Tombstone/compaction costs.

Do not evaluate solely from total Cassandra cluster disk capacity.

## 94. Scenario 4: Valid Batch Import with Partial Success

An import sends 25 items to a batch API. Result:

```text
20 items processed.
5 items not processed/throttled.
```

If the import tool sees an HTTP 200 and increments progress `25/25`, data is silently lost.

Required:
- Record processed/unprocessed item identities.
- Retry the 5 items with exponential backoff/jitter.
- Stable operation IDs.
- Bounded retry budget.
- Advance checkpoints only once all item outcomes are resolved.
- Report partial failures.
- Final count + key/digest reconciliation.

A batch API may not promise atomic all-or-nothing; read exact API response contracts.

## 95. Scenario 5: Read Model Is Fast Yet Incomplete

Search index holds 99% of listings:

```text
Query p99 = 4ms.
Source authority contains 100%.
```

If the product promises all active listings appear within a freshness window, track:
- Source commit watermark.
- Indexer applied watermark.
- Missing keys/tombstones.
- Refresh/CDC lag.
- Per-tenant coverage.
- Search query filters.
- Request latency.

An index returning 99% of data ultra-fast can still **fail the contract**. Indexer/backfill operation limits must be evaluated alongside read-model freshness.

## 96. Scenario 6: Restore Slowed Down by One Partition

Restoring 100 partitions:

```text
99 partitions restored in 8 minutes.
1 oversized partition requires 90 minutes.
```

Job completion must wait at least for the slowest partition if all are required.

Prevention:
- Partition data cleanly at design time.
- Test worst-case restores.
- Appropriate parallelism.
- Streaming checkpoints.
- Snapshot/PITR compatibility.
- Verify counts/digests.
- Budget disk/network.
- Enforce RTO gates.

**Ability to store data differs from ability to recover within deadline.**

## 97. Scenario 7: Redis Command Scanning an Oversized Key

An endpoint calls:

```text
HGETALL listing:reviews:L1
```

on a huge hash. One request returns a massive response and ties up Redis/server/client.

Solutions:
- Bounded hashes/windows or child keys.
- `HSCAN` / paged read models.
- Output byte limits.
- Never run `KEYS *` or `MONITOR` broadly in production.
- Measure tail latency and memory usage.
- Verify no lost reviews or ordering breaks when splitting.

Do not cut latency by returning only 100 reviews **without declaring pagination** if the API promises all of them.

## 98. Scenario 8: Oversized Transaction

A business workflow wants to write 500 line items, inventory reservations, and an outbox entry in one transaction.

Needs:
- Check real counts/actions/bytes/cross-partition scope.
- Analyze which invariants truly require atomicity.
- Cap max line items at the product level.
- Use an order aggregate or saga with a ledger.
- Split batches while keeping the business operationId.
- Never publish `ORDER_COMPLETED` before all required effects are durable.
- Recovery after partial failures.
- Reconciliation on timeouts/UNKNOWN.

This is a **data model + workflow semantics** decision, not merely bumping transaction timeouts.
## 99. Create a Limit Inventory per Product

A verification sheet needs **verified numbers**, not quotas copied from a blog post:

| Item | MongoDB | DynamoDB | Cassandra/ScyllaDB | Redis |
| --- | --- | --- | --- | --- |
| Version/edition | ... | ... | ... | ... |
| Hard max record/item/value | ... | ... | ... | ... |
| Key name/length/depth limits | ... | ... | ... | ... |
| Logical partition model | ... | ... | ... | ... |
| Soft max partition/key size | By benchmark | By workload/quota | By benchmark/repair | By memory/latency |
| Max batch actions | By API/driver | By API | By CQL/driver | By command/pipeline |
| Max transaction scope | By engine/config | By API | By conditional model | By Redis semantics |
| Max query/page result | By cursor/protocol | By Query/Scan pagination | By paging/read budget | By bounded commands |
| Hot partition behavior | ... | ... | ... | ... |
| Read/write consistency | ... | ... | ... | ... |
| Backup/restore window | ... | ... | ... | ... |
| CDC/event envelope | ... | ... | ... | ... |
| Quota escalation possible? | ... | ... | ... | ... |
| Evidence link/date/owner | ... | ... | ... | ... |

Never record a quota value without **unit, source, date, and applicability conditions**.

## 100. Grouping Criteria: Knockout vs Trade-Off

Two groups:

**Knockout criteria (mandatory):**
- Business records fit within hard limits.
- Read/write correctness and auth pass.
- Transaction/conditional model can uphold invariants.
- RPO/RTO and delete/retention targets met.
- Required APIs support the workload.
- Quotas are obtainable in the target environment.
- No unsolvable hot partition under the access patterns.

**Trade-off criteria (scored):**
- P99 latency.
- Cost per correct operation.
- Read/write amplification.
- Operational complexity.
- Schema flexibility.
- Indexing/query expressiveness.
- Scale-out efficiency.
- Developer experience.
- Migration/recovery overhead.

A system with the best P99 that **cannot represent a mandatory record or transaction** must not top the ranking via a high average score.

## 101. Weighted Scoring Only After Passing Mandatory Conditions

Among eligible candidates, you may score:

| Criterion | Suggested Weight | How Measured |
| --- | ---: | --- |
| Query latency P99 | 20% | Representative load test |
| Verified goodput | 15% | Correct business operations/s |
| Cost per verified operation | 20% | Resource/capacity/accounting |
| Data model flexibility | 15% | Migration/feature tests |
| Partition hot-key behavior | 15% | Skewed load tests |
| Recovery/operations burden | 15% | Restore/repair drills |

Weights are illustrative; organizations pick based on product goals. **Never use this table to let a data-correctness FAIL be offset by a latency PASS.** Knockout gates must pass before scoring.

## 102. Size/Partition/Operation Matrix Across 3 Load Tiers

A test suite needs at least:

| Workload | Normal | Peak | Stress/Edge |
| --- | --- | --- | --- |
| Record size | P50 | P99 | Max allowed/import |
| Partition size | P50 partition | P99 partition | Largest/highest-growth |
| Hot key | Typical | Top 1% traffic | Single viral key |
| Query result | 1 page | Many pages | Large export |
| Batch/transaction | Typical actions | Max planned | Near hard limit |
| CDC | Normal envelope | Large document update | Gap/replay after outage |
| Restore | Small sample | Realistic production subset | Full worst-case + failover |
| Concurrency | Baseline | Peak actual | Burst/fault/retry storm |

`Normal/Peak/Stress` here are **workload labels**, not three fixed iteration counts. At minimum select representative data and risk-focused scenarios.

## 103. Condition-Based Decision Matrix Instead of Intuition

Suppose requirements:

```text
Item/document max business payload: 600 KiB
One tenant may have 100 million events
Point reads need p99 < target
Per-booking conditional reservation mandatory
Reports scan last 2 years asynchronously
Restore RTO < specified bound
```

Process:

1. Check MongoDB document hard size, DynamoDB item hard size, CQL/Redis value models.
2. If a system cannot take 600 KiB in **one item**, assess whether splitting into child records still preserves transactions/invariants.
3. Build partition/key designs for 100 million events.
4. Calculate partitions touched / query fan-out.
5. Test hot-tenant peak, not just averages.
6. Test conditional reservation correctness and conflicts.
7. Test async export paging/checkpoints.
8. Test full restore/verification within RTO.
9. Compare cost/SLOs among candidates that **passed knockout gates**.

Never conclude "DynamoDB doesn't fit" merely because an item is 600 KiB if the domain can split child records without breaking invariants. Conversely, never pick DynamoDB assuming splitting works without testing transaction/access needs.

## 104. A Scorecard with PASS/FAIL/INCONCLUSIVE

Example:

```yaml
candidate: "engine-X"
version: "<exact-version>"
deployment: "<region/topology/edition>"
recordSize:
  result: "PASS"
  evidence: "<measured-encoded-max>"
  hardLimitReference: "<official-doc-version>"
partition:
  result: "INCONCLUSIVE"
  reason: "hot-tenant 10x peak not tested"
operations:
  result: "PASS"
  evidence: "<batch-query-transaction-matrix>"
correctness:
  result: "PASS"
  evidence: "<invariants-and-history>"
performance:
  result: "PASS"
  evidence: "<histograms-and-goodput>"
recovery:
  result: "INCONCLUSIVE"
  reason: "full restore not rehearsed"
decision: "NO_GO_PENDING_EVIDENCE"
```

While any knockout remains `INCONCLUSIVE`, never auto-fill PASS from vendor marketing.

## 105. Record Size Measurement Process

1. Gather synthetic fixtures and policy-anonymized production samples.
2. Group by entity type, tenant, age, and schema version.
3. Encode using the real driver/serializer.
4. Measure encoded bytes and DB/API size accounting.
5. Measure logical content bytes separately.
6. Record P50/P95/P99/max and sample coverage.
7. Test Unicode, numbers, binary, and nested fields.
8. Test new fields, large arrays, and encrypted values.
9. Deliberately push records near the hard limit **in an isolated environment**.
10. Record error classes, retryability, and partial effects.
11. Set soft limits and growth alerts.
12. Design escape hatches: child splits, blobs, archival.

Never extrapolate future maximums from one "representative" object.

## 106. Partition Distribution Measurement Process

1. Identify logical partition keys and physical mappings where exposed.
2. Collect bytes, rows, and time spans per logical partition.
3. Measure request rates, write conflicts, and retries per hot key.
4. Group by tenant/key cohort.
5. Inspect skew/hot keys during peak windows.
6. Calculate daily/monthly growth.
7. Test the worst-case bucket/tenant.
8. Measure read fan-out and page counts.
9. Measure compaction/repair/stream/restore tails.
10. Compare against resource headroom and SLOs.
11. Test alternative keys/buckets without breaking invariants.
12. Set re-partition triggers before breaching soft limits.

Never look at `node CPU average=40%` and conclude no partition is hot.

## 107. Operation Limit Measurement Process

1. Inventory operations: point reads/writes, queries, scans, batches, transactions, aggregations, CDC, imports/exports, restores.
2. Select input/output size distributions.
3. Identify max actions, bytes, partitions, duration, memory, and capacity for the API.
4. Use a workload generator with true offered load.
5. Record logical operations and physical attempts.
6. Measure partial/unprocessed items and retries.
7. Measure p95/p99 alongside errors/timeouts/UNKNOWN.
8. Monitor CPU, disk, network, JVM heap/GC.
9. Monitor background load, compaction, and CDC lag.
10. Test cancellations/deadlines/restarts.
11. Verify business invariants.
12. Set bounded batch/concurrency/queue limits and alerts.

A "100k/s bulk writes" benchmark lacking idempotency/response-level evidence is insufficient for production decisions.

## 108. Failure Scenarios to Include in the Plan

| Code | Scenario | What Must Be Proven |
| --- | --- | --- |
| F01 | Record exceeds hard cap | Clean reject with zero partial business effect |
| F02 | Single field too long | Validation matches encoding |
| F03 | Deeply nested document | Controlled failure |
| F04 | Unbounded array growth | Bounded model / escape hatch |
| F05 | Multibyte UTF-8 | Never confuse char count with bytes |
| F06 | Client-side encryption expansion | Limits checked on encoded values |
| F07 | Blob upload succeeds, DB metadata fails | Reconciliation / orphan cleanup |
| F08 | DB commits, blob upload fails | Never publish broken artifact |
| F09 | Hot single item | CAS/contention correctness |
| F10 | Hot tenant key | Quotas/fairness |
| F11 | Partition exceeds soft-size budget | Alert/split plan |
| F12 | Prolonged partition repair | RTO/stop conditions |
| F13 | Hash bucketing increases fan-out | Query SLO still met |
| F14 | Time bucket sees 20x peak | Measured headroom |
| F15 | Full result > one page | Complete pagination |
| F16 | Continuation token expires | Resume/error semantics |
| F17 | Page scan filter returns 0 items with token remaining | Never assume end of data |
| F18 | Batch exceeds item-count cap | Client chunks before sending |
| F19 | Batch exceeds byte cap | Flush by size |
| F20 | Batch partial success | Retry only unprocessed |
| F21 | Batch timeout UNKNOWN | Receipt/idempotency reconciliation |
| F22 | Transaction exceeds action/byte cap | Bounded workflow alternative |
| F23 | Multi-key transaction contention | Invariants + retry budget |
| F24 | Aggregation creates oversized output | Bound output/groups |
| F25 | Aggregation memory spill | Resource/deadline policy |
| F26 | CDC envelope too large | Quarantine/rebuild, no silent drops |
| F27 | CDC retention gap from consumer lag | Recovery plan |
| F28 | Redis huge hash/Lua | Slowlog, event-loop health |
| F29 | Redis stream trims unACKed events | Data safety gate |
| F30 | Cassandra huge partition/tombstones | Bounded queries, repair |
| F31 | DynamoDB GSI write amplification | Cost/throttling |
| F32 | Mongo jumbo shard range | Migration path |
| F33 | Search deep pagination | Supported cursor/export |
| F34 | Graph supernode traversal | Fan-out bounds |
| F35 | Import worker OOM | Heap/in-flight byte guards |
| F36 | Import job restart | Checkpoints/idempotent resume |
| F37 | Restore bottlenecked by oversized partition | Tail recovery SLA |
| F38 | Backup file valid yet missing logical records | Data verification |
| F39 | Tenant input triggers unbounded scan | Auth/query budgets |
| F40 | API returns 200 with silently truncated results | Contract FAIL |
| F41 | 2xx batch ACK yet skipped item | Per-item outcome checks |
| F42 | Retry storm inflates ops/s | Logical goodput |
| F43 | Large deletion reappears after replay | Tombstone/revision checks |
| F44 | Data model downgrade drops fields | Compatibility gate |
| F45 | Hot partition fails over to smaller capacity | Failover SLO |
| F46 | Sizing assumptions drift post-release | Alerts/re-evaluation |
| F47 | One tenant exceeds quota and hurts others | Isolation/fairness gate |
| F48 | Vendor quota increase denied | Alternate architecture |

Faults involving data corruption, lost permissions, or topology shifts must run in sandboxes or approved game days. Never run destructive production tests for evidence without blast-radius controls.

## 109. Acceptance Criteria for NoSQL Evaluation

| Code | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Every limit states unit, scope, product version | Limit inventory |
| AC-02 | Hard vs soft vs quota distinguished | Scorecard |
| AC-03 | Official version-matched quota citations | Source registry |
| AC-04 | Max encoded item size measured | Serializer/DB probe |
| AC-05 | P50/P95/P99/max entity sizes covered | Size histogram |
| AC-06 | Unicode/null/nested/encrypted data tested | Edge-case fixtures |
| AC-07 | Bounded growth for arrays/collections | Schema review |
| AC-08 | Blob/media storage has consistency/recovery plan | Data flow and tests |
| AC-09 | Business invariants preserved across split records | Atomicity tests |
| AC-10 | Engine-specific partition semantics clear | Data model |
| AC-11 | Per-key/per-tenant heat measured at peak | Load report |
| AC-12 | P99/max partition bytes and rows recorded | Distribution |
| AC-13 | Post-bucketing query fan-out acceptable | Access-pattern benchmark |
| AC-14 | Hot-key contention preserves correctness | CAS/ledger tests |
| AC-15 | Large partition recovery/repair tested | RTO evidence |
| AC-16 | Batch count/byte/action limits enforced | Client guard tests |
| AC-17 | Partial/unprocessed responses handled | Retry tests |
| AC-18 | UNKNOWN write outcomes not treated as failed | Receipt reconciliation |
| AC-19 | Max transaction scope and conflict rates measured | Transaction tests |
| AC-20 | Pagination drops neither tokens nor data | Full result comparison |
| AC-21 | Aggregation memory/output size bounded | Query plans/metrics |
| AC-22 | CDC event envelopes/retention examined | Stream checks |
| AC-23 | Import/export has checkpoints and coverage | Job manifest |
| AC-24 | Restore/backup tested on largest dataset | Recovery drill |
| AC-25 | JVM heap/GC/in-flight bytes within budget | Profiling/metrics |
| AC-26 | Offered load vs confirmed goodput separated | Load report |
| AC-27 | Retries/timeouts/throttles not hidden from p99 | Outcome histogram |
| AC-28 | Tenant permissions/scopes hold under heavy load | Auth negative tests |
| AC-29 | Zero silent truncation/drops | Correctness tests |
| AC-30 | Forecasts to soft limits and action triggers exist | Capacity plan |
| AC-31 | Storage/index/replication/backup costs fully scoped | Cost model |
| AC-32 | Final choice passes all knockout gates | Signed decision |
| AC-33 | Missing evidence marked INCONCLUSIVE | Evidence report |
| AC-34 | Split/repartition/archival plans exist | Migration design |
| AC-35 | Stop conditions exist for overloaded jobs/clusters | Runbook |
| AC-36 | Sizing reviewed after schema/workload shifts | Review cadence |

Quotas cited in marketing may not apply to your exact edition/version; never mark PASS for unverified items.

## 110. Exercise 1: Calculate Document Size

A document contains:

```text
Fixed fields and metadata:       12 KiB
200 photos metadata:            800 bytes/photo
500 reviews previews:           300 bytes/review
```

Tasks:

1. Compute approximate payload, distinguishing KiB from KB.
2. List uncounted overhead.
3. If reviews grow to 10,000, what risks emerge?
4. Redesign with child records.
5. How do you maintain summary counters accurately?
6. Choose real encoded BSON/item measurement methods.

## 111. Exercise 2: Hot Partition on One Tenant

```text
Tenant T1: 1000 writes/s to one partition key.
Tenant T2..T1000: each 1 write/s.
```

Questions:

- Does mean writes/key reflect the hotspot?
- Compute key concentration.
- If using 16 hash buckets, how does querying all records increase fan-out?
- How is a same-day room booking invariant affected?
- Can a per-slot owner/ledger be used?
- Choose metrics and negative correctness tests.

## 112. Exercise 3: Byte-Based Batch Limits

Assume **simulated budgets**:

```text
Max item encoded bytes: 2000
Max batch items: 3
Max batch bytes: 4000
Item sizes: 1500, 1800, 1000, 1900, 2500
```

Tasks:

1. Group valid items into batches.
2. Which item must be rejected/redirected?
3. If `UnprocessedItems` appears, how do you retry?
4. Why is HTTP 200 insufficient evidence of batch completion?
5. What risk arises if each retry generates a new operationId?

## 113. Exercise 4: Time-Bucket Trade-Offs

A listing has:

```text
100,000 events/day
2 KiB/event
```

Tasks:

- Compute payload for one day and 30 days.
- Evaluate partition sizes under two bucket strategies.
- Querying 365 days touches how many partitions?
- Identify workloads needing async export.
- Forecast a 5× peak day.
- Describe a repair/restore test.

## 114. Exercise 5: DynamoDB Items and Query Pages

A table has 300 KB items; a query needs 100 items, while the API returns size-limited pages.

Tasks:

- Why can one page not hold all 100 items?
- Write traversal logic using `LastEvaluatedKey`.
- Distinguish `Count` from `ScannedCount`.
- Compute read amplification when filters drop most records.
- Compare single-page accuracy against complete logical results.
- List quotas and endpoint variations to check in current docs.

## 115. Exercise 6: Cassandra Large Partition

A CQL partition `(tenant, month)` holds 40 million rows while other partitions hold a few thousand.

Tasks:

- Identify mechanisms slowing reads/repairs.
- Propose hourly/daily/key-shard buckets.
- Compute historical query fan-out.
- Examine TTLs/tombstones.
- If tenant-wide CAS is required, how does splitting partitions affect it?
- Define stop conditions for a re-partition migration.

## 116. Exercise 7: Redis Hot Key

A cache stores 2 million item IDs in one list and calls `LRANGE 0 -1`.

Tasks:

- Estimate output bytes from average item size.
- Examine list ordering/pagination semantics.
- Propose bounded windows.
- Measure server CPU/network/client memory.
- If Redis is the source of truth, what durability/backup rules apply?
- How do you migrate without losing items?

## 117. Exercise 8: Import 10 Million Records

An import job:

```text
10 million logical records
average item 2 KiB
safe apply speed 5000 items/s
```

Tasks:
1. Estimate minimum apply duration.
2. Estimate raw logical payload size.
3. Set chunk and worker limits.
4. Design checkpoints/idempotency receipts.
5. Inject crashes after effects before ACK.
6. Verify coverage/unique keys/digests.
7. Evaluate RTO if the job must recover after an incident.

## 118. Exercise 9: Technology Selection by Knockout Gates

System requirements:

```text
600 KiB logical object
critical conditional reservation
hot tenant 1000x normal
large export asynchronous
RTO under 1 hour
```

Tasks:
- Build a table of record/partition/operation constraints.
- Check whether splitting objects preserves invariants.
- Compare MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis in their proper roles.
- Define workload/fault tests.
- Identify when object storage is needed.
- Assign `PASS/FAIL/INCONCLUSIVE` to every gate before scoring.

## 119. Exercise 10: Fast Query with Missing Results

An optimizer speeds up a report from 2 minutes to 20 seconds by dropping all pages after the first query page.

Tasks:
- Why is this not a valid optimization?
- Write a complete-result oracle using stable keys/cuts.
- Measure memory/bytes/time per page.
- Propose async export.
- Design manifests/cursors/checkpoints.
- Define explicit "partial" status semantics for callers.

## 120. Runbook When an Oversized Record Appears

**Trigger:** client/DB reports a size/validation error or P99/max histogram approaches the limit.

1. Confirm whether the error is record size vs request/body/index limit.
2. Identify entity type, schema/codec version, and redacted record ID.
3. Measure encoded bytes using a supported method.
4. Check which array/field is growing.
5. Check whether the item has in-flight writes or UNKNOWN outcomes.
6. Stop retrying a payload guaranteed to exceed the hard limit.
7. Reject new invalid inputs with clear errors.
8. Choose child-record splits, blobs, archival, or stricter business cardinality caps.
9. Preserve legacy data and relationships/idempotency.
10. Migrate with checkpoints, backups, and consistency cuts.
11. Verify data completeness and invariants.
12. Add soft-limit monitoring and regression fixtures.

Never silently "truncate text/arrays" just to get a successful response by dropping data.

## 121. Runbook When a Hot Partition Spikes p99

**Trigger:** a key/tenant/partition exhibits abnormal retries, throttling, or latency.

1. Collect redacted per-key/tenant/partition metrics.
2. Compare total cluster vs hotspot utilization.
3. Distinguish read heat, write heat, and CAS contention.
4. Check recent changes, backfills, and TTL waves.
5. Throttle competing background jobs if policy permits.
6. Enable bounded retries/backoff and rate limits without breaking contracts.
7. Check whether caches or read models fit freshness rules.
8. If re-partitioning, analyze invariants and query fan-out.
9. Roll out by cohort with ownership/migration protocols.
10. Measure business goodput, not just HTTP successes.
11. Reconcile missing/duplicate operations after failovers/retries.
12. Enforce a stop condition if a new key design risks lost updates.

Never fix a hot partition by lowering consistency/durability if doing so breaks data contracts.

## 122. Runbook When a Batch/Transaction Is Rejected

1. Read exact service error codes and request/response evidence.
2. Identify whether item-count, byte, action, timeout, or consistency limit fired.
3. Check whether the server applied a subset of operations or left outcomes UNKNOWN.
4. Keep logical operation IDs intact.
5. If the API returns an unprocessed subset, retry only that subset with backoff.
6. Never change IDs or blindly replay non-idempotent increments.
7. Shrink batch sizes per item-count and byte budgets.
8. Throttle concurrency / hot-partition pressure.
9. For oversized transactions, redesign atomic scopes/workflows.
10. Reconcile receipts / unique business effects.
11. Record retry amplification and goodput.
12. Update runbooks/alerts from the actual data size distribution.

## 123. Runbook When Import/Export Times Out or Runs Out of Memory

1. Identify which task budget blew: heap, disk, request, response, driver timeout, or API quota.
2. Stop retry storms and collect evidence.
3. Check how far durable checkpoints advanced.
4. Identify chunks in UNKNOWN state.
5. Switch to streaming/paged/bounded units if needed.
6. Check per-tenant concurrency and backpressure.
7. Reconcile source/target logical keys, hashes, and deletes.
8. Resume idempotent chunks with stable IDs.
9. Mark job `COMPLETED` only upon full coverage.
10. Measure RTO and impact on online APIs.
11. Update sizing models from real outliers.

## 124. Pre-Selection NoSQL Runbook

```text
[ ] Business objects/entities and growth bounds identified.
[ ] Hard item/document/value limits verified for exact version.
[ ] Nested/field/key constraints checked.
[ ] Wire/storage/encoded sizes not confused.
[ ] P50/P95/P99/max record sizes measured.
[ ] Schema evolution/encryption overhead included.
[ ] Blob/offloaded data consistency designed.
[ ] Partition/key model and query access patterns documented.
[ ] Hot tenant/key skew simulated.
[ ] P99/max partition bytes/rows measured.
[ ] Query fan-out and pagination planned.
[ ] Transaction/CAS boundaries preserve invariants.
[ ] Batch count/byte/action limits documented.
[ ] Partial/unprocessed and UNKNOWN outcomes handled.
[ ] CDC event/broker envelope and replay retention checked.
[ ] Async import/export has checkpoint and idempotency.
[ ] JVM heap/concurrency/resource budgets tested.
[ ] Index/storage/replication/backup amplification modeled.
[ ] Full restore and data verification meet RPO/RTO.
[ ] Negative auth/tenant isolation tests passed.
[ ] Performance measured at normal, peak and edge workloads.
[ ] Goodput counts correct confirmed business operations.
[ ] Cost model includes index, CDC, backup and egress.
[ ] Soft limits, alerts and migration triggers set.
[ ] Hard knockout criteria all PASS.
[ ] INCONCLUSIVE items assigned owner and due date.
[ ] Decision record includes evidence sources and versions.
```

## 125. Decision Document Template

```markdown
# NoSQL Limits Evaluation

## Business and workload
- Critical entities and sizes:
- Growth assumptions and outliers:
- Tenant and hot-key distribution:
- Access patterns and consistency:
- Business invariants:
- Target read/write SLO and RPO/RTO:

## Record constraints
- Logical and serialized size distributions:
- Engine hard cap by version:
- Nesting/key/index constraints:
- Planned feature/data-format growth:
- Soft limits and escape hatches:

## Partition constraints
- Logical partition key:
- P50/P95/P99/max bytes and row count:
- Peak reads/writes per key:
- Hot key skew and fairness:
- Query fan-out:
- Repair/backup/restore tail:

## Operation constraints
- Query/scan page limits:
- Batch/transaction count and bytes:
- Aggregation memory and output:
- Import/export job limits:
- CDC event envelope and retention:
- Timeouts/retries/UNKNOWN behavior:
- Java heap and concurrency budgets:

## Experiments
- Dataset/fixture version:
- Driver/server/edition/Region:
- Normal/peak/stress workload:
- Correctness and security gates:
- Latency/goodput/cost evidence:
- Failure injection and recovery:

## Candidate decision
- Knockout PASS/FAIL/INCONCLUSIVE:
- Trade-offs and weighted score if applicable:
- Migration and rollback strategy:
- Headroom, alerts and re-evaluation triggers:
- Source links, report hashes and approvals:
```

## 126. Misconceptions to Eliminate

**"Cluster stores petabytes means a single document is unlimited."** False; individual objects have hard caps.

**"Average item is 5 KB so all items are small."** Extreme cases/max can still break the API.

**"Java `String.length()` equals storage bytes."** Neither UTF-8 nor DB encoding.

**"JSON payload size equals BSON/DynamoDB item size."** No; encoding and size accounting differ.

**"Compression lets every object clear hard limits."** Hard limits apply by engine rules, not assumed compression ratios.

**"Moving images to object storage is the whole job."** Still need owners, integrity, orphan cleanup, and restores.

**"Every document under the cap means the data model is fine."** Unbounded growth, hot updates, repair, and read amplification can still break it.

**"1 TB total data is far smaller than a 10 TB cluster so no hot partitions exist."** Does not follow.

**"One logical partition key always spreads evenly across nodes."** Engine-dependent.

**"Hash sharding doesn't affect queries or transactions."** Can raise fan-out and break atomicity.

**"Low partition bytes means not hot."** Write contention and RPS matter too.

**"Daily partitioning is always better than monthly."** Query fan-out and overhead must be balanced.

**"Soft limits are vendor guarantees."** Soft limits come from workloads, SLOs, and recovery targets.

**"DynamoDB 400 KB item means a 400 KB JSON response is valid."** Item-size accounting has specific rules.

**"A query with Limit=1000 definitely returns 1000 rows."** Pagination and filter semantics can differ.

**"A batch API is an ACID transaction."** Not by default.

**"BatchWrite success means all items applied."** Must check unprocessed items.

**"A write timeout means it did not commit."** It may commit while the ACK is lost.

**"Splitting a transaction into chunks automatically keeps the workflow atomic."** Needs publication protocols/reconciliation.

**"Small aggregation output means low memory use."** Intermediate stages can be huge.

**"CDC always accepts every record the DB accepts."** Event envelopes/brokers/consumers have separate limits.

**"Redis PING is fast so HGETALL on a huge key is fast too."** Complexity and payload differ.

**"SCAN returns a consistent snapshot while keyspace mutates."** Not by default.

**"Cassandra full COUNT is cheap because the DB is distributed."** Can scan numerous partitions.

**"Adding nodes automatically splits a huge CQL partition key."** Key models do not change just from scaling out.

**"Cloud auto-scaling fixes every single-key hotspot."** Localized capacity contention can persist.

**"A fast read benchmark proves fast backup recovery."** RTO must be rehearsed separately.

**"Speeding up a report by skipping trailing pages is a valid optimization."** That corrupts data.

**"API 202 means the import finished."** Only an accepted status per contract.

**"Goodput equals DB attempts/s."** Do not count retries/duplicates as new business effects.

**"Raising max timeout is always better."** Can increase queues, in-flight memory, and retry storms.

**"Size limits are DevOps details, irrelevant to business logic."** They affect atomicity, permissions, consistency, and serving paths.

**"A high score can offset a hard-limit FAIL."** Knockout criteria must remain separate.

## Conclusion

**Evaluating record, partition, and operation size limits** is an essential step in NoSQL selection and design because the three limit axes address three distinct risks. **Records** can hit serializer/engine/API hard caps or grow too large to read/write efficiently. **Partitions** can become hot keys, jumbo partitions, or long recovery tails despite plentiful cluster-wide capacity. **Operations** can exceed limits on actions, bytes, duration, memory, transaction scope, paging, or CDC envelopes, causing timeouts, partial successes, retry storms, and missing/duplicate data if mishandled.

A reliable approach builds a **version-pinned limit inventory**, measures **P50/P95/P99/max distributions and growth**, designs around **access patterns + business invariants**, and tests **normal/peak/edge workloads, failovers, and restores**. Techniques like child-record splits, object storage, time/hash buckets, bounded paging, chunked imports, and async jobs unlock scale, yet each must also be checked for **read fan-out, atomicity, idempotency, authorization, delete semantics, and recoverability**. Never trade accurate data for one fast request or one oversized batch.

When comparing MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and other NoSQL systems, **hard limits and correctness are knockout gates**, while latency, verified goodput, cost, and operational complexity are trade-off criteria scored **only after** candidates pass mandatory conditions. Where evidence is missing on hot tenants, outlier records, batch partial outcomes, or actual RTO, the right status is **INCONCLUSIVE**, not PASS. A sound choice does not merely store today's data—it **withstands the largest record, hottest partition, longest operation, and hardest recovery within committed product bounds**.
