# Source–Target Reconciliation by Row Counts, Values, and Business Rules

A NoSQL data migration project often reports: "The source has one million records, and the target also has one million records, so it is complete." That conclusion is **not enough**. One booking may have vanished while another was inserted in duplicate; the count remains the same. An amount might be rounded from 125,500 to 125,000; the record count does not change. An event processed twice can decrement inventory by two units, even though every document and event was migrated.

**Source–target reconciliation** is the systematic comparison of source data and target data at **a comparable logical state**, across multiple layers: counts, key sets, values/versions, relationships, and **business invariants**. The goal is not to make two systems show the same easily reported number, but to prove that the target system preserves the exact information and behavior that the source system is responsible for providing.

In the **Data Migration and Evolution** chapter of the **Database No SQL** module, this lesson guides you through establishing a reconciliation contract during migrations, snapshot + CDC, dual-write, schema changes, or architectural transitions; defining a **consistent watermark**; comparing bucketed counts, key sets, canonicalized values, hashes/checksums, versions, TTL/deletes, and business invariants; designing a controlled remediation workflow; writing an independent Java 17 reconciliation program; and evaluating pitfalls across MongoDB, DynamoDB, Cassandra, Redis, and search projections.

> **Core principle:** **Equal row counts do not prove equal data; equal data does not prove correct business logic.** You must verify **identity sets, contents, point in time, relationships, and business effects**.

## 1. Questions You Must Answer Before Running Reconciliation

1. Which store is the **source of truth**, and what role does the target play?
2. At **what point in time / commit position** are we comparing?
3. Which collections/tables/partitions/tenants and record types are in scope?
4. What is the unique business identity key of a record?
5. Do the source schema and target schema differ? Where is the mapping defined?
6. What data is legitimately allowed to differ, such as caches, TTLs, metadata, or eventual-consistency lag?
7. How do we perform a complete check rather than relying only on samples?
8. Which business rules must remain invariant after the migration?
9. At what cost can we detect missing/extra/duplicate records and value drift?
10. If discrepancies exist, how do we repair them **without overwriting newer updates on the target**?
11. What are the criteria for allowing cutover?
12. After cutover, who monitors divergence and for how long?

If you have not answered the questions about point in time and keys, a report claiming "99.99% records match" can easily carry a misleading meaning.

## 2. Running Example: Migrating Bookings from NoSQL A to NoSQL B

Suppose a rental application has:

~~~text
Users / Java Booking API
            |
            v
      Source NoSQL
       (authority)
            |
         Snapshot
            |
            v
        Target NoSQL
            ^
            |
          CDC tail

Reconciliation worker:
  Read source snapshot/watermark
  Read target at matching watermark
  Compare identities, values and invariants
  Produce signed/approved discrepancy manifest
~~~

The application is migrating from a document store to a managed key-value/document API. Source record:

~~~json
{
  "tenantId": "T1",
  "reservationId": "R101",
  "status": "CONFIRMED",
  "amountMinor": 125000,
  "currency": "VND",
  "version": 7,
  "updatedAt": "2026-11-14T03:00:00Z"
}
~~~

The target may use a composite key `(pk, sk)` and store the amount, version, and status under different field names. Reconciliation must understand **business mapping**, not merely compare two JSON payloads byte-for-byte.

## 3. Five Layers of Reconciliation Evidence

| Layer | Question | Example Check |
| --- | --- | --- |
| 1. Scope and Point in Time | Are we comparing the same dataset? | Source cutoff and target applied watermark |
| 2. Counts | Do record counts align? | Counts by tenant/status/day |
| 3. Identity | Are there missing/extra/duplicate keys? | Set difference, unique key |
| 4. Values | Does each record have the right content? | Canonical fields, hashes, versions |
| 5. Business Logic | Are invariants/side effects right? | No double booking, ledger sum, CDC freshness |

Checking in this order helps isolate faults: count mismatches are usually worth investigating first; however, **equal counts are not a sufficient condition to skip the remaining layers**.

## 4. What Does "Row Count" Mean in NoSQL?

In relational SQL, a row usually has a relatively clear structure. In NoSQL:

- MongoDB: number of **documents** within a collection/query scope.
- DynamoDB: number of **items** matching a table/key condition, which may include multiple entity types in a single-table design.
- Cassandra: distinguish between partitions, clustering rows, logical records, and tombstones.
- Redis: the number of **keys** in a keyspace is not equivalent to the number of booking objects; a hash/list can hold multiple entities.
- Search engine: a document may be a denormalized projection, not an authoritative record.
- Event store: the number of events does not equal the number of aggregate states.

Therefore, before stating "1 million source, 1 million target," you must document **the counting unit and the filter defining which objects are included**.

## 5. Comparison Contract: Reconciliation Contract

An example contract:

~~~yaml
reconciliation:
  name: "booking-migration"
  source: "authoritative-reservations"
  target: "new-booking-store"
  scope:
    tenants: "all approved tenants"
    entityType: "Reservation"
    includeStatuses: ["CONFIRMED", "CANCELLED", "PENDING"]
    deletedRule: "handled via tombstone mapping"
  identity:
    fields: ["tenantId", "reservationId"]
  comparison:
    asOf: "source CDC watermark W0"
    values:
      - "status"
      - "amountMinor"
      - "currency"
      - "version"
      - "customerRef"
    exclude:
      - "targetIngestedAt"
      - "targetInternalShardId"
  acceptance:
    criticalInvariantViolations: 0
    unresolvedMissingCriticalRecords: 0
  approval:
    dataOwner: "booking-domain"
    technicalOwner: "data-platform"
~~~

This is a configuration illustrating the concept, **not the schema of a specific tool**. Every rule must be agreed upon with the domain owner, versioned, and covered by tests. Do not automatically treat every differing field as an error if the migration intentionally transforms its representation.

## 6. Choosing the Right Identity Key

A reservation ID may be unique only **within a tenant's scope**:

~~~text
Tenant T1, reservation R101
Tenant T2, reservation R101
~~~

If you compare only by `reservationId`, the two records collide, and one record from T1 could even be mistaken as replacing T2's record.

### Canonical Identity

\[
Key=(tenantId,\ reservationId)
\]

For versioned/event data:

\[
EventKey=(tenantId,\ aggregateId,\ eventId)
\]

or a sequence whose uniqueness is guaranteed per aggregate.

### Principles

- Use a **stable business identity**, not an offset or auto-generated target ID as the comparison key.
- Include entity type if a table holds multiple entity types.
- Specify casing and Unicode normalization rules if a business key contains text.
- Do not omit partition/clustering key fields when they are part of the identity.
- If one source record maps to multiple target records, define the one-to-many relationship explicitly.

## 7. Example Where Counts Match but Data Is Wrong

Source:

| Key | Amount | Version |
| --- | ---: | ---: |
| T1/R1 | 125.000 | 4 |
| T1/R2 | 80.000 | 2 |
| T2/R3 | 200.000 | 5 |

Target:

| Key | Amount | Version |
| --- | ---: | ---: |
| T1/R1 | 125.000 | 4 |
| T1/R2 | 75.000 | 2 |
| T2/R4 | 200.000 | 1 |

~~~text
Source count = 3
Target count = 3

T1/R1: MATCH
T1/R2: VALUE MISMATCH (80,000 vs 75,000)
T2/R3: MISSING IN TARGET
T2/R4: EXTRA IN TARGET
~~~

The totals match, yet there are **three meaningful discrepancies**. If T2/R4 is a duplicate business booking or another tenant's data, the impact is even larger than a value mismatch.

## 8. Count by Scope, Not Just Cluster Totals

You should compute:

~~~text
count(entityType, tenant, status, timeBucket, partition)
~~~

For example:

| Scope | Source | Target | Delta |
| --- | ---: | ---: | ---: |
| Tenant T1, CONFIRMED | 120.000 | 120.000 | 0 |
| Tenant T1, CANCELLED | 5.200 | 5.198 | -2 |
| Tenant T2, CONFIRMED | 90.000 | 90.004 | +4 |
| Tenant T2, CANCELLED | 7.000 | 6.998 | -2 |

The total delta is 0, yet **several buckets are wrong**. Bucketing helps isolate which migration jobs, key ranges, time windows, or consumers have issues.

### Choosing Buckets

- Partition/hash range or key prefix.
- Tenant/project.
- Created-at/event-time window.
- Business status.
- Entity type.
- Region/shard.

Keep bucket sizes balanced enough to run reconciliation and investigation without creating millions of metric series or excessive scans.

## 9. Count APIs Are Not Always Exact Counts

Some databases provide:

- Estimated collection counts or cached statistics.
- Counts from table metadata.
- Scan-based exact counts.
- Approximate distinct counts.
- Counts via index queries.
- Delayed search index counts.

Therefore, you must explicitly record:

| Attribute | Value to Record |
| --- | --- |
| Exact or approximate? | Direct count or statistics? |
| Snapshot/read consistency? | Does it observe state at the cutoff? |
| Filter? | TTL, soft delete, entity types |
| Scope? | Tenant, partition, key ranges |
| Time? | When source/target were read |
| Duplicates? | Counting raw records or distinct business IDs? |

**Estimated counts are suitable for observing trends, but should not be used as the sole evidence for migration acceptance**.

## 10. Count Discrepancies: Missing, Extra, Duplicate

Define:

\[
S=\text{set of expected source keys}
\]

\[
T=\text{set of actual target keys}
\]

\[
Missing=S\setminus T
\]

\[
Extra=T\setminus S
\]

\[
MatchedKeys=S\cap T
\]

Note: set semantics **hide duplicates** if raw data allows multiple rows with the same business key. You must check uniqueness before reducing data into key sets.

~~~text
Source IDs: A, B, C
Target IDs: A, B, B, D

Raw source row count: 3
Raw target row count: 4
Target distinct keys: 3
Duplicate target key: B
Missing key: C
Extra key: D
~~~

A complete report must include **raw count**, **distinct-key count**, **missing**, **extra**, and **duplicates**.

## 11. A Useful Equation—Still Not Sufficient

If every key is unique and shares the same scope:

\[
|S|-|T|=|Missing|-|Extra|
\]

For example, 10 missing and 10 extra result in a difference of 0. That is why total counts can be deceptive.

### A Classification Scheme

~~~text
For every expected key:
  no target key         → MISSING
  one target key, equal → MATCH
  one target key, diff  → VALUE_MISMATCH
  many target keys      → DUPLICATE

For every target key not expected:
  → EXTRA
~~~

This does not yet account for business-logic violations; that layer is verified separately.

## 12. Time Boundaries: Do Not Compare Two Snapshots from Different Times

A system receiving live writes:

~~~text
10:00:00 Read source count = 1,000,000
10:00:01 New booking committed
10:00:02 Read target count = 1,000,001
~~~

A delta of 1 **can be completely normal** because data changed between the two measurements. You should not require source and target to have the exact same count "right this second" if they do not share a logical cutoff.

### Requirement

Reconciliation must be anchored to an **as-of commit position/event sequence/watermark**, or safely freeze writes long enough to capture a consistent logical snapshot when the architecture allows it.

## 13. Snapshot + CDC: A Common Pattern

~~~text
              SOURCE AUTHORITY
                 |          |
       Snapshot at W0     CDC after W0
                 |          |
                 v          v
              TARGET  ←  ordered/idempotent apply
                 |
      Applied watermark >= W1
                 |
                 v
       Reconcile state at W1
~~~

Conditions:

1. The snapshot contains the state at watermark W0 under guaranteed semantics.
2. CDC starts from the exact position so no gap occurs.
3. The consumer applies changes after W0 at least once with deduplication/idempotency.
4. Ordering is strong enough to protect each aggregate.
5. The target reports the applied watermark only after **durable apply**, not merely upon receiving a message.
6. Reconciliation compares source and target at **the same logical watermark W1**.

This is an **architectural pattern**; the specific APIs of each NoSQL engine and CDC tool have limitations regarding snapshot consistency and resume positions.

## 14. What Is a High-Watermark?

A high-watermark can be:

- A MongoDB change-stream resume token / cluster time within supported bounds.
- DynamoDB Streams position/sequence metadata per shard and consumer.
- Cassandra CDC segment/offset or a position managed by the connector.
- A database commit sequence or binlog position.
- An event-store aggregate version.
- Kafka topic-partition offsets (per partition).

**There is not necessarily a single integer for the entire system.** A multi-partition stream may require **vector watermarks**:

~~~text
Partition P0 applied through offset 120
Partition P1 applied through offset  75
Partition P2 applied through offset 204
~~~

The target has only "caught up" to the chosen cutoff when **every relevant partition** has been durably processed up to its corresponding position. Looking only at the highest offset of a single partition can miss the rest.

## 15. A Watermark Is Not Wall-Clock Time

An event has:

~~~text
businessTime = 10:00:00
sourceCommitTime = 10:00:03
CDCObservedTime = 10:00:05
targetAppliedTime = 10:00:06
~~~

An older event-time does not mean the event was committed before a checkpoint. Clock skew, delayed writes, and retries can cause timestamp order to differ from commit order.

### Recommendations

- Prefer source commit positions / monotonic aggregate versions.
- Distinguish business `createdAt` from `committedAt` and `ingestedAt`.
- If only timestamps are available, declare a **confidence bound** and handle late-arriving data.
- Avoid claiming two snapshots are globally consistent if the engine only provides per-partition guarantees.

## 16. When No System-Wide Consistent Snapshot Exists

Some NoSQL databases or deployments do not provide atomic snapshots across multiple shards/tables. In that case:

- Record snapshot positions separately per partition/table.
- Use the change feed to bridge the window of concurrent mutations.
- Design record-version checks or a quiescence window if permitted.
- Compare per aggregate after both source and target have passed a safe commit cutoff.
- Re-reconcile buckets that changed between passes.
- Tag records that cannot yet be concluded as an "uncertain window".

**A physically complete backup does not necessarily correspond to a single database transaction snapshot across the entire dataset**.

## 17. CDC Lag and Temporary Differences

For example:

~~~text
Source latest update version = 18
Target latest applied version = 16
CDC consumer backlog = 45 seconds
~~~

At this moment, a value mismatch may simply mean the target has not caught up yet, not that the mapping is wrong.

You must classify:

| Status | Meaning | Action |
| --- | --- | --- |
| LAGGING | Target watermark has not passed the cutoff | Wait / apply catch-up |
| MATCH | Watermark met, values match | Pass |
| MISSING | Watermark met, key is missing | Investigate |
| EXTRA | Target has an unexpected key | Investigate |
| VALUE_MISMATCH | Key exists on both sides, canonical values differ | Investigate |
| CONFLICT | Concurrent writes/versions cannot be reconciled automatically | Domain review |
| UNKNOWN | Missing evidence / unsupported semantics | Do not auto-pass |

Never "fix" data by deleting target records when the target is merely lagging or when source state changed outside the comparison scope.

## 18. Canonicalization: Compare Meaning, Not Raw JSON Text

Two documents:

~~~json
{"amount":125.00,"currency":"USD","status":"CONFIRMED"}
~~~

~~~json
{"status":"CONFIRMED","currency":"USD","amount":125.0}
~~~

The JSON bytes differ due to **field order and numeric formatting**, yet they may be equivalent under the business contract.

### Canonical Representation

Before comparing or hashing, you must:

1. Define the list of required fields.
2. Map source and target fields to a single logical schema.
3. Define data types and units.
4. Define rules for null/missing/empty.
5. Sort map keys if maps have no ordering semantics.
6. Preserve array ordering if order carries meaning.
7. Normalize timestamps/timezones.
8. Normalize case/Unicode **only when permitted by the domain**.
9. Exclude operational metadata outside the contract.
10. Serialize unambiguously before hashing.

An arbitrary canonicalization function can cause two genuinely different values to be treated as equal.

## 19. Currency: Do Not Reconcile Using Floating-Point

Wrong in terms of semantic precision:

~~~text
source amount = 0.1 + 0.2
target amount = 0.3
Compare raw IEEE-754 double bits
~~~

Binary floating-point cannot represent many decimal fractions exactly.

Prefer:

- **Integer minor units** per contract (and the exact unit of each currency).
- `BigDecimal` with explicit scale/currency rules.
- No silent rounding during migration.
- Range/overflow checks.
- Summing per currency rather than adding different currencies together.

For example, a source amount of `125000` in minor units and a target of `125.000` in another unit **cannot be compared directly** without defining the conversion.

### Business Money Check

\[
\sum_{\text{tenant,currency}}SourceAmount
=
\sum_{\text{tenant,currency}}TargetAmount
\]

Matching monetary totals is a complementary invariant, **not a substitute for comparing each transaction**.

## 20. Time, Timezones, and Precision

Source:

~~~text
2026-11-14T03:30:00.000Z
~~~

Target:

~~~text
2026-11-14T10:30:00+07:00
~~~

Both strings represent the exact same instant. Direct string comparison will report a false mismatch.

### Rules

- Compare `Instant` values after explicitly parsing timezone/offset.
- If the domain uses a local date (check-in date), preserve **local date semantics** rather than forcing everything into a UTC instant if the meaning differs.
- Document precision: milliseconds, microseconds, nanoseconds; avoid accidental truncation or rounding.
- When source and target store different resolutions, define a tolerance and prove it does not break business rules.
- Test DST/timezone conversions for local dates and times.

Do not use a vague "±1 day" tolerance to hide timezone bugs in booking dates.

## 21. Null, Missing, and Default Values

Three states:

~~~json
{"phone":null}
~~~

~~~json
{}
~~~

~~~json
{"phone":""}
~~~

can carry different meanings:

- Null: known to have no value.
- Missing: field was never declared / does not apply.
- Empty string: user entered blank input or a valid value depending on the schema.

A migration that assigns a default of `false` to a missing boolean can alter the meaning between **unknown vs false**.

### Writing the Contract

| Field | Source Semantics | Target Mapping |
| --- | --- | --- |
| `deletedAt` | Missing or null means active | Preserve distinction if needed |
| `phone` | Optional | Do not coerce empty to null unless allowed |
| `discount` | Missing means not yet calculated | Do not default to 0 if domain differs |
| `currency` | Required | Reject when missing |
| `version` | Monotonic | Do not reset to 1 on import |

**Canonicalization may merge two states only when the domain owner confirms they are equivalent.**

## 22. String Normalization, Unicode, and Case

For example:

~~~text
"Café" (composed)
"Café" (decomposed combining mark)
~~~

Two strings look identical, yet their Unicode code points differ. Depending on the domain, you may normalize to NFC before comparison.

However:

- Emails/usernames have their own case/normalization policies.
- Passwords, cryptographic identifiers, and opaque tokens **must not be normalized arbitrarily**.
- Collation/sort order can differ between databases.
- Whitespace, diacritics, and locale may carry real meaning.
- Changing key normalization risks collisions between two previously distinct keys.

**Before normalizing keys, check for collisions**: mapping two source IDs to a single target ID loses data even if counts are adjusted to look right.

## 23. Arrays, Sets, and Ordering

Source:

~~~json
{"amenities":["wifi","pool"]}
~~~

Target:

~~~json
{"amenities":["pool","wifi"]}
~~~

If `amenities` is a **set of features**, they may be treated as equivalent after sorting and deduplicating according to the rule. If an array contains **event history, ordered itinerary, or transaction lines**, order is part of the data and must not be sorted arbitrarily.

Similarly, duplicate array elements may or may not carry meaning:

- Tags: duplicates usually carry no extra meaning.
- Cart items: duplicate line items may represent multiple intents.
- Ledger: duplicate transactions must never be silently dropped.

The comparison contract must specify set/list/multiset semantics for each field.

## 24. Schema Evolution and Intentional Transformation

Source:

~~~json
{
  "totalPrice": "125000",
  "country": "VN"
}
~~~

Target:

~~~json
{
  "amountMinor": 125000,
  "currency": "VND",
  "countryCode": "VN"
}
~~~

Different field names and types do not necessarily mean different data. You need a **versioned mapping**:

~~~text
target.amountMinor = strictParseInteger(source.totalPrice)
target.currency    = "VND" only if source domain guarantees VND
target.countryCode = validatedIsoCode(source.country)
~~~

### Do Not Assign Defaults Without Evidence

If the source contains multiple currencies, defaulting every record to VND can make counts and keys match while corrupting monetary values. Every transformation must define input assumptions, error policies, overflow/range checks, and expected examples.

## 25. Hashing a Record After Canonicalization

Suppose the canonical payload is:

~~~text
Key: T1/R101
Status: CONFIRMED
AmountMinor: 125000
Currency: VND
Version: 7
~~~

Compute SHA-256 over **stably encoded bytes**:

\[
h(k)=SHA256(Canonical(k,value))
\]

For each key on both sides:

~~~text
sourceKey == targetKey?
sourceHash == targetHash?
~~~

Hashing detects differences efficiently, but:

- Hash equality is not an absolute proof of business correctness.
- Hash collisions remain theoretically possible.
- Two identically wrong records on source and target will still match by hash.
- If canonicalization omits an important field, the hash will not detect differences in that field.
- Do not write raw PII/secrets to logs merely to investigate hash mismatches.

## 26. Canonical Serialization Must Be Unambiguous

Wrong string concatenation:

~~~text
fields ["ab", "c"] → "abc"
fields ["a", "bc"] → "abc"
~~~

Two distinct records produce the same string **even before hashing**. Use a canonical format with escaping or length-prefixing.

Length-prefix example:

~~~text
["ab","c"] → "2:ab1:c"
["a","bc"] → "1:a2:bc"
~~~

For nested objects/arrays, use explicit type tags and recursive serialization rules rather than a language/locale-dependent `toString()`.

## 27. Bucketed Hashing and Merkle Trees

With billions of records, reading and comparing every record over the network is expensive. You can:

1. Partition the keyspace into buckets with deterministic boundaries.
2. Compute a count and deterministic digest for each bucket.
3. Compare bucket-level digests.
4. Drill down only into mismatched buckets.

~~~text
                  Root digest
                /             \
          Bucket group A      Bucket group B
            /     \            /     \
           A1     A2          B1      B2
                 mismatch!
                    |
            Compare individual keys
~~~

A **Merkle tree** is one way of organizing digests hierarchically to localize divergence; many implementation details around key ordering, hashing, versioning, and dynamic data require dedicated design.

### Be Careful with Simple Aggregation

Do not XOR hashes without accounting for duplicates: two identical copies cancel out under XOR, masking certain discrepancies. A more reliable set digest includes counts, unique-key rules, stable ordering/commit cutoffs, and ambiguity resistance.

## 28. Sampling: Useful but Insufficient for Critical Data

A random sample of 1,000 out of one million records can easily miss a rare yet severe discrepancy.

Sampling is well suited for:

- Testing transformation mappings early.
- Monitoring ongoing health between full scans.
- Exercising diverse query shapes.
- Detecting systemic corruption.

However, if the business requires **zero missing transactions**, you need full-keyspace reconciliation or a complete mechanism with equivalent evidence for critical records—not sampling alone.

### Stratified Sampling

Sample across tenants, data ages, statuses, record sizes, numeric edge cases, nested arrays, and hot/cold partitions. Purely uniform random sampling can miss small, high-risk cohorts.

## 29. Combining Count, Checksum, and Full-Diff Checks

A pipeline can follow this shape:

~~~text
Stage A: Scope + watermark completeness
   |
   v
Stage B: Exact counts by bucket
   |
   v
Stage C: Distinct keys + duplicate detection
   |
   v
Stage D: Bucket digests
   |
   +→ match → record evidence
   |
   +→ mismatch → key-level diff and canonical value compare
   |
   v
Stage E: Cross-record business invariant checks
   |
   v
Acceptance / remediation decision
~~~

**A hash mismatch is not where reporting stops.** You must be able to emit affected keys and mismatch types so they can be repaired accurately and explained to the domain owner.

## 30. Business Rules: An Indispensable Reconciliation Layer

Two systems can hold **the exact same documents**, yet the documents no longer satisfy business rules because migration broke relationships or consumers produced side effects:

- Booking is confirmed, but inventory was not properly reserved.
- A payment was captured twice.
- Loyalty points were credited extra times due to event replay.
- An expired voucher was resurrected.
- Ledger totals differ from the sum of transactions.
- Booking state violates workflow rules.
- Search projection advertises available capacity while the authority is sold out.

The business-invariants layer must be implemented as queries/validators independent of record hashes.

## 31. The "No Double Booking" Invariant

For example, a room has a capacity of 1 per day:

\[
ConfirmedAllocations(room,date)\le Capacity(room,date)
\]

This is a **business condition that must be enforced at the authority**, not merely a report to inspect afterward. Reconciliation can detect violations:

~~~text
room=R1, date=2026-11-20
source CONFIRMED allocations = 1
target CONFIRMED allocations = 2
physical capacity = 1
~~~

If the target has two bookings for the same slot, cutover must not proceed even if cluster-wide counts match.

### What to Verify

- Full inventory key: resource + date/time + tenant if applicable.
- Which statuses actually hold inventory?
- Hold/expiry/reservation window.
- Idempotency key for an intent.
- Concurrent writes and conditional transactions.

Do not make decisions based solely on eventual search/cache data; the business authority must decide.

## 32. Ledgers and Monetary Totals by Currency

Source and target example:

| Tenant | Currency | Source amountMinor sum | Target amountMinor sum |
| --- | --- | ---: | ---: |
| T1 | VND | 25.400.000 | 25.400.000 |
| T2 | VND | 11.300.000 | 11.250.000 |
| T3 | USD | 320.00 | 320.00 |

T2 differs by 50,000 (illustrative units). Yet even for T1 where totals match, you still must compare **individual transaction/payment IDs**: one +100,000 transaction and another -100,000 error can cancel each other out.

### Rules

- Sum separately by currency and tenant/account.
- Explicitly define signed amounts, refunds, voids, and chargebacks.
- Never mix VND and USD using an arbitrary exchange rate.
- Check transaction uniqueness and event idempotency.
- For money, prefer integer minor units / exact decimals and an immutable audit ledger.

**Aggregate sums are a strong signal, but they do not replace identity-level reconciliation.**

## 33. Cross-Record Referential Rules in NoSQL

NoSQL stores may not enforce foreign keys:

~~~text
Reservation
  listingId = L101
  customerId = U101
  paymentRef = P101
~~~

Checks:

- Does `listingId` reference a valid resource?
- Does `customerId` belong to the right tenant?
- Is `paymentRef` unique and in a valid state?
- Are parent/child counts accurate after denormalization?
- Does a CANCELLED booking still hold an active allocation in violation of policy?

If a migration splits one booking table into multiple documents/materialized views, **document counts cannot be compared 1:1 between source and target**. Reconcile by **business entities and relations**.

## 34. Verifying State Workflows

A workflow:

~~~text
PENDING → CONFIRMED → COMPLETED
    |          |
    +→ CANCELLED
~~~

Not every transition is valid. Check:

- Is the target status within the enum/transition contract?
- Does `version` increase monotonically per aggregate?
- Did a CANCELLED booking revert to PENDING due to out-of-order CDC?
- Do transitions have plausible timestamps/actors?
- Did a duplicate event trigger a side effect twice?

A record whose source and target share the same status but whose version is lower than the expected watermark may be hiding a **lost update** after migration.

## 35. TTL, Soft Deletes, and Retention

Source:

~~~json
{
  "reservationId":"R101",
  "deletedAt":"2026-11-14T08:00:00Z"
}
~~~

Target:

~~~text
No item exists because deletion was applied.
~~~

Both representations can be equivalent if the target contract specifies hard delete and CDC applied it properly. However, you must distinguish:

- User-requested deletion.
- Business soft delete.
- Valid TTL expiry.
- Compliance purge.
- Bad delete / accidental cleanup.

**Do not treat "missing" as an error** when target policy requires deleting that record; equally, do not resurrect an expired record just to make counts match.

## 36. Tombstones and Timestamps in Cassandra

In Cassandra/wide-column stores, deletes can create tombstones, and values/tombstones are merged according to the engine's timestamp/merge semantics.

Pitfalls:

- Counting rows from storage files does not equal logical live rows.
- TTL can make data unreadable before compaction reclaims physical bytes.
- Old snapshots may contain values shadowed by newer tombstones.
- Rewriting old data with arbitrary timestamps can cause **data resurrection** or overwrite legitimate writes.
- Unrepaired replicas may observe different states depending on consistency level.

When migrating from or to Cassandra, define the **logical read contract, TTL/tombstone semantics, and timestamp scope**. Never use total SSTable row counts as a source-of-truth count.

## 37. DynamoDB: Composite Keys and Streams

DynamoDB is commonly modeled with a partition key, optionally paired with a sort key. During reconciliation:

- Compare the **full primary key**, not just `pk` if the table has an `sk`.
- Distinguish multiple entity types in a single-table design.
- Do not rely on table metadata `ItemCount`—which is not real-time exact—as sole final evidence.
- Scans/Queries have capacity costs and page limits; handle pagination completely.
- Eventually consistent reads can surface temporary mismatches; choose read consistency per API/requirement.
- DynamoDB Streams emit stream records per shard with retention limits; never treat one shard's offset as global.
- Global Tables and multi-region replication carry conflict semantics that require dedicated design.

Reconcile by business IDs/versions and compare the target at a valid source watermark.

## 38. MongoDB: Counts, Change Streams, and Documents

A MongoDB workflow:

1. Define collection/query scope and soft-deleted states.
2. Choose a snapshot/cutoff compatible with the topology and write concerns.
3. Use a count with exact query semantics, not just an estimate.
4. Read documents by stable `_id`/business key and deterministic projection.
5. Normalize BSON types: Decimal128, ObjectId, dates, arrays, null/missing.
6. Reconcile indexes and query behavior post-migration, not only persisted values.
7. Track change streams along with resume tokens and retention if CDC is used.

### BSON Differs from JSON

MongoDB BSON has distinct types; stringifying to standard JSON can lose type and precision information. Canonicalization must preserve the actual values required by the business rather than coercing every number/date into arbitrary strings.

## 39. Redis, Cache, and Search: Do Not Misapply 1:1 Counts

Redis cache:

~~~text
Source DB has 1,000,000 listings.
Redis currently caches 50,000 hot listings.
~~~

Redis and DB counts **do not need to match** when the cache is permitted to hold a subset.

Search index:

~~~text
One listing → one denormalized document plus nested fields.
Some listings intentionally excluded from search.
~~~

A count difference may be entirely valid under projection rules.

### Contract for Derived Stores

- Which authoritative entities **must appear**?
- Which entities must be **excluded**?
- Which fields/aggregates must match?
- What are the freshness SLO and version watermark?
- When the source deletes, within what bound must the target remove the record?
- Can it be rebuilt from the source?

Do not treat Redis or search as an authority in place of the booking source database when semantics forbid it.

## 40. Reconciling Materialized Views and Denormalization

Suppose the source has:

~~~text
Booking R101
  3 line items
  2 guests
~~~

Target:

~~~text
booking-summary:R101
booking-lines:R101:1..3
guest-view:R101:1..2
~~~

Source count=1, target count=6. This is not a mismatch if the mapping is designed as one-to-many.

### How to Check

1. Reconcile the **aggregate booking identity**.
2. Verify child counts of 3 and 2.
3. Verify foreign-key-like references.
4. Verify that the summary total equals `sum(lines)`.
5. Verify that duplicated denormalized fields are consistent.
6. Verify that the source version has been applied by the projection.

Build a **logical reconciliation view** instead of comparing physical document counts directly.

## 41. Dual-Write and Outbox: Avoiding Two Sources of Truth

An early migration phase might do:

~~~text
Java service
    |
    +→ write Source
    |
    +→ write Target
~~~

Risks:

- Source write succeeds, target times out.
- Target write succeeds, source times out.
- The two writes apply in different orders.
- Retries cause duplicates.
- Cross-store transactions typically lack native atomicity.

### Recommended Approaches

- One clear authority, with target updated via CDC/outbox.
- Event IDs/idempotency.
- Frequent reconciliation.
- Version guards on the target.
- Recording an unknown-outcome state for write timeouts.
- If dual-write is unavoidable, design compensation and distinguish partial-success states.

**Dual-write does not automatically provide cross-database exactly-once guarantees**, even if both APIs return success most of the time.

## 42. Classifying Discrepancies by Root Cause

| Type | Example Cause | Next Step |
| --- | --- | --- |
| MISSING | CDC gap, failed insert, wrong filter | Guarded replay/repair |
| EXTRA | Bad delete propagation, filter mismatch | Verify legitimacy before deleting |
| DUPLICATE | Missing unique key/idempotency | Reconcile business identity |
| VALUE_MISMATCH | Mapping/rounding/truncation | Fix transform and reprocess |
| STALE_VERSION | CDC lag/out-of-order | Wait/catch-up, then compare |
| TYPE_MISMATCH | Integer/decimal/timestamp encoding | Canonicalize and validate |
| TTL_MISMATCH | Different expiry policy | Compare intended state as-of cutoff |
| WRONG_TENANT | Key mapping/cross-tenant bug | Security incident + stop cutover |
| INVARIANT_FAILURE | Double booking, ledger mismatch | Stop cutover, domain review |
| INDETERMINATE | Missing watermark/evidence | Gather evidence, do not auto-pass |

"Mismatch" is a technical state; **conclusions must be based on discrepancy type and business impact**, not merely the percentage of differing records.

## 43. Java 17: Independent Record Reconciliation Lab

The program below **runs standalone on Java 17**, requiring no NoSQL libraries or network connections. It compares booking lists from source and target, canonicalizes several fields, and detects duplicate raw business keys, missing, extra, and value mismatches. This lab assumes data has already been extracted at **the same logical watermark** and does not handle CDC itself.

Create `BookingReconciliationDemo.java`:

~~~java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.SortedMap;
import java.util.TreeMap;
import java.util.TreeSet;

public final class BookingReconciliationDemo {
    record Key(String tenantId, String reservationId)
            implements Comparable<Key> {
        @Override
        public int compareTo(Key other) {
            int first = tenantId.compareTo(other.tenantId);
            return first != 0 ? first
                    : reservationId.compareTo(other.reservationId);
        }

        @Override
        public String toString() {
            return tenantId + "/" + reservationId;
        }
    }

    record Booking(
            Key key,
            String status,
            BigDecimal amount,
            String currency,
            long version,
            boolean deleted) {}

    static SortedMap<Key, Booking> indexLive(
            List<Booking> rows, String label) {

        SortedMap<Key, Booking> index = new TreeMap<>();
        for (Booking booking : rows) {
            // Contract of this demo: exclude deleted state.
            if (booking.deleted()) {
                continue;
            }

            Booking duplicate = index.putIfAbsent(
                    booking.key(), booking);
            if (duplicate != null) {
                throw new IllegalArgumentException(
                    label + " duplicate key " + booking.key());
            }
        }
        return index;
    }

    static String field(String text) {
        // Length prefix prevents ["ab","c"] and
        // ["a","bc"] from serializing the same way.
        return text.length() + ":" + text;
    }

    static String canonical(Booking b) {
        String status = b.status()
                .trim().toUpperCase(Locale.ROOT);
        String currency = b.currency()
                .trim().toUpperCase(Locale.ROOT);
        String amount = b.amount()
                .stripTrailingZeros().toPlainString();

        return field(status)
                + field(currency)
                + field(amount)
                + field(Long.toString(b.version()));
    }

    static String sha256(String input) {
        try {
            byte[] bytes = MessageDigest
                    .getInstance("SHA-256")
                    .digest(input.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }

    static boolean domainValid(Booking booking) {
        // Illustrative invariant only.
        return switch (booking.status().toUpperCase(Locale.ROOT)) {
            case "CONFIRMED" ->
                    booking.amount().compareTo(BigDecimal.ZERO) > 0;
            case "CANCELLED" -> true;
            default -> false;
        };
    }

    static void reconcile(
            List<Booking> sourceRows,
            List<Booking> targetRows) {

        SortedMap<Key, Booking> source =
                indexLive(sourceRows, "source");
        SortedMap<Key, Booking> target =
                indexLive(targetRows, "target");

        Set<Key> allKeys = new TreeSet<>();
        allKeys.addAll(source.keySet());
        allKeys.addAll(target.keySet());

        int match = 0;
        int missing = 0;
        int extra = 0;
        int mismatch = 0;
        int invalid = 0;

        System.out.println("SOURCE_COUNT=" + source.size());
        System.out.println("TARGET_COUNT=" + target.size());

        for (Key key : allKeys) {
            Booking s = source.get(key);
            Booking t = target.get(key);

            if (s == null) {
                extra++;
                System.out.println("EXTRA " + key);
                continue;
            }
            if (t == null) {
                missing++;
                System.out.println("MISSING " + key);
                continue;
            }

            if (!domainValid(s) || !domainValid(t)) {
                invalid++;
                System.out.println("INVALID_DOMAIN " + key);
            }

            String left = sha256(canonical(s));
            String right = sha256(canonical(t));

            if (left.equals(right)) {
                match++;
                System.out.println("MATCH " + key);
            } else {
                mismatch++;
                System.out.println("DIFFERENT " + key
                        + " source=" + canonical(s)
                        + " target=" + canonical(t));
            }
        }

        System.out.printf(
                "MATCH=%d MISSING=%d EXTRA=%d"
                + " DIFFERENT=%d INVALID=%d%n",
                match, missing, extra, mismatch, invalid);
    }

    public static void main(String[] args) {
        List<Booking> source = List.of(
            new Booking(new Key("T1", "R1"),
                "CONFIRMED", new BigDecimal("125000.00"),
                "VND", 4, false),
            new Booking(new Key("T1", "R2"),
                "CONFIRMED", new BigDecimal("80000"),
                "VND", 2, false),
            new Booking(new Key("T2", "R3"),
                "CANCELLED", new BigDecimal("200000"),
                "VND", 5, false),
            new Booking(new Key("T2", "R0"),
                "CANCELLED", new BigDecimal("0"),
                "VND", 3, true));

        List<Booking> target = List.of(
            new Booking(new Key("T1", "R1"),
                "confirmed", new BigDecimal("125000"),
                "vnd", 4, false),
            new Booking(new Key("T1", "R2"),
                "CONFIRMED", new BigDecimal("75000"),
                "VND", 2, false),
            new Booking(new Key("T2", "R4"),
                "CANCELLED", new BigDecimal("200000"),
                "VND", 1, false));

        reconcile(source, target);
    }
}
~~~

Compile and run:

~~~bash
javac BookingReconciliationDemo.java
java BookingReconciliationDemo
~~~

Expected output according to program logic:

~~~text
SOURCE_COUNT=3
TARGET_COUNT=3
MATCH T1/R1
DIFFERENT T1/R2 ...
MISSING T2/R3
EXTRA T2/R4
MATCH=1 MISSING=1 EXTRA=1 DIFFERENT=1 INVALID=0
~~~

### Takeaways

- Source and target both have a count of 3, yet only one business key matches.
- `125000.00` and `125000` are treated as equivalent under the defined decimal rule.
- Status and currency are case-normalized **for this lab only**; a real production system must confirm its policy.
- R0 with `deleted=true` is excluded per the illustrative projection contract.
- The program detects duplicate raw keys (among live records) instead of silently overwriting entries in the map.

### Limitations

- The dataset is small and loaded entirely into RAM. Production requires streaming/pagination/bucket checkpoints.
- The canonical hash omits customer, room, payment, timestamps, and cross-record rules; the contract must be expanded.
- Equal source/target watermarks are not proven here.
- API errors, partial scans, retries, and network partitions are not handled.
- It performs no repair, computes no per-tenant monetary sums, and checks no actual inventory capacity.
- Matching hashes do not guarantee source data is correct; a validator independent of both stores may be needed.

## 44. From Lab to Billions of Records

You should not hold an entire table in a `Map<Key,Record>` when dealing with billions of keys. A scalable pipeline:

~~~text
Source enumerator -- pages --> Canonical sorted key stream
                           \
                            Merge-join by full business key
                           /
Target enumerator -- pages --> Canonical sorted key stream
                            |
                            v
                    Diff manifest + metrics
~~~

External sorting or partitioned buckets can be used when the two stores do not support the same sort order.

### Operational Requirements

- Stable pagination/resume tokens.
- Retries with backoff without skipping pages.
- Deduplication when rescanning after a failure.
- Checkpoints per bucket/partition.
- Snapshot/watermark consistency.
- Bounded memory, I/O, and egress.
- Avoiding a massive scan that overwhelms production.

A "full table scan" can consume substantial request units/IOPS; establish a capacity budget and consider off-peak windows or replicas if consistency requirements allow.

## 45. Streaming Merge-Join and External Sort

Suppose two files of normalized logical records are **sorted by full key**:

~~~text
Source: A, C, D, G
Target: A, B, D, F
~~~

Merge algorithm:

1. If the two keys are equal, compare canonical values and advance both cursors.
2. If the source key is smaller, record MISSING and advance the source cursor.
3. If the target key is smaller, record EXTRA and advance the target cursor.
4. Continue until both streams are exhausted.

Main comparison complexity: `O(n+m)` once both streams are sorted; upstream sorting cost is separate. There is no need to hold all records in memory—only buffers and checkpoints.

**You must ensure identical key ordering across both systems**, especially regarding collation, Unicode, and binary encoding.

## 46. Bucketed Reconciliation and Incremental Runs

A plan:

~~~text
Bucket = hash(canonicalBusinessKey) mod 1024

For each bucket:
  record source cutoff and target applied watermark
  count rows and distinct keys
  digest sorted keys+values
  deep-diff mismatched buckets
  write immutable evidence
~~~

After the full baseline, incremental runs can focus on:

- Keys changed via CDC.
- Buckets whose digest changed.
- Random/stratified samples of buckets that previously matched.
- High-risk tenants/statuses.

### Warning

Incremental reconciliation cannot catch a **completely dropped CDC event** without periodic full/bucket sweeps or cross-source completeness checks. Schedule periodic full checks commensurate with cost and risk.

## 47. Metrics for Reconciliation

| Metric | Purpose |
| --- | --- |
| `source_count` / `target_count` | Compare counts per bucket |
| `missing_keys_total` | Keys that should exist |
| `extra_keys_total` | Unexpected keys |
| `duplicate_keys_total` | Uniqueness violations |
| `value_mismatch_total` | Same key, different canonical value |
| `business_invariant_failures_total` | Domain violations |
| `unresolved_conflicts_total` | Require manual review |
| `source_cutoff_position` | Reconciliation cutoff |
| `target_applied_watermark` | Whether target has caught up |
| `reconciliation_lag_seconds` | Delay to complete reconciliation |
| `repaired_records_total` | Conditionally repaired records |
| `repair_conflicts_total` | CAS mismatches |
| `scan_errors_total` | Errors / pagination gaps |

Do not put individual `reservationId`/`userId` values in metric labels. Store affected keys in a **controlled manifest/log store**, and restrict metric labels to low-cardinality dimensions such as service, entity type, severity, region, and bucket class.

## 48. Detecting Rising Divergence

Repeated reconciliation runs:

~~~text
10:00 mismatched keys = 5
10:10 mismatched keys = 20
10:20 mismatched keys = 200
10:30 mismatched keys = 2,000
~~~

Rapidly rising error counts indicate pipeline drift. To interpret it properly, you must:

- Compare using the same scope and cutoff policy.
- Ensure CDC has caught up.
- Distinguish new discrepancies from unresolved backlog.
- Correlate with deploys/versions and source/target capacity changes.

A useful alert structure:

~~~text
Critical:
  business invariant violation > 0 in critical scope

Warning:
  validated mismatch rate rising for several windows

Info:
  target watermark still catching up after planned backfill
~~~

Specific thresholds depend on business risk; monetary errors or tenant isolation breaches may be **zero-tolerance**, whereas an eventually consistent projection may accept bounded lag.

## 49. Do Not Repair via Blind Overwrite

A diff result:

~~~text
Source reservation R101 version=7
Target reservation R101 version=9
Canonical values differ
~~~

You cannot assume "source wins" if:

- The target is receiving newer legitimate writes.
- The source ceased to be the authority after cutover.
- Version numbers were remapped or there are two writers.
- The difference comes from an intentional transformation.

### Before Repairing

1. Identify who is currently the authority.
2. Inspect the affected key and source/target commit positions.
3. Classify as missing/extra/value/stale/conflict.
4. Check the business effect of the repair action.
5. Record the expected state/version.
6. Use a conditional write/CAS or unique insert.
7. Re-read and verify after applying.
8. Log the repair event, reason, and idempotency key.

**Reconciliation detects and explains discrepancies; repair is a data mutation carrying its own risk, requiring approval and guards.**

## 50. Repair Manifest and Audit

Example:

~~~json
{
  "reconciliationRunId": "recon-531-001",
  "watermark": "W1",
  "entityKey": "T1/R101",
  "discrepancy": "VALUE_MISMATCH",
  "sourceVersion": 7,
  "targetVersion": 6,
  "plannedAction": "CONDITIONAL_UPDATE",
  "expectedTargetVersion": 6,
  "newTargetVersion": 7,
  "approval": "domain-owner-required"
}
~~~

Do not place PII or secrets in the manifest when only keys, field names, hashes, and references are needed.

A sound plan includes:

- Dry-run result.
- Approval/owner.
- Preconditions/expected version.
- Rate limits and batch policy.
- Stop conditions.
- Idempotency/repair ID.
- Rollback/compensation plan.
- Post-condition verification.

## 51. Conditional Repair on MongoDB

Suppose the target has `version=6` and needs to be updated to source version 7. Pseudocode:

~~~javascript
db.reservations.updateOne(
  { tenantId: "T1", reservationId: "R101", version: 6 },
  {
    $set: {
      status: "CONFIRMED",
      amountMinor: 125000,
      currency: "VND",
      version: 7,
      reconciliationId: "recon-531-001"
    }
  }
)
~~~

### What to Check

- Match the exact **full business key** and version.
- Do not use `upsert:true` when the target key exists with a different version.
- `matchedCount=0` indicates a conflict or changed state, not a reason to retry unconditionally.
- If the target already has a higher version, inspect post-cutover writes and authority.
- If atomic changes across multiple docs are required, check actual transaction scope and business invariants.

This is a syntax/methodology example, not a command authorized for direct execution in production.

## 52. Conditional Repair on DynamoDB

Concept:

~~~text
UpdateItem
  Key = (pk, sk)
  ConditionExpression = version = :expected
  UpdateExpression =
    SET status = :status,
        amountMinor = :amount,
        version = :newVersion
~~~

For a missing record confirmed to require creation, use `PutItem` with `attribute_not_exists(pk)` matching the table's full-key uniqueness semantics rather than overwriting an existing item.

### Notes

- `ConditionalCheckFailedException` may indicate a conflict from a concurrent write; re-read and reconcile rather than removing the condition.
- API timeouts have unknown outcomes; retries require idempotency/rechecking.
- Transactions have limits on operations/items and service semantics.
- Streams/Global Tables may propagate repair writes to downstream consumers/regions; ensure side effects are not duplicated.

## 53. Repairing Cassandra, Redis, and Search

### Cassandra

- Respect timestamps/tombstones, TTLs, and read/write consistency.
- Use versions/LWT if the business contract requires CAS and the engine supports it within that scope.
- Do not load old SSTables or force timestamps just to "overwrite to match the source."
- Data repair does not replace replica anti-entropy repair.

### Redis

- If it is only a cache: prefer invalidation/rebuilding from the authority.
- Do not restore old snapshots with `REPLACE` over keys holding valid newer values.
- If Redis is primary, compare full keys/types/TTLs and protect atomic mutations.

### Search Index

- Prefer rebuilding the projection from source + CDC catch-up.
- Build a new index and perform an alias cutover after validation.
- Measure query-visible freshness and excluded-record rules.
- Do not treat equal document count with the source as acceptance if the projection fans out or filters records.

**Choose the repair method based on the target's role and the storage engine's guarantees.**

## 54. Bulk Repair: Canary and Stop Conditions

A workflow:

~~~text
Approved discrepancy manifest
        |
        v
Canary 10–100 keys
        |
        v
Verify value + version + invariants + CDC
        |
        v
Bounded batches
        |
        v
Monitor p99, throttling, conflicts, lag
        |
        +→ If unsafe: PAUSE
        |
        v
Complete and final reconciliation
~~~

Canary and batch counts are illustrative; actual values depend on capacity and risk profile.

### Stop When

- Conflict count is abnormally high.
- Query/DB latency exceeds SLO and cannot be throttled down.
- Target watermark stops advancing.
- An invariant violation or cross-tenant anomaly occurs.
- Repaired records trigger duplicate external side effects.
- Manifest/approval no longer matches scope.
- Ability to roll back or reconcile is lost.

Never re-run a repair job "just to be safe" unless you know it is idempotent.

## 55. Cutover Decision Gate

A **cutover gate** may specify:

~~~yaml
cutoverGate:
  sourceSnapshot: "valid and reproducible"
  cdcContinuity: "no confirmed gaps"
  targetWatermark: "caught up to agreed W1"
  keySpace:
    criticalMissing: 0
    criticalExtra: 0
    duplicateBusinessKeys: 0
  values:
    criticalFieldsExactMatch: true
    noncriticalExceptions: "approved and bounded"
  business:
    inventoryViolations: 0
    ledgerReconciliationViolations: 0
    crossTenantLeakage: 0
  performance:
    peakReadWriteSlo: "passed"
  operations:
    rollbackRunbook: "approved"
    monitoringAndOncall: "ready"
  decision:
    domainOwner: "approval-required"
    incidentCommander: "approval-required"
~~~

**This template illustrates criteria**, not default thresholds. Definitions of "critical" and acceptable exceptions must be published prior to migration, not adjusted retroactively just to turn a dashboard green.

## 56. Do Not Let Success Percentages Hide Critical Data

Suppose:

~~~text
Total records: 100,000,000
Mismatch: 100
Match percentage = 99.9999%
~~~

That sounds impressive, yet those 100 mismatches could be **100 payment transactions with wrong monetary amounts** or another tenant's data. You cannot rely solely on an overall percentage.

### Tiering by Severity

| Scope | Acceptance Approach |
| --- | --- |
| Payments, inventory commitments | Zero tolerance for invariant violations |
| User privacy / tenant ownership | Zero tolerance for leakage / unauthorized access |
| Critical booking state | Zero unresolved missing/invalid records |
| Historical analytics | May allow approved bounded exceptions |
| Cache/search eventual projections | Freshness/error budget and rebuild policy |

Set quality gates according to **business impact**, not flattering average numbers.

## 57. Shadow Reads and Query Behavior Comparison

Even when record-level state matches, query behavior can still differ:

~~~text
Source query: available listings for dates X–Y
Target query: same business filter
~~~

Results can diverge due to:

- Index/range/pagination semantics.
- Collation/string comparison.
- Timezone/date boundaries.
- Null/missing filters.
- Sort stability on tied sort fields.
- Eventual consistency on read paths.
- New query bugs.

### Shadow Read

Return the response from the old authority while executing the target query without side effects, then compare the normalized **business result set** as well as SLO latency and cost.

Do not enable shadow reads on destructive/write APIs without protective isolation; bound load and access permissions.

## 58. Dual-Run Before and After Cutover

A progression:

~~~text
Phase 1: Backfill historical state.
Phase 2: Apply CDC and reconcile W0.
Phase 3: Shadow reads + query behavior comparisons.
Phase 4: Freeze/coordinate final authority transition.
Phase 5: Cut over write authority and traffic.
Phase 6: Post-cutover reconciliation + rollback window.
Phase 7: Retire old source only after signoff.
~~~

### Note the Authority Transition Point

After cutover, the old source may stop receiving writes. A new discrepancy **cannot always be fixed by copying source→target**, because the target is now the authority. Clearly record the **authority epoch** and which writes belong to each phase.

## 59. Rollback and Failback Are Not Just Flipping a Flag

If the target has received writes after cutover, routing traffic back to the old source is insufficient if the source lacks those writes.

~~~text
W1 cutover:
  target becomes authority

W2:
  target receives 1,000 legitimate bookings

Rollback:
  source needs safe replay/reconciliation of W1→W2
~~~

Without reverse CDC, dual replication, or export, a rollback can lose data. A rollback plan must:

- Track source/target high-watermarks.
- Transition writes under a safe authority protocol.
- Reconcile keys/values/invariants in the reverse direction.
- Prevent split-brain and duplicate business effects.
- Enforce quiescence/traffic gating if needed.

**The rollback plan must be tested with post-cutover writes**, not merely with a pre-cutover snapshot.

## 60. Sample Reconciliation Report

~~~text
Run ID: recon-531-20261114
Source authority: old-booking-store
Target: new-booking-store
Logical cutoff: W1, all CDC partitions confirmed
Scope: reservations, tenants T1..Tn

Source live entity count:      8,000,000
Target live entity count:      8,000,000
Unique business keys source:   8,000,000
Unique business keys target:   8,000,000

Matches:                       7,999,992
Missing keys:                          2
Extra keys:                            2
Value mismatches:                      4
Duplicate business keys:               0
Critical invariant violations:         1
Unresolved issues:                     9

Decision: NOT READY FOR CUTOVER
Owners: Booking domain and Data Platform
Next action: investigate + conditional repair + rerun
~~~

In this example, counts match and the mismatch fraction is tiny, yet **a single invariant violation** is enough to block cutover under a zero-tolerance policy.

## 61. Runbook: Source/Target Count Mismatch

1. Confirm both sides are counting the same logical entities, scope, and filters.
2. Check source snapshot position and target applied watermark.
3. Check exact vs. estimated counts.
4. Bucket by tenant/partition/time to localize the discrepancy.
5. Check TTL/deletes/soft-delete mapping.
6. Check pagination/scans for skipped pages or duplicate reads.
7. Check CDC errors, DLQs, checkpoints, and gaps.
8. Export missing/extra/duplicate keys.
9. Reconcile canonical values and business invariants.
10. Repair conditionally only after confirming authority and root cause.

Never run commands to "insert extra records to match the total count" or "delete excess target records" without identity and evidence.

## 62. Runbook: Equal Counts but Mismatched Values

1. Ensure the same watermark and that the target has caught up.
2. Pull representative mismatched keys from the manifest.
3. Compare canonical fields, types, and `schemaVersion`.
4. Check timezone, decimal, null/missing, and string normalization.
5. Check transform versions and recent deployments.
6. Check out-of-order events, stale replica reads, and retry effects.
7. Check expected source/target authority epoch.
8. Assess business impact, especially monetary values and statuses.
9. Fix the mapper/replay or apply a CAS-guarded repair.
10. Re-run full bucket checks and cross-record invariants.

If a mismatch stems from a proven intentional schema transform, update the **reviewed/versioned reconciliation contract** rather than simply silencing the checker.

## 63. Runbook: Business Invariant Fails Even Though Hashes Match

1. Confirm validators are not reading from stale search or cache.
2. Verify the business rule itself and the authoritative store.
3. Identify affected entity groups, tenants, and resources.
4. Reconcile inventory/payment/ledger/outbox references.
5. Determine whether the bug pre-existed in the source or was introduced by the migration.
6. If the source was already wrong, **do not treat a target match as a pass**.
7. Halt cutover or isolate critical operations.
8. Design domain-approved compensation rather than blind deletion.
9. Re-validate after remediation and check external side effects outside the database.
10. Document root cause and add regression tests for mappers and validators.

**Successful reconciliation does not mean "target matches source" when the source already violated business rules**. Independent correctness definitions are also required.

## 64. Common Mistakes

| Mistake | Harm | Right Approach |
| --- | --- | --- |
| Comparing only total counts | Missing and extra cancel out | Compare full keyspace and bucket counts |
| Treating estimated counts as exact | False results | Choose exact count semantics |
| Comparing source/target at different times | False mismatches | Common watermark/snapshot |
| Not verifying pagination | Skipped/duplicated pages | Durable checkpoints and page verification |
| Comparing raw JSON bytes | Field order / number format false positives | Canonical logical schema |
| Converting money to double | Precision loss | Integer minor units / BigDecimal |
| Normalizing all strings | Merges distinct IDs | Domain-specific normalization |
| Treating null and missing as always equal | Loss of information | Explicit field contract |
| Ignoring TTL/deletes | Resurrects legitimately deleted data | As-of retention/deletion rules |
| Not checking duplicates | Sets mask duplicates | Raw count + unique key detection |
| Hashing buckets with XOR | Duplicates can cancel out | Deterministic digests and counts |
| Sampling only | Misses rare critical errors | Full audit for critical scopes |
| Comparing only record-by-record | Misses ledger/inventory mismatches | Business invariants |
| Treating CDC received as CDC applied | Target remains stale | Durable applied watermark |
| Blind repair with upsert | Overwrites legitimate writes | CAS / conditional writes |
| Using old snapshot as authority post-cutover | Lost updates | Authority epoch and conflict rules |
| Treating 99.99% match as enough to cut over | Critical errors remain | Severity-based gates |
| Emitting PII records in metrics/logs | Data exposure | Secure manifests and hashes |
| Rolling back via routing switch alone | Loses post-cutover writes | Reverse reconciliation / guards |
| Skipping post-cutover reconciliation | Late drift goes unseen | Continuous checks and signoff |

## 65. Practice Exercises

### Exercise 1 — Equal Counts

Source has A, B, C; target has A, B, D. Both have three records. Identify missing/extra and explain why counts are insufficient.

**Hint:** Missing=C, Extra=D.

### Exercise 2 — Wrong Value

Key T1/R2 has `amountMinor=80000` on source and `75000` on target. Are matching counts and keys enough to pass?

### Exercise 3 — Composite Key

Two tenants both have `reservationId=R100`. Write the full key and explain the danger of comparing only by reservation ID.

### Exercise 4 — Distinct vs. Raw Count

Source has three unique records; target has A, B, B, D. Compute raw count, distinct count, duplicates, missing, and extra.

### Exercise 5 — Bucket Counts

Source and target totals both equal one million, yet tenant T1 is off by +5 and T2 by -5. How should you partition buckets and drill down?

### Exercise 6 — Snapshot Cutoff

Source was read at 10:00 and target at 10:02, with 200 new writes occurring in between. Why is a count delta of 200 not necessarily a migration error?

### Exercise 7 — Watermark

CDC has three partitions with offsets P0=100, P1=200, P2=300. Target has applied up to P0=100, P1=199, P2=350. Has the target caught up to the full cutoff?

**Hint:** P1 is not caught up.

### Exercise 8 — Event vs. Commit Time

An event has an eventTime before 10:00 but committed after 10:05. What risk arises if you cut a snapshot based on eventTime?

### Exercise 9 — Canonical Decimal

Compare `125.00` with `125.0` under BigDecimal numeric equality. Why can `BigDecimal.equals` differ from `compareTo`?

### Exercise 10 — Money

Source uses integer minor units; target uses decimal major units. Define the conversion as well as the overflow and rounding policies.

### Exercise 11 — Timestamp

Do `2026-11-14T03:30:00Z` and `2026-11-14T10:30:00+07:00` represent the same instant? What is the right way to compare them?

### Exercise 12 — Null/Missing

Distinguish `{"phone":null}`, `{}`, and `{"phone":""}`. When can they be normalized to the same state?

### Exercise 13 — Unicode/Case

If you normalize business keys to lowercase and NFC, what collisions could be introduced? What tests do you need?

### Exercise 14 — Arrays

Are amenities `["wifi","pool"]` and `["pool","wifi"]` equivalent? How does that compare to an event history array?

### Exercise 15 — Hash Ambiguity

Why is concatenating `["ab","c"]` into `"abc"` unsafe? Propose a length-prefixed canonical serialization.

### Exercise 16 — Bucket Digest

Design a bucket digest incorporating counts and ordered key/value hashes. Why can plain XOR mask duplicates?

### Exercise 17 — Sampling

You sample 1,000 out of 100 million bookings, and only one record has a wrong monetary amount. Why is sampling insufficient to guarantee correctness?

### Exercise 18 — TTL

The source contains a voucher that expired per policy, and the target has deleted it. Is this a missing-record error?

### Exercise 19 — Cassandra Tombstone

The source uses TTLs/tombstones; an older restored snapshot shows a deleted record. Should you force the target to restore that record?

### Exercise 20 — DynamoDB

A target table uses composite key `(pk,sk)`. Why can comparing `pk` alone or relying on cached `ItemCount` be wrong?

### Exercise 21 — MongoDB/BSON

The source stores Decimal128 and BSON Date. List the risks of JSON-stringifying and hashing without type-aware canonicalization.

### Exercise 22 — Redis Cache

The source has one million bookings while Redis caches only 50,000 hot keys. Why can unequal counts still be correct?

### Exercise 23 — Denormalized Projection

One source booking maps to one summary, three lines, and two guest views. State logical invariants instead of requiring a 1:1 count.

### Exercise 24 — Business Inventory

A room has capacity=1, yet the target holds two confirmed allocations for the same date. Field counts/hashes for individual records might all match. Which business rule must block cutover?

### Exercise 25 — Ledger

Payment amount totals per tenant/currency match, yet one payment is missing and an extra payment has the exact same amount. What additional key must be reconciled?

### Exercise 26 — Version

Source has R101 v7, and target has R101 v9 post-cutover. Why must you not blindly overwrite the target with the old source snapshot?

### Exercise 27 — Dual-Write

The source write succeeds while the target times out. How do you determine the outcome and restore synchronization safely?

### Exercise 28 — Java

Run `BookingReconciliationDemo.java` and explain the four categories MATCH, MISSING, EXTRA, and DIFFERENT. Add a duplicate-key test case and observe how the lab handles it.

### Exercise 29 — Java Canonicalization

Extend the program to compare `customerRef`, local booking dates, and version; specify which fields should be excluded from the canonical hash.

### Exercise 30 — Streaming Scale

Design an external-sort + merge-join pipeline to reconcile one billion records without keeping all keys in RAM. What checkpoints are needed?

### Exercise 31 — Repair

The target is at version 6, the source expected version is 7, and a worker wants to apply it. Write a conditional update that avoids overwriting a concurrent v8 update.

### Exercise 32 — CDC

The target has only received events up to W0, whereas the required cutoff is W1. Should you immediately mark missing/extra keys as permanent failures?

### Exercise 33 — Cutover Gate

99.9999% match, but there is one double booking and one cross-tenant leak. Can cutover proceed if the business owner has not signed off?

### Exercise 34 — Rollback

The target received 1,000 writes after cutover. If you immediately route traffic back to the old source, what can be lost and what must be prepared?

### Exercise 35 — Capstone Exercise

Design reconciliation for a rental system migrating its MongoDB booking authority to DynamoDB while also building a Redis cache and an OpenSearch projection:

1. Define the authority before and after cutover.
2. Specify the logical schema mapping and full business keys.
3. Create a snapshot + CDC watermark plan.
4. Count exact live entities by tenant/status/partition.
5. Detect missing/extra/duplicate keys.
6. Compare values using decimal/timezone/null/array semantics.
7. Use hashes/bucket digests to locate mismatches.
8. Verify monetary, inventory, referential, and lifecycle invariants.
9. Distinguish cache/search projections from the authority.
10. Set cutover gates and a rollback/conditional repair plan.

**Hint:** produce a report containing **watermarks, counts, key-level diffs, canonical value diffs, business invariants, and approvals**, not merely a "migration success" percentage.

## 66. Source–Target Reconciliation Operational Checklist

1. Do you know which database is the authority at every stage of the migration?
2. Do source and target share the same scope, entity types, and full business keys?
3. Are snapshot/CDC commit positions recorded rather than timestamps alone?
4. Does the target applied watermark cover every required partition?
5. Are counts exact or estimated, and is this explicitly documented?
6. Are counts compared by tenant, status, and key range/time bucket?
7. Are distinct keys compared and duplicates detected?
8. Are missing and extra sets clearly identified?
9. Has the canonicalization contract been approved by the domain owner?
10. Are integer/decimal precision, currency, and overflow checked?
11. Are instants/timezones normalized while preserving local date semantics?
12. Are null, missing, empty, and default distinguished?
13. Are list/set ordering semantics understood?
14. Are Unicode/case normalization collisions checked?
15. Do hashes include the exact right business fields?
16. Do bucket digests incorporate counts/key ordering and avoid serialization collisions?
17. Is there a full check for critical entities rather than sampling alone?
18. Are TTL/soft-delete/tombstone rules applied properly?
19. Are source-to-target CDC lag and freshness monitored?
20. Are gaps, out-of-order events, and duplicates detected?
21. Are cross-record invariants such as inventory and ledgers verified?
22. Is customer/tenant ownership verified to prevent cross-tenant leakage?
23. Are shadow-read/query behavior tests run in addition to record equality?
24. Do repairs enforce versions/CAS/unique keys/idempotency?
25. Are dry-run manifests and approvals required before destructive changes?
26. Are canaries, throttling, and stop conditions enforced during repair?
27. Are unresolved conflicts and responsible owners reported?
28. Are SLOs, cost/capacity, and rollback readiness included in the cutover gate?
29. Has rollback been tested with post-cutover writes?
30. Is post-cutover reconciliation scheduled before retiring the source?

## 67. Summary

1. **Reconciliation is a point-in-time logical-state problem**, not just running counts on two arbitrary tables.
2. **Row/record count is only the first layer**; missing, extra, and duplicate keys can cancel out while keeping total counts equal.
3. **You must use full business keys and a common watermark** to avoid mixing tenants or reporting false mismatches while CDC catches up.
4. **Canonicalization defines comparison meaning**: decimals, timezones, null/missing, Unicode, arrays, BSON types, and schema transforms require an explicit contract.
5. **Hashes/checksums isolate divergence quickly but do not replace business verification**, and must be computed from stable serialization.
6. **NoSQL engines differ in data models and consistency**: MongoDB documents/BSON, Cassandra rows/tombstones, DynamoDB composite keys/Streams, Redis caches, and search projections cannot share identical count semantics.
7. **Business invariants are the final gate**: no double booking, monetary/ledger totals, tenant isolation, status transitions, and idempotency must hold even when records match.
8. **Dual-write, snapshot+CDC, and cutover all require an authority/watermark protocol**; never infer migration completion from a single ACK or timestamp.
9. **Repairs must be conditional**, never blind overwrites or upserts; versions/CAS, manifests, dry runs, canaries, and approvals are mandatory safeguards.
10. **Rollback requires reverse reconciliation** to protect legitimate post-cutover writes; switching DNS or connection strings alone will not restore the right state.
11. **Reconciliation must leave auditable evidence** of scope, point in time, counts, keys, values, invariants, exceptions, and owner signoff.
12. **A migration is complete only when the target stores and serves the business domain accurately**, not when two numbers on a dashboard happen to match.

**Practical rule:** before declaring a NoSQL migration successful, prove **"are we comparing the same point in time?", "is the key set complete?", "are values correct under the logical schema?", "do business rules still hold?", and "if something is wrong, will repairing it lose legitimate writes?"**. Only when all five questions are backed by evidence and approved by accountable owners does reconciliation truly protect data integrity.
