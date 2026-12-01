# Verifiable Conversions of Data Types, Keys, and Relationships

## 1. Context: Completing a Migration Does Not Mean the Data Is Correct

A Java application initially stores orders in MongoDB with this structure:

```json
{
  "_id": "O1008",
  "tenant": "shop-a",
  "total": "129.90",
  "created": "14/11/2026 09:30",
  "customer": "C77",
  "items": [
    {"sku": "P10", "quantity": "2"}
  ]
}
```

The new version aims to use integer `totalMinor`, UTC `createdAt`, a composite tenant–order key, and structured references:

```json
{
  "_id": "shop-a|O1008",
  "tenantId": "shop-a",
  "orderId": "O1008",
  "totalMinor": 12990,
  "currency": "USD",
  "createdAt": "2026-11-14T02:30:00Z",
  "customerRef": {
    "tenantId": "shop-a",
    "customerId": "C77"
  },
  "lineItems": [
    {"productId": "P10", "quantity": 2}
  ],
  "schemaVersion": 2
}
```

A script can read all one million documents, write one million new documents, and report `100% complete`. Yet what happens if:

- The string `"129.90"` is converted via `double` and multiplied by 100, resulting in a rounding error?
- Source timestamps lack timezone info, yet the migration assumes UTC?
- Two tenants both have `orderId=O1008`, causing key collisions in the new key format?
- A `customerId` exists in another tenant and gets linked erroneously?
- `items` contains string `"02"` or negative values?
- An order changes state after backfill reads it but before writing to the target?
- `customerRef` switched to the new key format, while the Customer collection still uses the old keys?
- Source has 1,000,000 records and target also has 1,000,000 records, yet 10,000 records were assigned to the wrong tenant?

**Equal counts, a successful job run, and valid file checksums do not prove data correctness.** A migration must prove the target data is equivalent under the business contract, not merely equivalent in byte count.

The lesson **Database NoSQL → Migration and Evolution → Verifiable Conversions of Data Types, Keys, and Relationships** explains how to design transformations that are reproducible, verifiable, and safely recoverable.

---

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish conversions of **data types**, **identifiers/keys**, and **relationships**.
2. Design a migration contract specifying inputs, outputs, preconditions, and handling of anomalous data.
3. Convert currency, integers, decimals, datetimes, enums, `null`, missing fields, and polymorphic data without losing meaning.
4. Generate collision-free, traceable new keys compatible with tenant isolation.
5. Use mapping tables/ledgers to translate foreign references and build new relationships.
6. Evaluate when to embed, reference, denormalize, or materialize read models.
7. Implement backfill, change data capture (CDC), idempotency, checkpoints, and controlled replay.
8. Design an **expand → migrate → verify → cut over → contract** strategy.
9. Verify using invariants, record-level canonical hashes, group aggregates, relationship reconciliation, and mutation tests.
10. Distinguish immediate consistency, eventual convergence, and read states while a migration is in progress.
11. Handle engine-specific risks across MongoDB, DynamoDB, Cassandra, Redis, Elasticsearch/OpenSearch, and graph databases.
12. Prepare canaries, rollbacks, decision audit trails, and recovery runbooks when discrepancies are found.

## 3. Three Categories of Change to Manage Separately

| Category | Before → After Example | Core Risk |
| --- | --- | --- |
| Data type | `"129.90"` → `12990` cents | Loss of precision/semantics |
| Key | `_id="O1008"` → `(tenantId, orderId)` | Collisions, inability to locate records |
| Relationship | `customer="C77"` → reference/embedded snapshot | Wrong or orphan references |
| Structure | `items[]` → `order_items` | Missing, duplicate, or reordered items |
| Partitioning | shard by time → shard by tenant | Key distribution, routing, hotspots |
| Read model | normalized records → projection | Stale data, out-of-sync updates |
| Data permissions | shared table → per-tenant namespace | Data leakage during conversion |

A single migration may touch multiple categories, yet **each category needs its own set of invariants and checks**.

### 3.1. Form Changes Must Not Arbitrarily Alter Semantics

Converting `total` from string to integer is a representation change. Changing from "pre-tax price" to "post-tax price", however, is a **business rule** change, not a mere data cast.

Keep the two clearly separate so *schema migration* is never conflated with *business recalculation*.

## 4. What Does "Verifiable" Mean?

A transformation $T$ takes source state $S$ and produces target state $D$:

\[
D = T(S, C)
\]

Where $C$ is a pinned **migration context**: code version, schema, timezone, currency rules, key mappings, data cutoff, and error-handling policy.

A migration is verifiable when we can define predicates:

\[
I_1(S,D)=\text{true}
\]

\[
I_2(S,D)=\text{true}
\]

\[
\cdots
\]

For example:

```text
Every valid source Order maps to exactly one target Order.
totalMinor accurately reflects the source total and currency.
Tenant ownership remains unchanged.
Every customerRef points to a Customer in the same tenant.
No extra target records exist without valid provenance.
All changes occurring after the snapshot are applied in the right version/order.
```

### 4.1. Bytes Need Not Match Identically

Source holds `"129.90"` and target holds `12990`; raw JSON hashes differ completely. Compare **contract-normalized data** or verify invariants, rather than comparing raw file bytes.

### 4.2. Do Not Trust Only That the Script Ran

Checks must rely on evidence as independent as possible:

- Mapping ledgers and source snapshot/CDC checkpoints.
- Source and target reads.
- Count reconciliations by tenant/partition.
- Canonical domain representations.
- Reference and uniqueness checks.
- Restore/rollback rehearsal results.
- Audits and exception quarantine.

## 5. Migration Scope: Pinpoint Exact Data and Time Boundaries

A planning manifest:

```yaml
migration:
  id: orders-v1-to-v2
  source:
    system: mongodb
    collection: orders_v1
    logicalSnapshot: recovery-point-C
  target:
    system: mongodb
    collection: orders_v2
  codeVersion: migration-2.4.0
  dataContractVersion: 2
  businessRulesVersion: money-2026-11
  timezonePolicy: tenant-timezone-at-order-creation
  keyFormatVersion: 2
  cdcStartReference: checkpoint-C
  failureMode: quarantine-invalid-records
  verification:
    requireZeroUnmappedValidRecords: true
    requireZeroCrossTenantReferences: true
    requireExactMoneyMinorUnits: true
```

This is an illustrative structure only, not a built-in MongoDB manifest.

### 5.1. Questions to Lock Down

- Migrate full history or only active data?
- Are deleted/tombstone/TTL records in scope?
- How is data changing during backfill handled?
- Are there multi-tenant and region-specific policies?
- Must indexes, projections, and event history migrate too?
- Does the target immediately become the source of truth?
- Does cutover support rollback after the target accepts writes?

## 6. Inventory Source Data Before Defining Transformations

In NoSQL, schemas can vary across records within the same collection:

```json
{"total":"129.90","created":"2026-11-14"}
{"total":129.9,"created":1731547800000}
{"total":{"amount":"129.90","currency":"USD"}}
{"total":null,"created":null}
{"created":"invalid-date"}
```

Before migrating, measure:

- Record counts by `schemaVersion` or shape.
- Missing/null/empty rates.
- Actual value types observed per field.
- String lengths, precision, overflow risks.
- Timezone/locale distributions.
- Duplicate business IDs.
- Cardinality and foreign-reference coverage.
- Cross-tenant anomalies.
- Tombstoned/deleted records.
- APIs or jobs still writing old formats.

### 6.1. Do Not Infer Schema from the First Few Samples

A collection of one million records may contain 0.01% unusual legacy data. Sampling must uncover critical outliers; where absolute guarantees are required, full-scope validation is needed.

### 6.2. Track Both Rates and Absolute Counts

`0.01%` errors across 100 million records is 10,000 records. Track `invalid_count`, `affected_tenants`, `invalid_types`, and business impact.

## 7. Conversion Contract: Preconditions, Transformations, Postconditions

Each important field should have a table:

| Source | Valid Precondition | Target | Invariant |
| --- | --- | --- | --- |
| `total` string | Decimal, non-negative, scale matches currency | `totalMinor` long | Monetary value unchanged |
| `created` | Parseable with grounded timezone | `createdAt` UTC Instant | Same instant in time |
| `status` | Within supported enum mapping | Standard enum | No silent status alteration |
| `tenant` | Tenant exists/verified | `tenantId` | Ownership unchanged |
| `customer` | Lookup key in matching tenant | `customerRef` | No cross-tenant reference |
| `items[].quantity` | Integral, valid range | Integer | Quantity unchanged |
| `_id` | Canonical old ID | New key | One-to-one or explicit merge policy |

### 7.1. No Policy Means No Guessing

If `created="14/11/2026 09:30"` lacks a timezone and the tenant also lacks timezone history, **exact UTC cannot be inferred** from the data alone. A sound migration quarantines it, consults an authoritative source, or applies an approved business rule—never silently appending `Z`.

### 7.2. Specify Behavior for Invalid Data Too

Three strategies:

1. **Reject/halt:** stop when a critical invariant is violated.
2. **Quarantine:** store reference, reason, and source version for resolution.
3. **Explicit repair:** fix according to an approved, audited mapping.

Never silently replace unparseable values with `0`, `UNKNOWN`, or a default tenant.

## 8. Numeric Types: Decimal, Floating-Point, and Integer

Monetary data should not be converted via uncontrolled binary floating-point arithmetic:

```java
double amount = Double.parseDouble("0.29");
long cents = (long) (amount * 100);
```

`double` values cannot represent many decimal numbers exactly; casting to `long` risks losing fractional units due to precision error.

### 8.1. Use Decimal with Transparent Rounding Policies

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class MoneyConverter {
    public static long usdToCents(String amountText) {
        BigDecimal amount = new BigDecimal(amountText);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }

        BigDecimal cents = amount.movePointRight(2)
            .setScale(0, RoundingMode.UNNECESSARY);

        return cents.longValueExact();
    }
}
```

`UNNECESSARY` enforces exact alignment with minor units; `"12.345"` is rejected rather than silently rounded to `"12.35"`.

### 8.2. Currencies Do Not Always Have Two Decimal Places

Minor unit digits depend on currency and payment policy. Never assume every currency has `scale=2`; also account for business-rule versions if currency metadata changes.

### 8.3. Integer Overflow

32-bit `int` and 64-bit `long` have limits. Oversized values must be detected, never wrapped. Use `intValueExact()`/`longValueExact()` after scale checks.

## 9. Converting from BSON/JSON Numbers: Do Not Assume Every Number Is `double`

MongoDB has types such as Int32, Int64, Double, and Decimal128. Other JSON parsers may turn large numbers into `Double`, losing significant digits.

### 9.1. Safety Rules

- Document the source type explicitly.
- For `Decimal128`, retrieve exact decimal values via the proper API.
- For decimal strings, parse directly with `BigDecimal`.
- For historical floats/doubles, consult the contract: accept approximation or reconcile against the exact origin.
- Never pass long IDs through JavaScript `Number` if they exceed the safe integer range.
- Choose a target type with sufficient capacity.
- Test boundary and out-of-range values.

### 9.2. Precision Loss Example

A 64-bit integer like `9007199254740993` cannot be represented exactly as IEEE-754 double precision in many JSON/JavaScript pipelines. If it is a business ID or monetary amount, routing through `double` causes collisions or incorrect values.

## 10. Datetime Conversion: Instant, LocalDateTime, and Timezones

These values carry different meanings:

```text
2026-11-14T09:30:00Z
2026-11-14T09:30:00+07:00
14/11/2026 09:30
2026-11-14 (date only, no time)
1731547800000 (epoch? seconds? milliseconds?)
```

### 10.1. Distinguish Time Representations

- **Instant:** an absolute point in time.
- **LocalDate:** calendar date in a business context.
- **LocalDateTime:** local wall-clock time without a timezone.
- **OffsetDateTime:** date-time with a fixed offset.
- **ZonedDateTime:** date-time with regional timezone rules.

Never turn a `LocalDate` into an `Instant` at 00:00 UTC without checking the contract.

### 10.2. Parsing in Java with an Explicit Timezone

```java
import java.time.*;
import java.time.format.DateTimeFormatter;

public final class LegacyTimeConverter {
    private static final DateTimeFormatter LEGACY =
        DateTimeFormatter.ofPattern("dd/MM/uuuu HH:mm");

    public static Instant toInstant(
            String raw,
            ZoneId verifiedSourceZone) {

        LocalDateTime local = LocalDateTime.parse(raw, LEGACY);
        return local.atZone(verifiedSourceZone).toInstant();
    }
}
```

This example uses `atZone`, which applies Java's default resolution rules if a timestamp falls inside a DST gap/overlap. When business rules forbid auto-resolving ambiguity, **check valid offsets/gaps and quarantine** instead of defaulting to one offset.

### 10.3. Do Not Guess Epoch Units

`1731547800` may be seconds; `1731547800000` may be milliseconds. Use metadata/`schemaVersion` to decide, not string-length heuristics alone.

## 11. Booleans, Enums, and Business States

Historical data may represent values as:

```text
true / false
"true" / "false"
"1" / "0"
"Y" / "N"
1 / 0
null / missing
```

Allow only **explicitly defined** encodings. If an old field allowed `"unknown"`, converting anything other than `"true"` to `false` loses the third state.

### 11.1. Enum Mappings Need Versioning

```text
old "PENDING_PAYMENT" -> new "AWAITING_PAYMENT"
old "SUCCESS"         -> new "PAID"
old "VOID"            -> new "CANCELLED"
old "REVERSED"        -> ? (requires business decision)
```

Never let `default: return UNKNOWN` silently mask an unrecognized new value. `UNKNOWN` may be stored if permitted by contract and audited, but should not become a silent default fallback.

### 11.2. State Transitions Are Not Mere Renames

If `REVERSED` means refunded whereas `CANCELLED` means cancelled before payment, collapsing both into one value can break reporting and reconciliation.

## 12. `null`, Missing, Empty, and Default Are Four Distinct Concepts

A document might be:

```json
{}
```

or:

```json
{"phone": null}
```

or:

```json
{"phone": ""}
```

or:

```json
{"phone": "0000000000"}
```

These states may mean:

- Not yet collected.
- Actively deleted by the user.
- Empty string from an input bug.
- Valid phone number present.

### 12.1. Do Not Hide Missing Values with Defaults

Mapping `missing -> false` for `emailVerified` may be valid if approved. Yet `missing -> true` could cause a security incident. Record the decision and the count of records defaulted.

### 12.2. Unique Indexes and Null/Missing

NoSQL engines differ in unique, null, missing, and sparse/partial index semantics. When changing schemas, verify whether the target index accepts historical data shapes.

## 13. Strings, Unicode, Canonicalization, and Identifiers

Example:

```text
"Customer Café"
"Customer Café"  (decomposed Unicode representations may differ)
" ABC "
"abc"
```

Changing keys from names/emails via lowercasing or Unicode normalization can introduce collisions.

### 13.1. Do Not Canonicalize Business Keys Without Collision Checks

Multiple legacy records may collapse into the same string after `trim/lowercase/NFC`. Produce a collision report before creating a unique index.

### 13.2. Email Is Not Always a Good Identity Key

Emails can change, have case-sensitivity rules in the local part, and can be shared across domain users; never treat arbitrary lowercasing as proof that two accounts are the same.

### 13.3. Delimiters and Encoding

When concatenating `tenantId + ":" + orderId`, prevent ambiguity such as:

```text
tenantId = "A:B", orderId = "C"
tenantId = "A",   orderId = "B:C"
```

Both pairs yield the same string without escaping/encoding. Use canonical binary/length-prefixed encoding or a versioned escaped format.

## 14. Arrays, Sets, and Ordering

An `items` array may carry meaningful order (display order, priority, history) or simply be an unordered set.

When splitting into a separate collection/table:

```text
Order O1001:
  item[0] = P1
  item[1] = P2
```

if the target key is only `orderId + productId`, ordering is lost. If `P1` appears twice with different promotions, keying by `(orderId, productId)` also drops a line.

### 14.1. Use Line IDs/Ordinals per Contract

```text
tenantId
orderId
lineId
ordinal
productId
quantity
```

Determine whether `lineId` is stable or derived from source index; if arrays can be reordered during live migration, array index as ID is unstable. A stable item ID or mapping ledger may be needed.

### 14.2. Null Arrays, Empty Arrays, and Missing Fields

`items=[]` differs from `items=null` in some domains. Do not equate them if Order validity depends on state.

## 15. Polymorphic Documents and Schema Versions

NoSQL can store multiple shapes:

```json
{"kind":"BOOKING","details":{"checkIn":"2026-12-01"}}
{"kind":"DIGITAL","details":{"downloadCount":3}}
```

A unified converter must dispatch by `kind`/`schemaVersion`, avoiding parsing `BOOKING` details as `DIGITAL`.

### 15.1. Strategy Registry

```text
schemaVersion 1 / kind BOOKING -> BookingV1Converter
schemaVersion 1 / kind DIGITAL -> DigitalV1Converter
schemaVersion 2 / kind BOOKING -> passthrough/verify
```

### 15.2. Future Schemas Are Not Arbitrarily Invalid

During rolling deployments, newer versions may appear that older workers do not yet understand. Workers should quarantine/halt per contract rather than overwriting newer records with old schemas.

## 16. Binary/Blobs and Large Data Limits

Records may contain:

- Base64 strings.
- Native binary BSON/Redis values.
- Compressed payloads.
- Object storage references.
- Checksums.
- Encryption envelopes.

If moving embedded binaries to object storage:

1. Upload the object first using an idempotent key.
2. Verify checksum/size/media type.
3. Write the reference with tenant scope and access policy.
4. Delete the old blob only after verifying the object exists, decrypts properly, and the rollback window closes.

### 16.1. Do Not Substitute Byte Hashes for Semantic Checks

Matching SHA-256 detects binary payload modification, yet it does not prove the object ACL matches the tenant or that metadata/content type remain compatible.

## 17. Key Changes: Technical IDs vs. Business IDs

A record may carry:

```text
Mongo _id             = ObjectId(...)
Business order number = "O1008"
Tenant ID             = "T-A"
External ERP ID       = "ERP-778"
```

Each ID serves a distinct role. Do not replace `_id` with `businessOrderNumber` merely for readability if business numbers can duplicate, change, or be reused.

### 17.1. Properties to Define

- Uniqueness scope: global or per-tenant?
- Stability: does the ID change when business attributes change?
- Format: string/UUID/long/ULID/ObjectId?
- Routing: must the partition/shard key contain the tenant?
- Sortability: is the ID used for time ordering?
- Exposure: is it exposed in public APIs?
- Idempotency: do retries produce the same key?
- Compatibility: do old clients hold old IDs in links/events?

## 18. Old Key → New Key Mappings Must Be First-Class Data

Example:

| Tenant | Old ID | New key | Status |
| --- | --- | --- | --- |
| T-A | O1008 | v2/T-A/O1008 | MAPPED |
| T-B | O1008 | v2/T-B/O1008 | MAPPED |
| T-A | O1050 | v2/T-A/O1050 | MAPPED |

A **key mapping ledger** enables:

- Locating target records for source records.
- Translating foreign references.
- Handling idempotent retries/backfill.
- Analyzing collisions.
- Retaining lookup paths for old IDs during compatibility windows.
- Reconciliation and rollback.

### 18.1. Fields to Store

```json
{
  "migrationId": "orders-v2",
  "sourceSystem": "orders-v1",
  "sourceTenantId": "T-A",
  "sourceId": "O1008",
  "sourceVersion": 17,
  "targetKey": "v2/T-A/O1008",
  "keyFormatVersion": 2,
  "mappingStatus": "MAPPED",
  "provenance": "backfill-2026-11-14"
}
```

### 18.2. Mapping Ledgers Need Uniqueness Constraints

At minimum:

- One `(migrationId, sourceTenantId, sourceId)` cannot map to two target keys illicitly.
- One target key cannot accept mappings from two distinct sources when the conversion is one-to-one.
- If merging/deduplication is intentional, define an **explicit many-to-one policy**.

## 19. Composite Keys: Unambiguous Encoding

An easily verifiable format is length-prefixed:

```text
v2|3:T-A|5:O1008
```

Idea:

- Version prefix.
- Each component specifies its length and value.
- The decoder reads the exact specified number of characters/bytes.
- Immune to delimiters inside IDs.

### 19.1. Measure Length in Bytes or Characters?

With UTF-8, byte counts differ from Java UTF-16 character counts for many Unicode values. The encoding contract must specify whether length is in **UTF-8 bytes** or code points, and encoders/decoders must agree.

### 19.2. Individually Encoded Components

Base64url over each component's bytes paired with a separator outside the Base64url alphabet is another option. Still requires versioning, length limits, and canonicalization.

### 19.3. Round-Trip Test

Invariant:

\[
decode(encode(tenantId,oldId))=(tenantId,oldId)
\]

for all valid inputs, including Unicode, separators, and empty/numeric-like strings allowed by the schema.

## 20. Key Collisions: Never Pick a Winner Automatically

Suppose after lowercasing:

```text
Source user key "Alice" -> "alice"
Source user key "alice" -> "alice"
```

If a script upserts and overwrites, one user is lost.

### 20.1. Collision Workflow

1. Detect before writing to target whenever possible.
2. Preserve full source references and reason.
3. Classify whether truly duplicates or two distinct entities.
4. Obtain business decisions on merge/rename/reject.
5. Record mappings and audit logs.
6. Re-run uniqueness checks.
7. Never delete a source record just to make tests pass.

### 20.2. Deduplication Is Not Always One-to-One

If two source records must merge into one target, define explicit field precedence, history preservation, event idempotency, and ownership. Count reconciliation must use a **mapping cardinality policy**, not simply `sourceCount == targetCount`.

## 21. Database-Generated IDs and Determinism

A retried backfill must not create a new record each time:

```text
Attempt 1 -> target ID random-A
Attempt 2 -> target ID random-B
```

If target IDs are newly randomized without a durably persisted mapping, retries easily create duplicates.

### 21.1. Options

- Derive deterministic target keys from stable source identities where allowed.
- Or allocate the target ID once and persist it durably in the mapping ledger before use.
- Use conditional inserts to detect races.
- Maintain an idempotency key per source mutation.

### 21.2. Determinism Is Not Security

Keys may be guessable; APIs still require tenant/resource authorization. Never use key unpredictability as a substitute for AuthZ.

## 22. Decoupling Identity from Partition Keys

When moving between NoSQL engines, a stable entity ID does not have to be the partition key itself.

Example:

```text
Entity identity = (tenantId, orderId)
Physical partition key = TENANT#T-A#BUCKET#2026-11
Sort key = ORDER#O1008
```

Mappings and routing must track bucket/routing attributes. If bucketing by `createdAt` and the timestamp changes, a record could move partitions; consider immutable creation buckets or a routing directory.

### 22.1. Changing Shard Keys Can Be a Major Physical Change

Even if business IDs stay unchanged, repartitioning creates streaming, fan-out, and throughput impacts. Measure migration load and check for hot partitions, not just correctness.

## 23. DynamoDB: Composite Keys and Write Conditions

A new design:

```text
PK = TENANT#<tenant-id>
SK = ORDER#<order-id>
```

Note that `Query` requires a key condition matching the partition; `Scan`ning the whole table and filtering by tenant is not a preferred query path.

### 23.1. Java SDK v2 Example: Constructing Keys from Trusted Context

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import java.util.Map;

public final class OrderKeys {
    public static Map<String, AttributeValue> key(
            String verifiedTenantId,
            String orderId) {
        return Map.of(
            "PK", AttributeValue.fromS(
                "TENANT#" + verifiedTenantId),
            "SK", AttributeValue.fromS(
                "ORDER#" + orderId)
        );
    }
}
```

This example assumes IDs were already validated/canonicalized. If IDs may contain separators and are unrestricted, use a safe key encoder instead of string concatenation.

### 23.2. Conditional Insert

Use `PutItem` with a condition to avoid unintended overwrites:

```java
var put = PutItemRequest.builder()
    .tableName("OrdersV2")
    .item(newItem)
    .conditionExpression("attribute_not_exists(PK)")
    .build();
db.putItem(put);
```

For items with a composite primary key, `attribute_not_exists(PK)` is a condition pattern preventing overwriting an existing item at the specified key. A `ConditionalCheckFailedException` must be inspected to distinguish an **idempotent retry of identical content** from a true collision; never treat every conflict as success.

### 23.3. GSIs Are Independent Access Paths

Changing primary keys while forgetting to update GSI keys can mix tenants or break queries. Reconcile every access pattern, not just `GetItem` by PK/SK.

## 24. MongoDB: Immutable `_id` and New Collection Strategy

In MongoDB, a document's `_id` is immutable. You cannot simply `updateOne` to swap `_id` from an old key to a composite key.

A common strategy:

```text
orders_v1 (current reads/writes)
      |
      | read -> transform -> validate
      v
orders_v2 (new collection, new indexes)
```

### 24.1. Why Is a New Collection Easier to Verify?

- Supports parallel v1/v2 comparisons.
- Lets you build new indexes/validators cleanly.
- Leaves old `_id` untouched until cutover succeeds.
- Provides a clear read rollback path if source state is preserved properly.
- Makes it easy to isolate unmigrated records and data quality exceptions.

### 24.2. Caveat

A new collection does not make migration atomic on its own. If both old and new accept writes, CDC/dual-write/transaction semantics are needed. `renameCollection` or application-level alias switching also carries topology/privilege limits and does not solve data synchronization.

## 25. Cassandra: Changing Primary Keys Usually Means Switching Tables

Cassandra/CQL partition keys and clustering columns define the physical data model. Changing a primary key from:

```sql
PRIMARY KEY ((order_id))
```

to:

```sql
PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
```

usually requires creating a **new table** per query pattern, backfilling, and switching read/write paths.

### 25.1. Denormalized Tables Hold Multiple Copies of the Same Record

An Order may appear in:

```text
orders_by_id
orders_by_tenant_day
orders_by_customer
```

Backfill must verify coverage and correctness **for every projection**. A successful Cassandra write to one table does not prove all related tables are synchronized.

### 25.2. Do Not Use Broad Scans to "Fetch Data Easily" in Production

Efficient CQL queries depend on partition keys. For large datasets, use supported distributed export/scan mechanisms with throttling, checkpoints, and tombstone monitoring; never use `ALLOW FILTERING` across whole tables as a default backfill path.

### 25.3. Batches Are Not Always Distributed Transactions

CQL `BATCH` has its own semantics and limits; do not assume it equals a general ACID transaction across multiple partitions and read models. Use idempotent/eventual updates or actual engine transaction capabilities if the business requires them.

## 26. Redis: Changing Keys Must Preserve TTL and Namespaces

Suppose an old key:

```text
order:O1008
```

changes to:

```text
tenant:T-A:order:O1008
```

Do not copy only the value. Account for:

- Remaining TTL.
- Value encoding/serialization version.
- ACL key patterns.
- Memory/eviction policies.
- Cluster hash slots.
- Delete/tombstone events.
- Cache invalidation and races with new writes.

### 26.1. Is TTL Business-Critical or Just Cache?

If Redis is purely a cache, it may be better **not to backfill everything**, using a v2 namespace and refilling on demand.

If Redis holds sessions or authoritative state, TTL is part of the contract; resetting TTL to the original full duration extends lifetimes illegally.

### 26.2. `RENAME` Does Not Equal Safe Online Migration

Key-renaming commands (where permitted and applicable) have specific semantics and constraints; Redis Cluster also imposes slot rules. Never blindly run `RENAME` on millions of production keys without verifying blocking, atomicity, and collision behavior.

## 27. Relationships in NoSQL: More Than Foreign Keys

Common relationship types:

- `Order -> Customer` reference.
- `Order -> LineItems` embedded one-to-many.
- `User <-> Group` many-to-many.
- `Product -> Category` hierarchy.
- `GraphNode -[FOLLOWS]-> GraphNode`.
- `Event -> Aggregate` and version.
- `SearchDocument -> SourceRecord`.
- `CacheKey -> SourceVersion`.

NoSQL typically lacks RDBMS-style foreign-key constraints across all products and modes. Therefore **referential integrity must be designed into the model, write protocol, and verification**.

## 28. Choosing Embed vs. Reference via Access Patterns

| Choice | Best Fit | Migration Risk |
| --- | --- | --- |
| Embed | Small data, read together, shared lifecycle | Document size and multi-place updates |
| Reference | Independent entity lifecycle, shared | Dangling references, lookup/fan-out |
| Denormalize | Fast read paths and fixed query shapes | Stale projections, multiple writes |
| Join/materialize | Aggregations/many relationships | Snapshot consistency and cost |
| Graph edge | Multi-hop traversals/dynamic relations | Cross-tenant traversal, missing edges |

### 28.1. Never Embed Unboundedly

A Customer with millions of Orders should not automatically embed all Orders in the Customer document. Evaluate size limits, write contention, and access patterns.

### 28.2. Do Not Change Relationships Merely to Reduce Collection Count

Switching from reference to embed can destroy independent lifecycles, field-level permissions, or domain-level atomic update boundaries.

## 29. Migrating One-to-Many: Preserve Component Identity

Source:

```json
{
  "_id": "O1008",
  "items": [
    {"sku": "P1", "qty": "2"},
    {"sku": "P1", "qty": "3"}
  ]
}
```

Target has `order_items` table/collection:

```text
tenantId | orderId | lineId | ordinal | productId | quantity
T-A      | O1008   | L1     | 0       | P1        | 2
T-A      | O1008   | L2     | 1       | P1        | 3
```

If the key is only `(tenantId, orderId, productId)`, the two `P1` lines are erroneously merged.

### 29.1. Invariants

\[
\sum_{\text{lines of order}} quantity_{\text{source}}
=
\sum_{\text{lines of order}} quantity_{\text{target}}
\]

Matching sums alone do not prove line identities, discounts, or taxes are right. Both line counts and line-level mapping/semantic checks are required.

### 29.2. Handling Concurrent Reordering

If items can be reordered during migration, `ordinal` from an initial scan can become stale. Use record versions and CDC to update/remove/reorder lines accurately, or freeze domain mutations during the migration window.

## 30. Migrating Many-to-Many Relationships

Source has:

```json
{"groupId":"G1","members":["U1","U2","U3"]}
```

Target:

```text
group_membership:
  tenantId
  groupId
  userId
  role
  joinedAt
```

Verify:

- No lost memberships.
- No duplicate edges created.
- Roles not overwritten with defaults.
- Users and groups belong to the same tenant unless an explicit sharing policy exists.
- Delete/revoke events are applied without resurrecting old memberships.
- Whether memberships carry ordering or attributes.

### 30.1. Count Edges and Check Bidirectionally

```text
source memberships per group
target edges per group
target edges per user
dangling group references
dangling user references
```

An identical overall count does not rule out group G1 losing a user while group G2 gained an extra one.

## 31. Cyclic Relationships and Dependency Graphs

Example:

```text
A references B
B references C
C references A
```

If a converter requires B's target key before creating A, and likewise C and A, you hit a dependency cycle.

### 31.1. Two-Phase Strategy

1. **Phase 1:** allocate and store key mappings for **all entities**.
2. **Phase 2:** convert records and edges/references using the existing mappings.

This decouples identity assignment from content creation, eliminating cycle deadlocks.

### 31.2. Missing References Must Never Link Across Tenants

If Customer `C77` is missing in T-A yet exists in T-B, never link to T-B's Customer because the ID matches. Quarantine or resolve via authoritative owner mapping.

## 32. Deletes, TTL, and Tombstones When Changing Relational Models

A migration easily errs by processing creates/updates while dropping deletes.

Example:

```text
T0: Backfill reads Order O1008
T1: User deletes O1008
T2: Backfill writes O1008 into target
T3: No delete CDC event was processed
```

The target has **resurrected a deleted record**.

### 32.1. Rules

- Store source version/sequence.
- Capture delete/tombstone events as well.
- Block older events from overwriting newer tombstones.
- Retain tombstones long enough for the CDC lag/backfill window.
- Define TTL semantics and explicit expire-at timestamps.
- Enforce data-erasure permissions and retention requirements.

### 32.2. Expiry Is Not Always a Simple Ordered Event

TTL expiration may not emit CDC events identical to explicit deletes in every engine. Understand backend specifics and run a final reconciliation against the source/source snapshot at cutover.

## 33. Referential Integrity Is Not Automatic in Shared Collections

Model:

```text
orders(tenantId, orderId, customerId)
customers(tenantId, customerId)
```

Invariant:

\[
\forall o \in Orders_{\text{active}},
\exists c \in Customers:
o.tenantId=c.tenantId
\land o.customerId=c.customerId
\]

If the domain permits "guest orders" without a Customer, adjust the invariant by `customerType` rather than forcing every record to have a reference.

### 33.1. Cross-Tenant References Are Security Bugs

A `customerId` shared across T-A and T-B resolved via a global ID lookup can leak PII. Migration must verify tenancy **on both source and target**, not merely link counts.

### 33.2. Can Dangling References Be Valid Temporarily?

Under eventual consistency, a target Order may appear before its target Customer during backfill. That is temporarily acceptable only with **checkpoints/expiry and final verification**. Never let "temporary" turn into "permanent".

## 34. Source Snapshots: Creating a Reconcilable Dataset

If backfill runs for hours, the source keeps changing. To know "which 1,000,000 records must exist on target?", you need a consistent cut:

- Supported database snapshot/backup.
- Change stream resume point and snapshot boundary.
- A transaction/snapshot read within engine-supported bounds.
- Quiescence or a maintenance window when no suitable online mechanism exists.

### 34.1. Local Snapshots Differ from a Global Cut

If data spans multiple shards/tables, never assume independent shard snapshots taken at the same UTC wall-clock time represent a transactionally consistent global source point.

### 34.2. Source Scope Must Be Known

```text
Source baseline at C
  + ordered changes after C
  = target candidate state at cutover K
```

This is a logical model; log ordering and semantics differ by engine and may only guarantee per-partition ordering.

## 35. Expand → Migrate → Verify → Cut Over → Contract

An online migration lifecycle:

```mermaid
flowchart TD
    A["1. Expand: create compatible schema/indexes/read paths"] --> B["2. Snapshot/backfill v1 -> v2"]
    B --> C["3. Catch-up: controlled CDC / dual-write"]
    C --> D["4. Verify: counts, hashes, keys, references, versions"]
    D --> E{"Meets cutover criteria?"}
    E -->|No| F["Quarantine, repair, replay, reverify"]
    F --> D
    E -->|Yes| G["5. Canary readers/writers to v2"]
    G --> H["6. Cutover, monitor, rollback window"]
    H --> I["7. Contract: retire v1 once no dependencies remain"]
```

### 35.1. Do Not Merge All Phases Into One Deployment

If you simultaneously alter schemas, change keys, drop the old collection, and shift 100% traffic, you have very few recovery paths when a bug surfaces.

### 35.2. Backward/Forward Compatibility

During rolling deployments, app v1 and v2 may run concurrently. Clarify:

- Can v1 read new records?
- Can v2 read old records?
- Are new fields properly optional/defaulted?
- Do old writers still write deprecated formats?
- How are old client API IDs redirected/mapped?

## 36. Backfill: One Run Should Not Require One-Shot Perfection

Backfill is typically sharded by:

```text
tenant
partition/range
document ID interval
time bucket
shard/token range
```

Each worker should have:

- Stable task ID.
- Input snapshot/checkpoint.
- Retry-safe transformation.
- Bounded batch size.
- Concurrency/rate limits.
- Progress tracked by **confirmed writes**.
- Quarantine records.
- Metrics and durable checkpoints.
- Crash recovery/resume.

### 36.1. Offset Pagination Drifts Easily

While the source collection mutates, `skip/offset` pagination can skip or duplicate records. Prefer stable keyset cursors, snapshot cursors, or source-specific scan mechanisms.

### 36.2. Checkpoint After Durable Writes

If a worker checkpoints "processed up to O2000" before target ACK, a crash can lose O1999. Usually you write idempotently to target first and update checkpoints under an at-least-once/replay-safe protocol.

## 37. CDC and Order of Operations

A stream:

```text
Source writes:
  Order O1 version=10
  Order O1 version=11
  Order O1 DELETE version=12

Target apply order:
  v10 -> v11 -> v12 tombstone
```

If events arrive out of order, the target can regress in state.

### 37.1. Version Fencing

A policy:

```text
Accept incoming record if incomingSourceVersion > storedSourceVersion.
Ignore if incomingSourceVersion < storedSourceVersion.
If equal, compare deterministic payload hash and classify duplicate/conflict.
```

### 37.2. Versions Need Appropriate Scope and Semantics

Client-assigned timestamps are not always monotonic across writers. Use authoritative database versions/LSNs/sequences or application versioning with valid CAS.

### 37.3. Cross-Partition Ordering

CDC may guarantee order **within a partition/key** without providing a global total order across all keys. If relationships between Order and Customer require cross-key ordering, use dedicated reconciliation/gating protocols.

## 38. Dual-Write: Easy to Picture, Easy to Drift

An API writing to two places:

```text
Write source v1
Write target v2
```

If v1 succeeds and v2 fails, you have a partial write. Reversing the order still leaves one succeeding while the other fails.

### 38.1. Do Not Treat Try/Finally as a Distributed Transaction

```java
writeV1();
writeV2();
```

provides no atomicity across two databases outside a shared transactional boundary.

### 38.2. How to Improve

- Transactional outbox when supported by the source.
- CDC from the authoritative source.
- Idempotent target writes.
- Bounded retries/backoff.
- Dead-letter/quarantine for invalid records.
- Continuous reconciliation.
- Use direct dual-write only when failure semantics are acceptable and repair mechanisms exist.

## 39. Shadow Reads and Result Comparison

During migration, you can do:

```text
API reads v1 -> return to user
          \-> read v2 -> compare normalized result (do not return to user)
```

### 39.1. Things to Distinguish

- Semantic response equivalence, not raw JSON string equality.
- How much eventual lag is allowed?
- Are read concern/snapshot points aligned?
- Are user identity and tenant scope preserved?
- Does the v2 query trigger side effects?
- Does shadow traffic overload source or target?

### 39.2. Comparing with Source Versions

If v1 is at version 17 while v2 is at 16, a mismatch may just be CDC lag. The comparator should define an **expected convergence deadline** and prioritize unacceptable errors like wrong tenant or wrong amount.

## 40. Canary and Reversible Cutover

Instead of shifting 100% traffic immediately:

```text
0% -> 1% -> 5% -> 25% -> 50% -> 100%
```

Percentages are illustrative, depending on risk and capacity.

At each phase:

- Track success/errors and p95/p99.
- Check semantic mismatches.
- Check uniqueness and referential invariants.
- Compare target write conflicts.
- Check CDC lag.
- Check tenant isolation.
- Compare business outcomes and audits.
- Verify the rollback path.

### 40.1. Routing Must Be Entity-Stable When Needed

A user/request reading v1 and then writing v2 can encounter consistency mismatches. Consider routing deterministically by tenant/entity/session during canary; do not randomly split per-request if workflows require read-your-writes.

### 40.2. Do Not Delete v1 Within the Rollback Window

Preserve old read/write compatibility and a data replay plan for the agreed window. Once target becomes authoritative, rolling back to v1 **is not automatically safe** unless new writes are mirrored back.

## 41. Write Authority Cutover: The Riskiest Transition

At time K, make clear:

```text
Before K: v1 authoritative
After K:  v2 authoritative
```

If both accept writes without fencing, application-layer split-brain occurs.

### 41.1. A Sample Cutover Protocol

1. Pause/rate-limit new writers per policy.
2. Wait for in-flight operations and CDC catch-up to watermark K.
3. Close the old writer path or mark the old epoch.
4. Activate v2 write authority with the new epoch.
5. Verify idempotency/deduplication.
6. Route traffic through the new path.
7. Monitor divergence and failover readiness.

### 41.2. Epoch Fencing

A write carrying `writerEpoch=old` must never overwrite state already transitioned to `writerEpoch=new`. Real enforcement is required in the backend/coordination protocol, not merely a logged field.

## 42. Rollback: Reverting Code Differs from Reverting Data

You can roll back a code deployment, yet you cannot revert all new records if the target schema holds fields unrepresentable in v1.

### 42.1. Three Scenarios

- **Read rollback:** v1 still holds data and remains the source; simpler.
- **Write rollback:** v2 has already accepted writes; requires reverse CDC or an authority handback protocol.
- **Data restore:** restoring a pre-migration snapshot loses new writes and risks external side effects; requires RPO/reconciliation.

### 42.2. Asymmetry of Transformations

If a transformation merges two enums into one, drops fields, or rounds numbers, an inverse may not exist. Preserve source/lineage before permitting rollback.

### 42.3. Do Not Promise "One-Click Rollback"

A rollback strategy is valid only when rehearsed from a **post-cutover state with new writes**, not merely from an idle v2 receiving zero traffic.

## 43. Count and Bijection Invariants

If key transformation is one-to-one:

\[
|\text{ValidSourceAtC}| = |\text{TargetMappedAtC}|
\]

and:

\[
\forall s,\ \exists! t:\ t.key=map(s.key)
\]

Also check the inverse:

\[
\forall t \in Target,\ \exists s:\ t=transform(s)
\]

### 43.1. Counts Must Be Grouped

Not merely:

```text
source=1,000,000
target=1,000,000
```

Instead verify by:

```text
tenant
entity type
schema version
status
source partition/range
date bucket
```

A group missing 100 records and another with 100 extra will not be masked by a grand total.

### 43.2. Distinct Keys Matter

`count(target) == count(source)` does not prove uniqueness when one record is duplicated and another is missing. Check distinct keys and mapping cardinality.

## 44. Monetary Invariants and Aggregations

For Orders, for example:

\[
\sum_{\text{orders of tenant T}} totalMinor_{\text{source-normalized}}
=
\sum_{\text{orders of tenant T}} totalMinor_{\text{target}}
\]

Reconcile by:

- Tenant.
- Currency.
- Time range.
- Order status.
- Invoice/tax category if required by business rules.

### 44.1. Never Sum Different Currencies

`100 USD + 100 JPY` does not equal `200` in any common unit. If currency conversion is needed, use an explicit exchange-rate snapshot and business-rule version, never arbitrary live rates.

### 44.2. Equal Totals Can Still Hide Per-Record Errors

Swapping amounts between two records keeps the total unchanged. Use group sums to localize suspect regions, **followed by record-level verification**.

## 45. Reference and Relationship Graph Invariants

Checks:

```text
Target Orders referencing absent Customers
Target edges whose endpoints have different tenant scope
Target items without parent Order
Target duplicate line IDs
Target Customer with impossible membership count
Graph nodes not reachable under expected relation
```

### 45.1. A Reconciliation Table

| Check | Expected | Actual | Result |
| --- | ---: | ---: | --- |
| Valid Orders | 1,000,000 | 1,000,000 | PASS (count) |
| Distinct target order keys | 1,000,000 | 999,998 | FAIL |
| Dangling customerRefs | 0 | 2 | FAIL |
| Cross-tenant references | 0 | 0 | PASS |
| Orders with invalid money | 0 | 13 | FAIL |
| Target docs ahead of source watermark | Per policy | 0 | PASS |

Figures are illustrative. A single `FAIL` on a critical invariant can block cutover even when total record counts match.

## 46. Canonical Hashing: Compare Semantics, Not JSON Order

Raw JSON can differ due to:

- Field ordering.
- Number formatting `"1.0"` vs. `"1.00"`.
- Different timezone representations for the same Instant.
- Array ordering being significant or insignificant.
- `null` vs. missing per policy.
- Renamed or omitted fields.

A **canonical domain record** must be defined:

```text
canonicalOrder(
  tenantId,
  orderId,
  amountMinor,
  currency,
  createdAtEpochMicros,
  orderedLineItems,
  normalizedStatus
)
```

Then hash with a stable algorithm such as SHA-256.

### 46.1. Define Serialization

Lock down:

- Canonicalization version.
- UTF-8 encoding.
- Field ordering.
- Representation of null/missing.
- Decimal scale and integer formats.
- Timestamp precision.
- Array ordering and sort keys.
- Normalization/escaping.

If canonicalization is unversioned, upgrading a Java serializer can cause false mismatches.

### 46.2. Hashes Do Not Prove Uniqueness or Permissions

Matching hashes under a canonical representation confirm the compared contents match under that contract. They do not automatically prove the record has the right tenant, complete mappings, or uncorrupted source data.

### 46.3. Protect Sensitive Data in Fingerprints

Hashes of low-entropy values (e.g., statuses, phone numbers) can be brute-forced. Never publish unprotected per-record hashes containing PII; store them in authorized audit environments and consider keyed HMAC per policy.

## 47. Merkle Trees and Checking Large Datasets by Region

With hundreds of millions of records, repeated full record comparisons are costly.

One approach:

1. Canonicalize records by version.
2. Sort by stable `(tenantId, sourceId)` or target mapping.
3. Hash records.
4. Hash groups/ranges.
5. Build a Merkle tree to locate differing regions.
6. Drill down into mismatched leaves.

### 47.1. Trees Are Only as Good as Their Input Snapshot/Canonicalization

If the source mutates while the target is hashed without a shared watermark, mismatches may not indicate transformation bugs.

### 47.2. Membership Semantics Must Match

If source data contains tombstones or the target intentionally filters soft-deleted records, both trees must compare equivalent sets per contract.

## 48. Sampling Cannot Prove Absence of Rare Bugs

Shadow-comparing 1% of traffic helps catch regressions early, yet cannot prove all millions of records were mapped accurately.

Combine:

- **Full structural checks:** counts, uniqueness, mapping coverage, computable whole-set invariants.
- **Targeted high-risk full checks:** money, permissions, tenant ownership, identity.
- **Statistical sampling:** response semantics and performance.
- **Risk-stratified samples:** old data, large tenants, edge-case formats.
- **Canary online comparisons:** catching newly emerging mismatches.

### 48.1. State Confidence Accurately

An error-free random sample only estimates an error rate under specific assumptions; it does not equal a zero-bug guarantee. For financial data or tenant isolation, full-scope checks may be mandatory.

## 49. Quarantine for Invalid Data Must Be Stateful

Avoid merely doing:

```text
try transform
catch -> log "skip"
```

A quarantine record should contain:

```json
{
  "migrationId": "orders-v2",
  "sourceTenantRef": "T-A",
  "sourceRecordRef": "O1081",
  "sourceVersion": 3,
  "failureCategory": "AMBIGUOUS_TIMEZONE",
  "rawValueStoredSecurely": false,
  "firstDetectedAt": "2026-11-14T03:00:00Z",
  "attemptCount": 1,
  "decisionStatus": "PENDING_REVIEW",
  "resolutionPolicyVersion": null
}
```

### 49.1. Do Not Store Sensitive Plaintext in Default DLQs

Quarantine can safely store source references and diagnostic categories; if raw payloads are needed, protect them under dedicated access, encryption, and retention policies.

### 49.2. Provide a Repair Path

```text
PENDING_REVIEW -> APPROVED_MAPPING -> RETRY -> VERIFIED
```

Never "resolve" an issue by deleting records from the failed counter. Require reviewer approval and a corrected transformation.

## 50. Java: Strongly Typed Converters That Never Mutate Source

A converter should be a pure function wherever possible:

```java
import java.time.Instant;
import java.util.List;

record LegacyLine(String sku, String quantityText) {}

record LegacyOrder(
    String tenantId,
    String orderId,
    String totalText,
    Instant createdAt,
    List<LegacyLine> lines,
    long sourceVersion
) {}

record TargetLine(
    String lineId,
    String productId,
    int quantity
) {}

record TargetOrder(
    String targetKey,
    String tenantId,
    String orderId,
    long totalMinor,
    Instant createdAt,
    List<TargetLine> lines,
    long sourceVersion,
    int schemaVersion
) {}
```

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;

public final class OrderV2Converter {

    public static TargetOrder convert(LegacyOrder old) {
        if (old.tenantId() == null
                || old.tenantId().isBlank()) {
            throw new IllegalArgumentException(
                "Missing tenant");
        }

        BigDecimal minor = new BigDecimal(old.totalText())
            .movePointRight(2)
            .setScale(0, RoundingMode.UNNECESSARY);

        long totalMinor = minor.longValueExact();

        var lines = new ArrayList<TargetLine>();

        for (int i = 0; i < old.lines().size(); i++) {
            LegacyLine line = old.lines().get(i);

            int quantity = Integer.parseInt(
                line.quantityText());

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid quantity");
            }

            String lineId = old.orderId() + "#line-" + i;

            lines.add(new TargetLine(
                lineId,
                line.sku(),
                quantity
            ));
        }

        return new TargetOrder(
            composeKey(old.tenantId(), old.orderId()),
            old.tenantId(),
            old.orderId(),
            totalMinor,
            old.createdAt(),
            List.copyOf(lines),
            old.sourceVersion(),
            2
        );
    }

    private static String composeKey(
            String tenantId, String orderId) {
        // This example only accepts IDs with a fixed format,
        // disallowing '|' or '#' delimiters.
        if (!tenantId.matches("[A-Za-z0-9_-]+")
                || !orderId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid key");
        }
        return "v2|" + tenantId + "|" + orderId;
    }
}
```

### 50.1. Known Limitations

- The example hardcodes `scale=2` to focus on the transform; production requires per-record currency rules.
- Index-based `lineId` is stable only if source line ordering/identity is version-locked or mapped.
- The converter does not verify Customer references itself; a separate resolver and verification stage are needed.
- `totalMinor` is not checked against line price sums because the demo source omits unit price/tax/discount.
- Source records must be parsed and validated from the real schema before constructing `LegacyOrder`.

## 51. Java: Domain-Level Conversion Validators

An illustrative validator:

```java
import java.util.HashSet;

public final class OrderV2Validator {

    public static void verify(
            LegacyOrder source,
            TargetOrder target) {

        if (!source.tenantId().equals(target.tenantId())) {
            throw new SecurityException(
                "Tenant changed during conversion");
        }

        if (!source.orderId().equals(target.orderId())) {
            throw new IllegalStateException(
                "Business ID mismatch");
        }

        if (source.sourceVersion() != target.sourceVersion()) {
            throw new IllegalStateException(
                "Source version mismatch");
        }

        if (source.lines().size() != target.lines().size()) {
            throw new IllegalStateException(
                "Line count changed");
        }

        var lineIds = new HashSet<String>();

        for (TargetLine line : target.lines()) {
            if (!lineIds.add(line.lineId())) {
                throw new IllegalStateException(
                    "Duplicate target line");
            }
        }

        if (target.schemaVersion() != 2) {
            throw new IllegalStateException(
                "Wrong schema version");
        }
    }
}
```

This is an **incomplete validator**. A real check also compares amounts/currencies, `createdAt` semantics, line values, references, discounts/taxes, statuses, and active/deleted states.

### 51.1. Never Use the Same Conversion Function as Its Own Test Oracle

If `expected = converter(source)` and `actual = converter(source)`, both pass even with identical bugs. Combine independent oracles: raw source semantics, approved mapping tables, domain calculations, grouped totals, and domain experts.

## 52. JUnit: Table-Driven Edge Cases

Example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.math.RoundingMode;

final class MoneyMigrationTest {

    private long toMinor(String input) {
        return new BigDecimal(input)
            .movePointRight(2)
            .setScale(0, RoundingMode.UNNECESSARY)
            .longValueExact();
    }

    @Test
    void exactMoneyConversion() {
        assertEquals(12990L, toMinor("129.90"));
        assertEquals(1L, toMinor("0.01"));
        assertEquals(0L, toMinor("0.00"));
    }

    @Test
    void rejectsUnsupportedScale() {
        assertThrows(ArithmeticException.class,
            () -> toMinor("1.005"));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(ArithmeticException.class,
            () -> toMinor("99999999999999999999.00"));
    }
}
```

### 52.1. Additional Tests to Add

- Negative amounts if disallowed by the domain.
- Currencies with scale != 2.
- Null/missing money values.
- Unicode IDs.
- Key collisions after normalization.
- DST gaps/overlaps.
- Cross-tenant references.
- Duplicate line items.
- Stale CDC updates after delete.
- Backfill retries with the same source ID.

## 53. Property-Based and Metamorphic Tests

A test generator creating randomized records can assert:

```text
convert(source) always preserves tenantId = source.tenantId
convert(source) never creates valid negative quantities
decode(encode(key)) == key
convert(source) is deterministic under a fixed context
retry apply does not mutate target if source version is unchanged
```

### 53.1. Metamorphic Relations

For example, changing only a field unrelated to money must leave `totalMinor` unchanged.

Or adding an Order for tenant B must not alter reconciliation query results for tenant A.

### 53.2. Generate Dirty Data Too

Random tests generating only valid inputs miss real bugs. Inject malformed dates, Unicode separators, duplicate IDs, missing fields, numeric extremes, and orphan references.

### 53.3. Never Generate Real Data in Production

Fuzz/property-based tests must run against fixtures or authorized staging environments, never creating real financial transactions.

## 54. Verifying Large Table Mappings with Partitions and Checkpoints

A workflow can persist:

```text
Partition P01:
  sourceSnapshotCount
  targetMappedCount
  sourceCanonicalHash
  targetCanonicalHash
  lastVerifiedVersion

Partition P02:
  ...
```

When one partition mismatches, only recheck/reprocess that region instead of restarting the entire backfill.

### 54.1. Checkpoints Must Include a Recovery Epoch

If the data source is restored to an earlier point, checkpoints from a newer timeline become invalid. Record the source epoch/stream identity and validate before resuming.

### 54.2. Never Use Offsets as Record Identifiers

Page offsets/scan sequence numbers cannot replace stable source keys. When resharding occurs, offsets shift; mappings must rely on explicit contracted identities and versions.

## 55. Measuring Continuous Drift Under Concurrent Writes

A dashboard:

```text
backfill_records_read_total
backfill_valid_records_total
backfill_target_writes_confirmed_total
backfill_quarantined_total
cdc_events_applied_total
cdc_events_ignored_stale_total
cdc_lag_seconds
mapping_collisions_total
duplicate_target_keys_total
semantic_mismatch_total
dangling_references_total
cross_tenant_reference_total
unverified_oldest_age_seconds
```

Names are illustrative proposals, not built-in backend metrics.

### 55.1. Monitor the Oldest Backlog

If a CDC consumer stalls, `last_completed_event_latency` may still look healthy because no new events complete. Track `oldest_pending_age`, checkpoint freshness, and byte/event backlogs.

### 55.2. Avoid Unbounded Raw Tenant/User IDs as Metric Labels

Use bounded labels like `migrationPhase`, `entityType`, `errorClass`, `region`, `schemaVersion`. Tenant-level exception records belong in an access-controlled ledger, not high-cardinality time series.

## 56. Handling Discrepancies: Not All Mismatches Are Equal

| Category | Example | Handling |
| --- | --- | --- |
| Missing mapping | No target key for source | Quarantine/retry |
| Collision | Two sources share target key | Halt affected region, review |
| Type loss | Money rounded | Block cutover; fix converter |
| Temporal ambiguity | Missing timezone | Consult authoritative source |
| Stale target | CDC lag | Wait until watermark if within SLA |
| Dangling ref | Target Customer missing | Phase dependency/reconcile |
| Cross-tenant ref | Order A points to Customer B | Security blocker |
| Duplicate target | Retry insert generated new ID | Fix idempotency/mapping |
| Deleted resurrected | Stale event written after delete | Version/tombstone guard |
| Hash mismatch | Canonical representation differs | Drill down semantic diff |
| Extra target record | No source provenance | Investigate unknown writes |
| Projection mismatch | Search hasn't received event | Catch-up/rebuild |

### 56.1. Severity by Invariant

You may not need to halt an entire migration because a description field had policy-approved whitespace normalization; however, wrong tenants, money, or access permissions must generally be treated as **blockers**.

## 57. Live Business Traffic: Avoiding Read–Transform–Write Races

A backfill worker:

```text
T1: read O1008 version=10
T2: source updates O1008 to version=11
T3: worker writes target version=10
T4: CDC applies target version=11
```

If T4 runs last, target ends up right. Yet the order can flip:

```text
T3: CDC applies version=11
T4: backfill writes version=10 (overwrite)
```

Without a version condition on backfill writes, target state **regresses**.

### 57.1. Atomic Compare-and-Set on Target

Enforce a protocol like:

```text
Apply incoming version V only if
  target absent OR target.sourceVersion < V
```

Implement via conditional writes/updates or backend-supported transactions.

### 57.2. Equal-Version Conflicts

Same version with different payload hashes signals broken idempotency or flawed source version semantics. Never automatically pick the later-arriving write; quarantine and investigate.

## 58. MongoDB: Example v2 Update Guarded by Source Version

An illustrative single-document atomic update:

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

Bson filter = and(
    eq("_id", targetId),
    lt("sourceVersion", incomingVersion)
);

Bson update = combine(
    set("totalMinor", incomingTotalMinor),
    set("sourceVersion", incomingVersion),
    set("tenantId", verifiedTenantId),
    set("schemaVersion", 2)
);

var result = targetCollection.updateOne(filter, update);
```

### 58.1. Important Caveats

- If the target document **does not yet exist**, this filter will not insert it; a designed insert/conditional-upsert protocol is needed.
- If the `sourceVersion` field is **missing**, `$lt` may not match depending on query semantics; handle versionless records separately.
- Never let an unverified client choose `targetId`.
- If a record has nested relations/arrays, updates must cover all semantically transformed fields; the snippet above illustrates only the concurrency guard.
- With `upsert=true` and version-conditioned filters, duplicate-key conflicts can occur; handle via read/retry per protocol rather than treating one statement as the complete solution.

### 58.2. Changing `_id`

Create a separate `orders_v2` collection and insert using the mapped target `_id`; never try updating `_id` directly inside `orders_v1`.

## 59. DynamoDB: Version Guards and Batch Operation Limits

An `UpdateItem` can apply a condition:

```text
attribute_not_exists(sourceVersion)
OR sourceVersion < :incomingVersion
```

on the item identified by the appropriate PK/SK, paired with an `UpdateExpression` setting required data.

### 59.1. Checks to Perform

- Condition targets the actual **target item**.
- Both key and tenant ownership are correct.
- `ConditionalCheckFailedException` is classified as stale/duplicate/conflict.
- `sourceVersion` and data fields update atomically in the same write on that item.
- If multi-item atomicity is needed, review transaction APIs and their limits.

### 59.2. `BatchWriteItem` Lacks Per-Item Conditions

`BatchWriteItem` supports batch puts/deletes per the API contract but does not replace conditional writes used for version fencing. It can also return `UnprocessedItems` requiring bounded retry/backoff. Never use it and assume every item wrote in order/version.

## 60. Cassandra: Extra Care with Replays and Timestamps

Cassandra uses timestamps/conflict resolution under its own model; an application version column does not automatically act as an atomic CAS in standard INSERT/UPDATE statements.

### 60.1. LWT When Invariants Warrant It

Lightweight transactions/conditions can enforce compare-and-set on specific states. However, they carry distinct cost/semantics and are not a universal solution for bulk backfilling billions of records.

### 60.2. CDC/Write Ordering

An event with a higher application version yet a lower CQL timestamp can be shadowed depending on the model. Explicitly design source versions and write timestamp strategies, and test delete/tombstone behavior and consistency levels.

### 60.3. Never Assume "Last Backfill Wins" When Stale State Can Overwrite Newer State

This is especially dangerous when backfill runs for days while CDC workers continuously apply live changes.

## 61. Search/Analytics Read Models: Rebuild from Source, Never Invert Roles

Elasticsearch/OpenSearch documents are typically projections:

```json
{
  "tenantId": "T-A",
  "orderId": "O1008",
  "totalMinor": 12990,
  "customerName": "Customer C77",
  "sourceVersion": 17
}
```

When source schemas change:

- Create a new index version.
- Backfill projections with tenant scope.
- Track CDC/`sourceVersion`.
- Compare canonical searchable fields and aggregation invariants.
- Cut over aliases/query routers via supported mechanisms.
- Never let an old index serve incompatible data.

### 61.1. Search Has Its Own Consistency Model

Immediately after a write, a document may not yet be search-visible depending on refresh settings. Shadow comparisons need a freshness window/policy; do not classify every transient mismatch as data loss.

### 61.2. Vector Embeddings

If new data uses embeddings from a different model, schema changes are only part of the shift; track embedding model version, dimensions, normalization, and retrieval semantics. Never compare raw vector hashes against an old model and declare them invalid.

## 62. Migrating Across Multiple Systems and External Side Effects

An application might span:

```text
MongoDB Orders
DynamoDB idempotency ledger
Kafka events
Redis cache
OpenSearch projections
Payment provider
```

Converting Order v1 to v2 can ripple across all of those paths.

### 62.1. Source of Truth vs. Derived Stores

Identify the authoritative source, replayable business events, and rebuildable projections. Do not force every store into one shared transaction if the domain permits eventual convergence.

### 62.2. Outbox and Idempotency

Post-migration events should include:

```json
{
  "eventId": "E1008-17",
  "tenantId": "T-A",
  "sourceOrderId": "O1008",
  "targetOrderKey": "v2|T-A|O1008",
  "schemaVersion": 2,
  "sourceVersion": 17
}
```

Consumers must handle duplicate/out-of-order events and never trigger a new Payment charge upon seeing an Order migration event.

### 62.3. Protect Legacy Messages

While v1 events remain on the broker, v2 consumers must decode/map them or maintain compatibility until retention expires and the replay window closes.

## 63. Security and Permissions During Data Migration

Migration workers typically need broader source-read and target-write permissions than ordinary services, expanding blast radius if scripts or credentials leak.

Safeguards:

- Use a dedicated migration principal with least privilege.
- Never log raw documents containing PII.
- Never accept `tenantId` from untrusted external events without verifying origin.
- Never drop tenant scope in mappings or foreign keys.
- Encrypt artifacts/backups/transfers.
- Cap bandwidth, concurrency, time windows, and data residency.
- Audit all data-repair decisions.
- Revoke credentials after migration.
- Never use production data in sandboxes without an approved policy.

### 63.1. Restrict Delete Permissions

Backfill workers usually **do not need delete privileges on the source**. Separate the contract/cleanup phase behind different approvals so a bug cannot turn a backfill into a bulk delete.

## 64. Migration Performance: Do Not Kill the Live System

A backfill can scan an entire collection and build new indexes while the source handles peak traffic.

Monitor:

```text
documents/bytes scanned per second
target write rate
source/target p95 p99
CPU, disk IOPS, queue depth, network
replication lag
CDC backlog and oldest pending age
index build progress
throttling/retries
hot key/partition load
backup/compaction overlap
```

### 64.1. Per-Tenant/Partition Rate and Concurrency Limits

If one tenant is huge, its backfill can monopolize resources. Schedule by tenant, cap concurrent tasks, and reserve headroom for interactive traffic.

### 64.2. Check Capacity Under Node Loss

A healthy cluster may tolerate backfill yet overload during node loss/rebalancing. Define degraded-mode policies that throttle background throughput while preserving log retention/CDC catch-up.

## 65. Post-Migration Reconciliation Report Template

```markdown
# Migration verification — orders-v2

## Scope and watermark
- Source product/version/topology:
- Source snapshot/recovery point:
- CDC stream ID and checkpoint:
- Target product/schema version:
- Converter version:
- Key encoding version:

## Structural coverage
| Group | Source valid | Target mapped | Missing | Extra | Duplicate |
| --- | ---: | ---: | ---: | ---: | ---: |

## Semantic invariants
- Money conversion errors:
- Invalid/ambiguous timestamps:
- Enum mapping exceptions:
- Tenant ownership mismatches:
- Broken references:
- Duplicate line IDs:
- Missing tombstones:
- Canonical hash mismatches:

## Live synchronization
- CDC backlog:
- Oldest pending age:
- Stale update rejects:
- Equal-version conflicts:
- Last verified cutover watermark:

## Performance
- Source p99:
- Target p99:
- Peak IOPS/network:
- Backfill credits/rate:
- Index build and throttling:

## Decision
- PASS / FAIL / BLOCKED:
- Approved exception list:
- Remaining rollback window:
- Canary owner:
- Remediation/next verification:
```

Counts must reference query/run IDs and telemetry sources. Never report "100% migrated" while unresolved errors remain.

## 66. Cutover Gates Need Quantitative Criteria

Example:

```yaml
cutoverGate:
  allSourceRangesCovered: true
  targetKeyCollisions: 0
  crossTenantReferences: 0
  moneyConversionErrors: 0
  unexplainedRecordMismatches: 0
  staleCDCUpdatesApplied: 0
  mappingLedgerCompleteness: 100_percent
  CDCCheckpointAtOrBeyondTarget: true
  verificationWatermark: "K"
  criticalAPIp99WithinSLO: true
  rollbackPlanRehearsed: true
```

Criteria are illustrative. Any *allowed exceptions* require approval with documented business impact; never manufacture a 0-error rate by silently dropping records from the denominator.

### 66.1. Never Gate on Latency Alone

A target with great p99 but 0.1% wrong monetary values is a `FAIL` when exact precision is required. Conversely, accurate data on an overloaded target is also unready for production cutover.

## 67. Runbook: Monetary Discrepancies After Decimal → Minor Units Conversion

1. Isolate affected currencies, source schema versions, and converter builds.
2. Halt cutover/limit new writes if risk of spread exists.
3. Inspect raw source values and actual types.
4. Check for `double` parsing, rounding modes, scale, and overflow.
5. Verify currency minor-unit mappings and rule versions.
6. Compare canonical money against an independent oracle.
7. List impacted source/target IDs with proper authorization.
8. Fix the converter per approved policy.
9. Reprocess/reconcile respecting `sourceVersion`, without overwriting newer target state.
10. Re-run group sums, per-record verification, and integration tests.
11. If customers saw incorrect data, execute incident/business reconciliation.

## 68. Runbook: New Key Collisions

1. Pause writes for the affected key range.
2. Preserve source and target artifacts, mapping ledgers, and conflict logs.
3. Identify the mapping algorithm/version.
4. Inspect canonicalization, delimiter escaping, and length encoding.
5. Find all source IDs mapping to the colliding target ID.
6. Determine whether true duplicates or distinct entities.
7. Choose merge/rename/quarantine with domain owner approval.
8. Update mappings and all affected foreign references.
9. Run uniqueness, reverse-lookup, and relation checks.
10. Re-test rollback/canary before reopening writes.

## 69. Runbook: Orphaned Relationships After Backfill

1. Count missing references by tenant/entity type.
2. Check whether the referenced entity has a mapping yet.
3. Distinguish target lag, source orphans, deletes, and mapping bugs.
4. Verify cross-tenant reference policies.
5. Inspect phase ordering and CDC checkpoints.
6. Never auto-link to an entity with the same ID in another tenant.
7. Use the key ledger to resolve accurately.
8. Reprocess dependents against stable source versions.
9. Check cycle/two-phase mappings for complex graphs.
10. Re-run relation coverage and business invariants after fixes.

## 70. Runbook: Target Version Regression or Deleted Record Resurrection

1. Stop/throttle the writer path causing stale overwrites.
2. Verify authoritative source record versions and tombstones.
3. Trace backfill/CDC operation order, retries, and duplicate deliveries.
4. Check atomic conditional writes/compare-and-set.
5. Identify old events or worker epochs that bypassed fencing.
6. Replay the latest state at the proper watermark.
7. Verify idempotency and delete/TTL semantics.
8. Reconcile derived Search/caches and consumer offsets.
9. Add failure/concurrency tests.
10. Monitor rejected stale attempts after recovery.

## 71. Common Mistakes

| Anti-pattern | Why It Fails | Better Approach |
| --- | --- | --- |
| Just copy and rename fields | Semantics may differ | Transform contract |
| Use `double` for money | Loses decimal precision | Decimal + exact units |
| Silent cast overflow | Corrupts values | Exact conversion/range checks |
| Assume `scale=2` for all currencies | Currency rules differ | Per-currency rule versions |
| Guess timezone from server zone | Wrong timestamps | Verified source zone |
| Equate missing and null | Loses semantics | Explicit policy |
| Map every unknown enum to `UNKNOWN` | Masks business states | Quarantine/review |
| Lowercase keys without collision scan | Merges distinct entities | Mapping/uniqueness checks |
| Guessable UUIDs replace tenant scope | BOLA/IDOR | AuthZ and tenant keys |
| Change MongoDB `_id` via `updateOne` | `_id` is immutable | New collection/mapping |
| Unescaped string-concat composite keys | Key collisions | Versioned encoding |
| Backfill picks random target ID per retry | Duplicate records | Deterministic mapping |
| Join foreign keys by local ID only | Cross-tenant references | Scoped mapping |
| Verify line counts only | Values may be swapped | Per-line semantics |
| Source count == target count means PASS | Missing/extra balance out | Keys/hashes/invariants |
| Hash raw JSON | False mismatches | Canonical domain hash |
| 1% sample proves zero bugs | Does not cover full dataset | Full critical invariants |
| Omit source watermark | No baseline to compare | Consistent baseline |
| Skip errors to hit 100% progress | Silent data holes | Quarantine ledger |
| Checkpoint before target ACK | Risks dropping records | Durable replay-safe checkpoint |
| Dual-write = atomic | Partial failures | CDC/outbox protocol |
| Backfill overwrites newer CDC version | State regression | Conditional apply |
| Skip delete propagation | Resurrects records | Tombstones/versioning |
| `BatchWriteItem` acts as CAS | Lacks per-item conditions | Conditional API |
| Cassandra batch equals global ACID | Limited semantics | Proper transaction model |
| Build indexes before resolving collisions | Build may fail | Data quality/collision plan |
| Flip 100% traffic at once | Hard to detect and roll back | Canary/routing |
| Code rollback == data rollback | Target already took writes | Reverse sync/fencing |
| Drop source right after backfill | Loses recovery path | Contract after verification |
| Ignore cache/search projections | Reads stale/wrong keys | Rebuild/versioning |
| Permanent admin migration worker | Huge blast radius | Least privilege + revoke |
| Ignore source p99 during backfill | Noisy-neighbor overload | Rate/admission budgets |

## 72. Pre-Traffic-Cutover Checklist

- [ ] Source/target and data ownership defined.
- [ ] Every field's data type has a contract and failure policy.
- [ ] Money, dates/timezones, booleans, enums, and null/missing handled transparently.
- [ ] Legacy formats and schema versions inventoried.
- [ ] Zero precision loss/overflow in numeric conversions.
- [ ] New IDs are stable, unique, and version-encoded.
- [ ] Mapping ledger enforces both source→target and reverse uniqueness.
- [ ] Tenant scope preserved on every key/reference/query.
- [ ] Zero unresolved key collisions.
- [ ] Relations/embeds/edges define invariants, ownership, and delete behavior.
- [ ] Cycles and missing foreign keys handled.
- [ ] Source snapshot/CDC watermark has a consistent scope.
- [ ] Backfill is partitioned, bounded, idempotent, and resumable.
- [ ] CDC retries, ordering, deletes, and equal-version conflicts tested.
- [ ] Conditional writes block stale backfill overwrites.
- [ ] Shadow reads compare semantics under a freshness policy.
- [ ] Counts, distinct keys, group sums, and canonical hashes reconciled.
- [ ] Unmatched/quarantined records included in the denominator.
- [ ] Critical money/ownership/security invariants have strict gates.
- [ ] Indexes and query plans meet performance SLOs.
- [ ] Background jobs do not overload the source.
- [ ] Canary routing is stable per tenant/entity where required.
- [ ] Cutover ownership and writer fencing defined.
- [ ] Real rollback path exists after target accepts writes.
- [ ] Cache/Search/event/analytics projections are version-managed.
- [ ] Sensitive data does not leak into logs/public checksums.
- [ ] Migration principal has least privilege and expiration.
- [ ] Audits, manifests, dashboards, alerts, and runbooks in place.
- [ ] Source is not deleted before rollback window and DR checks finish.
- [ ] PASS/FAIL signed off by domain owner according to risk level.

## 73. Practice Exercises

### Exercise 1 — String Monetary Amount

Source `"129.90"` USD, target needs cents.

**Question:** What is the result and which Java API should be used?

**Hint:** `12990`, using `BigDecimal` and exact conversion.

### Exercise 2 — Invalid Scale

Source `"12.345"` USD; contract allows only cents and forbids rounding.

**Question:** What should happen?

**Hint:** Reject/quarantine; do not auto-round.

### Exercise 3 — Multiple Currencies

Source contains JPY and USD.

**Question:** Can every amount simply be multiplied by 100?

**Hint:** No; minor-unit rules depend on currency and rule version.

### Exercise 4 — Confused Epoch Units

A field holds `1731547800000`.

**Question:** Why can't you assume seconds by default?

**Hint:** Schema contract/metadata is required; milliseconds and seconds differ by 1000×.

### Exercise 5 — Missing Timezone

Source `"14/11/2026 09:30"` stores no timezone.

**Question:** Can you append `Z` and mark PASS?

**Hint:** No; require a verified zone source or quarantine.

### Exercise 6 — DST Overlap

A `LocalDateTime` falls in a repeated hour of a DST timezone.

**Question:** Does knowing only `LocalDateTime` uniquely determine an `Instant`?

**Hint:** No; an explicit offset or resolution policy is needed.

### Exercise 7 — Missing vs. Null

One record omits `status`, another has `status:null`.

**Question:** Can both default to `ACTIVE`?

**Hint:** Only if the business contract proves equivalence.

### Exercise 8 — Enum Merge

Both `REFUNDED` and `CANCELLED` map to `CLOSED`.

**Question:** What is the risk?

**Hint:** Loss of business meaning and inability to reverse-map on rollback.

### Exercise 9 — Unicode Keys

Two source names differ only in Unicode normalization form.

**Question:** Why is a collision scan required?

**Hint:** Canonicalization can collapse two distinct identities into one.

### Exercise 10 — Separator Collision

`tenant="A:B", order="C"` and `tenant="A", order="B:C"`.

**Question:** If the key is `tenant:order`, what happens?

**Hint:** Collision; use versioned escaping or length-prefixing.

### Exercise 11 — Random ID on Retry

Retrying a backfill generates a new target ID.

**Question:** What is missing?

**Hint:** Deterministic keys or a durable mapping ledger.

### Exercise 12 — Duplicate IDs Across Tenants

T-A and T-B both have `orderId=O1008`.

**Question:** Is keying solely by `orderId` sufficient?

**Hint:** No; uniqueness and authorization must be tenant-scoped.

### Exercise 13 — MongoDB `_id`

You want to change `_id` on existing documents.

**Question:** What is the migration approach?

**Hint:** Create a target collection with the new `_id` and data/key mappings.

### Exercise 14 — DynamoDB GSI

PK/SK were updated, yet a GSI still keys solely on customer email.

**Question:** What is the risk?

**Hint:** That access path can mix tenants; redesign the index key and scope.

### Exercise 15 — Cassandra Primary Key

You want to change the partition key to `(tenantId, day)`.

**Question:** Should you just alter the query?

**Hint:** Requires a new table/data model, backfill, and cutover per CQL semantics.

### Exercise 16 — Redis TTL

Source key has 10 minutes of TTL left; target key is created with a 24-hour TTL.

**Question:** What went wrong?

**Hint:** Extended lifetime illegally; must preserve the expiration contract.

### Exercise 17 — Duplicate SKUs in an Array

An Order has two line items with the same `productId`.

**Question:** Can `(orderId, productId)` be the unique line key?

**Hint:** Not if the two lines must remain distinct; use `lineId`.

### Exercise 18 — Orphan Relationship

An Order in T-A references Customer C77, which only exists in T-B.

**Question:** Can it be linked automatically?

**Hint:** No; that is a cross-tenant security blocker.

### Exercise 19 — Cycles

A→B, B→C, C→A.

**Question:** How do you map IDs?

**Hint:** Two-phase key mapping, then create edges/references.

### Exercise 20 — Source Changes During Backfill

Backfill reads version 10, CDC applies version 11, then backfill writes version 10.

**Question:** What guard is needed?

**Hint:** Atomic version check/CAS.

### Exercise 21 — Delete After Snapshot

An Order is deleted after backfill reads it but before the worker writes to target.

**Question:** What happens if delete CDC is skipped?

**Hint:** The record resurrects; tombstones and ordering are required.

### Exercise 22 — Dual-Write Partial Failure

Write v1 succeeds, v2 times out.

**Question:** Is there an automatic global transaction?

**Hint:** No; use CDC/outbox and reconciliation.

### Exercise 23 — Matching Counts

Both source and target have one million records.

**Question:** Is correctness proven?

**Hint:** No; verify key uniqueness, semantic hashes, group sums, and references.

### Exercise 24 — Raw JSON Hashing

Source JSON field ordering differs from target.

**Question:** Why can raw hash mismatches be false positives?

**Hint:** Canonical domain serialization is needed.

### Exercise 25 — Quarantine

A thousand records fail timezone parsing; the worker skips them and reports `100% complete`.

**Question:** What is the flaw?

**Hint:** Missing valid data with no error ledger; exclusions must be reported.

### Exercise 26 — Backfill Checkpoint

Checkpoint is saved before target ACK, and the worker crashes.

**Question:** What is the risk?

**Hint:** Records skipped on resume; checkpoint only under a durable/idempotent protocol.

### Exercise 27 — Canary

1% of traffic reads v2 and 99% reads v1; a user expects read-your-writes.

**Question:** What must be watched?

**Hint:** Routing stickiness/consistency and CDC lag.

### Exercise 28 — Post-Cutover Rollback

V2 received 10,000 new writes while v1 is out of sync.

**Question:** Can you simply flip config back to v1?

**Hint:** Unsafe; requires reverse sync, reconciliation, and fencing.

### Exercise 29 — Relationships and Sums

Order-level total sums match, yet one Order is off by +100 cents and another by -100 cents.

**Question:** Does the matching sum prove correctness?

**Hint:** No; per-record domain verification is required.

### Exercise 30 — End-to-End Design

A Java application uses a MongoDB Order v1 source, Cassandra read model, Redis cache, DynamoDB idempotency ledger, and OpenSearch index. Required changes:

- String `amount` to currency-aware minor units.
- Local timestamps to UTC with verified timezones.
- Single `_id` to versioned tenant–order keys.
- Customer references and line items to the new model.
- CDC/outbox to event schema v2.
- Query routing to the new collections/tables.
- Zero amount discrepancies, zero lost Orders, and zero cross-tenant links.

**Requirements:**

1. Write the manifest, invariants, and failure policies for each field/key/relation.
2. Design the key mapping ledger and uniqueness constraints.
3. Choose the baseline snapshot/CDC checkpoint.
4. Define a deterministic converter and quarantine flow.
5. Design partitioned backfill with bounded throughput.
6. Guard against stale CDC/backfill and handle deletes.
7. Reconcile counts, sums, hashes, foreign references, and provenance.
8. Design shadow reads/canary/fencing/cutover.
9. Specify rollback once the target has received writes.
10. Write at least 12 negative tests covering overflow, DST, collisions, orphan refs, cross-tenant data, stale replays, and partial failures.

**Hint:** Start from semantic contracts and data correctness, not copy scripts. Cut over only when key mappings, amounts, refs, CDC watermarks, and business invariants pass criteria.

## 74. References and Further Reading

When implementing, consult documentation for **your exact product and SDK versions**:

- MongoDB data modeling: https://www.mongodb.com/docs/manual/data-modeling/
- MongoDB Java Sync Driver: https://www.mongodb.com/docs/drivers/java/sync/current/
- MongoDB change streams: https://www.mongodb.com/docs/manual/changeStreams/
- MongoDB update operations: https://www.mongodb.com/docs/manual/tutorial/update-documents/
- DynamoDB data modeling: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-modeling-nosql.html
- DynamoDB conditional writes: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html
- AWS SDK for Java v2 DynamoDB: https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/examples-dynamodb.html
- Apache Cassandra documentation: https://cassandra.apache.org/doc/latest/
- Redis keyspace and TTL: https://redis.io/docs/latest/develop/data-types/
- Elasticsearch reindexing: https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html
- OpenSearch documentation: https://docs.opensearch.org/
- Neo4j migration documentation: https://neo4j.com/docs/
- Java BigDecimal: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html
- Java time API: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/package-summary.html
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- OWASP authorization guidance: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html

Links are provided for reference. Feature names, API signatures, consistency guarantees, and migration tooling can vary by version and managed mode; always rely on your actual deployment's contract.

## 75. Conclusion

**Converting data types, keys, and relationships succeeds only when the new data preserves business meaning and provides verifiable evidence of that accuracy.** Turning `String` into `long`, swapping `ObjectId` for a composite key, or splitting an array into a relational-style table can break monetary precision, timestamps, identity, and access control if done via naive casts or copies.

A solid process requires **versioned conversion contracts, a key mapping ledger, referential invariants, deterministic/idempotent backfill, ordered and version-fenced CDC, delete/tombstone handling, quarantine for ambiguous records, and reconciliation across counts, keys, semantic hashes, totals, and relationships**. Authority cutover and rollback protocols must be designed before the target receives traffic—never bolted on after an incident.

Finally, **never use "100% records copied" as the definition of done**. A trustworthy migration lets you demonstrate: which source maps to which target, how values and relationships were preserved, that concurrent changes during migration were neither lost nor reordered, how exceptions were handled, and why the entire dataset at cutover satisfies every committed invariant. Only when that evidence exists and rollback has been rehearsed can a NoSQL model change be deployed safely.
