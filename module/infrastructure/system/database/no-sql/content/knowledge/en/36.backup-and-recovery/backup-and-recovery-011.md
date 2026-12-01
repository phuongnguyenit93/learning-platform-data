# Verifying Counts, Checksums, and Business Invariants After Restore

Restoring a NoSQL backup does not end when the process reports `RESTORE COMPLETED`, nodes transition to `UP`, or the API returns HTTP 200. Those signals primarily indicate that the system **can run**. They do not prove that the data was recovered **accurately**, **completely**, **at the right point in time**, and **still satisfies business rules**.

For example, before an incident the system had 1,000,000 orders. After restore, the count query still returns 1,000,000 records. Yet a paid order might have disappeared while an old deleted order reappeared. The total does not change. Even when every record is readable, a balance increment applied twice during CDC replay can break business correctness without triggering any cluster health metrics.

A good verification plan must answer three distinct questions:

1. **Counts:** does the post-restore dataset have the expected number of records/keys/events per scope and status?
2. **Checksums/digests:** does record content match the expected dataset at the same recovery point?
3. **Business invariants:** do mandatory domain relationships and rules—such as no duplicate charges, no over-allocated inventory, and no dropped committed states—still hold?

This lesson belongs to **Database No SQL → Backup and Recovery**, focusing on turning these three questions into an **evidence-backed reconciliation workflow** executable on distributed data and usable as an acceptance gate before reopening traffic.

> **Core principle:** `Restore job succeeded` is only an operational milestone; `data verification passed` is a separate conclusion requiring independent evidence. All example commands must be adapted to the actual engine/version, permissions, scale, and consistency guarantees. Do not run full scans, change permissions, delete, or mutate production data solely for testing without approval.

---

## 1. Learning Objectives

After this lesson, you should be able to:

- Distinguish **backup integrity**, **restore completeness**, **logical data equality**, and **business correctness**.
- Determine the reference timestamp/checkpoint for comparing snapshots, PITR, and CDC replay.
- Define **counting units** and counting scopes aligned with partitions, tenants, record types, soft deletes, and TTL.
- Distinguish exact counts from metadata counts, approximate counts, and sample estimates.
- Design stable checksums across JSON/BSON/CQL/codecs, field ordering, timestamps, integers, decimals, and Unicode.
- Compare using logical buckets or Merkle trees to isolate missing/extra/modified records.
- Verify **idempotency, uniqueness, referential integrity, order state machines, financial transactions, and inventory**.
- Avoid mistaking replica lag, stale caches, or secondary-index lag for data loss.
- Verify that deletes/tombstones are not resurrected after restore and replay.
- Combine count checks, checksums, business reconciliation, and audit sources to issue `PASS`, `FAIL`, or `INCONCLUSIVE`.
- Produce evidence reports, fault-injection scenarios, and recovery runbooks.

## 2. Distinguishing Levels of "Successful Recovery"

| Verification Level | Question | Example Evidence | Limitation |
| --- | --- | --- | --- |
| **Artifact integrity** | Were backup files corrupted during storage/transfer? | SHA-256/checksum of backup manifest | Does not prove business data was valid when backed up |
| **Process completion** | Did the restore tool finish its technical steps? | Job status/logs | Does not prove every partition holds expected content |
| **Structural health** | Are cluster/nodes/indexes/schemas healthy? | Node/replica health, index readiness | Does not prove records are correct |
| **Cardinality checks** | Are record/key counts right? | Exact counts per bucket | Does not detect swaps or content edits that preserve count |
| **Logical content checks** | Do matching records have the same logical content? | Canonical digest/diff | Holds only for fields and scope included in comparison |
| **Business reconciliation** | Do business invariants still hold? | Ledger, state machine, uniqueness, inventory | Requires accurate rules and authoritative sources |
| **User-facing verification** | Does the API return accurate data when needed? | Synthetic probes and SLO/freshness | Only verifies tested paths |

No single metric represents all seven levels.

## 3. Restore Does Not Mean Returning to "Present"

There are at least three types of timestamps:

```text
T0 = time the snapshot/backup was taken.
T1 = time the incident occurred.
T2 = time restore finishes and reads are allowed.
```

If a backup was taken at T0 and restored at T2, the valid dataset may be **the state at T0**, not every state that ever existed before T1.

When using **point-in-time recovery (PITR)** or snapshot + log/CDC replay, you need a target timestamp:

```text
T_restore_target = 2026-11-14T08:37:00Z
```

The conclusion should state:

> "Restored consistently up to T_restore_target within the specified partitions/tables."

Do not claim "fully restored" when you only know the restore job finished and do not know the RPO or last durable position.

## 4. RPO and RTO Are Two Different Constraints

**Recovery Point Objective (RPO):** maximum acceptable data loss under business policy. **Recovery Time Objective (RTO):** target duration to restore the ability to deliver valid service.

Illustrative example:

```text
Incident at:           09:40
Last consistent backup:09:00
Available log replay:  through 09:38
Business RPO:          5 minutes
Business RTO:          60 minutes
```

Restoring only the 09:00 backup without log replay violates the 5-minute RPO. Recovering through 09:38 **may** satisfy the maximum two-minute loss window if there is evidence that log/commit coverage is complete and timestamps are trustworthy.

Reconciliation requires knowing the **commit boundary** rather than comparing wall clocks alone. Clock skew across nodes, failovers, and transaction log consistency can make a single timestamp insufficient.

## 5. Consistent Snapshot Cuts in Distributed Systems

Suppose an order is written in two places:

```text
orders partition A: order PAID
payments partition B: capture receipt
```

If snapshot A is from 10:00:01 while snapshot B is from 09:59:58, you may see a paid order without its corresponding receipt. This can be an **inconsistent snapshot cut**, not necessarily corrupted source data.

A restore plan must specify:

- Does the snapshot guarantee consistency across an entire collection/table, per partition, or per cluster?
- Are transactions spanning collections/shards cut at the same point?
- Do writes need to be paused or transaction-aware snapshot mechanisms used?
- If shards have different log positions, what **vector checkpoint/per-shard watermark** is recorded?
- Where does CDC replay start and stop?
- Were any events/transactions committed across a split boundary?

Do not invent a "global timestamp" and assume every engine provides a matching global snapshot.

## 6. Choosing a Reference Source for Comparison

Reconciliation requires an **expected state**. The reference source can be:

- A verified backup snapshot at timestamp T.
- A PITR log/commit sequence up to watermark W.
- An intact source replica or cluster confirmed to be authoritative.
- An immutable business ledger/outbox ordered by commit sequence.
- Independent audit records/receipts.
- A business balance sheet with clear provenance and consistent cut.

Not every source is authoritative:

```text
Redis cache          -> may be stale.
Search index         -> may lag.
Materialized view    -> may lag.
Client timeout log   -> does not prove a write failed to commit.
```

If the reference source itself might be flawed, tighten verification or mark `INCONCLUSIVE` instead of assuming every discrepancy belongs to the target.

## 7. Creating a "Restore Verification Contract"

Before running checks, document:

```yaml
verificationId: "restore-verify-20261114-example"
source:
  backupId: "snapshot-example"
  targetCheckpoint: "checkpoint-or-vector-W"
  coverage: "declared authoritative datasets"
target:
  environment: "isolated-restored-cluster"
  clusterGeneration: "restore-generation-01"
scope:
  datasets:
    - "orders"
    - "payment_ledger"
    - "inventory_ledger"
    - "processed_events"
  tenants: "all approved tenants"
comparison:
  logicalCut: "same committed boundary"
  includeFields: "versioned business canonical schema"
  ttlPolicy: "defined"
  tombstonePolicy: "defined"
  exactCounts: true
  canonicalHash: "SHA-256"
  bucketPartitionerVersion: "v1"
gates:
  unauthorizedAccess: "zero"
  businessInvariantMismatch: "zero for critical invariants"
  missingCommittedRecords: "zero outside approved RPO"
  unexplainedChecksumMismatch: "zero"
```

This is an illustrative manifest, not an official database configuration file. Replace placeholders with actual facts/versions and record who approved the scope.

## 8. "Record Count" Must Have an Explicit Unit

A dataset may contain:

```text
Active orders
Canceled orders
Soft-deleted orders
Tombstones
Expired TTL records
Version/history rows
Outbox events
CDC deduplication markers
```

These metrics are not equivalent:

- Total physical key/value entries.
- Total existing logical documents.
- Total unique business IDs.
- Total active records matching a filter.
- Total committed receipts.
- Total processed events.
- Total indexed entries in a GSI/search index.
- Total rows in a time bucket/partition.

A report stating `count=10,000,000` without specifying collection, filter, timestamp, and counting method is insufficient.

## 9. Count Across Multiple Dimensions, Not Just a Global Count

At minimum for a multi-tenant system:

| Dimension | Example | What It Detects |
| --- | --- | --- |
| Dataset | `orders`, `payments` | Missing table/collection |
| Tenant | T1, T2, T3 | One tenant lost data |
| Shard/partition bucket | B0..B255 | Missing data slice |
| Business state | PENDING, PAID, CANCELED | Incorrect state transitions |
| Time bucket | day/week/month | Missing CDC segment |
| Record type | source, tombstone, ledger | Lifecycle differences |
| Revision/generation | seq ranges | Missed recent updates |
| Data class | active, archived | Retention differences |
| Currency/region when needed | VND, USD | Business reconciliation |

A global count can match when **one bucket is missing 100 records and another bucket has 100 extra**. Multi-dimensional counts localize discrepancies before running deep content diffs.

## 10. Source and Target Counts Must Use the Same Predicate

Bad example:

```text
Source: COUNT active orders where deleted=false.
Target: COUNT all orders, including soft-deleted.
```

Comparing two different numbers yields no diagnostic value.

Better example:

```text
Source and target:
    tenant scope = same verified set.
    status in (PENDING, PAID, CANCELED).
    exclude logical deletes by same revision rule.
    event time <= chosen restoration boundary.
    TTL evaluation time = chosen reference time.
```

Do not mechanically apply `updatedAt <= T` if a record created before T was updated after T: querying current state may fail to reconstruct the earlier version. You need a snapshot/PITR or change history with proper semantics.

## 11. Exact Counts vs. Approximate Counts

There are three categories:

**Exact logical count** — querying/scanning all data within a view having a defined consistency guarantee.

**Metadata count** — a figure maintained by the system; may lag, estimate, or use a different filter.

**Sample estimate** — an estimate drawn from sampling with statistical error.

Never substitute a metadata estimate for an expected exact count when proving zero record loss. Specifically:

```text
estimate ~= 1,000,000
```

does not prove:

```text
exact = 1,000,000
```

For large datasets, metadata can be used for screening, while the final acceptance gate needs a method whose guarantee matches requirements.

## 12. Counting While Writers Are Active Can Be Unreliable

Suppose:

```text
Source count at 10:00:00 -> 100000
Target count at 10:00:05 -> 100020
```

If source or target received 20 inserts in 5 seconds, the difference does not prove a bad restore.

Options:

1. **Quiesce writes** where permitted and measure at the same cut.
2. Use snapshot-consistent reads at the same logical cut when the engine supports them.
3. Use transaction/commit watermarks and filter over history with proper semantics.
4. Compare immutable event ranges/versions by source sequence.
5. If a consistent comparison is impossible, record **inconclusive**.

Choosing the right snapshot cut often matters more than optimizing the `COUNT` query.

## 13. Count Formula for Snapshot + Replay

In a model with **one logical record per business key**, if events are applied with exactly-once net effect:

\[
N_W = N_B + I_{(B,W]} - D_{(B,W]}
\]

Where:

- \(N_B\): number of existing records at snapshot B.
- \(I\): number of keys **newly appearing** after B through watermark W.
- \(D\): number of keys **actually removed** from the existing set.
- Updates that neither create nor delete keys do not change the count.

Example:

```text
Base snapshot:        100,000 orders
New keys inserted:      2,000
Existing keys deleted:    300
Status updates:         5,000
Expected at W:        101,700 orders
```

This is a conceptual example, not a rule directly applicable to raw CDC opcodes:

- Upserting an existing key is not an insert that raises count.
- Deleting a nonexistent key does not decrease count.
- TTL expiry follows its own semantics.
- Redelivered events must not be counted twice.
- Soft deletes do not necessarily remove physical records.
- If one business ID has multiple history rows, adapt the formula to the data model.

## 14. Using a Count Vector Instead of a Single Number

Instead of:

```text
orders count = 101,700
```

you can record:

```json
{
  "dataset": "orders",
  "checkpoint": "W",
  "total": 101700,
  "byStatus": {
    "PENDING": 10000,
    "PAID": 80000,
    "CANCELED": 11700
  },
  "byBucket": {
    "00": 390,
    "01": 408,
    "02": 401
  }
}
```

`byBucket` is only partially shown here, so do not infer the total from three sample buckets. An actual report must include all buckets or account for the remainder.

A count vector gives stronger signals: if the total matches while `PAID` drops and `PENDING` rises, some state transitions may not have replayed.

## 15. `COUNT(*)` Does Not Prove Uniqueness

A system with 100 records having:

```text
99 unique orderIds
1 duplicate orderId
```

still yields `count=100`.

Distinguish:

\[
N_{\mathrm{physical}}\quad\text{and}\quad
N_{\mathrm{uniqueBusinessKeys}}
\]

An invariant:

```text
For every (tenantId, orderId):
    exactly one current authoritative record.
```

If the engine stores multi-version history, identify the "current" record before checking uniqueness. A unique index may protect some keys, but verify that the index exists, is active, and has proper semantics for nullable/partial fields.

## 16. Count Differences Do Not Always Mean Lost Data

Differences can come from:

- Soft delete vs. hard delete.
- TTL expiration.
- Backup taken before/after a batch insert.
- CDC replay not having reached target watermark yet.
- Eventual index/projection lag.
- Incomplete write quiescing.
- Ongoing partition migration.
- Different filter/tenant scope.
- Approximate count APIs.
- Duplicate records or missing keys.
- Partial table/collection restore.
- Schema evolution changing how "active" is interpreted.

Always **classify the root cause** instead of automatically "backfilling" every difference.

## 17. Checksums: Backup File Integrity vs. Logical Data Integrity

There are two very different questions.

**Backup artifact checksum:**

```text
SHA256(backup-file)
```

detects byte alterations during storage, copying, or transfer.

**Logical records checksum:**

```text
SHA256(canonical ordered business records at W)
```

compares expected content and restored content even when internal storage layouts differ.

For example, two MongoDB collections can hold identical documents with different physical layouts/indexes/pages. Hashing raw storage files differs even when logical data matches. Conversely, an intact backup file checksum does not guarantee the backup was captured at the right business point.

## 18. What Can and Cannot a Checksum Detect?

A checksum over a **fully canonicalized and stably ordered set of records** can detect:

- Missing records.
- Extra records.
- Altered values.
- Wrong versions/revisions.
- Wrong soft-delete states.
- Wrong relationship fields included in the canonical schema.
- Wrong ordering or wrong key sets if serialization covers keys and sorting.

However, it **cannot prove on its own**:

- That the expected dataset satisfies business logic.
- That fields excluded from the checksum are valid.
- That snapshot/W was chosen correctly.
- That data satisfies cross-record rules.
- That checksum code is bug-free on both sides.
- That source and target digests were collected independently.
- That nobody tampered with both the data and expected hashes afterward.

**Matching digests are strong evidence for the hashed scope and cut, not blanket certification of every business aspect.**

## 19. Why Must Data Be Canonicalized Before Hashing?

Two JSON documents:

```json
{"orderId":"O1","amountMinor":1000}
```

and:

```json
{"amountMinor":1000,"orderId":"O1"}
```

can be identical in field/value meaning while differing at the raw JSON byte level.

Sources of variation:

- Object property order.
- Whitespace.
- Unicode normalization.
- Number formatting: `1`, `1.0`, `1e0`.
- Timezone/timestamp precision.
- Binary encoding.
- Missing field vs. `null`.
- Array order.
- Numeric overflow/decimal conversion.
- Default fields added after schema migration.
- Internal IDs/version metadata.
- Encryption randomness/nonces.

You need a **versioned canonicalization contract**, not merely `toString()` piped into a hash.

## 20. Canonicalization Contract

A contract might specify:

```yaml
canonicalSchemaVersion: "orders-v3"
identity:
  - tenantId
  - orderId
fields:
  - status
  - totalMinor
  - currency
  - sourceRevision
  - deleted
encoding:
  text: "UTF-8 NFC"
  numbers: "fixed-scale or signed integer canonical encoding"
  timestamps: "UTC epoch with declared precision"
  objects: "field order fixed by schema"
  arrays: "preserve order unless domain defines set"
  missingVsNull: "distinct"
sorting:
  by: ["tenantId", "orderId"]
hashAlgorithm: "SHA-256"
```

All comparing sides must use the **exact same contract/version**. If source hashes under `v2` and target hashes under `v3`, mismatches may merely reflect canonicalization differences rather than bad data.

## 21. Choose Fields by Business Meaning, Do Not Blindly Hash All Metadata

A document:

```json
{
  "_id": "internal-01",
  "tenantId": "T1",
  "orderId": "O1",
  "status": "PAID",
  "totalMinor": 150000,
  "revision": 5,
  "restoredAt": "...",
  "lastIndexedAt": "..."
}
```

If `restoredAt` and `lastIndexedAt` are newly generated restore metadata, including them in the canonical hash triggers mismatches even when business data is sound.

Conversely, dropping `status`, `totalMinor`, or `revision` can mask critical mutations.

Separate into:

- **Logical business hash** for immutable/authoritative business fields.
- **Operational metadata checks** for TTL, timestamps, replication cursors, or index states.
- **Schema/index checks** for DDL/constraints.

Do not exclude `_id` if it serves as business identity or a critical reference; know the actual role of each field.

## 22. Missing, `null`, and Default Are Not Always Equivalent

For example:

```json
{"orderId":"O1"}
```

and:

```json
{"orderId":"O1","discountMinor":null}
```

and:

```json
{"orderId":"O1","discountMinor":0}
```

can carry distinct semantics:

- Missing: new schema not yet applied.
- `null`: unknown/not applicable.
- `0`: explicitly zero.

If `canonical()` blindly converts all three to `0`, the checksum may miss schema bugs.

Only normalize cases **explicitly defined as equivalent by the business contract**; otherwise encode presence/type/value distinctly.

## 23. Ordered Arrays vs. Unordered Sets

For example:

```json
{"orderId":"O1","items":[{"sku":"A"},{"sku":"B"}]}
```

versus:

```json
{"orderId":"O1","items":[{"sku":"B"},{"sku":"A"}]}
```

If `items` reflects display or fulfillment order, they are different.

If the domain defines an unordered set of permission IDs, sorting before hashing is appropriate.

Do not blindly sort every array, as doing so can hide ordering bugs. For multisets, preserve multiplicity rather than collapsing into a set and losing duplicates.

## 24. Money and Decimals: Never Use `double` for Exact Comparison

An invoice:

```text
totalMinor = 100050 VND minor units, as a signed integer
```

or:

```text
amount = decimal with fixed scale
```

should use an explicit numeric representation.

Avoid:

```java
double amount = ...;
```

converted to string for monetary comparison, because floating-point representation and rounding can cause false mismatches or mask errors.

Choose:

- Integer minor units per currency contract.
- `BigDecimal` with consistent precision/scale.
- Currency code paired with amount.
- Explicit tax/rounding rules and schema version.
- Never sum amounts across different currencies.

Hashes should include **type and scale when meaningful**, or normalize strictly per an approved contract.

## 25. Time and Precision

Two values:

```text
2026-11-14T08:00:00.123Z
2026-11-14T15:00:00.123+07:00
```

may represent the same instant.

If the domain only cares about the instant, canonicalize to UTC epoch at a declared precision. However:

- Preserve local timezone if it is a business attribute.
- Do not silently truncate nanoseconds to milliseconds when high precision matters.
- Distinguish event `createdAt` from ingestion `recordedAt`.
- Never substitute wall-clock order for commit sequence.
- Pick consistent precision across drivers/engines.

Restores can change date serializer types; verification must compare logical meaning rather than raw date strings alone.

## 26. Unicode and Identity Keys

Some Unicode strings have multiple byte encodings. If the contract permits equivalence, Unicode NFC can be used. However:

- Do not automatically lowercase names/keys when identities are case-sensitive.
- Do not trim whitespace when fields may legitimately contain spaces.
- Do not normalize emails/usernames using invalid assumptions.
- Composite keys require unambiguous encoding.
- Unicode normalization version/algorithm must stay consistent.
- Test IDs containing Vietnamese diacritics, special characters, and multi-byte characters.

When comparing old and new data, **canonicalization must never invent a different identity policy**.

## 27. Canonicalizing Composite Keys to Prevent Collisions

Concatenation like:

```text
tenantId + ":" + orderId
```

can collide when values contain `:`:

```text
("A:B", "C")  -> A:B:C
("A", "B:C")  -> A:B:C
```

Use **length-prefixed encoding**:

```text
length(tenant bytes) | tenant bytes
length(order bytes)  | order bytes
```

or a canonical serialization with explicit type/length framing.

Compute partition buckets from a stable **logical key**, not physical shard IDs, if you need comparisons to survive resharding.

## 28. Record Ordering Must Be Deterministic

Hashing:

```text
SHA256(recordA || recordB)
```

differs from:

```text
SHA256(recordB || recordA)
```

even for the exact same set of records.

Therefore:

1. Select the identity key.
2. Canonicalize the key.
3. Perform a stable sort by canonical encoded key.
4. Serialize each record with length prefixing.
5. Feed bytes into the digest in order.
6. Record the number of hashed records.
7. Record the canonical schema and hash algorithm versions.

For very large datasets, use external sorted merges or bucket partitioning. Never load an entire database into the JVM heap just to sort it.

## 29. Simple XOR/Sum Checksums Can Hide Errors

A weak design:

```text
checksum = SUM(amountMinor)
```

If one record increases by 100 and another decreases by 100, the sum still matches.

Nor should you merely XOR per-record hashes:

```text
XOR(h(A), h(A)) = 0
```

Two duplicate entries cancel out under certain combinations.

Prefer cryptographic digests over a **canonically ordered, unambiguously framed record sequence**, or a Merkle tree built by verified rules. Even then, cryptographic hashes do not replace uniqueness counts and business invariants.

## 30. SHA-256 and Checksum Limitations

With modern cryptographic hashes like SHA-256, accidental collisions between distinct inputs are vanishingly improbable in normal integrity checks. Still:

- It is not an absolute mathematical proof that two datasets are logically right.
- Hashing an untrusted source merely faithfully reflects a flawed source.
- If an attacker can alter both data and manifest, raw hashes alone do not prove authenticity.
- If hashed inputs contain low-entropy PII, digests are not fully anonymous.
- Apply access controls, provenance tracking, and signatures/HMAC as dictated by the threat model.

A signed manifest verified in a trusted environment improves **provenance assurance**, unlike raw file byte checksums alone.

## 31. Sensitive Data and HMAC

Plain hashes of emails, phone numbers, or small-domain statuses are vulnerable to dictionary attacks:

```text
SHA256("PAID")
```

does not hide the meaning `PAID`.

When reconciling sensitive data without exporting raw values:

- **HMAC-SHA-256 with a protected key** can be used, only when authorized verification parties share the key and schema.
- Never log the HMAC key or raw canonical payload.
- Separate read permissions for source, target, and verification evidence.
- Do not publish per-user digests on public dashboards.
- Maintain a key-rotation plan; HMACs under different keys cannot be compared directly.
- Never assume HMAC replaces encryption at rest or in transit.

Integrity hashing/HMAC must align with real **privacy classification and access models**.

## 32. Bucket Hashing for Fault Isolation

With hundreds of millions of records, a single collection-wide digest only tells you:

```text
source hash != target hash
```

without showing where the mismatch sits.

Partition by a hash of logical identity:

```text
bucket = first 8 bits of SHA256(canonical(tenantId, orderId))
```

creating 256 buckets B00..BFF.

For each bucket, record:

```text
count
unique-key-count
business-status-counts
canonical-record-digest
min/max revision if useful
```

Compare source and restored target:

```text
B00 MATCH
B01 MATCH
B02 MISMATCH
...
```

Only B02 needs a deep key-by-key diff.

**Bucket assignment must use the same schema/key hash algorithm**, independent of physical shards/partitions so it remains unchanged across rebalances.

## 33. Merkle Trees: From Bucket Down to Record

A **Merkle tree** aggregates digests upward by branch:

```text
               Root digest
               /         \
           Hash L        Hash R
           /    \        /     \
         B00    B01    B02     B03
```

If the root differs:

1. Compare branch digests.
2. Descend into mismatching branches.
3. Narrow down to small buckets.
4. Compare records key by key.

Benefit: minimizes comparison scope when most data matches.

Requirements:

- Stable tree structure and key-range boundaries.
- Leaf hashes use canonical content and ordering.
- Counts or leaf multiplicities included to catch duplicates.
- Each side captured at the same logical cut.
- Both trees generated from the same data/schema version.

Do not hash by changed physical partition placement and mistake placement drift for data loss.

## 34. Hashing by Physical Shard Can Cause False Alarms

Before restore:

```text
Shard A: keys K1..K100
Shard B: keys K101..K200
```

After resharding:

```text
Shard A: keys K1..K70 + K150..K200
Shard B: keys K71..K149
```

Per-shard hashes naturally change, even though the logical dataset is identical.

Therefore distinguish two checks:

- **Logical hash** by stable business key/partition function → verifies content.
- **Physical topology check** by current shard/range placement → verifies routing/replication health, without demanding per-shard hashes stay constant.

Separating these prevents "fixing data" merely because the cluster rebalanced.

## 35. Checksums Over Time and Immutable Snapshots

A manifest per checkpoint:

```text
Snapshot S0:
    data cut = W0
    hash schema v3
    bucket root hashes ...

Snapshot S1:
    data cut = W1
    hash schema v3
    bucket root hashes ...
```

Do not compare:

```text
hash(S0) == hash(S1)
```

if valid writes happened in between.

You can:

- Reconstruct expected state at W1 from S0 + committed delta log.
- Compare S1 against expected W1.
- Ensure state is not mutating while being hashed.
- Store manifests immutably per policy.
- Attach source backup ID, object version, and signer.

A multi-hour reconciliation may require snapshot isolation or reads from a frozen restored clone.

## 36. Replay Boundaries: Event Time Differs from Commit Order

A CDC event may contain:

```text
eventTime = business occurrence timestamp.
ingestTime = consumer receipt timestamp.
sourcePosition = log/transaction order.
```

Do not filter by `eventTime <= W` if timestamps do not reflect the commit cut.

Different engines expose:

- Transaction commit sequences.
- Oplog positions/resume tokens.
- Partition offsets.
- LSN/sequence numbers.
- Snapshot watermarks.
- Multiple per-shard cursors.

A cut W is often a **vector of positions** rather than a single scalar. Ensure multi-partition transactions are not split across the boundary.

## 37. Deduplication During Replay and Count Reconciliation

CDC commonly uses at-least-once delivery:

```text
Event E applied.
Consumer crashes before ACK.
Event E delivered again.
```

Deliveries increase, while business effect is applied only once if the consumer is idempotent.

Track separately:

```text
source_distinct_events
deliveries
already_processed_events
newly_applied_events
target_business_effects
```

Do not equate "number of consumed events" with "number of added records":

- One record can receive many updates.
- An event can be a delete.
- An event can be a snapshot/backfill record.
- Redeliveries produce no new effects.
- One transaction can emit multiple records.
- An insert can be validly undone later in its lifecycle.

## 38. Deletes, Tombstones, and Preventing Data Resurrection

Example:

```text
Revision 5: order exists.
Revision 6: order deleted.
Restore snapshot at revision 5.
Replay event revision 6.
```

Expected state at W≥6 is **no active record**, or a tombstone depending on data model.

If a consumer only upserts new events and ignores deletes:

```text
record deleted in source
record still visible in projection
```

If a late rev5 event runs after rev6:

```text
record resurrected
```

Verify:

- Delete events fall inside the replay range.
- Tombstones/generations/revisions are retained long enough.
- Projections/caches propagate deletes.
- Older versions never overwrite newer versions.
- TTL/soft-delete semantics match contract.
- Snapshot-to-stream handoff neither drops nor duplicates deletes.

Count reconciliation must distinguish **physical tombstones**, **logical live records**, and **business deleted states**.

## 39. TTL Makes "Exactly Equal" Conditional

A record has:

```text
expiresAt = 2026-11-14T10:00:00Z
```

If source is counted at 09:59 and target at 10:01, a count difference can be legitimate.

Lock down one contract:

1. Compare **stored TTL metadata + absolute `expiresAt`** at the same snapshot cut.
2. Compare **visible records at the same reference time** if the engine supports it.
3. Compare **expected retention state** with explicit expiry exceptions documented.
4. Separate expired records from exact live-count assertions.

Never arbitrarily extend TTLs during restore, as that can violate deletion policies. Conversely, do not classify valid TTL/tombstone cleanup as data loss once confirmed by business policy.

## 40. Backup/Restore Can Alter TTL Metadata

Depending on technology and backup method:

- TTL may be stored as an absolute `expiresAt`.
- Remaining TTL may be recalculated.
- TTL metadata may live in schema/index settings.
- Old snapshots may retain expired records not yet compacted.
- Restore may trigger cleanup as soon as processes start.

Test explicitly:

```text
Record expires soon.
Backup before expiration.
Restore after expiration.
Check visibility and retention contract.
```

Never assume every engine preserves "remaining TTL seconds" across restore. Business retention deadlines matter more than second-by-second physical counts.

## 41. Distinguishing Logical Delete from Legal Retention

Data marked:

```text
deleted=true
deletedAt=...
retentionHold=true
```

may need to remain in ledgers/audits for legal compliance even while hidden from APIs.

Verify separately:

- Active views exclude the record.
- Archived/held evidence remains intact per policy.
- Unauthorized roles cannot query held records.
- Privacy-erased data is never restored into public read models.
- Post-restore retention/erasure pipelines still run.

Restore must never turn an old backup into a backdoor returning legitimately deleted data to production.

## 42. Losing One Partition Can Hide Inside a Small Global Count Variance

Suppose 1,000 partitions exist:

```text
999 partitions restore correctly.
1 partition is missing, holding 0.01% of data.
```

Global count differs slightly and might pass under a 0.1% threshold even if that missing partition held critical orders.

Do not apply arbitrary global count tolerances to business-critical records. Instead:

- Exact counts per stable bucket/tenant.
- Check all backup parts/segments against the manifest.
- Targeted probes for high-risk keys.
- Full logical diff when zero-loss is required.
- Independent business reconciliation.
- Dedicated gates for strict-accuracy datasets.

**One lost committed payment record cannot be "offset" by 100,000 valid catalog records.**

## 43. When Is Sampling Useful?

Sampling is suitable for:

- Quickly spotting major failures in canary restores.
- Estimating error rates before running full comparisons.
- Testing encoder/schema edge cases.
- Inspecting high-risk tenants.
- Validating the diff pipeline itself.

However, sampling **does not prove two full datasets are identical**.

If 100 out of 1,000,000 records are wrong and you draw 1,000 independent random samples with replacement, the probability of catching at least one bad record is approximately:

\[
1-\left(1-\frac{100}{1\,000\,000}\right)^{1000}
\approx 9.5\%
\]

That means you could **miss roughly 90.5%** under these assumptions. (Without replacement, the exact hypergeometric formula differs slightly.)

For financial data, use **full verification/ledger reconciliation** instead of concluding "no bugs found in sample."

## 44. Planning Verification Depth by Data Tier and Risk

| Data Type | Recommended Verification Level | Reason |
| --- | --- | --- |
| Payment ledger/receipts | Full committed range + invariant checks | Even one wrong operation has severe impact |
| Inventory reservations | All active IDs and ledger arithmetic | Prevent overselling/double holds |
| Authoritative orders | Full keys/revisions/hashes at cut | Product correctness |
| User authorization records | Exact identities/roles/scopes | Data/permission leaks |
| CDN cache | Rebuild + freshness behavior | Usually non-authoritative |
| Search projection | Rebuild/catch-up + reconciliation | Eventual read model |
| Analytics aggregates | Recompute and compare by partition | Can often tolerate longer recovery |
| Audit/retention logs | Completeness by sequence and policy | Compliance/forensics |

These are **scope suggestions**, not universal mandates. RPO requirements, data classification, and recoverability determine actual gates.

## 45. What Are Business Invariants?

A **business invariant** is a relationship that must hold across all valid states or at defined verification checkpoints.

Examples:

```text
A captured payment must have a unique provider capture ID.
Refunded amount cannot exceed captured amount in the chosen ledger model.
One (tenantId, orderId) identifies one current authoritative order.
An inventory reservation cannot be applied twice for one operation ID.
A deleted object cannot reappear after older replay.
```

Invariants can span:

- Within a single record.
- Across multiple records.
- Across multiple collections/tables.
- Between the database and external systems.
- Along a state machine.
- Across a time window and snapshot boundary.

**Per-record hashes do not prove cross-record invariants.**

## 46. Business-Key Uniqueness Invariants

An order example:

\[
\forall (tenantId,orderId):
\#\{currentOrder\}=1
\]

Reconcile:

- Are there duplicate current records?
- Are there records with the same `orderId` under the wrong tenant?
- Are there ghost records left from an old restore?
- Are there contradictions between source and read models?
- Are unique indexes/conditional writes properly scoped?
- Must historical versions be filtered before checking uniqueness?

If the database maintains multi-version history, do not count all versions and call them duplicates; isolate the current record using the revision/generation rule.

## 47. State-Machine Invariants

Example simplified order state machine:

```mermaid
flowchart LR
    A[CREATED] --> B[CONFIRMED]
    B --> C[PAID]
    C --> D[FULFILLED]
    A --> E[CANCELED]
    B --> E
```

A post-restore record showing:

```text
state=FULFILLED
paymentCaptureReceipt missing
```

may violate policy if workflow requires capture before fulfillment.

Reconcile:

- Authoritative business events/receipts.
- Allowed state transitions.
- Last applied revision/sequence.
- Causal dependencies.
- Duplicated or omitted transitions.
- Compensation events.
- Explicitly modeled exceptions (COD, partial shipments, chargebacks).

Do not apply this simplified state machine blindly to every commerce platform; real rules must be **approved by the business owner**.

## 48. Monetary Invariants: Use the Ledger, Not Only the Orders Table Total

A simple per-currency payment model:

```text
Authorized amount = 100000 minor units.
Unique captures sum = 60000.
Unique refunds sum = 10000.
Net captured = 50000.
```

Sample invariants if the product forbids over-capture:

\[
0 \le \sum \mathrm{uniqueCaptured} \le \mathrm{authorized}
\]

\[
0 \le \sum \mathrm{uniqueRefunded} \le \sum \mathrm{uniqueCaptured}
\]

\[
\mathrm{netCaptured}
= \sum \mathrm{uniqueCaptured}
- \sum \mathrm{uniqueRefunded}
\]

Requirements:

- Stable provider event/operation IDs.
- Idempotency for captures and refunds.
- Accurate currency and scale.
- Reconciliation with the payment provider where available.
- Clear distinction among authorization, capture, refund, and chargeback.
- Never assume every domain flow has exactly one capture and one refund.

**Comparing daily total revenue is insufficient:** a duplicate `+100` and missing `-100` cancel out. Verify both unique IDs and per-order aggregates.

## 49. Inventory Invariants: A Simple Ledger Model

Suppose the model defines:

```text
Initial stock:           100
Restock:                 +20
Fulfilled sales:         -30
Active reservations:     -10
Available:                80
```

Then:

\[
Available =
Initial + Restocked - Fulfilled - ActiveReservations
\]

with signed business adjustments handled consistently.

Post-restore checks:

- Each reservation `operationId` contributes at most once.
- Canceled/expired reservations are no longer active.
- Sale fulfillment is never applied twice.
- `available >= 0` if overselling is disallowed.
- Ledger sum matches the materialized counter.
- Warehouses/SKUs/tenants are never mixed.
- If physical stock counts diverge from the ledger, an explicit adjustment workflow exists.

If your company models `onHand` inclusive of reservations or permits backorders, adjust the formula accordingly. **Never treat one illustrative formula as universal truth for every inventory model.**

## 50. Referential Integrity in NoSQL

Many NoSQL engines do not enforce foreign keys automatically across relationships.

Examples:

```text
orders.customerId -> customers
payments.orderId -> orders
order_items.productId -> products
```

Check:

- Do foreign references have targets at the same logical cut?
- Are any targets legitimately soft-deleted?
- How does the contract treat orphan records?
- Can an in-flight pending event be temporarily valid?
- Are cross-tenant references forbidden?
- Do denormalized models carry valid snapshot copies?

If a reference is designed to be eventual, do not compare it across mismatched watermarks. Wait for catch-up or verify the authority first.

## 51. Idempotency Invariants and Processed-Event Ledgers

During replay, an event E may arrive twice.

A design uses a marker:

```text
processed_events:
    consumerId + eventId -> APPLIED
```

and an effect:

```text
order_summary incremented
```

If marker and effect do not share an atomic boundary, you can encounter:

- Effect committed, marker uncommitted → replay applies it twice.
- Marker committed, effect uncommitted → event is skipped.
- Partial transaction across stores → requires a saga/compensation.

Post-restore checks:

- Unique `(consumerId,eventId)` receipts.
- Marker and actual effect correspond properly.
- Projection holds expected version/source sequence.
- No event marked `APPLIED` lacks its business effect.
- No duplicate business contributions exist.
- Ledger retention outlasts the replay window.

**Equating processed-marker count with delivered message count does not prove exactly-once business effects.**

## 52. Checking Log Sequences for Gaps

For an immutable stream/range:

```text
expected sequence: 1001,1002,1003,1004,1005
restored range:    1001,1002,1004,1005
```

Record count drops by one, though extra records elsewhere could keep total count unchanged.

Checks:

- Min/max committed sequence.
- Gaps in ranges defined to be contiguous.
- Distinct event IDs and versions.
- Per-partition offsets/checkpoints.
- Duplicates/redeliveries and applied effects.
- Transaction boundaries.
- Tombstone events.
- Source-to-target applied watermarks.

Do not assume Kafka offsets or database log positions are contiguous per business entity; define "gap" strictly per source semantics.

## 53. Source-to-Read-Model Reconciliation Often Needs Two Phases

A restored architecture:

```text
Authoritative orders -> outbox/CDC -> orders_by_customer view
```

Phase A:

```text
Verify source authority at W.
```

Phase B:

```text
Replay through W.
Verify read model at source revision W.
```

If the consumer is still catching up:

```text
source W=5000
projection W=4800
```

content hashes will legitimately differ during recovery. Do not flag `FAIL_DATA_LOSS` solely from eventual lag—nor mark the projection `PASS`.

Report:

```text
SOURCE=PASS
PROJECTION=RECOVERING
OVERALL=INCONCLUSIVE until freshness gate.
```

## 54. Cache Reconciliation After Restore

Caches are usually non-authoritative. Strategies include:

- Creating a new namespace/generation for cache keys.
- Invalidating by source revision/epoch.
- Controlled warming of hot keys.
- Keeping stale caches out of strong-read paths.
- Rate-limiting/concurrency-limiting fallback reads to source.
- Monitoring cache hit/miss rates and DB query load.
- Verifying read-your-writes and tenant scoping.

A Redis cache whose content hash differs from the authority **does not automatically** mean source restore failed; however, user-facing APIs can still serve wrong data if the cache is not refreshed. Therefore add a separate gate for **API-visible data**.

## 55. End-to-End Walkthrough Scenario

Suppose an order system has:

```text
Snapshot S at 09:00:
    live orders = 100000
    source ledger checkpoint = W0

PITR/replay target at 09:37:
    new live IDs = +2000
    hard/logical deletes = -300
    in-place updates = 5000
```

Expected logical live count:

\[
100000+2000-300=101700
\]

The restored target reports:

```text
live orders count = 101700
```

Yet per-bucket checking shows:

```text
B20 source digest != target digest.
```

A diff reveals:

```text
O-101 missing, O-555 unexpectedly extra,
O-777 amountMinor modified.
```

Missing and extra records canceled out in the global count. Furthermore, the payment ledger has a duplicate capture and the inventory projection has not caught up. **The conclusion must be FAIL or INCONCLUSIVE based on evidence**, never PASS simply because `101700 = 101700`.

## 56. Reconciliation Outcome Matrix

| Counts | Content Digest | Business Invariants | Conclusion |
| --- | --- | --- | --- |
| Match | Match | Match | Candidate PASS if cut/coverage/evidence valid |
| Match | Differ | Unknown | FAIL or investigate; count alone is insufficient |
| Differ | Differ | Unknown | FAIL or wrong cut/verification method |
| Match | Match | Violated | Business FAIL |
| Match | Match | Not run | INCONCLUSIVE |
| Cannot read consistently | Unavailable | Not run | INCONCLUSIVE |
| Differ due to valid TTL | Differ | Match per retention contract | Evaluate scope/time and expected exceptions |
| Read model lagging | Mismatch on view | Source matches | RECOVERING, not system-wide PASS |

**`PASS` does not mean zero future bugs; it states that defined checks passed across the stated scope, cut, and evidence sources.**

## 57. Separating Report Statuses

A standard taxonomy:

```text
PASS:
    All required checks passed at declared logical cut and scope.

FAIL:
    Confirmed violation, missing committed record or mismatch
    not covered by approved exception.

INCONCLUSIVE:
    Inadequate evidence, ambiguous snapshot boundary,
    incomplete scan or unavailable authoritative reference.

RECOVERING:
    Source may pass but dependent projections/replicas still catching up.

NOT_APPLICABLE:
    A check truly does not apply, with documented reason.
```

Never soften `INCONCLUSIVE` to `PASS_WITH_WARNING` when business invariants remain unchecked or the expected reference is untrustworthy.

## 58. Java 17: Canonical Checksum and Key-by-Key Diff Demo

The following program **compiles standalone on Java 17**. It represents records extracted from source and target at **the same logical cut**. Each record holds tenant, ID, status, minor-unit amount, revision, and a logical-delete flag.

The demo performs:

- Unicode NFC normalization.
- Length-prefixed UTF-8 string encoding.
- Fixed byte encoding for `long`/`boolean`.
- Sorting by composite business key.
- Duplicate identity detection per dataset.
- SHA-256 computation over **ordered canonical records**.
- Matching missing/extra/modified keys.
- Demonstration of two datasets having **the same count yet different data**.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public final class RestoreVerificationDemo {

    record Key(String tenantId, String orderId)
            implements Comparable<Key> {

        @Override
        public int compareTo(Key other) {
            int t = tenantId.compareTo(other.tenantId);
            return t != 0 ? t : orderId.compareTo(other.orderId);
        }
    }

    record OrderDoc(
            String tenantId,
            String orderId,
            String status,
            long amountMinor,
            long revision,
            boolean deleted) {
    }

    static String normalize(String text) {
        if (text == null) {
            throw new IllegalArgumentException(
                "Unexpected null field");
        }
        return Normalizer.normalize(
            text, Normalizer.Form.NFC);
    }

    static Key keyOf(OrderDoc doc) {
        return new Key(
            normalize(doc.tenantId()),
            normalize(doc.orderId()));
    }

    static void writeString(
            DataOutputStream out, String text)
            throws IOException {

        byte[] bytes = normalize(text)
            .getBytes(StandardCharsets.UTF_8);

        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static byte[] canonical(OrderDoc doc) {
        try {
            ByteArrayOutputStream bytes =
                new ByteArrayOutputStream();
            DataOutputStream out =
                new DataOutputStream(bytes);

            // Version prevents silent changes in canonical schema.
            out.writeInt(1);
            writeString(out, doc.tenantId());
            writeString(out, doc.orderId());
            writeString(out, doc.status());
            out.writeLong(doc.amountMinor());
            out.writeLong(doc.revision());
            out.writeBoolean(doc.deleted());
            out.flush();

            return bytes.toByteArray();
        } catch (IOException impossibleForMemoryBuffer) {
            throw new IllegalStateException(
                impossibleForMemoryBuffer);
        }
    }

    static NavigableMap<Key, OrderDoc> index(
            List<OrderDoc> records) {

        NavigableMap<Key, OrderDoc> result =
            new TreeMap<>();

        for (OrderDoc doc : records) {
            Key key = keyOf(doc);

            if (result.putIfAbsent(key, doc) != null) {
                throw new IllegalStateException(
                    "Duplicate current business key");
            }
        }
        return result;
    }

    static String sha256(NavigableMap<Key, OrderDoc> rows)
            throws NoSuchAlgorithmException {

        MessageDigest digest =
            MessageDigest.getInstance("SHA-256");

        for (Map.Entry<Key, OrderDoc> item
                : rows.entrySet()) {

            byte[] encoded = canonical(item.getValue());

            digest.update(ByteBuffer.allocate(4)
                .putInt(encoded.length).array());
            digest.update(encoded);
        }

        return java.util.HexFormat.of()
            .formatHex(digest.digest());
    }

    static void compare(
            NavigableMap<Key, OrderDoc> expected,
            NavigableMap<Key, OrderDoc> restored) {

        Set<Key> all = new TreeSet<>();
        all.addAll(expected.keySet());
        all.addAll(restored.keySet());

        for (Key key : all) {
            OrderDoc before = expected.get(key);
            OrderDoc after = restored.get(key);

            if (before == null) {
                System.out.println("EXTRA " + key);
            } else if (after == null) {
                System.out.println("MISSING " + key);
            } else if (!Arrays.equals(
                    canonical(before), canonical(after))) {
                System.out.println("CHANGED " + key);
            }
        }
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {

        NavigableMap<Key, OrderDoc> source = index(
            List.of(
                new OrderDoc(
                    "T1", "O-101", "PAID", 5000, 3, false),
                new OrderDoc(
                    "T1", "O-102", "CANCELED", 3000, 4, false),
                new OrderDoc(
                    "T2", "O-103", "PAID", 7000, 1, false)
            )
        );

        NavigableMap<Key, OrderDoc> restored = index(
            List.of(
                new OrderDoc(
                    "T1", "O-101", "PAID", 5001, 3, false),
                new OrderDoc(
                    "T1", "O-999", "CANCELED", 3000, 4, false),
                new OrderDoc(
                    "T2", "O-103", "PAID", 7000, 1, false)
            )
        );

        System.out.println("Expected count=" + source.size());
        System.out.println("Restored count=" + restored.size());
        System.out.println("Source SHA-256=" + sha256(source));
        System.out.println("Target SHA-256=" + sha256(restored));
        compare(source, restored);
    }
}
```

Meaningful output:

```text
Expected count=3
Restored count=3
Source SHA-256=<digest A>
Target SHA-256=<digest B>
CHANGED Key[tenantId=T1, orderId=O-101]
MISSING Key[tenantId=T1, orderId=O-102]
EXTRA Key[tenantId=T1, orderId=O-999]
```

**Demo limitations:**

- Entire datasets are held in memory, unsuitable for billions of records.
- NFC normalization is only valid if permitted by the business identity policy.
- `status` is treated as an exact string; production schemas need enum/unknown-value policies.
- `null`s, arrays, maps, decimals, and timestamps are not modeled.
- Composite key sorting uses the `Key` record avoiding delimiter ambiguity; Java string sort order must stay fixed across implementations.
- `revision` and `deleted` are present, but not TTL or commit watermarks.
- This hash does not authenticate backup/manifest provenance.
- It does not prove transactional consistency or cross-collection invariants.
- Console prints illustrative business IDs, whereas production reports must be redacted or access-controlled.
- Production verification must run on a **consistent snapshot/cut with streaming**, separating canonicalization and schema versions.

## 59. Streaming Diff Model for Large Datasets

Avoid:

```text
SELECT all records into JVM heap.
Sort all in memory.
Hash and compare.
```

For large datasets:

```text
Source snapshot at W
    -> external sort or deterministic key range iterator
    -> canonical encode -> hash per bucket
                            |
Target restored at W        |
    -> external sort ... -> compare
```

If the engine supports ordered iteration by key, use a **merge join** across two sorted streams:

```text
while source != EOF or target != EOF:
    if source.key < target.key:
        emit MISSING
        advance source
    else if source.key > target.key:
        emit EXTRA
        advance target
    else:
        if canonical(source) != canonical(target):
            emit CHANGED
        advance both
```

Memory stays close to record/page size; costs I/O and wall time. Bound concurrency, read capacity, temp disk usage, and data egress.

## 60. Bucket-Based Verification Pseudocode

```text
for each stable logical bucket B:
    source = read_consistent_source_bucket(B, W)
    target = read_consistent_target_bucket(B, W)

    sourceCount = count_current_records(source)
    targetCount = count_current_records(target)

    sourceDigest = SHA256(orderedCanonical(source))
    targetDigest = SHA256(orderedCanonical(target))

    save_evidence(
        B, W,
        sourceCount, targetCount,
        sourceDigest, targetDigest
    )

    if sourceCount != targetCount or sourceDigest != targetDigest:
        run_sorted_key_diff(B)
        classify_missing_extra_modified_duplicates()
```

In practice you do not read an entire bucket into a list; `read_consistent_*` is an abstraction **that must genuinely guarantee cut W** or read from frozen clones. If an engine lacks consistent cross-shard snapshots, naming a function this way does not solve the problem.

## 61. Verification Can Consume Heavy Resources

A full scan can:

- Spike IOPS/RCU and contend with API traffic.
- Cause cache churn and evict hot pages.
- Drive cross-region network egress.
- Incur cloud costs.
- Create backpressure on backups/CDC.
- Increase query p99 latency.
- Touch sensitive data outside intended scope.
- Run for hours and encounter TTL/time drift.

Controls:

- Run against an isolated restored cluster whenever possible.
- Budget read concurrency and rate limits.
- Prefer per-partition scans with resume checkpoints.
- Log progress, coverage, errors, and skipped pages.
- Project only fields required for the canonical hash.
- Use read-only roles without arbitrary PII export.
- Set timeouts and stop conditions.
- Persist evidence hashes/aggregates instead of raw dumps where feasible.

**Verification must never become a second performance or security incident.**

## 62. Checkpointing the Verification Job Itself

A verifier running for 6 hours can crash.

Checkpoint:

```text
verification run ID
logical snapshot/cut W
canonicalization version
bucket / key range position
last completed page
count so far
digest state or finalized bucket hashes
error count
version of verifier
```

Notes:

- `MessageDigest` internal state is not always portably serializable; use independent chunk/bucket digests instead.
- When resuming mid-range, never skip the boundary key or double-hash it.
- Completing a bucket must write a durable evidence receipt.
- Never advance progress markers before persisting evidence results.
- If the source snapshot expired or mutated, never resume as if cut W stayed valid.
- Restarting a single bucket cleanly may simplify correctness proofs.

## 63. Catching Verifier Runs with Incomplete Coverage

A report stating:

```text
Processed buckets: 250/256.
Matching processed buckets: 250.
```

does not mean overall `PASS`.

Report instead:

```text
TOTAL_BUCKETS=256
VERIFIED_BUCKETS=250
SKIPPED_BUCKETS=6
ERROR_BUCKETS=0
COVERAGE=97.66%
OVERALL=INCONCLUSIVE
```

If policy excludes six buckets, document exclusions explicitly; never hide them from the denominator while claiming full coverage.

For critical datasets, **coverage is a dedicated acceptance gate**, not a decorative metric.

## 64. MongoDB: Counts and Snapshot Consistency

MongoDB provides operations such as:

```javascript
db.orders.countDocuments(
  { deleted: { $ne: true } }
);
```

And grouped counts in authorized environments:

```javascript
db.orders.aggregate([
  { $match: { deleted: { $ne: true } } },
  { $group: { _id: "$status", count: { $sum: 1 } } }
]);
```

Important:

- `countDocuments` has different semantics from estimated/metadata counts.
- When writers are active, consecutive count commands may not observe the same snapshot.
- In sharded deployments, understand query routing, read concern, sessions, and snapshot transaction support in your exact version.
- Count/aggregate queries can be heavy on CPU/I/O at scale.
- Indexes, partial indexes, and TTL can alter live document visibility vs. expectations.
- `estimatedDocumentCount` and metadata estimates do not replace exact reconciliation.

During acceptance testing, use a **quiesced restored cluster** to eliminate drift, or vendor-supported snapshot/transaction mechanisms when consistent reads are needed.

## 65. MongoDB: `_id`, Indexes, and Restored Duplicates

MongoDB enforces a unique `_id` per collection, yet business uniqueness may be:

```text
(tenantId, externalOrderId)
```

After restore, verify:

- Collection/index definitions and unique constraints.
- That each business key has the right number of current documents.
- Partial/sparse unique index semantics around null/missing fields.
- Shard key and unique constraint rules in sharded topologies.
- TTL indexes and deletes.
- Revisions of committed records.
- Query plans via explain if the verifier unexpectedly hits expensive full scans.
- Outbox/change streams reconciliation where used.

Never assume business uniqueness solely because `_id` values do not collide.

## 66. MongoDB: Change Streams and Resume

For snapshot + change streams:

```text
Snapshot at supported cut S.
Resume token/position captured.
Replay change stream to W.
```

Check:

- Snapshot-to-stream handoff drops zero events.
- Multi-document transactions apply per contract.
- Stable event/operation IDs support deduplication.
- Delete events and tombstones.
- Resume token remains valid within source log retention.
- Old events never overwrite newer target revisions.
- Rollback/failover behavior is handled cleanly.
- Projection lag returns within threshold.

If oplog/change-stream history lacks the required segment, do not blindly `resume from latest` and claim completeness; switch to a rebuild/restore strategy.

## 67. DynamoDB: `DescribeTable.ItemCount` Is Insufficient

In DynamoDB, metadata such as table/index item counts may be **approximate or updated periodically**, rather than an exact real-time count.

Detailed verification may require:

- `Query` across known partition keys.
- Paginated `Scan` across the table in a controlled environment.
- `Count` and `ScannedCount` per page/operation.
- `ReturnConsumedCapacity` to track read cost.
- Checking GSIs separately (due to async propagation/consistency).
- Using `ConsistentRead` where supported and required.

**Even a strongly consistent Scan does not form a transactionally consistent full-table snapshot under concurrent writes.** You need a frozen/restored dataset or verified consistent-cut mechanism.

## 68. DynamoDB: Distinguishing `Count` vs. `ScannedCount`

Example:

```text
Scan with FilterExpression status=PAID.

Page:
    ScannedCount = 5000
    Count        = 200
```

`ScannedCount` reflects items evaluated before the filter; `Count` is the number matching after filtering. Continue paginating whenever `LastEvaluatedKey` is returned.

Never report `Count=200` as the **total** PAID order count after reading only one page.

A `ProjectionExpression` does not turn a Scan into an index query; evaluate read capacity consumption against full scanned items and service semantics.

## 69. DynamoDB: PITR and Streams

When using DynamoDB PITR, verify:

- Is the target restore timestamp supported by the service window?
- Does restore create a new table resource/ARN?
- Which IAM, table, and index settings must be restored or reapplied?
- Are Streams, TTL, GSIs, and integrations in the expected state?
- How are Global Tables/replication handled?
- Must consumer checkpoints be rebuilt?
- Do SDK routes point to the right target?
- Where do authoritative data and projection replay boundaries sit?

Do not assume `restore complete` copies every non-data table configuration identically from source. Cross-check against service documentation and deployment config.

## 70. Cassandra/ScyllaDB: Full-Table Counts Are Expensive and Not Snapshots

A CQL query:

```sql
SELECT COUNT(*) FROM orders_by_customer;
```

may scan huge numbers of partitions and exhaust resources; it is **not an "O(1)" metadata lookup**. Under active writes, a single count does not reflect a consistent global snapshot.

Prefer:

- Using snapshot/backup manifests and known token ranges.
- Splitting work across partitions/token ranges.
- Rate-limiting the verifier.
- Recording coverage across the token ring.
- Reconciling logical primary keys and clustering keys.
- Distinguishing live rows, tombstones, TTLs, and compaction state.
- Verifying version/schema/consistency settings.
- Avoiding approximate aggregate counts for zero-loss signoff.

Consult verification tooling capabilities for your exact Cassandra/ScyllaDB deployment version.

## 71. Cassandra/ScyllaDB: Partitions, Clustering, and TTL

A logical identity might consist of:

```text
partition key: (tenantId, customerId)
clustering key: (createdAt, orderId)
```

Do not hash only `orderId` if the same ID can appear across tenants/customers or multiple versions.

Reconcile:

- Token-range completeness.
- Partition keys and clustering rows.
- TTL/cell tombstones under read semantics.
- Static columns and collection types if present.
- Special behavior of counter columns.
- Materialized/indexed views against source data.
- Post-restore repair/hinted handoff lag.
- Read consistency levels.
- Proper paging boundaries for large partitions.

**SSTable file checksums only verify file bytes**, not that all live CQL rows at W match the source.

## 72. Cassandra/ScyllaDB: Counter and LWT Invariants

For distributed counters or lightweight transactions:

- Counter increments do not behave like idempotent set-value writes.
- Restoring/replaying counter increments can cause double counting.
- An LWT timeout may have an UNKNOWN outcome rather than proven failure.
- Business-safe receipts/ledgers may be needed for accurate reconstruction.
- Read consistency and replica repair affect observability.
- Never sum committed writes from client retry counts.

Where financial or inventory precision is required, use ledgers/unique operation IDs or models with conditional invariants rather than summing un-deduplicated increments.

## 73. Redis: RDB/AOF Integrity and Logical Key Verification

Redis may use RDB snapshots, AOF, or persistence mechanisms suited to its config. Upon restore:

- Check artifact checksums and successful data load.
- Verify logical keys/values in scope.
- Verify data types: string, hash, list, set, sorted set, stream, etc.
- Verify TTL/expiry semantics.
- Check stream IDs, consumer groups, and pending/acked state if applicable.
- Check AOF replay boundary/manifest if used.
- Check Redis ACLs and required module availability.
- Check replication and cluster slot state separately.

`DBSIZE` counts keys per instance/database; **it does not prove key contents**. `SCAN` is incremental and does not give a consistent snapshot if the keyspace is mutating.

## 74. Redis: Verifying Lists and Sets Must Preserve Type Semantics

Each type needs dedicated canonicalization:

| Redis Type | Logical Comparison Method | Risk |
| --- | --- | --- |
| String | Byte value + key identity | Encoding and TTL |
| Hash | Fields/values in canonical order | Missing fields |
| List | Preserve element order | Sorting a list masks order bugs |
| Set | Sort canonical members | Sets forbid duplicates |
| Sorted set | Exact member + score | Floating score normalization |
| Stream | Stream ID + fields + group state if needed | Replay/pending/trim |
| Module type | Versioned module-defined export | Undecodable if module is missing |

Never treat every Redis key as a JSON string and hash it blindly.

## 75. Redis Cache vs. Source of Truth

If Redis is purely a cache, comparing all keys against an old backup may be meaningless:

- TTLs and evictions legitimately shift contents.
- Caches rebuild from the authority.
- Keys may be namespaced by generation.
- Some entries are negative caches.

Appropriate gates might be:

```text
Source NoSQL authoritative data = PASS.
Cache invalidation/generation = PASS.
API critical reads meet freshness contract = PASS.
```

If, however, Redis stores authoritative sessions, durable streams, or business counters, apply corresponding data verification instead of labeling everything "just cache."

## 76. Search Indexes and Materialized Read Models After Restore

A search index may:

- Be rebuilt from the source.
- Have eventual update lag.
- Store normalized/tokenized fields differing from raw source text.
- Filter/sort via different analyzers.
- Retain denormalized records and tombstones.

Do not demand byte-identical hashes between source documents and search index documents when schemas differ.

Use instead:

- A versioned mapping function from source to projection.
- A canonicalized **expected projection** at W.
- Comparison against target projection hash/count.
- Source revision/watermark tracking.
- Delete and tenant-scoping checks.
- Query visibility and freshness tests.

**Projection correctness** means verifying post-transformation equivalence, not raw byte equality.

## 77. Schema, Index, and Access Checks Are a Separate Gate

Restoring data may keep all records while losing or changing:

- Primary/secondary indexes.
- Unique constraints.
- TTL policies.
- Partition/shard key definitions.
- Role grants/IAM policies.
- TLS/authentication settings.
- Encryption keys.
- CDC stream configurations.
- Backup/retention schedules.

Report explicitly:

```text
DATA_COUNT=PASS
DATA_DIGEST=PASS
BUSINESS_INVARIANTS=PASS
SCHEMA_AND_ACCESS=FAIL
```

Overall status still fails go-live criteria if misconfigured roles allow cross-tenant reads or a missing unique index fails to guard new writes.

## 78. Evaluating Differences Caused by Schema Migration

When restoring into a newer schema version:

```text
Source record v1:
    total = "100.00"

Target record v2:
    totalMinor = 10000
```

Raw document hashes differ, potentially legitimately due to migration.

Choose one of two paths:

1. Convert source v1 to canonical business model v2, then compare.
2. Convert target v2 into an agreed canonical domain model shared by both sides.
3. Verify transformations with schema-mapping and invariant tests.
4. Fail verification if migration loses required information.

Never simply "ignore old/new fields" to force matching hashes. Prove the transformation preserves business semantics.

## 79. Restores Can Break Encryption Keys Without Immediately Triggering File Checksums

An encrypted dataset can:

- Recover complete ciphertext.
- Pass file checksums.
- Yet lack its data-encryption key or KMS grant.
- Fail client decryption.
- Leave older records bound to retired key versions.

Verify:

- Key IDs, grants, and rotation state.
- Sample and scoped decryption tests.
- TLS/transport encryption during reads.
- Encryption metadata compatibility.
- Field-level encryption/queryability.
- Never log plaintext or keys while debugging.

**A backup with valid bytes that cannot be decrypted fails the recovery contract.**

## 80. Verification Must Enforce Security Boundaries

A verifier often needs broad read privileges to compare data. Risks include:

- Cross-tenant data exports.
- Writing raw PII into temporary files.
- Putting business identifiers into hash logs.
- Exposing credentials on command lines.
- Connecting to the wrong environment's cluster.
- Running unapproved checksum libraries.
- A compromised verifier accessing the full backup.

Mitigations:

- Isolated environments/networks.
- Scoped read-only identities.
- Temporary/JIT privileges.
- Encryption at rest and in transit.
- Log redaction and strict access controls.
- Never grant modify/delete permissions on source to a read-only checker.
- Audit all commands and reports.
- Enforce retention and secure deletion on temp files.
- Verify target cluster ID before scanning.

Do not run a Java hashing utility with production root credentials.

## 81. Minimum Evidence Report

A per-bucket result:

```json
{
  "verificationRunId": "RV-EXAMPLE-001",
  "dataset": "orders",
  "logicalCut": "W",
  "bucket": "B20",
  "canonicalVersion": "orders-v3",
  "hashAlgorithm": "SHA-256",
  "expectedCount": 400,
  "actualCount": 400,
  "expectedDigest": "<hex-from-source>",
  "actualDigest": "<hex-from-target>",
  "digestMatch": false,
  "missingKeys": 1,
  "extraKeys": 1,
  "modifiedKeys": 1,
  "coverage": "COMPLETE",
  "status": "FAIL",
  "sourceEvidenceId": "manifest-S0",
  "checkedAt": "2026-11-14T09:00:00Z"
}
```

These values are illustrative; do not treat placeholders as real checksums. Real evidence should record:

- Source/target cluster IDs.
- Snapshot/backup IDs.
- Logical cut/commit watermark.
- Verification tool and version.
- Schema/canonical version.
- Read consistency level.
- Coverage and excluded ranges.
- Error and retry counts.
- Operator and approver.
- Report SHA-256/digital signature if policy requires it.
- Security classification and retention.

## 82. Mismatch Taxonomy

Do not lump everything under `FAIL_COUNT`:

| Category | Meaning | Next Investigation |
| --- | --- | --- |
| `MISSING_KEY` | Present in expected, missing in target | Snapshot/CDC cut, delete, partial restore |
| `EXTRA_KEY` | Unexpected record in target | Stale restore, missed delete, ghost insert |
| `DUPLICATE_IDENTITY` | Multiple current rows share a business key | Dedupe/uniqueness/indexes |
| `FIELD_MISMATCH` | Same key, differing content | Schema/codec/replay/ordering |
| `REVISION_REGRESSION` | Target holds an older revision | Out-of-order replay, partial failure |
| `TOMBSTONE_MISSING` | Delete was not preserved | Expiry/replay/retention |
| `TTL_POLICY_MISMATCH` | Different lifecycle settings | Restore time/expiration semantics |
| `ORPHAN_REFERENCE` | Broken relationship | Partial snapshot/business workflow |
| `DOUBLE_EFFECT` | One logical operation applied repeatedly | Idempotency/ledger |
| `INVARIANT_VIOLATION` | Business rule broken | Data owner review |
| `UNREADABLE_DATA` | Bytes exist but fail decode/decrypt | Schema/encryption |
| `COVERAGE_GAP` | Not all ranges verified | Verification job failure |
| `SOURCE_UNCERTAIN` | Insufficient expected reference | Backup provenance/log gap |

Each category needs an owner and remediation plan, never a blanket overwrite script.

## 83. Distinguishing Verifier Bugs from Data Corruption

For instance, `FIELD_MISMATCH` may arise because:

```text
Source writer emits decimal 100.00.
Verifier source canonicalizes as integer 100.
Verifier target serializes 100.00 with scale 2.
```

Here the two pipelines violate the shared canonical contract.

Steps:

1. Verify matching source/target cut.
2. Confirm schema/version and field set.
3. Check charset, ordering, nulls, and timestamps.
4. Check pagination/scans for skipped or duplicated pages.
5. Check verifier timeout/retry bugs.
6. Check whether writers or TTL mutations occurred during the scan.
7. Inspect redacted representative diffs.
8. Rerun one bucket after fixing the methodology.

Never mark `PASS` merely assuming "it's probably just formatting," nor declare data corruption before ruling out verifier bugs.

## 84. Do Not Mutate Data Immediately After the First Mismatch

A safe workflow:

```text
Detect mismatch
    -> preserve original restore state and evidence
    -> classify root cause
    -> determine authoritative version
    -> estimate blast radius
    -> approve correction plan
    -> apply idempotent, bounded repair
    -> rerun verification
```

Blind repair can:

- Overwrite a newer target record.
- Resurrect legitimately deleted data.
- Corrupt the idempotency ledger.
- Trigger unintended CDC side effects.
- Muddle the audit trail.
- Cause irreversible data loss.

For financial or PII datasets, always obtain data/security owner review and approval.

## 85. Go-Live Gates: Three Mandatory Layers

A decision checklist:

```text
1) Data shape and counts
    all required partitions/datasets covered?
    counts/unique keys as expected?

2) Content integrity
    versioned canonical checksums match?
    all mismatches classified/resolved?

3) Business correctness
    critical invariants pass?
    replay/restore has no gaps/double effects?
    deletes and access control correct?
```

Together with:

```text
Cluster/replication health
Index readiness
Application auth/TLS
CDC/read-model freshness
Backup/restore repeatability
Performance/capacity SLO
Owner approval
```

Only reopen service under an approved **go-live policy**; passing one layer does not substitute for the others.

## 86. Recording Approved RPO Exceptions Properly

If business approves up to 5 minutes of data loss, that does **not** mean:

```text
Missing any 10,000 records -> acceptable.
```

Document:

```text
Last recovered committed boundary:
Last known acknowledged transaction:
Accepted data-loss time window:
Specific operations potentially affected:
External-system reconciliation scope:
Notification/compensation plan:
Approving data/business owner:
```

A payment capture during the lost window may already have settled at the provider; you cannot dismiss it as "acceptable loss" and create a fresh charge.

**RPO is a contractual time/scope target, not permission to violate business invariants.**

## 87. Do Not Use Projection Counts as Truth When Source Is Lost

Scenario:

```text
Source orders corrupted.
Search projection has 101,700 docs.
```

Projections can serve as **an investigative reference**, not an automatic source of truth:

- They may retain indexed stale records.
- Deletes may not have propagated yet.
- Projections hold only subsets of fields.
- Updates/duplicates may have coalesced.
- Tenant scoping may differ.
- Search refresh exhibits eventual lag.

If forced to consult a secondary store during recovery, record an explicit recovery decision, provenance, and cross-checks against independent ledgers/receipts.

## 88. Exercise 1: Counting After Snapshot + Replay

Given:

```text
Snapshot live records: 500,000
New unique inserts:      15,000
Deletes of existing:      4,000
Updates in place:         20,000
Duplicate CDC deliveries:  1,500
```

Assume proper deduplication, no TTL expiry, and a uniform logical cut.

Questions:

1. Compute expected live records.
2. Do duplicate deliveries increase the expected count?
3. If the restored count matches, can you conclude zero data errors?
4. Specify the required count vector.
5. If 10 inserts were actually upserts of existing keys, how does expected count change?
6. If deletes were only soft deletes, which count metric must be adjusted?

## 89. Exercise 2: Matching Counts and Sums with Wrong Data

Two datasets:

```text
Source:
    O1 amount=1000
    O2 amount=2000

Restored:
    O1 amount=1100
    O2 amount=1900
```

Questions:

- Do record counts match?
- Does total amount match?
- Does per-key canonical SHA-256 match?
- Why is `SUM(amount)` a weak checksum?
- If both records belong to the same tenant, how does bucket hashing catch this?
- Which additional business invariant should be checked?

## 90. Exercise 3: TTL and Comparison Cutoffs

```text
Snapshot at 09:59.
Record K expires at 10:00.
Target restored at 10:05.
```

Tasks:

1. Describe three distinct count semantics.
2. Does K being "missing" necessarily mean restore failed?
3. If K held an idempotency marker whose replay window runs until 11:00, what risk arises?
4. Which TTL policy must be locked down in the manifest?
5. How must purge/retention compliance be verified?
6. When must `INCONCLUSIVE` be declared?

## 91. Exercise 4: Cross-Shard Snapshot Without a Common Cut

```text
Shard A snapshot at 10:00:01.
Shard B snapshot at 09:59:58.
Transaction updates A and B at 10:00:00.
```

Questions:

- Why might a cross-shard invariant fail?
- What must be proven about snapshot consistency?
- Can CDC replay bring B up to the same cut?
- Without a global scalar LSN, what checkpoint format is required?
- Why is querying current source at 10:20 not the expected state for 10:00?
- When do you report `FAIL` vs. `INCONCLUSIVE` in each scenario?

## 92. Exercise 5: Payment Reconciliation

An order:

```text
Authorized: 100000
Capture C1: 60000
Capture C1: 60000 (duplicate delivery)
Refund R1: 10000
```

Tasks:

- Distinguish duplicate delivery from duplicate effect.
- Compute correct net captured assuming C1 applies once.
- List ledger fields requiring uniqueness.
- If target stored two distinct captures sharing a provider ID, what invariant failed?
- If the client timed out during capture, how do you classify `APPLIED`/`UNKNOWN`?
- What external provider evidence must be reconciled against the restored ledger?

## 93. Exercise 6: Inventory and Reservations

Given:

```text
Initial: 100
Restocked: +20
Fulfilled: 30
Active reservations: 10
Stored available: 90
```

Using the **lesson's illustrative model**:

1. Calculate expected `available`.
2. Identify the discrepancy.
3. Describe a duplicate-reservation scenario from replay.
4. How must reconciliation split per SKU/warehouse/tenant?
5. If the business allows backorders, how must the invariant change?
6. Why does hashing only the inventory counter fail to verify the full ledger?

## 94. Exercise 7: Building Bucket Hashes

A dataset has 10 million records, and source and target differ by one record.

Design:

- Bucket assignment independent of physical shards.
- Canonical schema version.
- Hash algorithm.
- Sorting and record-length framing.
- Count/unique-key counts per bucket.
- Plan for diffing a mismatching bucket.
- HMAC/privacy protections when hashing sensitive data.
- Evidence proofs and resume progress.

Explain why hashing physical shards before and after rebalance is insufficient.

## 95. Exercise 8: Restoring into a New Schema

Source:

```json
{"orderId":"O1","total":"100.00","currency":"USD"}
```

Target:

```json
{"orderId":"O1","totalMinor":10000,"currency":"USD"}
```

Requirements:

1. Why do raw JSON hashes differ?
2. Choose a canonical business model.
3. Define decimal conversion rules.
4. Handle rounding, overflow, and nulls.
5. Verify source and target hold the same business amount.
6. Give a case where migration loses information and must FAIL.

## 96. Exercise 9: Go-Live Decision

You receive:

```text
Restore process: PASS
Cluster health: PASS
Exact count: PASS
Canonical hash: PASS for 250/256 buckets
Remaining buckets: NOT_SCANNED
Payment invariant: PASS for selected sample
CDC projection lag: 30 minutes
```

Tasks:

- Determine the overall status.
- List missing evidence.
- Decide whether read-only or a safe subset can open under an assumed policy.
- Specify required approvals.
- Propose stop conditions.
- Draft a go-live decision record noting residual risks.

## 97. Technical Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Restored backup file has modified bytes | Artifact checksum fails |
| T02 | Same records, different JSON field order | Canonical digest matches |
| T03 | Same count, one missing and one extra | Logical digest mismatches |
| T04 | Same count, amount modified | Field mismatch |
| T05 | Duplicate business key | Uniqueness fails |
| T06 | Canonical schema v2 vs. v3 | Version mismatch/Inconclusive |
| T07 | Source/target at different snapshot cuts | Do not allow PASS |
| T08 | TTL expires between two counts | TTL policy recognized |
| T09 | Soft vs. hard delete | Count scopes distinguished |
| T10 | Tombstone lost during replay | Delete invariant fails |
| T11 | Event redelivered | No double effect |
| T12 | Marker persisted but effect missing | Ledger/effect invariant fails |
| T13 | Effect persisted but marker missing | Do not auto-PASS |
| T14 | Cross-shard transaction split in half | Consistent-cut validation fails |
| T15 | Gaps in source ledger | Replay evidence fails |
| T16 | Stale replica returns NOT_FOUND | Do not record false data loss |
| T17 | Search projection lags | RECOVERING, not PASS |
| T18 | Only 255/256 buckets verified | Incomplete coverage |
| T19 | Verifier crashes mid-page | Resumes without skipping/duplicating |
| T20 | Verifier exhausts read capacity | Throttle/partial evidence |
| T21 | Schema v1->v2 decimal migration | Domain hash succeeds |
| T22 | Encryption key unavailable | Readability gate fails |
| T23 | Unique index lost after restore | Schema gate fails |
| T24 | Restored IAM role overly broad | Security gate fails |
| T25 | MongoDB estimated count differs from exact | Do not confuse with exact |
| T26 | DynamoDB Scan partial pagination | Do not treat as full count |
| T27 | Cassandra full count causes heavy I/O | Rate-control verification |
| T28 | Redis cache TTL differs from source | Separate cache contract |
| T29 | Redis Stream pending state lost | Stream invariant fails |
| T30 | Inventory available disagrees with ledger | Business invariant fails |
| T31 | Duplicate payment capture | Business invariant fails |
| T32 | Cross-tenant orphan reference | Security/data integrity fail |
| T33 | Restore after resharding | Logical bucket hashes stay valid |
| T34 | Hash logs expose PII | Privacy control fails |
| T35 | SHA-256 manifest lacks provenance | Document limitations |
| T36 | Counts match but source ref unreliable | INCONCLUSIVE |
| T37 | Approved RPO gap | Scope recorded, exceptions audited |
| T38 | Delete request completed before snapshot | Do not resurrect |
| T39 | API returns 200 but projection stale | User-facing gate fails |
| T40 | Canary looks good, full comparison pending | Do not declare full PASS |

## 98. Acceptance Criteria

| ID | Acceptance Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Backup/restore target ID and logical cut recorded | Restore manifest |
| AC-02 | Consistent snapshot/PITR/CDC boundaries | Checkpoint evidence |
| AC-03 | Any RPO gap identified and approved | Business decision |
| AC-04 | Complete dataset/tenant/bucket scope | Coverage report |
| AC-05 | Exact counts distinct from estimates | Methodology |
| AC-06 | Counts broken down by status/partition/tenant | Count vector |
| AC-07 | Unique business key counts match | Duplicate scan |
| AC-08 | Canonicalization schema is versioned | Schema/version |
| AC-09 | Unicode/null/decimal/timestamp rules specified | Unit/integration tests |
| AC-10 | Binary artifact vs. logical data checksums separated | Artifact + logical reports |
| AC-11 | SHA-256/Merkle leaves use clear sorting/length framing | Algorithm spec |
| AC-12 | Digest mismatches investigated per key | Diff report |
| AC-13 | Sensitive hashes/evidence protected | Security controls |
| AC-14 | Verifier enforces read budget and isolation | Run config/metrics |
| AC-15 | Verifier resumes without skipping ranges | Checkpoint audit |
| AC-16 | Source/target compared at the same cut | Consistency evidence |
| AC-17 | TTL/soft-delete/tombstone semantics verified | Lifecycle tests |
| AC-18 | Deleted data never resurrected | Replay test |
| AC-19 | CDC log neither drops nor doubles effects | Event ledger proof |
| AC-20 | Payment/capture/refund invariants hold | Financial reconciliation |
| AC-21 | Inventory/reservation ledger accurate | Warehouse reconciliation |
| AC-22 | Referential and tenant isolation verified | Referential/security checks |
| AC-23 | Source vs. read-model watermarks aligned | Projection verification |
| AC-24 | Cache invalidation/freshness verified | End-user probes |
| AC-25 | Schema/indexes/TTL/roles reconciled | Configuration diff |
| AC-26 | Anything unverified marked INCONCLUSIVE | Gate report |
| AC-27 | Data repairs require owner/approval | Decision log |
| AC-28 | Sampling alone not accepted when full accuracy required | Coverage evidence |
| AC-29 | Backup artifact has valid digest/provenance | Manifest/audit |
| AC-30 | Restored version/driver/codec decrypts data | Readability tests |
| AC-31 | Post-go-live mismatch/lag monitoring active | Dashboards/runbooks |
| AC-32 | Go-live decision signed by owner with residual risk | Go-live record |

Exact thresholds and invariants must be confirmed by data, security, and product owners; this table does not replace concrete recovery policies.

## 99. Complete Post-Restore Runbook

### Phase A — Define Ownership and Data Cut

1. Record incident/change ID, backup ID, and source/target cluster IDs.
2. Assign incident commander, DB owner, verifier operator, and data owner.
3. Determine RPO/RTO and restore type (snapshot/PITR/log replay).
4. Confirm expected logical cut and all per-shard checkpoints.
5. Verify backup artifact integrity and provenance.
6. Confirm data classification, read permissions, and evidence storage location.
7. Lock scope of collections/tables/tenants and any excluded ranges.
8. Select versioned canonical schema/algorithm.

### Phase B — Verify Infrastructure and Readability

9. Verify target does not point to production source by mistake.
10. Verify restore job outcome/logs and node/replica health.
11. Verify schemas/indexes, TTL/retention, IAM/ACLs, and encryption keys.
12. Test reading/deserializing/decrypting representative records.
13. Confirm a consistent cut or quiesced state.
14. Ensure connectors/read models cannot issue unintended writes.
15. Configure read budget, temp storage, and verifier checkpoints.
16. Capture pre-verification metrics and resource headroom.

### Phase C — Verify Counts

17. Count exact logical records per dataset/tenant/state/bucket.
18. Count unique current business keys.
19. Separate physical rows, tombstones, and soft deletes.
20. Apply TTL reference-time/retention policy.
21. Reconcile against expected counts from backup/W or log deltas.
22. Record count mismatches and scan coverage.
23. If source is still mutating, halt conclusions and fix consistent-cut methodology.
24. Never overlook small mismatches on critical data.

### Phase D — Verify Checksums

25. Extract fields under the canonical schema version.
26. Encode null/missing/numeric/time/array values per contract.
27. Use stable logical bucket assignment.
28. Compute per-bucket digests in sorted key order.
29. Compare source and target at the same cut W.
30. Diff mismatching buckets: missing/extra/changed/duplicates.
31. Preserve manifests/hashes/evidence and redacted samples.
32. Separate schema/codec/tool issues from genuine data issues.
33. Rerun affected buckets as needed once methodology is fixed.
34. Never mutate data without approval.

### Phase E — Verify Business Invariants

35. Check payment unique captures/refunds and provider receipts.
36. Check order state machine and unique IDs.
37. Check inventory reservations, available counts, and ledger sums.
38. Check referential integrity and cross-tenant isolation.
39. Check event ID uniqueness and idempotency receipts.
40. Check CDC gaps, checkpoints, outbox, and tombstone replay.
41. Verify source-to-projection reconciliation at matching watermarks.
42. Verify TTL/legal deletion/retention obligations.
43. Probe API-visible data/freshness under valid credentials.
44. Classify all UNKNOWN outcomes instead of blindly retrying.

### Phase F — Conclude and Go Live

45. Summarize `PASS/FAIL/INCONCLUSIVE/RECOVERING` per dataset.
46. Verify full coverage, source provenance, and exclusions.
47. Review RPO gaps/compensations if any.
48. Confirm security/schema/role/index readiness.
49. Confirm restored cluster capacity/replication and take a fresh backup.
50. Review open mismatches with the data owner.
51. Finalize go-live approvals and gradual traffic ramp plan.
52. Define stop/rollback criteria for canary traffic.
53. Monitor read/write p99 latency, CDC lag, and data mismatches after cutover.
54. Store reports/evidence/approvals in access-controlled storage.
55. Update runbooks, retention policies, and next drill schedule.

## 100. Acceptance Report Template

```markdown
# Restore Verification Report

## Identification
- Verification run ID:
- Incident/change ID:
- Source cluster and target cluster:
- Engine/version/topology:
- Backup ID and artifact digest:
- Snapshot/PITR/CDC logical cut:
- RPO/RTO contract:
- Operators and approvers:

## Scope and methodology
- Authoritative datasets:
- Tenants/partitions/buckets included:
- Exclusions:
- Source-of-truth and provenance:
- Exact count method and consistency:
- Canonical schema/hash algorithm:
- Verifier tool version:
- Read budget and scan completion:

## Results by dataset
- Source expected count / target count:
- Unique business key count:
- Status/time/tenant count vectors:
- Bucket digest coverage:
- Matching/mismatching buckets:
- Missing / extra / changed / duplicate keys:
- TTL/soft-delete/tombstone findings:

## Business verification
- Order state machine and unique IDs:
- Payment capture/refund/provider receipts:
- Inventory/reservation ledger:
- Tenant isolation/reference integrity:
- Idempotency/outbox/CDC:
- Projection and cache freshness:
- Encryption/schema/ACL/index checks:

## Decision
- Dataset statuses:
- Overall: PASS / FAIL / INCONCLUSIVE / RECOVERING
- Accepted RPO scope and compensation:
- Open mismatches/uncertainties:
- Data/security owner approval:
- Go-live plan and rollback/stop conditions:
- Evidence manifest locations and hashes:
- Next review/reconciliation:
```

A report template only has value when fields are filled with **real evidence**; never use `N/A` to conceal missing sources, tenants, or critical time ranges.

## 101. Misconceptions to Eliminate

**"Restore job COMPLETED means we can open traffic."** Not yet; data correctness has not been proven.

**"Cluster GREEN proves no data loss."** No; health checks measure operational status.

**"Source and target having the same COUNT means they are equal."** No; missing and extra records can cancel out.

**"`SUM(amount)` matching is a sufficient checksum."** No; offsetting errors hide discrepancies.

**"Matching backup file hashes mean business data is valid."** File integrity differs from logical correctness.

**"Hashing raw JSON is fine."** Field ordering, numbers, and Unicode can trigger false mismatches.

**"Just sort every array before hashing."** That hides bugs in ordered arrays.

**"Missing and `null` are always equivalent."** Usually they are not.

**"Decimals can use `double` and stringify."** Unsafe for financial precision.

**"Matching SHA-256 proves all invariants."** No; hashes only cover included fields and the chosen cut.

**"HMAC digests are no longer sensitive."** They may still require confidentiality and access restrictions.

**"Same shard ID means same logical keys after resharding."** Possibly not.

**"Metadata count APIs are always exact."** Many engines return estimated/cached counts.

**"Strongly consistent Scan means a whole-table snapshot during writes."** Not automatically, especially in distributed systems.

**"`COUNT` in Cassandra is O(1)."** It can be very resource-intensive.

**"Matching Redis `DBSIZE` means lists/streams are right."** It is only a key count.

**"A `NOT_FOUND` from a replica proves the record is lost."** It may just be stale.

**"A timed-out request definitely did not commit."** It may have committed before the ACK was lost.

**"CDC consumer reading enough events means effects are right."** There can be duplicate or missing markers.

**"Just reset the checkpoint to latest to clear lag."** That can drop events permanently.

**"Expired TTL records mean restore failed."** Check the reference time and retention policy.

**"Tombstones need no restoring because the user deleted them."** They may still be required to prevent resurrection.

**"Sampling 1,000 records with zero errors means the whole dataset is sound."** No such guarantee exists.

**"On a digest mismatch, just overwrite target from live current source."** Live current source may have moved past the restoration cut.

**"A restore containing all ciphertext is ready to use."** It might lack the decryption keys.

**"Checking read models before CDC catches up proves corruption."** It might simply be projection lag.

**"Grant the verifier root access for convenience."** That widens data-exfiltration and operational risks.

**"API returning 200 means the business is recovered."** Still need data, freshness, and invariant checks.

**"A 5-minute RPO means discarding any 5 minutes of data is fine."** You still must identify concrete committed operations and compensation.

**"Count delta from CDC deliveries equals net inserts."** No, because of updates, deletes, and retries.

**"Report PASS even with unscanned buckets left."** Must be flagged as incomplete coverage.

## 102. Ready-to-Use Checklist

```text
[ ] Recorded accurate backup ID, source/target, and restore cut W.
[ ] Confirmed consistent snapshot/PITR/CDC boundaries.
[ ] Identified RPO and any potentially missing writes.
[ ] Verified backup artifact checksums and provenance.
[ ] Verified restore job and data readability/decryption.
[ ] Compared schemas, indexes, TTLs, and ACLs/IAM.
[ ] Separated authoritative datasets from projections/caches.
[ ] Defined exact count predicates and visibility semantics.
[ ] Distinguished metadata estimates from exact counts.
[ ] Counted by tenant/status/time/logical bucket.
[ ] Counted distinct current business IDs and duplicates.
[ ] Fixed canonicalization schema version.
[ ] Handled missing/null, Unicode, timestamps, and decimals.
[ ] Preserved sorting, array, and type semantics properly.
[ ] Hashed logical keys and contents with length prefixes.
[ ] Collected per-bucket digest and coverage evidence.
[ ] Diffed every unexplained mismatch key by key.
[ ] Verified TTL/soft-delete/tombstones do not resurrect.
[ ] Checked UNKNOWN transaction/write receipts.
[ ] Checked payment/idempotency/ledger uniqueness.
[ ] Checked inventory/reservation invariants.
[ ] Checked referential integrity and tenant isolation.
[ ] Checked CDC gaps/lag, read-model, and cache freshness.
[ ] Protected PII and credentials in verifier and evidence.
[ ] Bounded read load, memory, and resume checkpoints.
[ ] Classified PASS/FAIL/INCONCLUSIVE clearly.
[ ] Documented approvals and any residual RPO/risk.
[ ] Verified user-facing API against contract.
[ ] Prepared go-live, rollback, and monitoring plans.
[ ] Evidence report carries provenance, timestamps, and integrity.
```

## Conclusion

**Verifying counts, checksums, and business invariants after restore** is a multi-layered verification chain, not three interchangeable measurements. **Counts** reveal dataset scale and scope, yet miss offsetting errors. **Canonical checksums/Merkle hashing** expose missing, extra, or modified records, yet remain trustworthy only when comparing at **the same logical cut**, using a stable schema/version/serialization with complete coverage. **Business invariants** verify what the domain must guarantee: no duplicate captures, no broken inventory math, no lost committed transactions, no orphan/cross-tenant references, and no resurrected deleted data.

In distributed NoSQL engines, factors such as replication lag, unsynchronized cross-shard snapshots, TTLs, tombstones, schema migrations, CDC replay, eventual read models, and caches make verification far richer than a single `COUNT` query. Build a **restore verification contract** declaring backup IDs, RPO, expected checkpoints, sources of truth, scope, consistent read methods, and acceptance gates. Every mismatch must be classified with evidence and an owner; never repair data blindly without knowing the authoritative source.

A restore should only be declared business-successful once **all mandatory scopes are covered**, **counts and logical contents match or discrepancies are contractually approved**, **critical invariants are proven**, and **services/CDC/projections meet freshness, security, and SLO targets**. Whenever reference truth, coverage, or commit boundaries remain uncertain, the right verdict is **INCONCLUSIVE**, not PASS. The ultimate goal is restoring **trustworthy data**, not merely booting a running cluster.
