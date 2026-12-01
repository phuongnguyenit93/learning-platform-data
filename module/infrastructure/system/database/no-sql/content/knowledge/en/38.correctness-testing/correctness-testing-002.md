# Designing Minimal, Boundary, and Invalid Datasets

A Java service backed by NoSQL exposes endpoints to look up bookings by customer, update booking status, and return data from search replicas. Testing with a single booking that has all fields populated, a short ID, a normal timestamp, and a valid status may pass cleanly. Yet production systems encounter **the same booking ID across two tenants**, **two records sharing the exact sort timestamp**, **a missing field versus an explicit null**, **monetary amounts exceeding storage types**, **records past their TTL**, **out-of-order CDC events**, or **two writers updating the same version simultaneously**.

Without preparing data designed to trigger these distinctions, tests can pass even when the application harbors serious defects. Conversely, copying millions of production records into a test environment does not necessarily catch bugs; it also creates privacy, performance, and reproducibility risks.

This lesson belongs to **Database NoSQL → Correctness Testing** and teaches how to design three layers of test data:

1. **Minimal data:** the smallest set of entities, relationships, and events needed to prove a behavior or invariant.
2. **Boundary data:** values at, just before, and just beyond the limits of types, business domains, keys, time, sizes, pagination, partitions, and consistency levels.
3. **Invalid data:** inputs or stored states violating schemas, permissions, relationships, version ordering, formats, or invariants; tests must verify the system **rejects them properly with zero side effects**.

> **Principle:** A good fixture is not measured by row count, but by its ability to **distinguish a correct implementation from a specific bug**. Every case should state its **goal**, **initial state**, **operation**, **expected outcome**, **evidence/assertions**, and **reset strategy for repeatability**. "Syntactically valid" data is not necessarily "business valid," and "no exception thrown" does not mean "correct."

> **Scope:** Examples use Java 21 and JUnit Jupiter alongside document, key–value, wide-column, and graph models. Each engine—MongoDB, DynamoDB, Cassandra, HBase, Redis, or Neo4j—has distinct semantics for types, indexes, transactions, consistency, TTLs, and index freshness. Sample JSON/CQL/Cypher payloads and fixtures are illustrative, not ready-to-run production scripts; verify them against your actual driver and engine versions before execution.

## 1. Learning Objectives

After this lesson, you will be able to:

- Derive **assertable invariants** from a business requirement.
- Craft a minimal fixture that genuinely catches missing tenant filters, broken sorting, versioned update races, or deletion bugs.
- Partition input values into **typical valid, boundary valid, boundary invalid, and clearly invalid**.
- Distinguish **missing, explicit null, empty, wrong type, and expired/deleted** in a NoSQL data model.
- Select datasets sufficient to exercise partitions, indexes, fan-out, pagination, cache/CDC, and concurrency.
- Use seeds, frozen clocks, operation IDs, cleanup, and version pinning to make tests repeatable.
- Know when a handful of records suffices and when you must add a **shape/scale/topology fixture**.
- Avoid using real personal data or secrets as default test fixtures.

## 2. Test Data Starts from the Contract, Not a Random Generator

Suppose an API provides four behaviors:

- Look up a booking by `tenant + bookingId`.
- List a customer's bookings ordered by `createdAt` descending, with `bookingId` as tie-breaker.
- Update status guarded by `expectedVersion`.
- Hide deleted or unauthorized bookings.

An assertion like "the query returns two rows" is insufficient. Those two rows could belong to the wrong tenant or arrive in the wrong order.

A **test oracle** must specify the expected truth. For example:

- `GET(T-A, B-001)` returns `T-A/B-001`, never `T-B/B-001`.
- `List(T-A, C-9, limit=2)` returns `B-003` then `B-002` in the defined sort order, with no duplicates or missing keys across page boundaries.
- A conditional update with `expectedVersion=4` succeeds only when the current version is `4`.
- Deleting at source version `7` ensures a late-arriving upsert event at version `6` never resurrects the record.

### 2.1. From Requirement to Data and Assertions

| Requirement | Bug to Catch | Minimal Fixture | Primary Assertion |
| --- | --- | --- | --- |
| Do not leak other tenants' data | Omitting `tenantId` in filter | Two tenants sharing the same `bookingId` | Identity includes exact `tenantId` |
| Deterministic sorting | Sorting only by `createdAt` | Three bookings with identical timestamps | Exact key order across two pages |
| Conditional updates | Lost update | One record + two writers on same version | One commit, one conflict |
| Never resurrect deletes | Backfill writing after `DELETE` | Upsert v6 and delete v7 | Record remains deleted |
| Enforce page limits | Missing `limit` validation | 101 records or `limit=101` | Reject or cap per contract |
| Read exact types | String treated as long | One legacy string-typed document | Decoded/validated per contract |
| TTL | Wrong boundary comparison | Records just before/after expiry | Visibility matches clock/engine |
| Eventual GSI/search | Assuming strong consistency | Source v5, index v4 | Test per freshness contract |

### 2.2. "Minimal" Depends on the Bug You Want to Catch

For point lookups, two documents suffice if one belongs to another tenant with the same `bookingId`. For pagination with `pageSize=2`, at least three matching records are required. For hot-partition testing, three records are **not enough**: you must reproduce the key distribution, item sizes, and load that create the hotspot.

Never reuse one "standard" fixture for every test. **Each test needs a minimal distinguishing set.**

## 3. The Three Data Layers and How They Work Together

### 3.1. Minimal Data — Minimal Distinguishing Fixture

Goals:
- Make the hypothesis explicit.
- Eliminate noise.
- Fail reliably when the code has the target bug.
- Stay easy to read and maintain.
- Reproduce cleanly in CI.

For example, to catch a missing tenant predicate:

~~~~json
[
  {"tenantId":"T-A","bookingId":"B-001","status":"CONFIRMED"},
  {"tenantId":"T-B","bookingId":"B-001","status":"CANCELLED"}
]
~~~~

A single record cannot catch a query filtering only by `bookingId` if IDs happen not to collide.

### 3.2. Boundary Data — Boundary Fixture

Designed to test limits:
- Lengths `0 / 1 / max / max+1`.
- Numbers `-1 / 0 / 1 / long max / overflow`.
- Timestamps right before / at / right after a deadline.
- Minimum and maximum page sizes.
- Arrays, partitions, or documents right at or just over limits.
- Versions `0 / 1 / max valid`.
- Missing / null / empty.
- Two concurrent operations on the same key.

### 3.3. Invalid Data — Invalid/Adversarial Fixture

Designed to verify:
- Parsing rejects malformed input.
- Domain validation rejects rule violations.
- Authorization blocks unauthorized access.
- Conditional writes leave state unchanged on mismatch.
- NoSQL drivers reject raw operators outside the contract.
- Errors never leak internal data.
- Failed operations produce zero side effects.

### 3.4. Combining All Three Layers Does Not Mean Large Datasets Everywhere

Use:
- Small unit tests with 2–5 records.
- Parameterized tables for boundary and negative cases.
- Integration tests against a real database.
- Concurrency tests with controlled event ordering.
- Dedicated scale tests with representative sizes and skew.

Using 200,000 records to test enum parsing is wasteful. Using 2 records to test compaction across wide partitions is unrealistic.

## 4. Illustrative Baseline Dataset for Bookings

Business record definition:

| Field | Domain Type | Required | Meaning |
| --- | --- | --- | --- |
| `tenantId` | Canonical String | Yes | Ownership scope |
| `bookingId` | Canonical String | Yes | Identifier within tenant |
| `customerId` | Canonical String | Yes | Booking owner |
| `propertyId` | Canonical String | Yes | Booked property |
| `status` | Enum | Yes | `PENDING` / `CONFIRMED` / `CANCELLED` |
| `amountMinor` | Long | Yes | Monetary amount in minor units |
| `createdAt` | Instant | Yes | Creation timestamp |
| `version` | Non-negative Long | Yes | Optimistic version |
| `deleted` | Boolean | Yes | Logical deletion flag |
| `expiresAt` | Instant or null | Model-dependent | Absolute expiry |
| `items` | Bounded List | Per contract | Line items |
| `schemaVersion` | Integer | Yes | Format version |

### 4.1. Typical Valid Fixture

~~~~json
{
  "tenantId":"T-A",
  "bookingId":"B-001",
  "customerId":"C-9",
  "propertyId":"P-3",
  "status":"CONFIRMED",
  "amountMinor":1800000,
  "createdAt":"2026-11-14T09:00:00Z",
  "version":4,
  "deleted":false,
  "expiresAt":null,
  "items":[
    {"itemNo":1,"description":"NIGHT","amountMinor":1600000},
    {"itemNo":2,"description":"FEE","amountMinor":200000}
  ],
  "schemaVersion":3
}
~~~~

This JSON illustrates the API/fixture payload; when writing to MongoDB, `createdAt` should be stored as a BSON Date if required by the schema. When reading from DynamoDB or Cassandra, map each engine's native types accurately.

### 4.2. Minimal Dataset for Three Queries

~~~~text
T-A/C-9/B-001 createdAt=2026-11-14T09:00:00Z version=4
T-A/C-9/B-002 createdAt=2026-11-14T09:00:00Z version=1
T-A/C-9/B-003 createdAt=2026-11-14T10:00:00Z version=2
T-B/C-9/B-001 createdAt=2026-11-14T11:00:00Z version=7
~~~~

This dataset verifies:
- Tenant scoping with colliding `bookingId`s.
- Descending `createdAt` sorting.
- `bookingId` tie-breaking.
- Pagination with `limit=2`.
- Excluding tenant B's bookings.

With sort `createdAt DESC, bookingId ASC`, the result for `T-A/C-9` must be:
- `B-003`.
- `B-001`.
- `B-002`.

If the tie-breaker is `DESC`, the order of the two same-timestamp bookings swaps accordingly. **Expected output must always match the actual sort contract.**

## 5. Controlled Minimization: One Bug, One Distinguishing Factor

When testing a tenant-scoped query, do not simultaneously vary:
- Status.
- Timestamp.
- Data type.
- Document size.
- Cache TTL.
- Driver version.

If the test fails, pinpointing the cause becomes hard. Build a baseline fixture and vary **one targeted attribute**.

### 5.1. Delta Debugging

When a bug reproduces only on a 10,000-record dataset:
1. Keep the exact expected failure signature fixed.
2. Partition the dataset into chunks.
3. Re-run on subsets.
4. Shrink iteratively.
5. Retain the records/relationships that trigger the bug.
6. Record the seed, schema, and version of the minimal final subset.

Be careful with bugs that depend on cardinality, ordering, or concurrent load: shrinking too far can make the failure vanish not because the dropped records were irrelevant, but because the trigger condition disappeared.

### 5.2. Proving a Fixture Is Not Too Small

A "GET by `bookingId`" test with only one booking still passes if the code omits `tenantId`. Adding a second record with the same `bookingId` in another tenant exposes the missing filter.

A pagination test with exactly `pageSize` records cannot test `hasNext` or cursors. You need at least `pageSize + 1` records.

A sort test without two equal sort keys cannot verify the tie-breaker.

## 6. Equivalence Partitioning and Boundary-Value Analysis

**Equivalence partitioning** divides inputs into groups expected to follow the same rule. **Boundary-value analysis** targets the edges where behavior transitions from valid to invalid.

Example for a valid `limit` from `1` to `100`:

| Partition | Value | Expected |
| --- | ---: | --- |
| Below range | -1 | Reject |
| Invalid lower boundary | 0 | Reject |
| Valid lower boundary | 1 | Accept |
| Typical value | 50 | Accept |
| Valid upper boundary | 100 | Accept |
| Invalid upper boundary | 101 | Reject |
| Wrong type | "50" | Reject if strict JSON typing |
| Missing | Field omitted | Default or reject per contract |
| Explicit null | null | Default or reject per contract |
| Overflow | 2147483648 | Reject if contract uses int32 |

### 6.1. Do Not Check Only Min and Max

Consider:
- Values right on the boundary.
- Immediate neighbors before and after.
- Null and missing.
- Wrong type.
- Values too large to parse.
- Cross-field constraints creating new rules.

A non-negative `amountMinor >= 0` still needs currency/scale rules; an individually valid `createdBefore` must still be checked against `createdFrom`.

### 6.2. Pairwise Instead of Full Cartesian Products

With 12 fields and 8 cases each, $8^{12}$ combinations are infeasible. Combine:
- Unit tests per field/type.
- Pairwise/combinatorial testing for key interactions.
- Directed tests for invariants, authorization, and transactions.
- Property-based generation.
- A few representative end-to-end scenarios.

Never treat pairwise coverage as sufficient for bugs requiring 3+ simultaneous conditions; keep explicit regression tests for known bugs.

## 7. Missing, Explicit Null, Empty, and Absent Data

This is one of the most important distinctions in NoSQL document models.

Four documents:

~~~~json
{}
~~~~

~~~~json
{"customerNote":null}
~~~~

~~~~json
{"customerNote":""}
~~~~

~~~~json
{"customerNote":[]}
~~~~

do not necessarily mean the same thing—and the fourth is **wrong-typed** if `customerNote` must be a string.

### 7.1. Cases to Test Separately

- Missing field: how do defaults or schema migrations behave?
- Explicit null: is it accepted?
- Empty string: does business validation consider it present content?
- Empty array: valid only for list-typed fields?
- Nested object: wrong type?
- Valid value: are read, write, and serialization accurate?

### 7.2. MongoDB Null Query Caveat

In MongoDB, an equality filter against `null` can match both explicit `null` values and missing fields depending on query semantics. When tests need to distinguish them, combine existence checks or explicit BSON type checks; never assume an equality-to-null query matches only explicit nulls.

### 7.3. DynamoDB `NULL` vs. Absent Attribute

An item with a `NULL`-typed attribute differs from an item lacking that attribute. Test `ConditionExpression`, `AttributeValue` decoding, and schema mappers per contract rather than assuming equivalence.

### 7.4. Redis: Absent Key vs. Empty Value

A `GET` returning nil/absent differs from a key holding an empty string. An absent Redis hash field likewise differs from a field holding an empty string. Write assertions matching command semantics and serializer behavior.

## 8. Numeric Boundaries: int32, int64, Decimal, and Precision

A non-negative long field `amountMinor` can include these test cases:

| Case | Value | Goal |
| --- | ---: | --- |
| Negative | -1 | Domain rejection |
| Zero | 0 | Allow/reject per contract |
| Minimum positive | 1 | Rounding |
| Typical | 1500000 | Baseline |
| Int32 maximum | 2147483647 | Codec boundary |
| Int32 max + 1 | 2147483648 | Ensure no downcasting |
| Long maximum | 9223372036854775807 | Arithmetic overflow checks |
| Over long max | 9223372036854775808 | Parse rejection |
| String number | "1500000" | Type strictness |
| Floating number | 1500000.5 | No silent truncation |
| NaN/Infinity | Invalid in standard JSON | Reject |
| Decimal scale | 1.005 | Rounding policy |

### 8.1. Addition Can Overflow Even When Each Operand Is Valid

If line-item amounts are longs:
- `A = Long.MAX_VALUE`.
- `B = 1`.

Each field fits in `long`, yet their sum overflows. Tests must assert the system **rejects the sum or uses a wider type**, never producing a negative total.

### 8.2. Never Coerce Money Through `double`

For instance, `amountMinor` uses integer minor units paired with a currency. When using `Decimal128` or `BigDecimal`:
- Preserve scale.
- Preserve precision.
- Enforce rounding mode.
- Enforce currency compatibility.
- Never silently truncate.

### 8.3. Comparing Types in Fixtures

A document storing BSON `Long` and one storing BSON `String` with identical digits must not be treated as equal when checking raw storage types. Mapper and type-conversion tests should seed data using typed writes rather than relying solely on JSON strings.

## 9. Strings, Unicode, and Identifiers

A boundary set for `displayName` or a search keyword can include:
- Empty string.
- Single character.
- Exact max length.
- `max + 1` length.
- Vietnamese diacritics.
- Unicode combining marks.
- Emoji or characters outside the Basic Multilingual Plane.
- Leading/trailing whitespace.
- Tabs, newlines, control characters.
- Separator characters inside IDs/keys.
- Visually similar characters with different code points.
- Strings containing regex or query DSL metacharacters.

### 9.1. "Length" Has Multiple Meanings

In Java:
- `String.length()` counts UTF-16 code units.
- `codePointCount` counts Unicode code points.
- User-perceived grapheme clusters can differ from both.
- Storage limits on encoded UTF-8 bytes differ yet again.

If a contract specifies max UTF-8 bytes, testing a 100-character ASCII string is insufficient; use multi-byte Unicode strings.

### 9.2. Canonicalization Must Be Consistent

A customer ID may be case-sensitive. If authorization or caching lowercases it while the DB query uses the raw string, cache collisions or cross-tenant leaks can occur. Fixtures should include:
- `"T-A"` and `"t-a"` when the contract is case-sensitive.
- IDs containing separators.
- Leading zeros.
- Unicode normalization variants if supported.
- Empty/malformed IDs.

Do not blindly normalize every field; business IDs and display text have different semantics.

### 9.3. Operator-Like Values Must Never Become Query Syntax

If an API expects a `status` enum string, an object with operator-like keys must be rejected:

~~~~json
{"status":{"$ne":"CANCELLED"}}
~~~~

Tests must verify:
- HTTP/client validation outcome.
- No raw query operator reaches the DB.
- No other tenant's data appears in the response.
- No side effects occur.
- Logs never record raw secrets.

## 10. Time: Exactness at the Boundaries

Suppose a filter is:

~~~~text
createdFrom <= createdAt < createdBefore
~~~~

with bounds:
- `from = 2026-11-14T00:00:00Z`.
- `before = 2026-11-15T00:00:00Z`.

The dataset needs at least:

~~~~text
R1 = 2026-11-13T23:59:59.999Z -> excluded
R2 = 2026-11-14T00:00:00.000Z -> included
R3 = 2026-11-14T12:00:00.000Z -> included
R4 = 2026-11-14T23:59:59.999Z -> included
R5 = 2026-11-15T00:00:00.000Z -> excluded
~~~~

If the code uses `<=` instead of `<` for the upper bound, `R5` leaks into results. A single midday record would never catch that bug.

### 10.1. Precision Mismatches

SQL timestamp microseconds, BSON Date milliseconds, and Java `Instant` nanoseconds differ in precision. Test:
- Values sharing the same millisecond but differing in microseconds/nanoseconds.
- Rounding vs. truncation on conversion.
- Equality and range checks at precision boundaries.
- Avoid creating test timestamps that the storage engine cannot faithfully represent.

### 10.2. UTC and Timezones

Test:
- ISO timestamps with `Z`.
- Offsets like `+07:00` representing the same instant.
- Date-only values in a business timezone.
- UTC midnight.
- DST transitions if the system uses a DST-observing timezone.
- Leap days and month-end boundaries.

Never test date logic with naive string comparisons.

### 10.3. Clock Injection

For domain logic checking `expiresAt`:
- Inject `java.time.Clock`.
- Use a fixed clock in unit tests.
- Advance the clock deterministically.
- Test before, at, and after expiry.

**However, a fake `Clock` inside the JVM does not control Redis/MongoDB/Cassandra server clocks.** TTL integration tests require engine-appropriate conditions and waits.

## 11. TTL, Expired, and Tombstone Are Three Different States

Suppose a key has expiry instant `T`.

Cases:
1. Read at `T - 1 ms`.
2. Read at `T`.
3. Read at `T + 1 ms`.
4. Logically expired while physical bytes are not yet reclaimed.
5. Explicit `DELETE` before TTL.
6. Re-creating the key after delete.
7. An old upsert event arriving after a delete event.

### 11.1. What to Assert

If the contract says a record is no longer visible when `now >= expiresAt`:
- Unit-test domain logic using `Clock`.
- Integration-test against the engine honoring actual TTL semantics.
- Do not assert physical storage bytes are reclaimed at exact instant `T`.
- Ensure old backfills cannot resurrect deletes committed after the snapshot.

### 11.2. Redis TTL Tests

Test:
- Key with no TTL.
- Key about to expire.
- Expired key.
- Key evicted by memory policy rather than TTL.
- Existing key with an empty string value.
- TTL reset behavior on `SET` with and without `KEEPTTL`.
- Replica/failover behavior in an appropriate test setup.

Timing tests must use bounded polling rather than sleeping an exact 1 ms and assuming instantaneous server reaction.

### 11.3. Cassandra/HBase Tombstones

Test more than simple absence:
- Write v1.
- Delete/tombstone v2.
- Late write/replay v1.
- Repair and compaction.
- TTL expiry.
- Permitted re-insert v3.

Especially with timestamp-based conflict resolution, a write with a higher timestamp can let stale data "win." Fixtures must control timestamps explicitly rather than assuming application version equals storage timestamp.

## 12. Key and Partition Boundaries

A query-aligned key might look like:

~~~~text
tenantId#customerId#bucketDay
~~~~

Fixtures should cover:
- Two tenants with the same `customerId`.
- A customer straddling a day boundary.
- An empty bucket.
- A bucket with 1 row.
- A bucket with exactly `pageSize` rows.
- A bucket with `pageSize + 1` rows.
- A bucket approaching target max partition size.
- A tenant generating hot-key traffic.
- An ID containing separators requiring escaping/encoding.

### 12.1. Cross-Tenant Duplicate IDs Are Valuable Test Data

Some fixtures accidentally make `bookingId` globally unique across the test database when production only requires uniqueness **within a tenant**. That hides missing tenant filters. Seed the same `bookingId` in both `T-A` and `T-B`.

### 12.2. Hot Keys and Wide Partitions Are Different

A hot key receives heavy read/write traffic. A wide partition holds millions of clustering rows. Their resource profiles differ:

- Small unit fixtures prove key routing.
- Skewed load fixtures test capacity and hotspots.
- Never use uniform random keys to simulate an oversized tenant.

### 12.3. Salted/Hashed Buckets

If a schema uses hashed buckets:
- Test that the same key consistently maps to the same bucket per version.
- Verify zero lost records if bucket count changes.
- Verify fan-out queries gather all matching keys.
- Verify no duplicates during rebalancing.
- Test boundary `bucketId` `0` and `N - 1`.
- Never rely on Java `String.hashCode()` for cross-system routing if a stable cross-language hash is required.

## 13. Array and Document Nesting Boundaries

Cases for booking `items`:
- Absent list.
- Null list.
- Empty list.
- Single item.
- Maximum allowed items.
- `max + 1` items.
- Duplicate `itemNo`.
- Item with negative amount.
- Nested object with wrong type.
- Item missing a mandatory field.
- Sum of items mismatching `totalMinor`.
- Large payload pushing the document against size limits.

### 13.1. Atomic Aggregate Tests

If a MongoDB document embeds both `items` and `totalMinor`:
- After an update, items and total must remain consistent.
- A conditional version update protects concurrent edits per contract.
- Assert the sum/invariant, not just array length.
- Never infer multi-document consistency from single-document atomicity.

### 13.2. Nested Paths vs. Flat Fields

A document with:

~~~~json
{"metadata":{"channel":"web"}}
~~~~

differs from:

~~~~json
{"metadata.channel":"web"}
~~~~

depending on storage and query semantics. Test mapping explicitly when using nested paths, and never allow raw client input to inject arbitrary operators or paths.

### 13.3. BSON / Document Size

Fixtures just below and just above document-size limits must be generated with the actual driver/codec and engine. Do not estimate from UTF-8 JSON length and assume it matches BSON overhead. Verify limits via budgeted integration tests.

## 14. Boundary Data for Indexes and Queries

An index on:

~~~~text
tenantId, customerId, createdAt DESC, bookingId ASC
~~~~

can serve a customer timeline. Fixtures need:
- Rows with identical `createdAt`.
- Different tenant/customer rows sharing the same timestamp.
- Rows at lower and upper date boundaries.
- A row missing the sort field if legacy schemas permit it.
- Records with `null` values if supported by the engine.
- Row counts equal to `pageSize` and `pageSize + 1`.
- Concurrent inserts between pages.
- Missing or differing indexes in test environments when verifying query-plan fallbacks.

### 14.1. Asserting Only Row Count Is Not Enough

If the expected order is `B-003, B-001, B-002`, assert the **ID sequence**. Returning the right count from the wrong tenant or in the wrong order is still a bug.

### 14.2. Negative Filter Inputs

Cases:
- Unsupported sort field.
- Unknown filter operator.
- Inverted time range.
- Oversized page limit.
- Tampered page cursor.
- Cursor from another tenant.
- Invalid ID type.

Tests must verify rejection per contract rather than silently dropping the filter and widening the query.

### 14.3. Querying via Secondary Indexes

A GSI or search index may be eventually consistent:
- Include `sourceVersion` in test data.
- Poll within a bounded deadline until the target reflects the expected version.
- Record freshness lag.
- Never assert immediate visibility if the contract is eventual.

### 14.4. Query Plans Depend on Data and Environment

A 10-record fixture rarely exposes full-scan costs. When validating index usage and performance, build datasets with realistic cardinality and selectivity and inspect explain plans in the target engine.

## 15. Invalid Data: Layering to Assign Responsibility

Invalidity spans multiple layers:

| Layer | Example | Expected |
| --- | --- | --- |
| JSON syntax | Missing closing brace | Parse rejection |
| JSON type | `status` is an object instead of string | Type rejection |
| JSON structure | Duplicate or unknown fields | Reject per strict policy |
| Domain | Negative `amountMinor` | Reject |
| Relationship | Non-existent `customerId` | Reject or handle per policy |
| Authorization | Booking belongs to another tenant | Deny / not found per policy |
| Concurrency | Stale `expectedVersion` | Conflict |
| State machine | Forbidden `CANCELLED → CONFIRMED` | Reject |
| Query resource | `IN` with 100,000 values | Reject / throttle |
| Storage constraint | Document exceeds max bytes | Fail without corruption |
| Event ordering | Upsert v6 arrives after delete v7 | Skip stale event |
| External system | Duplicate payment callback | Idempotent, no duplicate effect |

### 15.1. "Invalid" Does Not Always Mean Throwing an Exception

If a stale CDC event v5 arrives after v6, **ignoring the event** may be the correct behavior. If a user lacks permission for another tenant, returning 404 to conceal existence may match policy. On optimistic version mismatch, 409/conflict is more appropriate than 500.

Tests must verify the contracted outcome rather than assuming `invalid == RuntimeException`.

### 15.2. Check More Than Status Codes

When input is rejected:
- Zero writes occur.
- Version does not change.
- Zero outbox, notification, or payment side effects occur.
- Existence of unauthorized resources is not leaked.
- Secrets and raw PII are not logged.
- Rejection metrics record the proper reason.

### 15.3. Invalid Stored State Differs from Invalid Requests

Production may hold legacy records violating current schemas. When testing readers:
- Does decoding fail per policy or fall back?
- Is the record quarantined?
- Are partial results returned?
- Is an alert emitted?
- Never silently substitute defaults that corrupt monetary amounts or statuses.

Data already stored in a database is not automatically trustworthy.

## 16. Dangerous Inputs for Query Builders

A public API accepting a `status` enum must never accept an object:

~~~~json
{"status":{"$ne":"CANCELLED"}}
~~~~

An API allowing sorting only by `CREATED_AT` must never accept:

~~~~json
{"sortBy":"internalRiskScore"}
~~~~

An endpoint updating `displayName` must never accept:

~~~~json
{
  "displayName":"Test",
  "tenantId":"T-OTHER",
  "role":"ADMIN"
}
~~~~

Invalid fixtures should guard against:
- Wrong types.
- Unknown fields.
- Operator-like objects.
- Nested paths.
- Raw update operators.
- Injection-like strings (treated as literals or rejected per contract).
- Deeply nested JSON.
- Oversized arrays.
- Cross-tenant IDs.

**Never send adversarial test payloads to unauthorized production services.** Use isolated test clusters and synthetic tenants.

## 17. Java 21: Records for Meaningful Fixtures

A plain Java record reduces mistakes when building valid inputs:

~~~~java
import java.time.Instant;

public enum Status {
    PENDING, CONFIRMED, CANCELLED
}

public record BookingCase(
        String tenantId,
        String bookingId,
        String customerId,
        Status status,
        long amountMinor,
        Instant createdAt,
        long version,
        boolean deleted
) {
    public BookingCase {
        if (tenantId == null || tenantId.isBlank()
                || bookingId == null || bookingId.isBlank()
                || customerId == null || customerId.isBlank()
                || status == null || createdAt == null
                || version < 0 || amountMinor < 0) {
            throw new IllegalArgumentException("invalid fixture");
        }
    }
}
~~~~

### 17.1. Do Not Force All Invalid JSON into Typed Records

This record prevents invalid types in Java, making it ideal for **valid domain fixtures**. To test JSON deserialization receiving `status` as an object or `amount` as a string, supply **raw HTTP/JSON inputs** or untyped representations.

If tests only build always-valid `BookingCase` instances, they will never exercise the deserialization boundary.

### 17.2. Name Fixture Factories After Scenarios

~~~~java
import java.time.Instant;

public final class BookingFixtures {
    private BookingFixtures() {}

    public static BookingCase confirmed(
            String tenant, String id, long version
    ) {
        return new BookingCase(
                tenant,
                id,
                "C-9",
                Status.CONFIRMED,
                1800000L,
                Instant.parse("2026-11-14T09:00:00Z"),
                version,
                false
        );
    }

    public static BookingCase deleted(
            String tenant, String id, long version
    ) {
        BookingCase base = confirmed(tenant, id, version);
        return new BookingCase(
                base.tenantId(),
                base.bookingId(),
                base.customerId(),
                base.status(),
                base.amountMinor(),
                base.createdAt(),
                base.version(),
                true
        );
    }
}
~~~~

### 17.3. Avoid Fixture Defaults That Hide Bugs

If every fixture shares:
- The same tenant.
- The same status.
- The same timestamp.
- `version=1`.
- No deletes.
- No nulls.

then many broken code paths will still pass. Factories provide convenient baselines, while each test must introduce **targeted distinguishing data**.

## 18. JUnit 5: Testing Value Ranges with `ParameterizedTest`

A sample validator:

~~~~java
public final class PageLimit {
    private PageLimit() {}

    public static int validate(Integer value) {
        if (value == null) {
            return 50;
        }
        if (value < 1 || value > 100) {
            throw new IllegalArgumentException("limit");
        }
        return value;
    }
}
~~~~

JUnit Jupiter:

~~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.junit.jupiter.api.Test;

final class PageLimitTest {
    @ParameterizedTest
    @ValueSource(ints = {-1, 0, 101, Integer.MAX_VALUE})
    void rejectsOutsideRange(int input) {
        assertThrows(
                IllegalArgumentException.class,
                () -> PageLimit.validate(input)
        );
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 50, 100})
    void acceptsBoundariesAndTypicalValues(int input) {
        assertEquals(input, PageLimit.validate(input));
    }

    @Test
    void missingUsesDocumentedDefault() {
        assertEquals(50, PageLimit.validate(null));
    }
}
~~~~

**Limitation:** This is a unit test on values already parsed as `Integer`. It does not test JSON string `"50"`, JSON `null`, or decoder overflows. Add separate API/parser tests.

### 18.1. Case-Driven `ParameterizedTest` with Expected Outcomes

For multi-variable cases, use `@MethodSource` with a test-case record containing:
- Name.
- Raw input.
- Expected status/error.
- Expected stored state.
- Expected events.

Avoid packing unrelated assertions into one test method where failures become hard to diagnose.

## 19. JUnit 5: Verifying Tenant Isolation with Minimal Data

A repository-level test should seed:

~~~~text
(T-A, B-001, CONFIRMED)
(T-B, B-001, CANCELLED)
~~~~

and assert:

~~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

final class BookingLookupTest {
    private final BookingRepository repository =
            createIsolatedTestRepository();

    @Test
    void sameBookingIdAcrossTenantsIsNeverConfused() {
        repository.insert(BookingFixtures.confirmed("T-A", "B-001", 1));
        repository.insert(BookingFixtures.confirmed("T-B", "B-001", 1));

        BookingCase result = repository
                .findByTenantAndId("T-A", "B-001")
                .orElseThrow();

        assertAll(
                () -> assertEquals("T-A", result.tenantId()),
                () -> assertEquals("B-001", result.bookingId()),
                () -> assertEquals(Status.CONFIRMED, result.status())
        );
    }

    // Repository/factory are test-specific interfaces/adapters.
}
~~~~

This illustrates the test structure; `createIsolatedTestRepository` and `BookingRepository` must be defined in your project. If the repository queries only by `bookingId` while test IDs happen to be globally unique, the test passes falsely. Sharing the same ID across two tenants exposes the defect.

### 19.1. Also Verify Negative Paths

- `T-A` cannot look up a booking `B` that exists only in `T-B`.
- `T-A` cannot update or delete `T-B`'s booking.
- Counts or sort orders never leak another tenant's fields.
- Error messages never log or expose another tenant's details.

## 20. Testing Pagination with Three Records, Not Thousands

Suppose `pageSize=2` and sort order is:
- `createdAt DESC`.
- `bookingId ASC`.

Data:

~~~~text
B-003 @ 2026-11-14T10:00Z
B-001 @ 2026-11-14T09:00Z
B-002 @ 2026-11-14T09:00Z
~~~~

Expected:
- Page 1: `B-003, B-001`.
- Page 2: `B-002`.
- Zero duplicates or omissions.

With only two records, the test cannot prove cursor continuation works.

### 20.1. Why Is a Tie-Breaker Necessary?

Two records with identical `createdAt` lack a total order if sorted only by timestamp. Keyset cursors must encode all sort keys to locate the next item unambiguously.

### 20.2. Testing Under Concurrent Inserts

In a separate test:
1. Read page 1.
2. Insert a booking whose `createdAt` falls between existing records.
3. Read page 2.
4. Compare behavior against the contract: snapshot consistency or live pagination?

Never assert zero duplicates/omissions across pages during concurrent mutations unless the API guarantees snapshot/cursor isolation.

### 20.3. Page Tokens Are Not Credentials

Replaying a token issued to tenant B under tenant A must be rejected per policy; even signed tokens must be bound to tenant and query scope.

## 21. Data for Testing Optimistic Concurrency

One record:

~~~~json
{
  "tenantId":"T-A",
  "bookingId":"B-001",
  "status":"PENDING",
  "version":4
}
~~~~

Two writers:
- A attempts `PENDING → CONFIRMED` with `expectedVersion=4`.
- B attempts `PENDING → CANCELLED` with `expectedVersion=4`.

Exact semantics depend on the state machine, but when both updates execute via proper compare-and-set, **both cannot succeed from the same version 4**.

### 21.1. Minimal Fixture vs. Random Timing

One record + two actors + a barrier suffice to create contention. You do not need 100,000 records. Use `CountDownLatch`, `CyclicBarrier`, or test hooks instead of random sleeps.

### 21.2. Required Evidence

- Each attempt ID.
- Expected version.
- Outcome.
- Resulting version.
- Final source state.
- Side effects / outbox event counts.
- Exactly one valid transition applied.

### 21.3. Timeouts in Concurrency Tests Are Not Always Rollbacks

If a write times out after the server already committed, the client outcome is **UNKNOWN**. Tests should reconcile via `operationId`/ledger rather than asserting `timeout == no-write`.

## 22. Java 21: Reproducible Two-Actor Schedule

~~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class TwoWriterSchedule {
    private final CountDownLatch bothReady =
            new CountDownLatch(2);
    private final CountDownLatch release =
            new CountDownLatch(1);

    public void awaitStart() throws InterruptedException {
        bothReady.countDown();
        if (!release.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("start barrier timeout");
        }
    }

    public void releaseBoth() throws InterruptedException {
        if (!bothReady.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("writers not ready");
        }
        release.countDown();
    }
}
~~~~

Test runner:
- Seed entity at version 4.
- Launch two threads that call `awaitStart` and then issue conditional updates.
- Main thread calls `releaseBoth`.
- Wait on both futures/threads with timeouts.
- Assert one success, one conflict, and final version 5.
- Clean up the fixture.

### 22.1. Limits of Releasing a Barrier Simultaneously

Releasing threads simultaneously does not force every DB operation to interleave in one deterministic order. To reproduce a race at a critical boundary deterministically, use test hooks controlling "read version", "pause", "write", and "resume" in test environments. Never expose such hooks on uncontrolled production routes.

### 22.2. Do Not Rely on Exact Sleeps

`Thread.sleep(50)` introduces only a relative delay, not a guaranteed execution order. GC pauses, CI load, and OS scheduling will make sleep-based tests flaky.

## 23. Fixtures for Event Ordering and CDC

A source emits:

~~~~text
UPSERT B-001 v5 status=PENDING
UPSERT B-001 v6 status=CONFIRMED
DELETE B-001 v7
~~~~

Test arrival sequences:
- `5, 6, 7` (normal).
- `6, 5, 7` (out-of-order).
- `6, 6, 7` (duplicate).
- `7, 5, 6` (delete arrives before older updates).
- `5, 7, 6` (late upsert after delete).
- `5, 6, 5, 7` (backfill replay).

### 23.1. Oracle

After applying `v7 DELETE`, an upsert at `v6` must never resurrect `B-001`. If a valid `v8 UPSERT` represents a business-permitted re-creation, the target handles it per explicit policy.

### 23.2. Preserve Metadata, Not Just Payload

Every event needs:
- Stable entity key.
- `tenantId`.
- `eventId`.
- `sourceVersion`.
- `schemaVersion`.
- Deleted/tombstone flag.
- Source commit position/epoch if available.
- Payload.
- Correlation/`operationId`.

If no reliable version or ordering field exists, the fixture must make explicit how the engine or consumer establishes order.

### 23.3. Backfill Race

Test:
1. Snapshot reader captures v5.
2. CDC updates target to v6.
3. Backfill writes v5 afterward.
4. Verify target retains v6.

A test that seeds only v5 and runs backfill alone will never catch overwrite bugs.

### 23.4. Lost Events

Source is at v7 while target is at v5. If event v6 is lost:
- Current-state snapshots/backfills can reconcile final state.
- Current snapshots alone cannot reconstruct all historical notifications or audit records.
- Tests must distinguish current-state projections from event-sourced histories.

## 24. Consistency Testing: Never Assume "Immediate Read Must Match"

In distributed NoSQL, expected outcomes depend on:
- Read/write consistency levels.
- Primary/replica selection.
- Session tokens.
- Transaction boundaries.
- GSI/index freshness.
- CDC lag.
- Cache policies.

### 24.1. Strong vs. Eventual

If the API guarantees read-your-writes:
- After write ACK, reads in the same session must observe at least `minVersion` per contract.
- Tests assert `sourceVersion >= committedVersion`.

If the API is eventual:
- Never assert immediate reads always return the new version.
- Assert **convergence within the published freshness bound**.
- Record elapsed time from ACK to visibility.
- Fail the test if the bound is exceeded.

### 24.2. Bounded Polling Instead of Fixed Sleeps

Pseudo-flow:

~~~~text
write source -> version 8
deadline = now_monotonic + allowedLag
repeat until deadline:
    read projection
    if version >= 8: PASS
    wait bounded interval
if deadline: FAIL with sourceVersion, targetVersion, elapsed
~~~~

Avoid a fixed 500 ms sleep across all environments; it is both flaky under load and needlessly slow when fast.

### 24.3. Eventual Lag Is Not Always Acceptable

Eventual consistency still needs monitoring and SLAs. A projection lagging 30 minutes against a 5-second SLO is not "correct" just because the model is called eventually consistent.

### 24.4. Testing Under Network Partitions

During replica lag or network partitions:
- Record the failure mode.
- Never confuse `503`/timeout with `NOT_FOUND`.
- Never infer that $R + W > N$ guarantees linearizability in every engine without inspecting membership, repair, and engine semantics.
- Verify against the vendor's exact consistency guarantees.

## 25. Key–Value: Minimal and Boundary Datasets

A key–value store serving as a booking cache:

~~~~text
booking:T-A:B-001 -> serialized booking v4
booking:T-B:B-001 -> serialized booking v7
booking:T-A:B-002 -> empty string (invalid for booking schema)
booking:T-A:B-003 -> absent
~~~~

Tests:
- Tenant namespacing.
- Key existence vs. absence.
- Empty/corrupted value decoding.
- Version-aware cache fill.
- TTL before/after expiration.
- Eviction vs. expiry.
- Large values near storage limits.
- Multi-key operations across shard/slot boundaries.

### 25.1. Cache Stampedes Require Different Datasets and Load

An expiring hot key + many concurrent callers:
- Assert origin load stays bounded if singleflight is used.
- Assert stale fills never overwrite newer versions.
- Measure `429`/timeouts if admission control is enabled.
- Never test with only a single thread.

### 25.2. Redis Specifics

For Redis:
- `GET` nil vs. empty string.
- Hash field absent vs. empty.
- Key type mismatch (`WRONGTYPE`).
- TTL semantics.
- Sorted-set score ties.
- Cluster hash-slot key placement.
- Eviction policies.
- Lua script key/argument validation.

Do not generalize Redis-specific assumptions as universal behavior across all KV engines.

## 26. Document Stores: Flexible Schemas Still Need Schema Tests

A MongoDB collection may contain multiple generations of documents:

~~~~json
{"bookingId":"B-v1","amountMinor":"1500000","schemaVersion":1}
~~~~

~~~~json
{"bookingId":"B-v2","amountMinor":1500000,"schemaVersion":2}
~~~~

~~~~json
{"bookingId":"B-v3","amountMinor":1500000,"currency":"VND","schemaVersion":3}
~~~~

These are illustrative JSON representations; when testing exact BSON types, write typed values via the driver.

### 26.1. Testing Schema Evolution

- How does a v3 reader decode v1 and v2?
- Is there an eager migration or lazy upgrade?
- Are unknown fields ignored or rejected?
- How is missing `currency` defaulted?
- Are string amounts converted cleanly or quarantined?
- Does re-serialization drop unknown historical fields?
- How do unique constraints, indexes, and filters behave with wrong-typed values?

### 26.2. Embedded Arrays

Tests:
- Empty array.
- Single item.
- Maximum items.
- Duplicate `itemNo`.
- Missing nested fields.
- Document growth exceeding policy.
- Atomic updates to items + total.

### 26.3. Compound Indexes

Tests:
- Query sorting.
- Collation.
- Null/missing values.
- Multikey indexes on arrays.
- Sparse/partial indexes where used.
- Index build status and versions.

### 26.4. Referential Consistency

Bookings reference `customerId` without automatic foreign keys in many document models. Fixtures include:
- Existing customer.
- Missing customer.
- Deleted customer.
- Cross-tenant `customerId`.
- Customer rename.
- Booking with an embedded historical `displayName`.

Expected behavior must follow contract: reject, eventual repair, render snapshot, or fallback.

## 27. DynamoDB: Partition Keys, Sort Keys, and Item Types

A table with:

~~~~text
PK = TENANT#T-A#CUSTOMER#C-9
SK = BOOKING#20261114#B-001
~~~~

Fixtures:
- Same `PK`, multiple `SK` values.
- Different `PK`, same `SK`.
- Empty partition.
- Page limit boundary.
- `LastEvaluatedKey` behavior.
- Items near size policy limits.
- String (`S`) vs. Number (`N`) attributes.
- Conditional write match/mismatch.
- GSI lag.
- Batch partial / `UnprocessedItems`.
- TTL expiry.

### 27.1. `Query` vs. `Scan`

A `FilterExpression` behaves like a post-read SQL `WHERE`, not a `KeyConditionExpression`, and does not reduce consumed read capacity the same way. Cost-validation fixtures need sufficiently large partitions and realistic distributions.

### 27.2. DynamoDB GSI

Source item v5 may have committed before the GSI reflects it. Test:
- Table point reads at the supported consistency.
- GSI queries.
- Comparing version and lag.
- Never asserting strong GSI reads since DynamoDB does not provide them.

### 27.3. `ConditionalCheckFailed`

When `expectedVersion` mismatches, tests must verify:
- Item remains unchanged.
- Zero business side effects emitted.
- Appropriate conflict returned.
- No infinite retries as if it were a transient network error.

## 28. Wide-Column: Cassandra and HBase

### 28.1. Partition-Aligned Cassandra Fixtures

A table:

~~~~sql
CREATE TABLE booking_by_customer_day (
    tenant_id text,
    customer_id text,
    bucket_day date,
    created_at timestamp,
    booking_id text,
    status text,
    PRIMARY KEY (
      (tenant_id, customer_id, bucket_day),
      created_at,
      booking_id
    )
);
~~~~

Test:
- Empty partition.
- Single-row partition.
- Partition with `pageSize` rows.
- Partition with `pageSize + 1` rows.
- Multiple rows sharing `created_at` with distinct `booking_id`.
- Bucket boundary at `23:59:59.999` vs. `00:00`.
- Very wide partition.
- Tombstones and TTL.
- Missing/legacy columns.
- Read consistency level variations.

### 28.2. Do Not Turn Consistency Tests into In-Memory Unit Tests

Cassandra read/write consistency, replica repair, and tombstones require integration/distributed tests. Unit tests validate key builders and mappers; they cannot prove cluster-level guarantees.

### 28.3. HBase Row Keys

Example row key:

~~~~text
T-A#C-9#20261114#B-001
~~~~

Test:
- Prefix scan boundaries.
- Byte encoding and lexicographic ordering.
- Leading zeros.
- Unicode keys.
- Region splits and hot prefixes in scale tests.
- Cell versions/timestamps.
- Tombstone/delete markers.
- Column family TTLs.
- Absent vs. empty qualifiers.

### 28.4. Version Ordering Differs

Cassandra write timestamps and HBase cell timestamps are not automatically equivalent to domain `sourceVersion`. Fixtures must specify:
- Storage timestamp.
- Business version.
- Event ID.
- Expected visibility.

## 29. Graph: Minimal Data and Fan-Out Cases

A domain graph:

~~~~text
(Customer C-1)-[:BOOKED]->(Booking B-1)
(Booking B-1)-[:FOR]->(Property P-1)
(Property P-1)-[:HAS_TAG]->(Tag T-SEA)
(Customer C-2)-[:VIEWED]->(Property P-1)
~~~~

### 29.1. Minimal Traversal Tests

To test "find properties matching tag viewed by same-tenant customers," include:
- An existing start node.
- A valid path.
- An invalid path (different tenant).
- A path with a disallowed edge type.
- A graph with no matching path.

Testing only one valid path will not catch queries that traverse too far or omit tenant filters.

### 29.2. Edge Direction

If `BOOKED` is a directed edge `Customer → Booking`:
- Test forward traversal.
- Test reverse traversal if allowed by the query contract.
- Never treat directed edges as undirected unless semantics dictate it.

### 29.3. Cycles and Duplicate Paths

Add:
- An `A → B → A` cycle.
- Two distinct paths reaching `P-1`.
- A self-loop if the schema permits it.
- Disconnected nodes.

Assert:
- No infinite traversal.
- Correct `DISTINCT` semantics.
- Max depth honored.
- Path ordering where specified.
- Authorization enforced on every node and edge.

### 29.4. Supernodes

A popular `Tag` connects to huge numbers of properties. Testing query cost requires a representative degree distribution, not a 4-node graph. Still, a 4-node graph suffices to verify path and edge-type correctness.

## 30. Relationship Errors and Integrity Fixtures

NoSQL models often omit foreign keys. Tests should construct:
- A booking pointing to a non-existent customer.
- A booking pointing to a customer in another tenant.
- A payment referencing a non-existent `bookingId`.
- A deleted booking still visible in a read projection.
- Negative inventory counts.
- Two bookings occupying the same slot when prohibited by policy.
- A payment marked `CONFIRMED` whose ledger lacks an `operationId`.

### 30.1. Bad Source Data vs. Bad Derived Copy?

If a read model lacks customer `displayName`:
- Is the source customer actually missing?
- Has the CDC event simply not arrived yet?
- Did the projection transformer drop the field?
- Was a schema migration incompatible?

Create distinct fixtures for each cause rather than asserting only "missing name on screen."

### 30.2. Testing Repair Jobs

A repair job must:
- Identify orphans accurately.
- Never mutate the wrong tenant.
- Never overwrite newer versions.
- Support dry-run and audit logs.
- Be idempotent.
- Never re-trigger notification or payment side effects.

## 31. Authentication and Authorization in Test Data

A schema-valid dataset that skips authorization checks will miss cross-tenant bugs.

Minimal fixtures:
- Tenant A, user A1.
- Tenant A, user A2 with different permissions.
- Tenant B, user B1.
- Booking A1 belonging to A.
- Booking A2 belonging to A but private.
- Booking B1 belonging to B.
- A colliding ID shared between A and B if permitted by contract.

Test operations:
- Read by ID.
- Query/list.
- Sort/projection.
- Update.
- Delete.
- Aggregate/count.
- Export.
- Graph traversal.
- Cache lookup.
- Cursor reuse.

### 31.1. Authorization Oracle

Look beyond HTTP status codes. Verify:
- Identity of every returned record.
- Aggregations exclude unauthorized records.
- Sort order leaks no hidden data.
- Zero writes occur.
- Error messages do not confirm existence in violation of policy.

### 31.2. Never Store Real Tokens in Fixtures

Construct synthetic test principals and claims; never commit real access tokens, secrets, emails, or customer addresses.

## 32. Snapshots, Backups, Restores, and Boundary Data

To test restore correctness:
- Snapshot contains record v5.
- Live database reaches v6 after snapshot.
- Record deleted at v7.
- TTL expiration between snapshot and restore.
- Different schema version.
- Unrestored indexes or permissions.
- Selective restore of just 3 records.

### 32.1. Never Blindly Replace

Test a selective restore patch:
- Preserves valid newer fields.
- Never resurrects deleted records.
- Uses expected live versions.
- Raises conflict if live data changed.
- Emits zero duplicate side effects.
- Verifies per-key membership, values, and versions.

### 32.2. Backup Checksums Are Not Enough

A valid checksum does not prove the business data was consistent at backup time. Restore tests must verify schemas, transaction invariants, key sets, and query paths.

### 32.3. Data with PITR Gaps

If a log chain is missing a segment, the system must not claim a consistent restore past the gap. Test error reporting and explicit `UNKNOWN`/`BLOCKED` recovery states.

## 33. Java 21: `Clock` Injection for Testing Expiry Policies

Pure application policy:

~~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        return expiresAt != null
                && !clock.instant().isBefore(expiresAt);
    }
}
~~~~

JUnit:

~~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

final class ExpiryPolicyTest {
    @Test
    void expiresExactlyAtDeadline() {
        Instant deadline =
                Instant.parse("2026-11-14T12:00:00Z");

        ExpiryPolicy before = new ExpiryPolicy(
                Clock.fixed(deadline.minusMillis(1), ZoneOffset.UTC)
        );
        ExpiryPolicy at = new ExpiryPolicy(
                Clock.fixed(deadline, ZoneOffset.UTC)
        );
        ExpiryPolicy after = new ExpiryPolicy(
                Clock.fixed(deadline.plusMillis(1), ZoneOffset.UTC)
        );

        assertFalse(before.isExpired(deadline));
        assertTrue(at.isExpired(deadline));
        assertTrue(after.isExpired(deadline));
        assertFalse(at.isExpired(null));
    }
}
~~~~

### 33.1. Limitations

This unit test does not verify:
- Redis server TTLs.
- MongoDB TTL monitor sweeps.
- Cassandra TTLs/tombstones.
- HBase physical compaction.

Those must be tested against real engines with appropriate wait tolerances and visibility semantics.

## 34. Integration Tests: Running Real NoSQL in Isolated Environments

A common setup uses Testcontainers or an isolated test cluster with:
- Pinned engine versions.
- Startup readiness checks.
- Schema/index migrations.
- Synthetic fixtures.
- Per-test cleanup.
- No production credentials.
- Network and account isolation.
- Explicit test timeouts.

Example MongoDB setup with Testcontainers (exact API varies by library version):

~~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
final class MongoBoundaryIntegrationTest {
    @Container
    static final MongoDBContainer mongo =
            new MongoDBContainer("mongo:7.0");

    @Test
    void containerIsAvailableForIsolatedTests() {
        assertTrue(mongo.isRunning());
        // Connect a MongoClient to mongo.getReplicaSetUrl(),
        // seed scoped synthetic docs, execute query,
        // assert exact tenant/key order, then clean up.
    }
}
~~~~

**This is only an environment skeleton**, not a complete data test. A complete integration test creates a `MongoClient`, isolated namespace, and fixtures, invokes the repository, and asserts outcomes. Pin exact image digests or versions in CI to prevent silent environment drift.

### 34.1. In-Memory Fakes vs. Real Engines

An in-memory `Map` fake is useful for domain logic, but fails to model:
- BSON type comparisons.
- Null/missing query semantics.
- Sort/index collations.
- Transaction isolation.
- TTLs.
- Driver retries.
- Quorum/replica lag.
- Cassandra tombstones.
- DynamoDB conditional failures.

Therefore combine **unit**, **integration**, **distributed fault**, and **scale** tests according to the goal.

### 34.2. Cleanup

No test may depend on data left behind by an earlier test:
- Per-test namespaces or tenant IDs.
- Truncate/drop only the isolated test namespace.
- Clean up in `finally` / `@AfterEach`.
- Never wipe data using broad production-like wildcards.
- Confirm the target test environment before destructive operations.

## 35. Test Data Seeding and Reproducibility

A fixture described in YAML:

~~~~yaml
fixtureId: booking-search-boundary-v1
seed: 538001
schemaVersion: 3
clockUtc: "2026-11-14T10:00:00Z"
tenantIds:
  - T-A
  - T-B
records:
  - tenantId: T-A
    bookingId: B-001
    createdAt: "2026-11-14T09:00:00Z"
    status: CONFIRMED
    version: 4
  - tenantId: T-A
    bookingId: B-002
    createdAt: "2026-11-14T09:00:00Z"
    status: PENDING
    version: 1
  - tenantId: T-A
    bookingId: B-003
    createdAt: "2026-11-14T10:00:00Z"
    status: CANCELLED
    version: 2
  - tenantId: T-B
    bookingId: B-001
    createdAt: "2026-11-14T11:00:00Z"
    status: CONFIRMED
    version: 7
expected:
  listTenantACustomerC9:
    orderedBookingIds: [B-003, B-001, B-002]
  tenantBRecordExcluded: true
~~~~

This YAML illustrates the concept; when implementing it, include `customerId` and any mandatory schema fields. Never leave required fields absent unless specifically testing missing-field behavior, or tests will fail for unrelated reasons.

### 35.1. A Seed Is Not Just a Single Number

Record:
- Generator version.
- PRNG algorithm.
- Seed.
- Schema and codec versions.
- Input distribution.
- Clock/timezone.
- Engine/driver versions.
- Region/topology.
- Test execution mode.
- Exact failure assertion.

A seed alone cannot guarantee reproduction if generator code or the environment changes.

### 35.2. Seeded Random Generator

~~~~java
import java.util.SplittableRandom;

public final class DeterministicIds {
    public static String[] makeIds(long seed, int count) {
        if (count < 0 || count > 10_000) {
            throw new IllegalArgumentException("count");
        }

        SplittableRandom random = new SplittableRandom(seed);
        String[] ids = new String[count];

        for (int i = 0; i < count; i++) {
            ids[i] = "B-" + i + "-" +
                    Long.toUnsignedString(random.nextLong(), 36);
        }

        return ids;
    }
}
~~~~

Seed reproducibility is valuable, yet this generator **does not guarantee** coverage of sort ties, rare null types, or hot partitions. Explicitly inject targeted boundary cases.

### 35.3. Versioning Snapshot Fixtures

Version a fixture whenever:
- Schema changes.
- Serializer changes.
- Sort/filter contracts change.
- Partition keys change.
- New authorization policies apply.
- New engine behaviors require testing.

Never silently alter the expected output of a regression test that previously caught a bug.

## 36. Golden Datasets, Golden Outputs, and Oracle Drift

A **golden dataset** is a versioned input collection; a **golden output** is its expected result.

Risks:
- Golden output was originally generated by a buggy implementation.
- When code changes, developers regenerate snapshot outputs without reviewing the business contract.
- Serialization field order triggers false diffs.
- Engine version or index plan changes alter output even when semantics stay valid.

### 36.1. Keep Golden Assertions at the Business Level

Good:
- `tenantId` / key / `status` / `version`.
- Ordered IDs where required by sort contracts.
- Exact `amountMinor`.
- Deleted records absent.
- Error category.

Use caution with:
- Raw JSON bytes.
- Internal driver exception text.
- Physical partition/node IDs.
- Nanosecond latencies.
- Detailed query plan strings, unless testing a pinned version.

### 36.2. When Golden Outputs Change

Document:
- Why the output changed.
- Contract version.
- Which data changed.
- Whether any security or consistency regression is introduced.
- Which bug the original test prevented.

Never blindly accept snapshot diffs just to turn CI green.

## 37. Property-Based Testing

Rather than picking a few fixed examples, generate inputs across value domains and verify invariants.

Examples:
- For any valid `amountMinor >= 0`, serialize/deserialize preserves the exact amount.
- For any booking belonging to `T-B`, a `T-A`-scoped query never returns it.
- For any event with version below watermark, the target never regresses version.
- For any valid page size, concatenating pages produces zero duplicate keys when the source is static.
- For any malformed enum or object input, the API rejects without writing.

### 37.1. Keep Valid and Invalid Generators Separate

If a generator produces only valid data, it never tests rejection paths. If it produces only invalid data, it never tests core functionality. Build separate generators for:
- Valid domain values.
- Boundary values.
- Invalid inputs.
- Schema versions.
- Large/skewed distributions.

### 37.2. Shrinking

When a property fails on 1,000 records, property-based tools shrink the input down to:
- Two tenants with the same `bookingId`.
- One timestamp tie.
- One null/missing field.
- One version inversion.

Save the minimized counterexample as a permanent regression fixture.

### 37.3. Metamorphic Testing

When computing full expected outputs is hard, verify metamorphic relations:
- Adding records for tenant B must not alter query results for tenant A.
- Reversing insertion order must not change output when total sort order is defined.
- Duplicate delivery of the same event must not multiply side effects.
- Adding a non-projected field must not alter public responses.
- Rebuilding a read model from the same source snapshot must yield a canonically equivalent result.
- Increasing max page size must not change the union of results when the source is static.

These relations catch defects without requiring large hand-crafted expected outputs.

## 38. Mutation Testing and Fault-Detection Power

A test suite is truly effective when it fails on realistic code mistakes. Mutations to consider:
- Dropping the `tenantId` predicate.
- Changing `<` to `<=` on an upper bound.
- Removing the sort tie-breaker.
- Removing the version guard.
- Changing `OR` to `AND`.
- Ignoring delete events.
- Coercing unknown enums to null and dropping the filter.
- Dropping page-size caps.
- Upserting stale events regardless of `sourceVersion`.
- Skipping resource authorization checks.

### 38.1. Mutation Score Is Not the Only Goal

Tests can kill many mutations yet still miss:
- Lost ACK / unknown commits.
- Cross-store invariants.
- TTL and replica lag.
- Privacy deletes.
- Hot partitions.

Use mutation testing to complement threat models and business invariants, never to replace them.

## 39. Scale and Shape Data: Minimal Logic Fixtures Are Not Enough for Performance

If a bug is slow querying on wide partitions, a 3-row fixture will not trigger the same access path. Maintain two tiers:

- **Logic fixture:** small, deterministic, catches semantic bugs.
- **Shape fixture:** realistic partition width, item sizes, tombstone density, skew, indexes, and concurrent load.

### 39.1. Shape vs. Raw Production Dumps

A shape fixture might construct:
- 100 tenants.
- One tenant accounting for 60% of writes.
- 10% of records missing a legacy field.
- 2% oversized documents.
- One partition with 500,000 rows.
- Explicit TTL/delete churn rates.
- Mixed point, range, and scan queries.
- Skewed key distributions.

Numbers are illustrative; calibrate from production telemetry while using **synthetic data**.

### 39.2. Keep Only the Fault-Inducing Characteristics

When testing a hot partition, real customer names are unnecessary; you need the key distribution and item sizes. When testing BSON type mismatches, 500,000 records are unnecessary; you need one wrong-typed record.

### 39.3. Do Not Default to Uniform Random Distributions

If production has heavy-hitter tenants, uniform generators hide hotspots. Use Zipfian/hotset distributions or explicit tenant weights, and verify the generator actually produces the intended skew.

### 39.4. Measure Offered Load

For stress fixtures, track:
- Planned, sent, and completed operations.
- Rejected, timed-out, and unknown outcomes.
- Generator lag.
- Operation p99 latency.
- DB CPU, IO, and compaction.
- Connection pool wait times.
- Source read/write errors.

If the load generator itself stalls, completion p99 can look artificially healthy; never claim the system sustains a target arrival rate if the generator failed to emit it.

## 40. Full-System NoSQL Coverage Matrix

| Component | Minimal | Boundary | Invalid |
| --- | --- | --- | --- |
| KV lookup | 2 tenants, same ID | Long keys, hot keys, TTL | Wrong key namespace/type |
| Document | 1 booking + items | Large arrays, null/missing, decimal | Wrong BSON type/schema |
| Wide-column | 1 partition + 3 rows | Bucket boundary, wide partition, tombstones | Missing partition key / invalid query |
| Graph | 1 valid + 1 invalid path | Cycles, supernodes, max depth | Cross-tenant edge / forbidden relation |
| Pagination | `pageSize + 1` records | Equal sort keys, concurrent insert | Tampered / cross-tenant cursor |
| Versioned update | 1 record + 2 writers | Max version, retry after timeout | Stale `expectedVersion` |
| CDC | v5, v6, delete v7 | Out-of-order, duplicate, log gap | Malformed event/schema |
| Index | Selective key set | Index lag / large scan | Disallowed dynamic field |
| TTL | 1 key with expiry | Before/at/after deadline | Invalid/negative TTL |
| Authorization | Two tenants | Roles, field-level permissions | Unauthenticated / out-of-scope |
| Backup | Snapshot + updated key | PITR boundary, deleted records | Missing log segment/checksum |
| Cache | Hit/miss | Stampede, stale fill | Corrupted payload/token |

This matrix does not mean every case belongs in one giant test. Separate them by fixture type and test layer so failures remain easy to diagnose.

## 41. API and Storage Fixtures Must Align Without Being Identical

A system has two boundaries:
1. HTTP JSON request → Java DTO.
2. Java DTO → BSON / `AttributeValue` / CQL / Redis bytes.

Inputs rejected at layer 1 may never reach storage. Corrupted stored records may bypass all HTTP-layer validation.

### 41.1. API Tests

Send raw JSON:
- Wrong types.
- Missing or unknown fields.
- Malformed dates.
- Invalid enums.
- Duplicate keys.
- Unauthorized tenants.
- Oversized bodies.

Assert HTTP status and errors without executing queries or writes.

### 41.2. Repository/Codec Tests

Write typed data directly into an isolated test database:
- BSON `Int32` vs. `Int64` vs. `Decimal128`.
- `AttributeValue` `S` vs. `N`.
- CQL `timestamp` vs. `text`.
- Undecodable Redis bytes.
- HBase cell versions.
- Graph property absent vs. null semantics.

Assert domain mapping, fallback, or quarantine behavior works as specified.

### 41.3. End-to-End Tests

Drive the API through the real driver and DB:
- Correctness, tenant scope, concurrency.
- Response projection.
- Event publication.
- Read model consistency.
- Error handling.

A mocked API test passing does not prove real database indexing or transaction semantics work.

## 42. Avoiding Nondeterministic Tests

Common sources of flakiness:
- Relying on real wall clocks.
- Using `Thread.sleep` to orchestrate races.
- Shared database state from prior tests.
- Unseeded randomness.
- Unfinished index builds.
- Lagging read replicas.
- CI resource contention.
- TTL monitors not sweeping on the exact millisecond.
- Background compaction.
- Polling without deadlines.
- Unpinned test container images.

### 42.1. Stability Principles

- Fixed `Clock` for domain logic.
- Monotonic deadlines for polling.
- Latches/barriers for concurrency.
- Unique per-test namespaces.
- Explicit schema/index readiness checks.
- Version-pinned engines.
- Bounded waits.
- Structured failure diagnostics.
- Repeatable seeds.
- Per-test cleanup.

### 42.2. Never "Fix" Flaky Tests with Huge Sleeps

Raising a sleep from 100 ms to 10 seconds masks real bugs and slows down CI. For eventually consistent systems:
- Record observed versions.
- Poll for the convergence condition.
- Set deadlines derived from the freshness SLO.
- Distinguish fixture timeouts from product bugs.

## 43. Controlling Independence and Cleanup of Test Data

### 43.1. Every Test Owns Its Namespace

Create:
- Dedicated database/collection.
- Dedicated tenant ID.
- Table prefix or key prefix.
- Unique `runId`.
- Bounded cleanup.

Never share a hard-coded `"test"` tenant on a busy staging cluster when tests run in parallel.

### 43.2. Cleanup Without Destroying Failure Evidence

A clean pattern:
- Log synthetic fixture ID, seed, and namespace.
- Capture redacted failure diagnostics.
- Then run cleanup per policy.
- Never leave test data accumulating indefinitely in shared environments.

### 43.3. Test Data Lifecycle

- Set TTLs on test records where helpful.
- Restrict test account credentials.
- Never send real emails or payments.
- Never trigger external notifications.
- Never read production backups without formal approval.
- Never commit secrets or PII into the repository.

### 43.4. One Fixture per Purpose

Never maintain a single "God fixture" with tens of thousands of records shared by all tests. One test adding a record can unexpectedly break dozens of others. Share small reusable builders, but build isolated state per test.

## 44. Real Data, Synthetic Data, and Privacy

For testing:
- Prefer synthetic data.
- Generate fake names, emails, and non-routable payment IDs.
- Preserve required types, shapes, lengths, and distributions.
- Never use production credentials.
- Never copy full customer records unnecessarily.

### 44.1. Hashing Is Not Sufficient Anonymization

Low-entropy hashes of emails, phone numbers, or IDs can be reversed. When correlating a subject across records is required, use controlled HMAC/tokenization with protected keys, or replace them with consistent synthetic identifiers.

### 44.2. Production Bug Data

If a production incident stems from a specific Unicode string or legacy type:
- Document its minimal shape and characteristics.
- Craft a synthetic value reproducing the exact behavior.
- Use raw data only in an authorized evidence store if replacement is truly impossible.
- Purge according to retention rules.

### 44.3. Check Permissions on Test Infrastructure

If fixtures hold PII, test environments often have broader access than production—creating serious risk. Enforce least privilege, encryption, access audits, and data minimization.

## 45. Test Oracles for Each Invalid Data Category

An invalid test suite must assert explicit outcomes:

| Case | API/DB Outcome | Post-Test State |
| --- | --- | --- |
| Negative `amountMinor` | Domain validation rejection | No booking created |
| Unknown `status` enum | Parse/validation rejection | Status filter not dropped |
| Object instead of `status` string | Wrong-type rejection | No raw operator sent to DB |
| Spoofed `tenantId` in body | Reject/ignore per controlled policy | No cross-tenant access |
| Stale `expectedVersion` | Conditional conflict | Record unchanged |
| Duplicate `operationId` | Return canonical result | Exactly one logical effect |
| Deleted record | `NOT_FOUND`/denied per contract | Not resurrected |
| Stale-version CDC upsert | Skip stale event | Target does not roll back |
| Page size 101 | Reject | No wide query executed |
| Cursor from tenant B | Reject | Zero tenant B data returned |
| Query timeout | Timeout / `UNKNOWN` by operation type | Reconciled if write |
| Invalid data codec | Error / quarantine | No wrong monetary amount or silent default |

### 45.1. Verify Side Effects

Beyond source state, inspect:
- Outbox events.
- Payment operations.
- Inventory holds.
- Cache invalidations.
- Search updates.
- Audit trails.
- Metrics.

A rejected mutation that still fired a payment webhook is a critical bug even if it returned HTTP 400.

## 46. Workflow to Design a Fixture from a Bug Report

Suppose a bug report states:

> "Sometimes the booking list duplicates a booking across page 1 and page 2."

A workflow:

1. **State the failure condition:** the same `bookingId` appears twice during a pagination traversal.
2. **Capture the query contract:** sort `createdAt DESC, bookingId ASC`; cursor encodes both keys.
3. **Create the baseline:** three bookings, page size two.
4. **Add the boundary:** two bookings sharing the exact same `createdAt`.
5. **Reproduce the bug:** if the cursor tracks only `createdAt`, a record can be duplicated or skipped.
6. **Assert the sequence:** `page1 + page2` equals the expected ordered unique IDs.
7. **Add concurrency case:** insert between pages if the contract covers it.
8. **Record seed and expected output.**
9. **Create a failing regression test before fixing.**
10. **After fixing, run both deterministic and integration variants.**

### 46.1. If the Bug Does Not Reproduce

Compare differences in:
- Engine/driver versions.
- Indexes/collations.
- Page tokens.
- Dataset cardinality.
- Timestamp precision.
- Concurrent writes.
- Read consistency.
- Query sort order.
- Projection/serialization.

Never assume a bug report is invalid simply because your first fixture missed it.

## 47. Putting It Together: Designing a Targeted 12-Record Fixture

You do not need millions of rows to catch logic defects. A 12-record catalog can be **partitioned independently by test case** rather than loaded together into every test:

| Record | Distinguishing Trait | Test |
| --- | --- | --- |
| `B-001/T-A` | Happy path | Point read |
| `B-001/T-B` | Same ID, different tenant | Tenant isolation |
| `B-002/T-A` | Same `createdAt` as `B-001` | Sort tie |
| `B-003/T-A` | Newer `createdAt` | Pagination |
| `B-004/T-A` | Missing optional field | Missing-field mapping |
| `B-005/T-A` | Explicit `null` | Null semantics |
| `B-006/T-A` | Empty array | Collection behavior |
| `B-007/T-A` | Legacy schema v1 | Codec/migration |
| `B-008/T-A` | Logically deleted | Delete filtering |
| `B-009/T-A` | `expiresAt` near boundary | TTL |
| `B-010/T-A` | Maximum valid amount | Numeric boundary |
| `B-011/T-A` | Version near update limit | Conditional write |

### 47.1. Each Test Uses Only the Relevant Subset

The pagination test seeds only the sorting records. The TTL test uses a frozen clock. Invalid JSON tests send raw payloads rather than squeezing invalid records into a valid `BookingCase`.

### 47.2. Minimality Is Context-Dependent

The minimal fixture for test A may be too small for test B. Correctness tests involving scale or distributed consistency sometimes require multiple nodes and partitions to reproduce.

## 48. Hands-On Exercise: Designing the Three Data Layers

Assume a Booking API service:
- Java 21, MongoDB source.
- Redis cache.
- DynamoDB secondary lookup table.
- Cassandra customer timeline.
- OpenSearch search index.
- Graph projection for recommendations.
- Multi-tenant.
- Bookings have `amountMinor` long, `status` enum, `version`, `createdAt`, `expiresAt`, `items`.
- Some legacy records omit `currency`.
- CDC updates projections asynchronously.
- Booking creation must never double-book.
- Search freshness SLO is at most 5 seconds.

### Part A — Query-Minimal Fixtures

Design the smallest fixture that catches:
1. Query omitting `tenantId`.
2. Query omitting `bookingId`.
3. Pagination omitting tie-breaker.
4. Filtering on wrong `status`.
5. Update omitting `expectedVersion`.

For each fixture, list IDs, distinguishing values, and assertions.

### Part B — Monetary Amounts

Create test cases for:
- `-1`.
- `0`.
- `1`.
- `Int32 max`.
- `Int32 max + 1`.
- `Long max`.
- `Long max + 1`.
- String number.
- Decimal fraction.

State expected outcomes per domain contract and overflow/precision risks.

### Part C — Null and Missing

Construct the same field in five states:
- Absent.
- Explicit `null`.
- Empty string.
- Wrong type.
- Valid value.

Explain behavioral differences across:
1. Deserialization into a Java record.
2. MongoDB filters.
3. DynamoDB `AttributeValue`.
4. Redis cache values.

### Part D — Time and TTL

Given filter `[2026-11-14T00:00Z, 2026-11-15T00:00Z)` and expiry `12:00Z`:
1. Design the five boundary timestamps to verify.
2. Apply `Clock.fixed` for domain TTL checks.
3. Explain why a fake `Clock` does not control Redis TTLs.
4. Explain how bounded polling should test server-side expiration.

### Part E — Concurrency

Two users concurrently confirm and cancel booking v4:
1. Minimal fixture?
2. Using a barrier to stage the race?
3. Expected outcomes?
4. If one write times out after commit, what can be concluded?
5. How do you verify side effects?

### Part F — CDC

Produce `v5 / v6 / delete v7`:
1. Test out-of-order arrival.
2. Test duplicates.
3. Test delete arriving first.
4. Test stale backfill.
5. Test unsupported `schemaVersion`.

Write assertions on `sourceVersion` and tombstones.

### Part G — Wide-Column

Design:
- Empty partition.
- Single row.
- `pageSize` rows.
- `pageSize + 1` rows.
- Bucket boundary.
- Hot partition.

State which need small fixtures and which need scale fixtures.

### Part H — Graph

Build a graph containing:
- One valid path.
- One cross-tenant path.
- One cycle.
- One duplicate path to the same node.
- One supernode.

Write expected results for a query bounded by `depth=2` and tenant permissions.

### Part I — Invalid Inputs

Design at least 20 cases:
1. Malformed JSON.
2. `status` as an object.
3. `status` as an array.
4. Unknown enum.
5. Negative amount.
6. Long overflow.
7. String amount.
8. `createdBefore <= createdFrom`.
9. Invalid timezone.
10. Null mandatory tenant.
11. Missing `bookingId`.
12. Unknown field.
13. Duplicate JSON keys.
14. Raw operator-like object.
15. Wrong tenant.
16. Tampered cursor.
17. Oversized page limit.
18. `max array + 1`.
19. Duplicate `itemNo`.
20. Invalid state transition.
21. Stale `expectedVersion`.
22. Malformed CDC event.
23. Negative TTL against API policy.
24. Corrupted cache bytes.

For each case, document:
- Input.
- Rejecting layer.
- Status/error.
- Zero side effects.
- Setup and cleanup.

### Part J — Property / Metamorphic Testing

Write three properties:
1. Adding tenant B data does not alter tenant A results.
2. Duplicate CDC delivery does not multiply logical effects.
3. Lower-`sourceVersion` upserts never roll back the target.

Specify generator, seed, shrink strategy, and expected invariant.

### Part K — Representativeness

Production exhibits:
- One tenant generating 70% of writes.
- 10% legacy documents.
- 1% very large keys.
- Heavy TTL tombstones.
- One high-degree graph tag.

Design a synthetic scale fixture preserving these distributions without PII. Explain why uniform randomness is inadequate.

### Part L — CI Pipeline

Design the execution order:
- Unit parsing/domain tests.
- Parameterized boundary tests.
- Database container integration tests.
- CDC/outbox tests.
- Authorization/cross-tenant tests.
- Concurrency/fault tests.
- Scheduled scale/distributed tests.

Define version pinning, seeds, cleanup, and failure artifacts.

### Solution Guidance

A rigorous design will:

- Build **small fixtures with distinguishing data**, not just happy paths.
- Write **explicit oracles**: exact keys, order, versions, fields, and errors—not just counts.
- Use **boundary tables** for numbers, timestamps, pagination, TTLs, strings, arrays, and partitions.
- Test **missing/null/empty/wrong type** independently.
- Keep **raw invalid JSON** separate from valid Java domain records.
- Test **tenant scope and authorization** using colliding IDs across two tenants.
- Use **barriers and version guards** for concurrency rather than sleeps.
- Exercise **out-of-order, duplicate, delete, and backfill CDC events** with version-aware assertions.
- Separate **small logic fixtures** from **large shape fixtures** for hot partitions and index performance.
- Use **fixed `Clock`s, deterministic seeds, pinned engines, per-test namespaces, and isolated cleanup**.
- Avoid production PII/credentials, and always verify **zero side effects** on rejected operations.

## 49. Runbook for Designing and Maintaining Test Datasets

### Step 1 — State the Invariants

Examples:
- No cross-tenant access.
- No double-booking.
- No version rollback.
- No resurrection of deleted records.
- Exact monetary totals.
- No duplicate items across pages within a snapshot contract.

### Step 2 — Choose Minimal Fixtures

Include the fewest records/events needed to expose a broken implementation. Name the case and document the distinguishing factor.

### Step 3 — Enumerate Boundaries

- Min/max.
- Null/missing.
- Type/precision.
- Time/TTL.
- Partition/key.
- Page size.
- Schema version.
- Version/CDC ordering.

### Step 4 — Generate Invalid Cases

Test parser, domain, authorization, concurrency, and query resource limits separately. Never pass raw invalid payloads through valid domain factories.

### Step 5 — Select the Test Layer

- Unit for validation, mapping, and `Clock`.
- Integration for codecs, queries, indexes, and storage semantics.
- Distributed/fault for consistency, retries, and failover.
- Scale for partitions, cardinality, and hotsets.

### Step 6 — Define Oracle and Observability

Specify expected keys, ordering, versions, errors, business side effects, and data that must never be returned.

### Step 7 — Pin the Environment

Pin versions, seeds, timezones, schemas, index readiness, namespaces, and feature flags.

### Step 8 — Execute and Collect Evidence

Save:
- Test case ID.
- Seed.
- Engine/driver versions.
- Fixture version.
- Expected vs. actual.
- Query shape.
- Error category.
- Sanitized trace.
- Zero secrets or PII.

### Step 9 — Shrink Failures and Save Regression Tests

Shrink the failing dataset while preserving its failure signature. Isolate the new test from shared fixtures if it depends on specific setup.

### Step 10 — Re-Evaluate Whenever Schema or Engine Changes

Whenever you modify:
- Schemas or codecs.
- Query sorts or indexes.
- Partition keys.
- Consistency modes.
- Authorization rules.
- TTLs or retention.
- Driver versions.

re-verify that affected fixtures and assertions still match the contract.

## 50. Common Mistakes to Avoid

1. **Having only one happy-path record.** Misses missing tenant/filter bugs.
2. **Generating lots of random data without an oracle.** You cannot tell if results are right.
3. **Asserting counts instead of exact IDs.** Wrong records can slip through.
4. **No duplicate sort keys.** Misses pagination tie-breaker bugs.
5. **Dataset size equals `pageSize`.** Fails to test cursor continuation.
6. **Testing only `limit=50`.** Misses `0/1/100/101`.
7. **Conflating `null` and missing.** Different semantics.
8. **Turning all JSON numbers into `double`.** Loses type and precision.
9. **Not checking `Long` overflow on addition.** Can produce negative totals.
10. **Omitting legacy schema fixtures.** Production codecs break.
11. **Using ASCII only.** Misses Unicode and UTF-8 byte lengths.
12. **Treating `String.length()` as user-visible character count.** Often wrong.
13. **Using real wall clocks in TTL unit tests.** Causes flakiness.
14. **Assuming fake `Clock` controls server TTLs.** False.
15. **Asserting physical TTL deletion to the exact millisecond.** Varies by engine.
16. **Ignoring deletes and tombstones.** Risks data resurrection.
17. **Never sharing the same ID across two tenants.** Masks missing tenant filters.
18. **Uniform random data only.** Misses hot tenants.
19. **Testing only one partition for cross-partition queries.** Misses fan-out bugs.
20. **Not testing `pageSize + 1` in wide-column tables.** Misses paging boundaries.
21. **Not testing wrong-typed BSON fields.** Covers only JSON parsing.
22. **Mocking the DB yet drawing conclusions about query planners.** Unfounded.
23. **Testing only valid inputs.** Rejection behavior stays unknown.
24. **Asserting HTTP 400 without asserting zero writes.** Side effects may slip through.
25. **Mapping unknown enums to null and dropping filters.** Queries become overly broad.
26. **Never testing stale `expectedVersion`.** Misses lost updates.
27. **Using sleeps to force races.** Nondeterministic.
28. **Assuming timeouts mean rollbacks.** Commits may be `UNKNOWN`.
29. **Never testing duplicate CDC events.** Risks duplicate effects.
30. **Never testing out-of-order CDC.** Risks version rollbacks.
31. **No tombstone watermarks.** Old backfills resurrect deleted records.
32. **Asserting immediate visibility on eventual indexes.** Contradicts contract.
33. **Fixed sleeps instead of bounded polling.** Slow and flaky.
34. **Not recording event IDs and versions.** Insufficient evidence.
35. **Graphs without cycles or duplicate paths.** Misses traversal bugs.
36. **Claiming supernodes work based on a tiny graph.** Insufficient degree.
37. **One giant shared fixture for all tests.** Creates fragile coupling.
38. **Unpinned engine container images.** Tests shift silently.
39. **Omitted seeds and generator versions.** Failures become irreproducible.
40. **Updating golden outputs without reviewing contracts.** Masks regressions.
41. **Comparing raw JSON bytes as every oracle.** Field ordering causes false diffs.
42. **Comparing datasets across mismatched points in time.** False mismatch alerts.
43. **Unprotected test namespaces.** Tests collide.
44. **Wildcard cleanup resembling production patterns.** Risk of accidental deletion.
45. **Using real PII in fixtures.** Privacy and security risk.
46. **Hashing emails and calling them anonymous.** Easily reversed.
47. **Not checking output fields.** Internal fields can leak.
48. **Ignoring query cost bounds.** DoS via valid inputs.
49. **Inferring offered load from successful throughput.** The generator itself may be slow.
50. **Treating green tests as proof of every consistency guarantee.** Requires the right layer, topology, and invariant.

## 51. Pre-Merge Fixture Design Checklist

1. **Is the invariant protected by the test explicitly stated?**
2. **Does the fixture contain a distinguishing factor that exposes the target bug?**
3. **Is the dataset reasonably minimal for that bug class?**
4. **Are exact expected IDs, order, and versions specified?**
5. **Are empty and single-record datasets tested?**
6. **Is a two-tenant colliding-ID case included where applicable?**
7. **Are lower/upper numeric boundaries and overflows covered?**
8. **Are null, missing, empty, and wrong types tested?**
9. **Are legacy schemas and unknown enums included?**
10. **Are timestamps tested before, at, and after boundaries?**
11. **Are precision and timezone edge cases covered?**
12. **Are TTLs tested before, at, and after expiry?**
13. **Are delete, tombstone, and re-insert scenarios covered?**
14. **Are duplicate sort keys and `pageSize + 1` tested?**
15. **Are cursors bound to tenant and filter scope?**
16. **Are bounded arrays and document-size limits tested?**
17. **Are partition and bucket boundaries covered?**
18. **Is a scale/skew fixture used when testing hotspots?**
19. **Do typed DB writes verify BSON/`AttributeValue`/CQL semantics?**
20. **Are concurrency version-guard tests included?**
21. **Are retries, `UNKNOWN` commits, and idempotency covered?**
22. **Are CDC duplicates, out-of-order arrival, and backfill races tested?**
23. **Is eventual consistency freshness policy tested?**
24. **Are cross-tenant read, write, and aggregation checks included?**
25. **Do invalid inputs assert zero side effects?**
26. **Are unit, integration, fault, and scale tests matched to their goals?**
27. **Are fixed `Clock`s or deterministic timing controls used?**
28. **Are deterministic seeds and generator versions recorded?**
29. **Are engine, driver, and container versions pinned?**
30. **Is index and schema readiness verified before running?**
31. **Are per-test namespaces and safe cleanup enforced?**
32. **Is data minimization applied with zero real PII or secrets?**
33. **Are clear diagnostics captured on test failure?**
34. **Are property-based and metamorphic tests applied where valuable?**
35. **Are shrunk regression fixtures saved for discovered bugs?**
36. **Is the oracle grounded in the business contract rather than current code?**
37. **Do tests cover failure, error, and timeout paths?**
38. **Are response fields verified not to leak private values?**
39. **Are fixtures reviewed whenever schemas, consistency, or engines change?**
40. **Do you avoid claiming a small fixture proves distributed load behavior without scale testing?**

**Conclusion:** Designing test data for NoSQL correctness is an exercise in **selecting the distinctions that expose faults**, not stuffing millions of rows into a database. **Minimal** data must provide just enough contrast to verify tenants, keys, sorting, updates, and invariants. **Boundary** data must probe limits of numbers, types, time, TTLs, pagination, document sizes, partitions, and concurrency. **Invalid** data must challenge parsers, schemas, permissions, state machines, and query budgets while asserting **zero side effects**. For replication, CDC, caches, and read models, fixtures also require **versions, deletes, event ordering, and freshness contracts**. Combine **typed Java fixtures for valid data, raw inputs for wrong-typed payloads, fixed clocks, deterministic seeds, real engine integration, and isolated cleanup**, and preserve minimized failing cases as regression tests. A strong test suite states precisely **which data, which conditions, and which invariants** it protects—as well as the boundaries it has not yet proven.
