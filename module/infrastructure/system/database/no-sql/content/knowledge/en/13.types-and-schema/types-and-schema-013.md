# Detecting Heterogeneous Data and Planning Normalization

A major strength of NoSQL is its ability to accept flexibly structured data. In a document database, two documents in the same collection can hold different fields; a field may appear as a string in older records and a number in newer records; an object may have been embedded in an earlier version and turned into a reference in a later version. That flexibility helps as an application evolves, yet it also allows **schema drift**—the gap between actual stored data and the data conventions the application expects—to accumulate over time.

For example, a sales system wants to calculate total revenue while documents store order totals as **`120000`**, **`"120000"`**, **`"120.000"`**, and **`null`**. On the UI, users may have seen all four displayed as “120,000 VND” or “no data”; inside the database, they are not equivalent at all. Trying to sum them all as numbers can cause type-conversion errors, silently skip records, or report wrong revenue.

Therefore, normalization is not **blindly casting everything to one type and running `updateMany`**. A sound plan starts by **detecting and classifying variants**, establishing a **target schema contract**, defining **conversion rules that preserve business semantics**, and then executing **controlled backfills, version compatibility, monitoring, and a recovery path**.

This lesson uses MongoDB as its primary technical example, then compares DynamoDB, Redis, and Cassandra to show that heterogeneous data is not unique to document stores. Commands illustrate patterns on test data; any plan touching production data must follow business rules and operational bounds suited to the live system.

## 1. What Is Heterogeneous Data?

**Heterogeneous data** is a set of records serving the same business purpose yet differing in field types, shapes, value conventions, units, encodings, or semantics.

Consider two order records representing paid orders in different ways:

~~~javascript
// Legacy record
{
  _id: "order-1001",
  tenantId: "shop-a",
  total: "120000",
  status: "paid",
  createdAt: "2026-11-10 09:30:00",
  customer: { id: "customer-07", name: "An" }
}

// New record
{
  _id: "order-1002",
  tenantId: "shop-a",
  totalMinor: NumberLong("120000"),
  currency: "VND",
  status: "PAID",
  createdAt: ISODate("2026-11-10T09:30:00Z"),
  customerId: "customer-07",
  schemaVersion: 2
}
~~~

Both describe a paid order yet differ across at least five dimensions:

1. **Field name:** `total` vs. `totalMinor`.
2. **Data type:** string vs. BSON `long` integer.
3. **Value set:** `"paid"` vs. `"PAID"`.
4. **Temporal type and semantics:** timezone-less string vs. BSON `Date` representing a UTC instant.
5. **Relationship structure:** embedded `customer` object vs. `customerId` reference.

Determining whether these two records are equivalent **cannot rely on syntax alone**. For instance, **`"2026-11-10 09:30:00"`** lacks timezone metadata. If legacy records were recorded in Vietnam local time, converting straight to **09:30 UTC** shifts the real instant by seven hours.

**Schema normalization** in this lesson means bringing data under **one unified representation contract** aligned with business semantics. This differs from **relational database normalization**, which typically decomposes functional dependencies to reduce redundancy. The two topics are related, not identical.

## 2. Classifying Types of Heterogeneity

| Discrepancy type | Examples | Common consequences |
|---|---|---|
| **Missing fields** | Missing `currency` or `schemaVersion` | Unclear default logic, filters skip records |
| **Null vs. missing** | `status: null` vs. no `status` | Hard to distinguish “unknown” from “not recorded” |
| **Wrong type** | `quantity: "3"` instead of `3` | Arithmetic, comparisons, and indexes behave differently |
| **Multiple names for one meaning** | `total`, `amount`, `totalMinor` | Queries need multi-branch predicates or miss records |
| **Inconsistent formats** | `"2026-11-10"`, ISO Date, epoch milliseconds | Chronological sorting and report windows break |
| **Differing units** | VND major Dong, USD cents, °C vs. °F | Arithmetic sums are wrong even when all are numbers |
| **Unstandardized enums** | `paid`, `PAID`, `completed`, `"Already Paid"` | Status filters miss records |
| **Object/array variants** | `items` as single object or array | Traversal code crashes or skips items |
| **Mixed reference types** | `customerId` as `String`, `ObjectId`, or embedded object | Joins, lookups, and subject deletions become hard |
| **Semantic drift** | `total` was subtotal in old records, grand total in new | Same type yet reporting formulas break |
| **Duplicate identities** | Two records sharing the same `externalOrderId` | Double counting, blocks unique indexes |
| **Locale/encoding** | Decimal commas vs. thousand separators | Ambiguous numeric parsing |
| **Changed nesting** | `shipping.address` vs. `deliveryAddress` | Field update bugs and legacy API breakage |
| **Stale derived data** | `order.total` differs from sum of `items` | Business invariants violated |

In practice, a single document can exhibit multiple issues simultaneously. For example, **`status = "paid"`** combined with a wrong-timezone **`createdAt`** breaks both status filters and daily rollups.

## 3. Why Does Schema Drift Happen Easily in NoSQL?

Common root causes:

- Applications deploy **multiple writer versions** concurrently: web, mobile, workers, batch jobs.
- A new version changes fields while older instances **keep writing the old schema**.
- Data arrives from **external partners/APIs** with different formats and conventions.
- **Import/migration jobs** write directly to the database, bypassing API validation.
- The database permits **flexible schemas** without an enforced type contract across all write paths.
- Software previously relied on **implicit defaults** without persisting them explicitly in documents.
- **Historical records** predate current business rules.
- **CDC, caches, analytics, and replay** pipelines re-emit incompatible data versions.
- Different maintainers interpret **the same field name** differently.

Consequences rarely show up immediately on write. Data can sit quietly for months before failing when a new feature runs an **aggregation**, **sort**, **join**, or attempts to build a **unique index**.

For example, **`db.orders.find({status: "PAID"})`** will miss records with **`status: "paid"`** unless data is normalized or queries list every variant. Those records are “still in the database,” yet **disappear from status reports**.

## 4. Lock Down the Target Data Contract Before Modifying Records

Do not start with update scripts. Define the canonical target document with explicit semantics:

~~~javascript
{
  _id: "order-1002",
  tenantId: "shop-a",
  customerId: "customer-07",
  items: [
    {
      sku: "BOOK-01",
      quantity: 2,
      unitPriceMinor: NumberLong("60000")
    }
  ],
  totalMinor: NumberLong("120000"),
  currency: "VND",
  status: "PAID",
  createdAt: ISODate("2026-11-10T09:30:00Z"),
  schemaVersion: 2
}
~~~

The **target contract** should answer:

| Field | Proposed type / constraint | Semantics |
|---|---|---|
| `_id` | Stable, unique identifier | Keep unchanged during normalization unless required |
| `tenantId` | Non-empty `String` | Ownership scope and access control |
| `customerId` | `String` or unified ID type per design | Customer reference, tenant-scoped |
| `items` | `Array`, optionally non-empty | Line items locked at purchase time |
| `items.quantity` | Positive integer | Quantity in selling units |
| `items.unitPriceMinor` | Integer in minor currency units | Historical unit price |
| `totalMinor` | Integer in the same currency unit | Payable total per business formula |
| `currency` | Contracted currency code | Never guess for multi-currency data |
| `status` | Value from official enum | Order status per state machine |
| `createdAt` | BSON `Date` | Absolute instant with verified timezone |
| `schemaVersion` | Integer version | Enables controlled reading and migration |

**Not every record can be converted automatically.** The contract must also state which cases **convert deterministically**, which **require looking up authoritative sources**, and which **must never be guessed**.

If legacy records omit `currency` for a tenant that sold in both USD and VND, filling in **VND** blindly corrupts financial reports. Only if logs or app release records prove all orders before a cutoff date for that tenant used VND can that rule apply to **that exact scope**, with an audit trail of the decision source.

## 5. Creating a Purposeful Exploratory Dataset

Create a synthetic dataset on a test database:

~~~javascript
db.ordersRaw.insertMany([
  {
    _id: "r1", tenantId: "shop-a",
    total: "120000", currency: "VND",
    status: "paid",
    createdAt: "2026-11-10T09:30:00Z",
    customerId: "customer-07"
  },
  {
    _id: "r2", tenantId: "shop-a",
    totalMinor: NumberLong("250000"), currency: "VND",
    status: "PAID",
    createdAt: ISODate("2026-11-11T10:00:00Z"),
    customerId: "customer-09",
    schemaVersion: 2
  },
  {
    _id: "r3", tenantId: "shop-a",
    total: "120.000", currency: "VND",
    status: "Already Paid",
    createdAt: "10/11/2026 16:30",
    customer: { id: "customer-07" }
  },
  {
    _id: "r4", tenantId: "shop-a",
    total: null,
    status: "pending",
    createdAt: null,
    customerId: "customer-10"
  },
  {
    _id: "r5", tenantId: "shop-b",
    total: 125.50, currency: "USD",
    status: "paid",
    createdAt: 1794303000000,
    customerId: "customer-02"
  },
  {
    _id: "r6", tenantId: "shop-b",
    total: { value: "39.99", currency: "USD" },
    status: "PAID",
    createdAt: "2026-11-10T09:30:00-05:00",
    customerId: "customer-03"
  }
]);
~~~

These documents are **intentionally inconsistent**. They are for profiling, **not a normalized dataset**.

Issues visible on inspection:

- **r1** has string `total`, lowercase `status`, and zoned ISO timestamp.
- **r2** already uses `long` `totalMinor`, canonical `status`, and BSON `Date`.
- **r3** has a dot in the number and a `DD/MM/YYYY` timestamp lacking timezone; parsing cannot be guessed without source context.
- **r4** lacks `currency`, with `null` `total` and `createdAt`.
- **r5** has a USD float and numeric timestamp; you must know whether the number is **dollars or cents** and whether the timestamp is **milliseconds or seconds**, not just that both are numbers.
- **r6** uses an object for `total` and an offset-stamped timestamp string.

That is why profiling must examine both **actual types** and **per-variant semantics**, rather than merely counting documents.

## 6. Detecting Missing Fields, Nulls, and BSON Types

MongoDB provides **`$exists`** in queries and **`$type`** in aggregation. Before normalizing, separate them cleanly:

~~~javascript
// Field total does not exist at all
db.ordersRaw.find({ total: { $exists: false } });

// Field total exists and has value null
db.ordersRaw.find({ total: { $type: "null" } });

// Find all records where total has type string
db.ordersRaw.find({ total: { $type: "string" } });
~~~

Note: `{total: null}` in MongoDB queries matches both documents with `null` **and** documents missing the field, so do not use it to distinguish the two. When precision matters, use **`$exists`** or **`$type`** appropriately.

An aggregation inventorying field types:

~~~javascript
db.ordersRaw.aggregate([
  {
    $project: {
      totalType: { $type: "$total" },
      totalMinorType: { $type: "$totalMinor" },
      statusType: { $type: "$status" },
      createdAtType: { $type: "$createdAt" }
    }
  },
  {
    $group: {
      _id: {
        total: "$totalType",
        totalMinor: "$totalMinorType",
        status: "$statusType",
        createdAt: "$createdAtType"
      },
      count: { $sum: 1 }
    }
  },
  { $sort: { count: -1 } }
]);
~~~

In aggregation, **`$type`** returns **`"missing"`** for absent paths. For numbers, it distinguishes BSON types like **`int`**, **`long`**, **`double`**, and **`decimal`**, each with distinct ranges and numeric behavior.

The inventory reveals **how many structural variants** exist. Yet identical types still do not guarantee valid contents: **`"120000"`** and **`"12O000"`** are both strings, yet the **`O`** in the second is not a zero.

## 7. Counting Actual Enum Values, Including Missing

For order status, next inspect the actual values stored:

~~~javascript
db.ordersRaw.aggregate([
  {
    $project: {
      normalizedDisplay: {
        $cond: [
          { $eq: [{ $type: "$status" }, "missing"] },
          "<MISSING>",
          {
            $cond: [
              { $eq: ["$status", null] },
              "<NULL>",
              "$status"
            ]
          }
        ]
      }
    }
  },
  {
    $group: {
      _id: "$normalizedDisplay",
      count: { $sum: 1 }
    }
  },
  { $sort: { count: -1 } }
]);
~~~

Build the mapping table **only after business stakeholders confirm semantics**:

| Source value | Candidate target value | Condition |
|---|---|---|
| `PAID` | `PAID` | Already canonical |
| `paid` | `PAID` | If confirmed to mean paid |
| `Already Paid` | `PAID` | Only if the legacy system used the exact same definition |
| `pending` | `PENDING` | If matching “awaiting action” in the new state machine |
| `completed` | Do not auto-decide | Some systems mean paid, others mean delivered |
| `null` or missing | Do not auto-fill | Verify source, timestamp, and order type |
| Unknown string | `QUARANTINE` or manual review | Never guess from spelling similarity |

Never run **`toUpperCase`** and assume enum normalization is done. **`"COMPLETED"`**, **`"SETTLED"`**, and **`"PAID"`** can represent three distinct business states.

## 8. Profiling by Tenant, Time Period, and Writer Version

A collection may look “90% valid” overall while a single tenant or time window holds nearly all the bad records. Grouping by **origin and write time** pinpoints the source of drift:

~~~javascript
db.ordersRaw.aggregate([
  {
    $group: {
      _id: {
        tenantId: "$tenantId",
        totalType: { $type: "$total" },
        statusType: { $type: "$status" },
        createdAtType: { $type: "$createdAt" }
      },
      count: { $sum: 1 }
    }
  },
  { $sort: { "_id.tenantId": 1, count: -1 } }
]);
~~~

When reliable **`writerVersion`**, **`sourceSystem`**, **`importBatchId`**, or **`ingestedAt`** fields exist, group by them to identify the exact legacy writer needing a fix. Never group chronologically by a mistyped **`createdAt`** before establishing how its timestamps should be parsed.

Questions to answer:

- Did the variant start after a specific deployment or import?
- Does it come solely from one device, SDK, or mobile app version?
- Is any running service still writing the legacy schema?
- Are two writers sharing one collection with different currency rules?
- Are bad records durable business data or regenerable cache?

If **a broken writer is still active**, running a backfill alone will not fix the problem—new writes will keep drifting right after migration.

## 9. Full Collection Scan vs. Sampling?

A collection of hundreds of millions of records does not always need repeated full scans upfront. Combine approaches:

**Exploration phase:** take random or stratified samples by tenant, time, and source to discover error shapes and design measurements.

**Quantification phase:** run targeted counts via indexes, aggregations, or resource-bounded jobs to measure exact distributions across the target scope.

**Verification phase:** after backfilling, re-measure the exact same metrics on migrated records and reconcile against initial counts.

Sampling example with **`$sample`**:

~~~javascript
db.ordersRaw.aggregate([
  { $sample: { size: 1000 } },
  {
    $project: {
      tenantId: 1,
      totalType: { $type: "$total" },
      statusType: { $type: "$status" },
      createdAtType: { $type: "$createdAt" },
      schemaVersion: 1
    }
  }
]);
~~~

If the collection has fewer than 1,000 documents, `$sample` returns at most the existing documents. On large datasets, `$sample` execution depends on collection size, pipeline stage position, and the optimizer; never treat one sample as an exact census for small tenants.

**Small samples excel at discovering error shapes, yet cannot prove rare-error rates are zero.** Financial, authorization, and deletion workflows need stricter verification.

## 10. Numeric Type Conversion: Cast Only Once Units Are Understood

Suppose the target contract is **`totalMinor`** as an integer in the currency's minor unit.

Source values:

~~~text
"120000"    -> likely 120,000 minor units
"120.000"   -> could be 120,000 with thousand separator,
               or 120.000 as a decimal in another locale
120000      -> integer, yet is the unit Dong or cents?
125.50      -> could be 125.50 USD or 12,550 cents?
"12O000"    -> contains letter O, not a valid number
null        -> missing information
~~~

A safe automated rule **strictly bounds accepted inputs**. For example, accept only digit-only strings without separators when proven to represent integer minor units:

~~~javascript
function parseMinorUnits(rawValue) {
  if (typeof rawValue === "string" && /^[0-9]+$/.test(rawValue)) {
    const number = Number(rawValue);
    if (Number.isSafeInteger(number)) {
      return number;
    }
  }
  if (typeof rawValue === "number" &&
      Number.isSafeInteger(rawValue) && rawValue >= 0) {
    return rawValue;
  }
  return null;
}
~~~

This function **illustrates avoiding ambiguous conversions**, not a complete currency converter for all transactions. It rejects negatives, decimals, and integers beyond JavaScript's safe range, and **does not know the currency**. Returning `null` here means “could not auto-normalize,” not zero amount.

To convert decimal strings accurately to **cents**, use a decimal library or verified string parsing rather than multiplying binary floats and rounding casually. For very large values, use `Decimal128` or an appropriate integer type in the DB, aligned across Java, JavaScript, APIs, and storage.

### Using `$convert` to Inspect Unconvertible Values

MongoDB aggregation provides **`$convert`** with **`onError`** and **`onNull`**, useful for dry-run reporting before writing:

~~~javascript
db.ordersRaw.aggregate([
  {
    $project: {
      rawTotal: "$total",
      rawType: { $type: "$total" },
      asLong: {
        $convert: {
          input: "$total",
          to: "long",
          onError: null,
          onNull: null
        }
      }
    }
  }
]);
~~~

This is a **technical type-conversion test**, not a business normalization decision. For instance, `$convert` may cast or truncate certain numeric inputs depending on source type; obtaining a `long` **proves neither correct currency units nor valid rounding**.

Never run **`$convert`** in a mass update before classifying failures and “succeeded yet semantically wrong” cases.

## 11. Normalizing Time: Never Ignore Timezones and Precision

Timestamps can appear as:

~~~text
2026-11-10T09:30:00Z      Explicit UTC
2026-11-10T09:30:00+07:00 Explicit offset
2026-11-10 09:30:00       No offset
10/11/2026 09:30          Ambiguous DD/MM/YYYY; no offset
1794303000000             Number needing unit: millis or seconds?
ISODate(...)              BSON Date
~~~

These two strings represent **the exact same instant**:

~~~text
2026-11-10T09:30:00Z
2026-11-10T16:30:00+07:00
~~~

However, **`"2026-11-10 09:30:00"`** does not say whether it is Vietnam time or UTC. Appending `Z` blindly introduces silent multi-hour errors without throwing parse failures.

Normalization rules must specify:

1. Target field is a **BSON `Date`** representing an absolute instant.
2. Each legacy source's **timezone and format**, evidenced by release version, locale, or source config.
3. Whether numeric epochs are **seconds, milliseconds, or nanoseconds**.
4. Calendar dates without time mean **days in the business timezone**, not automatically midnight UTC.
5. Handling DST, non-existent local times, and repeated local times in DST zones.
6. Routing ambiguous records to **manual review or source lookup**, never guessing.

An aggregation test conversion:

~~~javascript
db.ordersRaw.aggregate([
  {
    $project: {
      rawCreatedAt: "$createdAt",
      originalType: { $type: "$createdAt" },
      candidateDate: {
        $convert: {
          input: "$createdAt",
          to: "date",
          onError: null,
          onNull: null
        }
      }
    }
  }
]);
~~~

Even if the engine parses an offsetless string without error, **still verify timezone semantics** before trusting the result. For known legacy formats, use **`$dateFromString`** with an explicit format and timezone rather than relying on heuristic guessing across all sources.

## 12. Normalizing Strings, Enums, and Identifiers

### Strings and Whitespace

Fields like **`email`**, **`name`**, or **`code`** may contain:

~~~text
"  An  "
"AN"
"An"
"An\u00a0"   (non-breaking space)
~~~

Variants may look identical in the UI yet differ byte-for-byte. **Trimming** and Unicode normalization fit certain labels, yet **must not be applied arbitrarily to every identifier**. Some external customer codes treat spaces or casing as significant.

For usernames/emails, determine:

- Case-insensitive or case-sensitive per business policy?
- Is Unicode normalization applied, and which form?
- Is mutating an original value already used as a foreign reference allowed?
- Will any two existing records **collide** after canonicalization?
- When collisions occur, who has authority to merge or rename identities?

### Mixed Identifier Types

A collection may contain **`customerId`** as a `String` in one document and an `ObjectId` in another. Before changing:

1. Inventory both types.
2. Check which ID type the authoritative **`customers`** store uses.
3. Verify whether 24-char strings actually correspond to `ObjectId` hex values or are independent business codes.
4. Audit references in orders, payments, caches, and analytics.
5. Maintain a mapping table if IDs change and preserve historical links.

**Never blindly cast every 24-hex-character string to `ObjectId`**: it might be an unrelated business code that happens to be 24 hex characters long.

## 13. Objects, Arrays, and Nested Structures

Two data shapes:

~~~javascript
// Old shape: single item as a plain object
{ _id: "a", items: { sku: "BOOK-01", quantity: 1 } }

// New shape: items as an array
{ _id: "b", items: [{ sku: "BOOK-01", quantity: 1 }] }
~~~

If business logic defines **`items` as always a list**, a single object can be wrapped into a **one-element array**. Yet watch for these cases too:

~~~javascript
{ _id: "c", items: null }
{ _id: "d" }
{ _id: "e", items: [] }
{ _id: "f", items: "BOOK-01" }
~~~

They do not mean the same thing:

- **`null`:** field exists with no value; investigate why.
- **missing:** older version never wrote the field.
- **`[]`:** intentionally empty list or unpopulated data.
- **string:** may be a raw SKU or import bug—do not fabricate a full line item automatically.

A valid converter defines **supported inputs**, **outputs**, and **exception handling**. For example, wrap only objects containing valid **`sku`** and **`quantity`** into an array; flag all other variants for investigation.

For nested objects, remember that **replacing an entire object** can erase new fields added concurrently by another writer. During backfills, use conditional updates or targeted field updates instead of overwriting whole documents read earlier.

## 14. Same Type Does Not Guarantee Same Semantics

This form of drift is harder to catch than type mismatches.

Suppose every record has:

~~~javascript
{ total: 120000 }
~~~

Yet:

- Writer A wrote **`total` = pre-tax subtotal**.
- Writer B wrote **`total` = post-tax total**.
- Writer C wrote **`total` = net paid after vouchers**.

No **`$type`** operator can tell these three meanings apart. Only **business contracts, deployment history, `sourceSystem`, receipts, and reconciliation** can distinguish them.

Therefore, schema plans must separate:

**Representation normalization:** converting string to integer, renaming fields, using BSON `Date`.

**Semantic normalization:** establishing what a field means, its unit, its calculation formula, and valid states.

Fixing only representation while leaving semantic mismatches unresolved produces a cleaner-looking schema with still-broken reports.

## 15. Expressing Conversion Rules as a Decision Table

Before running jobs, write a reviewable **mapping specification**:

| Input group | Required evidence | Action | Outcome |
|---|---|---|---|
| `totalMinor` is `long`/`int`, valid currency | Already satisfies contract | Leave as-is | **UNCHANGED** |
| `total` is digit-only string | Source confirms minor units within safe range | Convert to `totalMinor` | **NORMALIZED** |
| `total` string has separators | Verified source locale rule exists | Parse with verified locale parser | **NORMALIZED or REVIEW** |
| `total = null` or absent | No authoritative amount source | Never default to `0` | **REVIEW** |
| `status = paid` | Business glossary confirms equivalence to `PAID` | Map to `PAID` | **NORMALIZED** |
| `status = completed` | Unclear whether paid or delivered | Never guess | **REVIEW** |
| `createdAt` has valid ISO offset | Represents unambiguous instant | Convert to BSON `Date` | **NORMALIZED** |
| `createdAt` lacks timezone | Source writer timezone known for that period | Parse per source rule | **NORMALIZED or REVIEW** |
| Embedded `customer` `{id: ...}` | ID verified within tenant | Write `customerId` | **NORMALIZED** |
| Unresolvable `customerId` | Potential orphan reference | Retain for investigation | **REVIEW/QUARANTINE** |
| `schemaVersion=2` yet violates contract | New record breaks rules | Investigate writer and repair safely | **INVALID** |

**REVIEW** does not mean **delete**. Ambiguous records usually keep raw fields intact until resolved. For financial or legal records, stamping `0` or `UNKNOWN` arbitrarily corrupts audit records.

A strong plan documents **who approved each mapping**, **which tenants/periods each rule covers**, **how source fields are preserved**, and **stop thresholds if anomaly rates spike**.

## 16. Choosing Normalization Strategy: In-Place vs. Side-by-Side?

Two main strategies exist, each with trade-offs.

### 16.1. In-Place Backfill

Each legacy document gets normalized fields added and its version updated. Advantage: preserves IDs and existing read paths without migrating all foreign references to a new collection. Drawback: jobs contend with live writers, and rollback gets hard once old fields are deleted.

Fits when dataset size is manageable, rules are idempotent, and **expand → migrate → contract** can roll out smoothly without downtime.

### 16.2. Building a New Collection / Table (Side-by-Side)

Create **`orders_v2`** from **`orders_raw`**, preserving keys or maintaining an ID mapping table if IDs change. New writers write to the new contract; a pipeline migrates historical data and syncs ongoing changes during transition.

Advantage: easy to compare old and new datasets and shift reads gradually. Drawback: extra storage, indexes, replication, CDC, dual-sync complexity, and reference cutovers.

| Aspect | In-place | Side-by-side |
|---|---|---|
| Preserves IDs and query targets | Easy | Needs read-path cutover or aliases |
| Storage overhead during migration | Usually lower | Extra dataset and duplicate indexes |
| Rollback | Hard if old fields deleted early | Can switch reads back while still synced |
| Contention with live writers | Guard in-place updates | Guard delta stream between datasets |
| Old/new verification | By field/version or backup | Direct comparison between two collections |
| Major structural overhaul | Can be awkward | Often cleaner for deep schema redesigns |

Neither is universally right. In particular, **side-by-side also risks stale data overwriting newer writes** if consumers or backfills apply out of order, so track versions and checkpoints carefully.

## 17. Expand → Migrate → Contract Plan Template

A zero-downtime rollout typically has three phases:

~~~mermaid
flowchart TD
    A["Profile + target schema v2 contract"] --> B["EXPAND: apps read both v1 and v2"]
    B --> C["Update all writers to emit valid v2"]
    C --> D["MIGRATE: batch backfill v1"]
    D --> E["Monitor errors, lag, versions, and reconciliation"]
    E --> F{"Ready to finalize?"}
    F -->|"Not yet"| G["Fix mapping, rerun safely"]
    G --> D
    F -->|"Yes"| H["CONTRACT: switch reads to v2-only"]
    H --> I["Enforce strict validation, retire legacy fields"]
    I --> J["Delete legacy fields per retention and rollback window"]
~~~

### EXPAND: Compatibility During Mixed-Data Phase

New application versions read both shapes:

~~~javascript
function readOrderTotalMinor(order) {
  if (Number.isSafeInteger(order.totalMinor)) {
    return order.totalMinor;
  }

  if (typeof order.total === "string" &&
      /^[0-9]+$/.test(order.total)) {
    const parsed = Number(order.total);
    if (Number.isSafeInteger(parsed)) return parsed;
  }

  throw new Error("ORDER_TOTAL_REQUIRES_NORMALIZATION");
}
~~~

This snippet covers only **VND safe-range integers** after business rules are confirmed; USD/decimal cases need their own converters.

In this phase, **new writers write valid v2**, while **legacy writers are prevented from creating new v1** or converted via a shared API boundary. If legacy mobile clients still run, the API server converts incoming requests into v2 before persisting.

### MIGRATE: Converting Legacy Data

Backfill reads v1, runs the converter, and persists v2. Classify every record:

~~~text
ALREADY_VALID
NORMALIZED
NEEDS_REVIEW
INVALID_SOURCE
WRITE_CONFLICT_RETRY
FAILED_TECHNICAL
~~~

Never lump all outcomes into a single **“processed”** counter. A document read and skipped due to missing info is not a normalized document.

### CONTRACT: Enforce New Schema Only

Only after confirming zero v1 writers remain, v2 read paths work cleanly, exceptions are handled, and rollback windows are addressed, stop reading old fields and turn on strict validation for future writes. Physical deletion of legacy fields may wait an extra safety window to preserve investigative data.

## 18. Converters Must Be Deterministic and Lossless

A good converter behaves logically like a pure function:

\[
\text{normalize}(\text{raw},\ \text{mappingVersion})
\rightarrow \text{Normalized} \mid \text{NeedsReview}
\]

It applies published rules and yields reproducible outputs. Illustrative JavaScript for **`mongosh`**, intentionally handling only a strictly safe subset:

~~~javascript
const statusMapping = new Map([
  ["paid", "PAID"],
  ["PAID", "PAID"],
  ["pending", "PENDING"],
  ["PENDING", "PENDING"]
]);

function normalizeForMigration(raw) {
  const reasons = [];

  if (!raw || typeof raw !== "object") {
    return { kind: "NEEDS_REVIEW", reasons: ["INVALID_DOCUMENT"] };
  }

  const currency = raw.currency;
  if (currency !== "VND") {
    reasons.push("CURRENCY_NOT_COVERED_BY_THIS_RULE");
  }

  const status = statusMapping.get(raw.status);
  if (!status) {
    reasons.push("STATUS_UNKNOWN");
  }

  let totalMinor = null;
  if (typeof raw.total === "string" &&
      /^[0-9]+$/.test(raw.total)) {
    const parsed = Number(raw.total);
    if (Number.isSafeInteger(parsed)) totalMinor = parsed;
  }
  if (totalMinor === null) {
    reasons.push("TOTAL_UNSAFE_OR_AMBIGUOUS");
  }

  let createdAt = null;
  if (typeof raw.createdAt === "string" &&
      /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(raw.createdAt)) {
    const parsed = new Date(raw.createdAt);
    if (!Number.isNaN(parsed.getTime())) {
      createdAt = parsed;
    }
  }
  if (createdAt === null) {
    reasons.push("CREATED_AT_UNSAFE_OR_AMBIGUOUS");
  }

  if (typeof raw.customerId !== "string" ||
      raw.customerId.length === 0) {
    reasons.push("CUSTOMER_ID_MISSING");
  }

  if (reasons.length > 0) {
    return { kind: "NEEDS_REVIEW", reasons };
  }

  return {
    kind: "NORMALIZED",
    fields: {
      totalMinor: NumberLong(String(totalMinor)),
      currency: "VND",
      status,
      createdAt,
      customerId: raw.customerId,
      schemaVersion: 2
    }
  };
}
~~~

This snippet intentionally **does not** handle:

- Strings with separators or decimal points.
- Non-`Z` offsets, epochs, `DD/MM/YYYY` formats, or local times.
- USD totals and missing currencies.
- Customers present only inside embedded objects.
- Existing v2 records or undefined variants.

That restraint **is a strength of a safe converter**, refusing to guess unapproved rules. Real converters also validate min/max bounds, tenant mappings, timezones, precision, and order-total invariants from line items per contract.

## 19. Dry Run Before Modifying Any Document

Before backfilling, run the converter in **read-only stats mode** with zero writes:

~~~javascript
const stats = {
  NORMALIZED: 0,
  NEEDS_REVIEW: 0
};
const reviewExamples = [];

db.ordersRaw.find({ schemaVersion: { $ne: 2 } }).forEach(raw => {
  const outcome = normalizeForMigration(raw);
  stats[outcome.kind] += 1;

  if (outcome.kind === "NEEDS_REVIEW" &&
      reviewExamples.length < 20) {
    reviewExamples.push({
      id: raw._id,
      reasons: outcome.reasons
    });
  }
});

printjson(stats);
printjson(reviewExamples);
~~~

For large datasets, never buffer whole documents or every error in RAM. Record **aggregated metrics**, **bounded error samples**, and **per-batch checkpoints**. When reviewing personal data, keep unnecessary PII out of logs—log record IDs and error codes instead of full payloads.

Break down dry-run outputs by **tenant**, **`sourceSystem`**, **writer version**, and **time window**. A low conversion rate usually signals incomplete mappings or ununderstood data—never a reason to loosen parser safety blindly.

Sample dry-run summary:

| Outcome category | Illustrative count | Action |
|---|---:|---|
| Already valid v2 | 700,000 | Skip write |
| Safely auto-convertible | 240,000 | Include in backfill |
| Needs timezone verification | 30,000 | Look up source and rules |
| Ambiguous currency or unit | 18,000 | Business reconciliation |
| Unresolved reference | 8,000 | Investigate linked data |
| Wrong type / unknown value | 4,000 | Quarantine and resolve with approval |

Numbers above only illustrate classification. Real totals and counts must come from your system's actual measurements.

## 20. Backfilling with Checkpoints, Idempotency, and Lost-Update Protection

Suppose a worker reads a v1 order to convert it to v2. Meanwhile, an API request updates `status`. If the worker writes back the old document, it **overwrites the newer status**.

Proper backfill design requires:

1. **Bounded batches**, avoiding multi-million-record single-command updates.
2. **Versions or concurrency tokens** on updates so documents modified after read are never overwritten.
3. **Writing only converter-approved fields**, never replacing the whole document.
4. **Setting `schemaVersion`** alongside required canonical fields in the same atomic operation.
5. **Checkpoints** to resume after failures; never mark a record succeeded just because it was read.
6. **Idempotent reruns:** records already at v2 are skipped or confirmed unchanged.
7. **Rate limiting** to protect production latency and throughput.

Illustrative example for records with a writer-maintained **`revision`**:

~~~javascript
const raw = db.ordersRaw.findOne({ _id: "r1" });
const outcome = normalizeForMigration(raw);

if (outcome.kind === "NORMALIZED") {
  const result = db.ordersRaw.updateOne(
    {
      _id: raw._id,
      schemaVersion: { $ne: 2 },
      revision: raw.revision
    },
    {
      $set: outcome.fields,
      $inc: { revision: 1 }
    }
  );

  if (result.modifiedCount !== 1) {
    print("Possible conflict; must reload, do not overwrite");
  }
}
~~~

**Critical prerequisite:** this is safe only when every writer mutating those fields maintains **`revision`** consistently, and an uninitialized revision is never mistaken for concurrency safety. For legacy records lacking `revision`, introduce versioning or write coordination before relying on this pattern.

In multi-writer systems lacking revisions, alternative options include converting into a new collection with a change stream reconciled in order, or gating writers/transactions at the needed consistency level. **Never add `schemaVersion` alone as a filter and assume lost updates are prevented.**

### Advancing Checkpoints at the Right Time

Advance a checkpoint only after all batch writes are durably acknowledged. If the job crashes after DB commit yet before saving the checkpoint, rerunning must recognize already-v2 records without duplicate side effects.

If the converter consults external reference data (such as FX tables or customer profiles), pin the **reference snapshot version** so rerunning yields identical outputs even if reference tables change.

## 21. Enabling Schema Validation at the Right Stage

MongoDB supports **JSON Schema validation** on collection writes. Example creating a new target collection:

~~~javascript
db.createCollection("ordersV2", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "tenantId",
        "customerId",
        "totalMinor",
        "currency",
        "status",
        "createdAt",
        "schemaVersion"
      ],
      properties: {
        tenantId: { bsonType: "string" },
        customerId: { bsonType: "string" },
        totalMinor: {
          bsonType: ["int", "long"],
          minimum: 0
        },
        currency: { enum: ["VND"] },
        status: { enum: ["PENDING", "PAID", "CANCELLED"] },
        createdAt: { bsonType: "date" },
        schemaVersion: { enum: [2] }
      }
    }
  },
  validationAction: "error"
});
~~~

This validator is **narrowed to the illustrative VND scenario**, not a full multi-currency schema. It also does not check **`items`**, **total calculation accuracy**, **customer belonging to tenant**, or state machine transitions—those invariants require dedicated enforcement.

Turning on a strict validator over millions of v1 documents can reject updates touching legacy records that still fail the new schema. Roll out in stages:

- Fix **new writers** first so no more bad documents are created.
- Use a new collection or transition-friendly validation settings.
- Clean and reconcile v1 records.
- **Tighten validation** once ready, without breaking active v1-dependent update paths.

Schema validation is a **guardrail against new drift**, not a repair tool for pre-existing records or a substitute for business validation.

## 22. `schemaVersion` and Multi-Version System Compatibility

In systems with multiple services and mobile clients, all of these can run simultaneously:

~~~text
Writer v1   -> writes total as string
Writer v2   -> writes totalMinor as long
Reader v1   -> understands only total
Reader v2   -> understands both total and totalMinor
Analytics   -> periodically scans the collection
CDC worker  -> emits events from document changes
~~~

Deploying writer v2 before compatible readers breaks reader v1 on new records. Shipping reader v2 while writer v1 stays live lets schema drift keep accumulating.

A rollout sequence:

1. **Inventory writers and readers** accessing the collection and their expected schemas.
2. Deploy **compatible readers** with explicit handling for unmigrated records.
3. Switch all **server-side writers** to v2; normalize legacy client inputs at the API boundary.
4. Backfill and monitor v2 coverage.
5. Confirm analytics, CDC, and read models support the new schema.
6. Cut over to **v2-only** once zero v1 dependencies remain.
7. After the rollback window, drop old fields per policy.

Never treat **`schemaVersion: 2`** as proof a document is valid: a buggy importer can stamp `2` while writing **`totalMinor: "120000"`**. Validate types and invariants independently of the version tag.

## 23. Copies, Caches, and Read Models During Normalization

In NoSQL architectures, one authoritative record is often projected into several places:

~~~text
orders (primary source)
   |
   +--> recent_orders_by_customer
   +--> sales_dashboard
   +--> search_index
   +--> Redis order-cache
   +--> analytics warehouse
   +--> archives/backups
~~~

Normalizing only **`orders`** while a dashboard still reads string **`total`** from an old pipeline leaves reports broken.

Migration plans should inventory:

- **Canonical source:** owns semantics and authoritative version.
- **Derived stores:** which fields are computed/copied and whether they can be rebuilt.
- **Change feeds / outbox / CDC:** which event schema versions are emitted and consumed.
- **Caches:** TTLs, invalidation, and rebuild procedures.
- **Analytics:** whether pre/post-migration historical reports need recomputation.
- **Archives/backups:** historical records often must stay unmodified for audit; ensure readers/restore scripts decode older versions.

**Never sync historical snapshots as if they were caches.** For example, **`unitPriceAtPurchase`** on an invoice must retain the locked-in purchase price, whereas **`product.currentPrice`** holds the live price. Normalizing field types across both must never overwrite historical prices with current prices.

## 24. Comparing Across Other NoSQL Engines

### DynamoDB: Typed Item Attributes

DynamoDB supports `String`, `Number`, `Binary`, `Map`, `List`, `Set`, `Boolean`, `Null`, and related types. Within one table, older items may store **`amount`** as `String` while newer items store **`amountMinor`** as `Number`.

Applications must:

- Inventory attribute/type distributions via controlled scans or analytics exports.
- Define canonical attribute names and types.
- Update writers to write canonical types.
- Backfill with **`ConditionExpression`s** or version checks to avoid overwriting newer edits.
- Budget read/write capacity, pagination, throttling, and backfill cost.
- Review GSIs and read models, since changing attribute names/types impacts index queries.

A **`FilterExpression`** on `Scan` does not turn it into a cheap query; items are still read before filtering. On large tables, consider table exports and batch processing rather than unbounded production scans.

### Redis: Same Key Pattern, Different Value Formats

Example:

~~~text
profile:user-01 -> JSON String v1
profile:user-02 -> JSON String v2
profile:user-03 -> Redis Hash
~~~

Old code calling **`GET`** on all three hits **`WRONGTYPE`** on the Hash. Before normalizing, inspect **`TYPE`**, key namespaces, TTLs, and serializers, then choose a strategy:

- Enforce one value type per key namespace.
- Migrate keys conditionally with version checks.
- Introduce versioned key prefixes like **`profile:v2:{userId}`** for side-by-side transitions.
- Manage TTLs and cache misses; for pure caches, invalidating and rebuilding from the authoritative source is often simplest.

Heavy full-keyspace commands can stall Redis. Use batched cursor scanning (`SCAN`) with rate limits rather than single blocking commands.

### Cassandra: Declared Table Schemas, Yet Semantic Drift Still Happens

Cassandra CQL enforces stricter column schemas than schemaless JSON: an **`int`** column rejects arbitrary strings. Yet data can still drift **semantically**, for example:

- Service A writes **cents** while Service B writes **Dong**.
- Text/JSON payload columns hold incompatible event versions.
- Text enums vary in casing.
- Two denormalized query tables fall out of sync.
- Newly added columns are `null` across most historical rows.

Plans may introduce v2 tables for new access patterns, compatible writers, paged/checkpointed backfills, and careful timestamp/tombstone handling. Never assume multi-partition batches provide relational ACID transactions.

### Other Document Databases

Document engines differ on validation, indexing, and transactions. Read your engine's exact documentation rather than copying MongoDB commands blindly. Yet the overall workflow—**profile → contract → classify → migrate → validate → monitor**—still applies.

## 25. Changing Unique Keys and Post-Normalization Collisions

Suppose user IDs were previously stored as:

~~~text
"User-07"
"user-07"
" user-07 "
~~~

After trimming and lowercasing, all three collapse to **`user-07`**. If they represent three distinct people, auto-merging destroys data. If they represent the same person, references, permissions, history, and linked records must still be reconciled.

Before creating a unique index on the canonical key:

1. Compute **candidate normalized keys** across the dataset.
2. Group by candidate key to detect **collisions**.
3. Verify colliding entities with business owners and external records.
4. Choose accountable merge/rename/reject rules.
5. Update references and projections safely.
6. Create the unique index only after data satisfies uniqueness.

Creating a unique index on duplicate data fails. Treat that as a **signal to resolve data conflicts**, not an excuse to drop uniqueness or silently delete records to force index creation.

In multi-tenant systems, decide whether uniqueness is **global or per-tenant**. If two tenants may both use customer code **`customer-07`**, the unique key must include `tenantId`.

## 26. Protecting Data Throughout Migration

When migrating live data, enforce safety across at least four dimensions:

**Integrity:** never drop unrelated fields, corrupt timezones, coerce `null` to `0` blindly, overwrite newer updates, or alter historical snapshots improperly.

**Availability:** bound batch size/concurrency, use retry/backoff, and monitor impact on indexes, replication lag, disk I/O, caches, and production API p95/p99 latency.

**Security / Authorization:** grant migration jobs least privilege; avoid logging PII or secret payloads; enforce tenant isolation when resolving references or rebuilding projections.

**Recoverability:** checkpoints, verified backups, ability to revert readers, replayability, and documented irreversible steps.

Never run:

~~~javascript
// Anti-example: dangerous on unclassified data.
// db.ordersRaw.updateMany({}, { $set: { currency: "VND" } });
~~~

Such a command corrupts every USD order. Nor should you assume a generic `updateMany` skips already-normalized records or concurrently updated documents.

Only delete old fields **after compatibility/rollback windows expire** and after verifying no readers, analytics, exporters, or consumers still depend on them. Backfills may be technically reversible, yet **not all semantic conversions can be reversed** once original values are discarded.

## 27. Measuring Data Quality Before, During, and After Normalization

A sound plan tracks clear metrics:

| Metric | Meaning | Why it matters |
|---|---|---|
| **Coverage** | Percentage of documents containing all required fields | Measures remaining missing scope |
| **Type conformity** | Percentage with expected BSON/attribute types | Tracks type drift |
| **Semantic validity** | Percentage meeting enum, unit, and formula rules | Catches “right type, wrong meaning” |
| **Normalization success rate** | Converted records / eligible records | Tracks true progress |
| **Review/quarantine rate** | Percentage lacking evidence for auto-conversion | Reflects source data quality |
| **Writer drift rate** | Newly written off-schema records per unit time | Confirms root causes are fixed |
| **Write conflict/retry rate** | Contention between backfill and live writers | Tunes concurrency |
| **Backfill lag** | Time/volume gap between primary store and v2 | Tracks catch-up progress |
| **Reference mismatch** | Unresolvable foreign IDs | Detects orphans and tenant leaks |
| **Business reconciliation** | Pre/post deltas on revenue sums, order counts, statuses | Proves meaning stayed intact |
| **Query latency** | p95/p99 on critical read paths | Ensures migrations protect SLOs |
| **Post-rollout error rate** | Parse, validation, and reader fallback errors | Surfaces unmodeled edge cases |

An operational dashboard might show:

~~~text
orders_total                   1,000,000
orders_schema_v2_valid           930,000
orders_v1_auto_normalizable       45,000
orders_needs_review              25,000

new_invalid_writes_per_hour            0
normalization_write_conflict_rate     0.4%
read_fallback_v1_rate                2.1%
projection_lag_p95                   8 s
~~~

These numbers are illustrative. Crucially, **define the denominator of every metric**. “93% v2 records” does not equal “93% valid records” if some v2 documents violate the schema, and “2.1% fallback reads” reflects traffic distribution rather than the percentage of v1 records on disk.

## 28. Reconciling with Business Invariants, Not Just Record Counts

Post-migration, two datasets can have identical record counts while being catastrophically wrong:

~~~text
Before migration:
  100 orders, valid total revenue = 8,000,000 VND

After migration:
  100 orders, yet some orders had units divided/multiplied
  -> reported total revenue = 800,000,000 VND
~~~

Reconcile across multiple dimensions:

1. **Record counts** by tenant, month, and status.
2. **Revenue/unit sums** per currency and contract formula.
3. **Valid reference counts**, orphans, and collisions.
4. **Min/max timestamps** and order counts by UTC/local calendar windows.
5. **Pre/post status distributions** under approved mappings.
6. **Per-order invariants:** total equals sum of locked line items per rules.
7. **Read-model alignment:** dashboards, search, and caches match the source within allowed lag.

For financial reconciliation, never mix currencies or use imprecise floats. When FX conversion is required, define **the exact rate timestamp and source**, never using today's rate to rewrite history.

## 29. Phased Execution Plan

An execution plan can be structured as a table:

| Phase | Activities | Exit criteria for next phase |
|---|---|---|
| **A — Profile** | Inventory types, fields, enums, tenants, writers, copies | Baseline report and variant catalog complete |
| **B — Design** | Target v2 contract, mappings, exceptions, invariants | Approved by business and data owners |
| **C — Stop new drift** | Compatible readers, v2 writers, input validation | New writes conform; drift metrics hit target |
| **D — Dry run** | Read-only converter measuring auto/review/error | Zero widespread misinterpretations; cost acceptable |
| **E — Pilot** | Backfill one tenant or bounded subset | Data reconciled and SLOs met |
| **F — Backfill** | Checkpointed batches, retries, CAS/version, throttling | Target v2 coverage met; ambiguous records logged |
| **G — Shadow / read switch** | Compare old/new, canary read traffic | Accuracy and latency meet requirements |
| **H — Contract** | Strict validation, retire fallbacks and legacy fields | All writers/consumers aligned; rollback window cleared |
| **I — Operate** | Drift alerts, reconciliation jobs, runbooks | Owners and anomaly workflows established |

Document explicit **stop conditions**, such as:

- **`NEEDS_REVIEW`** ratio in a batch exceeds approved thresholds.
- Unexplained discrepancies in total revenue or order counts.
- Sharp spikes in p95/p99 latency or timeouts.
- Elevated **write conflicts** impacting live writers.
- CDC lag exceeding safe backfill recovery bounds.
- Discovering an incorrect mapping for a specific tenant or source.

When a stop condition triggers, **halt writes immediately**, preserve checkpoints and evidence, and diagnose root cause—never relax validation just to make progress bars look better.

## 30. Decision Example for Timestamps Without Known Timezones

Suppose one million orders have `createdAt` formatted as:

~~~text
"2026-11-10 09:30:00"
~~~

There are three origins:

| Source | Verifiable evidence | Handling |
|---|---|---|
| Mobile app A, pre-2025 | Documentation confirms `Asia/Ho_Chi_Minh` local time | Parse in that timezone for that scope |
| Payment API B | Contract confirms UTC time | Parse as UTC |
| Import file C | No timezone metadata | Do not auto-convert; trace source/records |

If a parser defaults all three to UTC, mobile A records shift by seven hours, pushing orders into **different reporting days** and skewing peak-hour metrics, daily revenue, and refund eligibility windows.

A sound rule specification looks like:

~~~yaml
# Illustrative pipeline spec, not an auto-executable config
mappingVersion: "orders-time-v2"
rules:
  - sourceSystem: "mobile-a"
    period: "before-2025-01-01"
    inputFormat: "yyyy-MM-dd HH:mm:ss"
    timezone: "Asia/Ho_Chi_Minh"
    output: "BSON Date UTC instant"
  - sourceSystem: "payment-b"
    inputFormat: "yyyy-MM-dd HH:mm:ss"
    timezone: "UTC"
    output: "BSON Date UTC instant"
  - sourceSystem: "import-c"
    decision: "NEEDS_REVIEW"
~~~

The goal is storing **the true instant** in the target field, not blindly appending `Z`. Whenever a source's timezone or rule changes, version the mapping and track which mapping version converted which records for future verification or correction.

## 31. Common Misconceptions

| Misconception | Why it is dangerous | Right approach |
|---|---|---|
| “NoSQL has no schema” | Apps still expect concrete fields, types, and semantics | Define schema contracts and validation |
| “Same `$type` means valid data” | Numbers may differ in units; strings may differ in enums | Validate semantics and invariants |
| “Just run `$toInt` on all strings” | Ambiguous formats, overflows, decimals, wrong currency | Classify first; convert per source rules |
| “`createdAt` is a string, just append `Z`” | Can shift timestamps by hours | Verify source and timezone |
| “Treat both `null` and missing as `0`” | Fabricates zero amounts or quantities | Keep unknown/review state explicit |
| “`toUpperCase` normalizes all enums” | `COMPLETED` and `PAID` may differ in business meaning | Map according to state machine |
| “`schemaVersion=2` proves validity” | Writers/importers can stamp the wrong version | Validate types and values independently |
| “`updateMany` backfill is always safe” | Overwrites live writers or mutates wrong records | Batches, version checks, retries, checkpoints |
| “Updating source fixes everything” | Caches, analytics, and read models may hold old schemas | Inventory copies and consumers |
| “Unique index will resolve duplicates” | Index creation fails on duplicates; cannot decide merges | Detect collisions and resolve via business rules |
| “Equal record counts mean migration succeeded” | Totals, dates, and links can still be wrong | Reconcile invariants and distributions |
| “Skip fixing writers, just run daily migrations” | Bad data keeps arriving and operational cost drags on | Stop new drift before/early in backfill |
| “Delete ambiguous records to clean up” | Loses history, receipts, and investigative evidence | Quarantine, retain raw source, approve fixes |
| “Enabling validators fixes old records” | Validation only checks configured writes | Run backfills and reconciliation separately |

## 32. Reusable Practical Workflow

~~~mermaid
flowchart TD
    A["Real NoSQL dataset"] --> B["Profile: fields, types, enums, times, IDs"]
    B --> C["Classify variants by tenant/writer/time"]
    C --> D["Target v2 schema contract + invariants"]
    D --> E["Evidence-backed mapping + exceptions"]
    E --> F["Compatible readers + valid v2 writers"]
    F --> G["Dry run / pilot"]
    G --> H{"Auto-conversion safe enough?"}
    H -->|"No"| I["Review, add approved rules"]
    I --> E
    H -->|"Yes"| J["Batch backfill + checkpoints + CAS/version"]
    J --> K["Reconcile schemas, data, and reports"]
    K --> L{"Discrepancies or errors?"}
    L -->|"Yes"| M["Halt, keep evidence, fix, rerun"]
    M --> G
    L -->|"No"| N["Canary v2 reads + contract"]
    N --> O["Monitor for new schema drift"]
~~~

To execute a similar project, prepare:

1. **Inventory of collections/tables/key namespaces** and all services with read/write access.
2. **Baseline metrics** for types, missing fields, nulls, enums, units, formats, duplicate IDs, and invariant violations.
3. **Target schema contract**, data owners, and policy for ambiguous records.
4. **Versioned converter specification**, separating auto-convertible from review-required cases.
5. **Writer/reader compatibility plan**, stopping new v1 records from appearing.
6. **Dry run / pilot**, batch/concurrency caps, and stop conditions.
7. **Checkpoints, idempotency, and protection against overwriting live writers.**
8. **Reconciliation of counts and business semantics**, not just type-conversion rates.
9. **Sync plan for caches, read models, analytics, and backups.**
10. **Rollback runbooks, long-term monitoring**, and alerts if schema drift returns.

## 33. Practice Exercises

### Exercise 1 — Finding Variants

A collection stores:

~~~javascript
{ _id: "a", amount: "150000", status: "paid" }
{ _id: "b", amount: 150000, status: "PAID" }
{ _id: "c", amount: "150.000", status: "completed" }
{ _id: "d", amount: null }
{ _id: "e", status: "PAID" }
~~~

Classify **missing**, **null**, **string**, **number**, enum values, and ambiguous cases. Write a MongoDB aggregation counting records by `amount` type and a query finding records missing `amount`.

### Exercise 2 — Choosing the Target Schema

Design an order schema with **`totalMinor`, `currency`, `createdAt`, `status`, `customerId`, `schemaVersion`**. Specify target data types, required fields, business invariants, and rules that cannot be enforced by BSON types alone.

### Exercise 3 — Interpreting Temporal Data

Three writers store:

~~~text
Writer A: "2026-11-14 09:00:00" (Asia/Ho_Chi_Minh)
Writer B: "2026-11-14T09:00:00Z"
Writer C: 1794646800000 (documented as Unix milliseconds)
~~~

Convert them to absolute instants, list what must be verified before parsing, and explain how to verify reporting dates do not shift. If a writer lacks timezone documentation, define the handling policy.

### Exercise 4 — Currency Units

A system has **`amount = 125.50`** for USD orders and **`amount = 125500`** for VND orders. Explain why both cannot become `totalMinor` simply by casting to integer. Propose how to store amount, currency, and per-source conversion rules.

### Exercise 5 — Restructuring Arrays

Some records have **`items`** as an object, others as an array, `null`, or missing. Define which cases may auto-convert to a single-element array, which need review, and how to avoid dropping fields during backfill.

### Exercise 6 — Legacy Writers Still Running

A new API writes **`schemaVersion=2`** while an old batch job keeps writing string **`total`**. Outline an expand → migrate → contract roadmap, identify which writers must be fixed, when strict validation turns on, and criteria for retiring v1 support.

### Exercise 7 — Concurrent Updates

A worker reads an order with **`status=PENDING`** to migrate its schema. Meanwhile, a payment webhook updates **`status=PAID`**. Describe the bug if the worker replaces the entire document, and design a conditional/versioned update preventing overwriting the newer status.

### Exercise 8 — Collisions When Normalizing IDs

Three customer IDs are **`"User-07"`**, **`"user-07"`**, **`" user-07 "`**. Compute the candidate normalized ID, detect collisions, explain why all three cannot simply be merged automatically, and list all references to audit before creating a unique index.

### Exercise 9 — Backfill and Progress Tracking

A collection has 3 million documents: 2.4 million already valid v2, 400,000 safely convertible, 150,000 needing timezone review, and 50,000 with unknown currency. Design metrics, checkpoints, batches, stop conditions, and a remediation plan for the 200,000 review records.

### Exercise 10 — Source and Read Models

Orders converted `totalMinor` to `long`, yet dashboards and Redis caches still read string **`total`**. Design the rollout to update consumers, invalidate/rebuild caches, reconcile dashboards, and handle v1 events replayed after migration.

### Exercise 11 — Validation Does Not Replace Business Logic

A validator requires **`totalMinor` to be `long`** and **`status` in an enum**. List at least five types of bad data that still pass validation—such as wrong currency, wrong sum formula, nonexistent customer reference, or wrong tenant. Identify which layer enforces each invariant.

### Exercise 12 — Safe Rollout Plan

Write a migration plan for a 100-million-record dataset under continuous writes. Include at minimum **baseline**, **mapping version**, **pilot**, **throttling**, **CAS/version**, **checkpoints**, **dry run**, **rollback**, **business reconciliation**, **monitoring**, and **reader/consumer cutover**. Describe conditions that force the job to halt rather than continuing to corrupt data.

---

**Conclusion:** Flexible schemas let NoSQL accept new variants without centralized DDL changes on every release, yet that flexibility never removes the need for a **data contract**. Detecting and normalizing heterogeneous data requires following the right order: **profile real data → identify variants and semantics → design target schema → build evidence-backed mappings → stop writers from introducing new drift → dry run → run controlled idempotent backfills → reconcile invariants → tighten validation and monitor long-term**. The goal is not merely making every document look alike, but preserving **business semantics, queryability, and correctness** throughout the entire transition.
