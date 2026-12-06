# Storing Money, Time, or Business Codes in Lossy Representations

## 1. The Problem: Stored Data May No Longer Retain Its True Meaning

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications use MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Each DBMS offers different data types and encodings. Picking a type solely for serialization convenience lets the application **write successfully, read successfully, and yet lose the meaning of the data**.

Three common failure areas:

1. **Money:** storing as floating-point, omitting currency units, altering rounding rules, or overflowing integer bounds.
2. **Time:** storing business calendar dates as UTC timestamps, dropping timezones, mixing seconds with milliseconds, losing precision, or treating cache TTLs as business expiration dates.
3. **Business codes:** parsing order codes as numbers and losing leading zeros, mutating letter casing, breaking formatting, conflating codes across tenants, or using internal database IDs as stable public keys.

For example, an order priced at **159,900 VND**, created at **09:15 Vietnam time**, with code **000042**. Storing the price as floating point without currency, the timestamp as a timezone-less string, and the code as integer 42 lets all three values pass through the API without error—yet **the original semantics cannot be reliably reconstructed**.

This lesson in the **Common Pitfalls** chapter focuses on recognizing and preventing semantic distortion across schema design, codec choices, Java repositories, library migrations, backups, and data evolution. Afterward, you will be able to:

- Separate **raw values** from **units, scales, precision, timezones, and identity**.
- Pick proper representations for money, time, and business codes across all four datastores.
- Write Java validation, accurate conversions, and out-of-range handling.
- Design indexes/constraints and migrations without creating duplicates, losing order, or dropping information.
- Build boundary tests before and after codec/driver changes.

## 2. Design From Business Meaning, Not Convenient Data Types

Before picking `long`, `double`, `String`, BSON `Decimal128`, CQL `decimal`, or Neo4j `Integer`, establish a **data contract**:

| Property | Must Decide Upfront | Example |
| --- | --- | --- |
| Value and unit | Monetary amount in which unit? | 159900 VND, 12.34 USD |
| Value domain | Can it be negative, huge, or fractional? | Negative refunds; non-negative integer quantities |
| Precision | How many decimal places, any rounding? | Tax calculated under specific rules |
| Point in time | Absolute instant or civil wall-clock time? | UTC payment instant |
| Calendar and timezone | Local date, which DST rules? | Expires at regional midnight |
| Identifier | Must preserve exact characters or compare case-insensitively? | SKU “AB-007” |
| Uniqueness scope | Globally unique or per-tenant? | `(tenantId, externalOrderId)` |
| Lifecycle | Will format evolve and read legacy records? | Serializer versions, migrations |
| Verification rule | What invariants can be tested? | Money unchanged across read/write round trips |

A sound representation **preserves committed semantics** while fitting the datastore's querying, indexing, filtering, partitioning, and transaction capabilities.

### 2.1. Quick Diagnostic Questions

- Does the number **1000** mean 1,000 VND, 10.00 USD, or 1,000 loyalty points?
- Which timezone does **2026-11-29 09:00** belong to? Is it a scheduled appointment, a business date, or an event instant?
- Is code **00123** equivalent to **123**? Are **ab** and **AB** distinct?
- If two readers produce different Java types, under what rule are they considered equal?
- Are there one-way conversions (like Double -> Decimal or Long -> String) where lost information cannot be recovered?

Framework annotations or Java type names alone cannot answer these questions.

## 3. Money Pitfalls: Treating Floating Point as Exact Decimal

### 3.1. Why `double`/`float` Fail for Exact Monetary Values

IEEE 754 floating-point numbers store most decimal fractions as binary approximations. Java example:

~~~java
double a = 0.1;
double b = 0.2;
System.out.println(a + b); // typically prints 0.30000000000000004
~~~

If money is stored as `float`/`double` and used in addition, subtraction, equality checks, or ad-hoc rounding, errors accumulate and skew balances, settlements, or reconciliation. Formatting to two decimals in the UI only **hides the representation**; it never makes underlying math exact.

**Important distinction:** `double` works great for scientific measurements and approximate math; the flaw is using it when **exact decimal precision and controlled rounding** are required. Not every domain bans `double`, yet money requires following its contract.

### 3.2. Two Generally Appropriate Representations

**Option A — integer in minor currency units:**

~~~text
amountMinor = 159900
currency = "VND"

amountMinor = 1234
currency = "USD"    # 12.34 USD at business scale 2
~~~

Benefits: integer addition/subtraction is exact within bounds, easy to transmit across systems limited to 64-bit integers, and avoids binary approximation. Mandatory conditions: **carry currency and scale rules**, and use overflow-checked arithmetic (`Math.addExact`, `Math.multiplyExact`, or `BigInteger` if needed).

**Option B — exact decimal:** use Java `BigDecimal` paired with currency, scale, and rounding rules; store in a native exact decimal type of the datastore (e.g., BSON `Decimal128`, CQL `decimal`), or a canonical string representation with an explicit schema if no suitable native decimal exists.

Never default blindly to “every currency has two decimal places”. VND, JPY, and custom units differ in fractional digits. Financial systems may also retain higher internal precision than settlement precision. Scale and rounding must be defined by the business contract, never guessed from UI formatting.

### 3.3. Java `BigDecimal` and Conversion Checks

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;
import java.util.Objects;

public final class MoneyValue {
    // Example application scale policy, not a universal currency table.
    private static final Map<String, Integer> SCALE =
        Map.of("VND", 0, "USD", 2);

    private final String currency;
    private final BigDecimal amount;

    public MoneyValue(String currency, BigDecimal value) {
        this.currency = Objects.requireNonNull(currency);
        int digits = scaleFor(currency);
        // Never silently round at the persistence boundary.
        this.amount = Objects.requireNonNull(value)
            .setScale(digits, RoundingMode.UNNECESSARY);
    }

    private static int scaleFor(String currency) {
        Integer digits = SCALE.get(currency);
        if (digits == null) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        return digits;
    }

    public long toMinorUnitsExact() {
        int digits = scaleFor(currency);
        return amount.movePointRight(digits).longValueExact();
    }

    public String currency() {
        return currency;
    }

    public BigDecimal amount() {
        return amount;
    }

    public static MoneyValue fromMinorUnits(
        String currency, long minorUnits
    ) {
        return new MoneyValue(currency,
            BigDecimal.valueOf(minorUnits, scaleFor(currency)));
    }
}
~~~

Examples:

~~~java
MoneyValue vnd = new MoneyValue("VND", new BigDecimal("159900"));
long stored = vnd.toMinorUnitsExact(); // 159900

MoneyValue usd = new MoneyValue("USD", new BigDecimal("12.34"));
long cents = usd.toMinorUnitsExact();   // 1234

// Wrong: constructing BigDecimal from an already-approximated double.
BigDecimal risky = new BigDecimal(0.1);

// Right for decimal literals provided as text:
BigDecimal exact = new BigDecimal("0.1");
~~~

With the `SCALE` policy above, `12.345` USD is rejected rather than silently rounded. At steps like **tax calculation, discount allocation, or FX conversion**, the app must apply **explicit, tested rounding rules** before constructing a `MoneyValue` in storage units.

When summing monetary values, enforce matching currencies first; never add 100 USD and 100 VND. During FX conversions, record source/target currencies, exchange rate, effective time, rate source, rounding policy, and pre/post amounts. `BigDecimal` does not fix broken FX logic.

### 3.4. Overflow and Client Precision Limits

`long` has finite range. Multiplying price by a huge quantity can overflow even when both operands fit in `long`:

~~~java
long totalMinor = Math.multiplyExact(unitPriceMinor, quantity);
long newBalance = Math.addExact(balanceMinor, deltaMinor);
~~~

These methods throw `ArithmeticException` on overflow rather than silently wrapping negative or corrupting totals. If business domains exceed 64-bit limits, use `BigInteger`/`BigDecimal` with matching database types.

When JSON APIs serve JavaScript clients, integers exceeding **Number.MAX_SAFE_INTEGER (2^53 - 1)** cannot be represented accurately as JS `Number`. If IDs or `amountMinor` can exceed that limit, transmit them as **schema-documented decimal strings** or use large-integer-capable types/codecs; never emit plain JSON numbers expecting zero precision loss.

### 3.5. Never Drop Currency or Calculation Metadata

Storing **price: 1200** without a unit is ambiguous. A clearer record:

~~~json
{
  "amountMinor": 1200,
  "currency": "USD",
  "roundingPolicyVersion": "billing-v2"
}
~~~

`roundingPolicyVersion` can be helpful when reproducing historical calculations; it is a design example, not mandatory on every record. With pricing and taxes, separate **unit price, quantity, line total, tax, discount, and grand total** instead of reverse-computing from a rounded display total lacking inputs.

## 4. Time: Three Distinct Categories of Values

### 4.1. Instant, Local Date, and Local Time Are Not Interchangeable

Consider these cases:

| Business Data | Meaning | Typical Java Type |
| --- | --- | --- |
| When did the transaction commit? | An absolute instant on the timeline | `Instant` |
| Date of birth, accounting close date | A calendar date, not necessarily an instant | `LocalDate` |
| Store opens at 09:00 local time | Civil time plus governing region | `LocalTime` + `ZoneId` + schedule rules |
| Local meeting on a specific date | Civil date-time with timezone and DST rules | `LocalDateTime` + explicit `ZoneId`/offset |
| Deadline 15 minutes after creation | A duration anchored to start instant | `Duration` alongside start `Instant` |

Converting a birth date **2000-01-01** into a UTC timestamp and rendering it in a negative-UTC timezone can show **1999-12-31**. A birth date is not a midnight timestamp; use `LocalDate` or a native date type.

Conversely, a payment event requires knowing the exact absolute moment it occurred. Storing `"2026-11-29 09:15"` without an offset or timezone leaves readers in different regions unable to determine when it happened.

### 4.2. UTC, Offset, and Zone Are Three Separate Concepts

- **Instant**: an absolute moment, carrying no local timezone.
- **ZoneOffset**: a fixed displacement from UTC, e.g., `+07:00`.
- **ZoneId**: a region identifier from the timezone rules database, e.g., `Asia/Ho_Chi_Minh` or `America/New_York`.
- **ZonedDateTime**: an instant paired with a `ZoneId`, useful for display or regional scheduling.

An offset of **-05:00** is not equivalent to **America/New_York** year-round, because daylight saving time shifts offsets seasonally. For recurring schedules like “daily at 09:00 local time”, store **local time + ZoneId + recurrence rule**, never just an instant incremented by 24 hours.

### 4.3. DST: Nonexistent or Ambiguous Local Times

In DST-observing regions, a civil time can **fail to exist** when clocks spring forward, or **occur twice** when clocks fall back. For example, “01:30 on the fall-back transition day” corresponds to two distinct instants; “02:30 on the spring-forward day skipping 02:00” corresponds to none.

Therefore, if inputs supply `LocalDateTime` + `ZoneId` for legally or financially significant appointments, explicitly specify **which offset wins on overlap** and **how gaps are handled**. Never call `atZone` assuming every input maps unambiguously without testing transitions.

### 4.4. Epoch Unit Mismatches

Unix epochs are often expressed in seconds, whereas many Java APIs and databases expect milliseconds:

~~~java
long epochSeconds = 1_800_000_000L;
Instant correct = Instant.ofEpochSecond(epochSeconds);

// Wrong if epochSeconds is mistakenly interpreted as milliseconds:
Instant wrong = Instant.ofEpochMilli(epochSeconds);
~~~

A timestamp off by 1,000x lands in a completely wrong year while still parsing cleanly—corrupting TTLs, audits, and time filters. Field names and schemas holding epoch numbers must include **units**, e.g., `createdAtEpochMillis`, paired with domain range validation.

### 4.5. Time Precision Truncation

Java time classes represent **nanoseconds**, yet datastores and protocols do not always preserve sub-millisecond precision. For example, MongoDB **BSON Date** stores milliseconds since epoch; **Cassandra `timestamp`** also has millisecond precision. If a Java `Instant` has nanoseconds not divisible by 1,000,000, a round trip drops sub-millisecond digits.

Do not assume **nanosecond exact equality** across every datastore. Choose precision per contract and verify:

- When micro/nanoseconds are unnecessary, normalize deliberately before writing rather than letting drivers truncate silently.
- When higher resolution is required, store sub-second components separately or choose a supporting type/model and test thoroughly.
- When ordering nearly simultaneous events, timestamps alone rarely suffice: add sequence numbers, versions, or event IDs.

### 4.6. Java Code: Preserving Instants, Dates, and Zones Faithfully

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

// An occurred event: store Instant under UTC contract.
Instant paidAt = Instant.parse("2026-11-29T02:15:00Z");

// Business calendar date: keep pure calendar date separately.
LocalDate businessDate = LocalDate.parse("2026-11-29");

// Store opening hours: requires zone and schedule rules, not just an Instant.
LocalTime opensAt = LocalTime.of(9, 0);
ZoneId storeZone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime localPaidAt = paidAt.atZone(storeZone);
System.out.println(localPaidAt.toLocalTime()); // 09:15
~~~

For absolute moments, use ISO 8601 with explicit offset or native temporal types. For schedules, store `ZoneId` and generation rules. If historical records must reproduce **past timezone rules** across tzdb updates, also persist the resolved instant/offset per occurrence alongside the `ZoneId` and schedule.

### 4.7. TTL Is Not Business Expiration

Redis or Cassandra TTL manages storage/cache lifecycle, not business rules like “invoice remains valid until end of local day”. Keys can be evicted, distributed clocks skew, and expiration cleanup runs asynchronously. When expiration affects critical decisions, store an explicit **`expiresAt` instant or normalized business deadline**, enforce checks against a durable source, and use TTL purely for cleanup.

In logs/audits, record timestamps with adequate precision using appropriate clocks. Measure **durations** in Java with `System.nanoTime()`; never measure elapsed time by subtracting two wall-clock timestamps when system clocks can jump.

## 5. Business Codes: Identifiers Are Not Quantities

### 5.1. Losing Leading Zeros and Formatting

Order code **000042**, postal code **00705**, or SKU **AB-007** are **identifier labels**, not numbers for arithmetic. Parsing `"000042"` into `42` and formatting back to `"42"` destroys information. Even when all characters are digits, never default to `int`/`long`.

~~~java
String externalOrderCode = "000042"; // Preserves business label
long incorrect = Long.parseLong(externalOrderCode);
String lost = Long.toString(incorrect); // "42", no longer "000042"
~~~

Business codes also need not fit 64-bit integers and can contain letters, hyphens, Unicode characters, or check digits. Exporting them as JSON numbers read by JavaScript also risks digit loss beyond safe integer bounds.

### 5.2. Do Not Blindly Force Case, Trimming, or Unicode Forms

Codes **abc** and **ABC** may be equal or distinct depending on business policy. The policy must answer:

- Is matching case-sensitive?
- Are leading/trailing spaces allowed or meaningful?
- Can visually identical Unicode forms with different code-point sequences occur?
- Are non-ASCII characters allowed? If so, is NFC/NFKC normalization or another rule applied?
- Is the code system-generated or user-entered? Should both **raw value** and **canonical key** be stored?

Never blindly apply **`trim().toLowerCase()`** to every code. That causes silent collisions and loses the original code. When policy dictates case-insensitivity, apply consistent normalization across all writes, reads, searches, and indexes using an explicit locale (such as `Locale.ROOT` for locale-independent rules). For natural-language matching, define Unicode collation and test on real domain inputs.

### 5.3. Uniqueness Must Have the Right Scope

Suppose `externalReference` can appear independently in tenant A and tenant B; the business key is:

~~~text
BusinessKey = (tenantId, externalReference)
~~~

Creating a global unique constraint on `externalReference` alone **rejects valid multi-tenant data**; enforcing uniqueness only on a random internal ID **allows two orders with the same `externalReference`** inside one tenant. Enforce the exact scope in the datastore:

- MongoDB: compound unique index on `tenantId` and `externalReference`, with policy-aligned collation/normalization.
- Neo4j: uniqueness constraint on the appropriate composite properties; add existence validation if required by business rules.
- Cassandra: partition/primary key design or LWT claims on the contended key; secondary indexes do not enforce uniqueness.
- Redis: `SET NX` is atomic only for that key within its active lifetime; TTL/eviction prevents Redis keys from acting as permanent uniqueness guarantees.

When constructing `tenant:reference` Redis keys or composite IDs anywhere, never concatenate strings naively:

~~~text
tenant="a:b", reference="c"    -> "a:b:c"
tenant="a",   reference="b:c"  -> "a:b:c"
~~~

Store separate fields whenever the datastore supports it, or use unambiguous delimited encoding (length-prefixing, canonical escaping/encoding, or structured binary) to avoid collisions. On Redis Cluster, align hash-slot design and never embed sensitive data in keys.

### 5.4. Do Not Abuse Internal Datastore IDs

MongoDB `ObjectId`, Cassandra `timeuuid`, and Neo4j internal element IDs have distinct mechanics and scopes. Never pick one merely for convenience or rough time ordering and assume it is a **permanent cross-environment business key**:

- **MongoDB `ObjectId`** is a BSON identifier containing coarse timestamp bytes, not the authoritative source of truth for business commit time.
- **Cassandra `timeuuid`** has specific semantics, not a universal substitute for all business IDs or exact timestamps.
- **Neo4j internal IDs/element IDs** are not guaranteed business keys preserved across imports, restores, or migrations.
- Auto-incrementing IDs, where used, merely allocate numbers; they prove neither business ordering nor tenant isolation.

Prefer an **explicit business ID** independent of datastore internals, with clear formatting, scope, and unique constraints or conditional writes.

## 6. Four Datastores: Representations and Specific Traps

### 6.1. Selection Table by Data Semantics

| Value | MongoDB (BSON) | Redis (key-value) | Cassandra (CQL) | Neo4j (property) |
| --- | --- | --- | --- | --- |
| Integer minor-unit money | `Int64`/`Long` | Decimal integer string or integer-safe commands | `bigint` | 64-bit `Integer` |
| Decimal money | `Decimal128` if range/precision fit | Canonical decimal string or schema-typed payload | `decimal`, with Java precision validation | Minor-unit `Integer` or agreed decimal string; no native arbitrary `BigDecimal` property |
| Event instant | BSON `Date` (milliseconds) | ISO 8601 with offset or unit-explicit epoch | `timestamp` (milliseconds) | `datetime` |
| Calendar date | ISO `YYYY-MM-DD` string or schema-mapped date | `YYYY-MM-DD` string | `date` | `date` |
| Scheduled time / zone | Separate local time + `ZoneId` fields | Schema-typed fields or payload | `time` + separate zone field as needed | `localtime`/`time` paired with schedule policy |
| Business code | `String` with scoped unique index | `String` key/value with canonical key encoding | `text`/`varchar` or semantic `uuid` | `String` property + uniqueness constraint |

These are **common design choices**, not guarantees that every version, edition, or field supports every type identically. Actual behavior depends on drivers, serializers, topology, schemas, range limits, and query needs.

### 6.2. MongoDB: Numbers, BSON Dates, and Text Keys

MongoDB offers BSON types including `Int32`, `Int64`, `Double`, and `Decimal128`. Once an exact amount has been written as `Double`, reading it back into Java `BigDecimal` **cannot recover precision already lost on write**. When using minor units, explicitly store `Int64` and verify clients handle large values properly.

MongoDB synchronous Java driver example:

~~~java
import org.bson.Document;
import java.time.Instant;
import java.util.Date;

Document order = new Document("_id", "000042")
    .append("tenantId", "tenant-A")
    .append("amountMinor", 159900L)
    .append("currency", "VND")
    .append("paidAt", Date.from(
        Instant.parse("2026-11-29T02:15:00Z")))
    .append("businessDate", "2026-11-29");
~~~

**Note:** `businessDate` here is an ISO string per schema, not a native date-only BSON type. If using BSON `Date` for calendar dates, define exact hour/zone conventions and accept date-shift hazards; if using strings, validate formatting and range queries.

BSON `Date` has millisecond precision. `Instant` can hold nanoseconds; verify precision across round trips. Never treat `ObjectId` timestamps as sole proof of `paidAt` or `committedAt`.

If business codes are unique per tenant:

~~~javascript
db.orders.createIndex(
  {tenantId: 1, externalCode: 1},
  {unique: true, name: "ux_tenant_external_code"}
);
~~~

Verify **"000042"** stays distinct from **"42"** per policy. When enabling case-insensitive collations or Unicode normalization, check for collisions and test nulls/missing fields, partial indexes, and pre-existing duplicates before index creation.

### 6.3. Redis: Bytes and TTL Carry No Built-In Semantics

Redis stores keys and values primarily as byte sequences; numeric commands like `INCRBY` operate on integer strings within bounds. Redis does not know **"159900"** is 159,900 VND, **"12.34"** is USD, or **"000042"** must keep three leading zeros.

Test-environment hash example:

~~~text
HSET order:000042 code "000042" amount_minor "159900" currency "VND" paid_at "2026-11-29T02:15:00Z" business_date "2026-11-29"
~~~

Java must parse `amount_minor` as an exact integer, validate currency, and never pass through `double`. `HSET` is one command; updating multiple keys atomically requires proper primitives and understanding Redis transaction/cluster boundaries—do not infer cross-DBMS transactions from this snippet.

Changing key/value serializers, Redis clients, or codecs can make new clients miss old keys or turn strings into numbers. Tests must read fixtures written by older serializers rather than only having the new client read its own writes.

TTL via `EXPIRE`/`SET EX` governs storage lifecycle, not business `expiresAt`. Keys can be evicted or expire; idempotency keys, payment states, and uniqueness locks must not treat TTLs as permanent guarantees. Encode composite Redis keys unambiguously and check hash slots for multi-key Redis Cluster ops. Never embed tokens or raw personal data in key names or logs.

### 6.4. Cassandra: CQL `decimal`, `timestamp`, and Primary Keys

Cassandra provides types such as `decimal`, `bigint`, `timestamp`, `date`, `time`, `text`, `uuid`, and `timeuuid`. Proper type choices must pair with partition keys, clustering columns, consistency, and write conditions.

Example schema keyed by tenant and `orderCode`:

~~~sql
CREATE TABLE orders_by_key (
    tenant_id text,
    order_code text,
    amount_minor bigint,
    currency text,
    paid_at timestamp,
    business_date date,
    version bigint,
    PRIMARY KEY ((tenant_id, order_code))
);
~~~

The primary key identifies **one row per key pair**, yet **repeated `INSERT`s do not automatically fail as duplicates**: matching keys overwrite cells per Cassandra semantics. If business rules require create-once, use **`INSERT ... IF NOT EXISTS`** (LWT) with appropriate consistency/serial consistency and inspect the `applied` flag.

This schema serves lookups by that key pair; listing orders by tenant/month needs a separate query path or projection table. Projection tables need reliable synchronization—never assume Cassandra gives general cross-partition transactions.

CQL `timestamp` stores millisecond instants; `date` stores calendar dates. Java drivers must map `timestamp`/`date` to proper types without letting the JVM default timezone define business dates. CQL `decimal` keeps exact decimals, though Java `BigDecimal` still requires scale/rounding rules; never round-trip through `double` in DTOs. `timeuuid` does not substitute for all business IDs or commit times.

### 6.5. Neo4j: Numeric, Temporal, and Business ID Properties

Neo4j supports `Integer` (64-bit), `Float` (floating point), `String`, and temporal types like `datetime`, `localdatetime`, `date`, and `time` per version/features. For money, an easily verifiable approach is **`amountMinor + currency`** using `Integer`. For decimals beyond 64-bit range, design explicit codecs/schemas rather than assuming properties store arbitrary-precision Java `BigDecimal`.

Parameterized Cypher example:

~~~cypher
CREATE (o:Order {
  tenantId: $tenantId,
  orderCode: $orderCode,
  amountMinor: $amountMinor,
  currency: $currency,
  paidAt: datetime($paidAtIso),
  businessDate: date($businessDateIso)
});
~~~

Parameters must be bound and type-validated; this minimal `CREATE` omits duplicate protection, transactional workflows, and access control needed in production.

Uniqueness by business key can be expressed as:

~~~cypher
CREATE CONSTRAINT order_business_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderCode) IS UNIQUE;
~~~

Uniqueness constraints differ from mandatory-property existence constraints: enforce existence via validation or existence/key constraints supported by your edition/version. During restores or graph refactoring, match by business ID, labels, relationship types/directions, and endpoints—never expose internal node IDs as stable public keys.

## 7. Bugs at the API, Serialization, and Query Boundaries

### 7.1. Database Types Are Right, Yet Data Breaks at the API Edge

A value travels across multiple layers:

~~~text
Java domain (Money / Instant / OrderCode)
                     |
              Driver / codec
                     |
                 Datastore
                     |
            Driver / ORM mapping
                     |
                 JSON / API
                     |
          JavaScript / other consumer
~~~

For instance, MongoDB stores `Int64` accurately and Java reads `long` accurately, yet the API emits a JSON number consumed by JavaScript `Number`. Once amounts or sequences cross **2^53 - 1**, the client loses precision. Or Cassandra keeps `decimal` exact, while a DTO mapper converts it to `double` before serializing.

Always run **end-to-end round-trip tests**: original data -> datastore -> Java -> JSON/message -> consumer -> compare against original. Use JSON strings for huge integers or exact decimals only when the schema explicitly specifies string-encoded numbers and consumers parse with exact types.

### 7.2. Storing Everything as Strings Also Causes Bugs

Strings fit business IDs or canonical decimals well, yet without a strict schema:

- **"100"** and **"20"** sort differently lexicographically than numerically.
- **"12/11/2026"** is day/month ambiguous without a locale rule.
- **"2026-11-29 09:15"** lacks a timezone or offset for an occurred event.
- **"1,234.50"** breaks under locale-dependent thousand separators.
- **"000042"** may be coerced into JSON number `42` by loose serializers.

Whenever using `String`, specify **grammar, canonical form, validation, sorting, indexing, and migrations**. Never dump everything into text just to dodge type design.

### 7.3. Sorting and Filtering Depend on Representation

Databases sort money accurately as integer minor units, yet mis-sort unnormalized decimal strings. Likewise, ISO 8601 strings carrying **mixed offsets** do not necessarily sort lexicographically in chronological instant order. For absolute-time sorting, use native temporal types or normalize to UTC with uniform format and precision, and test thoroughly.

Business codes with leading zeros sometimes sort lexically for display yet have a separate business sequence order. If you need both, store **`externalCode` as `String` and `sequenceNumber` as a numeric field** rather than overloading one field as both ID and quantity.

### 7.4. Missing Differs From Null, Empty, and Zero

An omitted `price` field does not mean `0`. A `null` `paidAt` does not mean Unix epoch `1970-01-01`. An empty `orderCode` is invalid input, not a valid order identifier.

Distinguish these states explicitly:

~~~text
MISSING       field absent
EXPLICIT_NULL field present with null
EMPTY         empty string or empty collection
ZERO          meaningful numeric value 0
VALUE         other valid value
~~~

In MongoDB, Cassandra, and Neo4j, `null` vs. missing fields have different storage and query semantics depending on context. DTO mappers must not silently coerce all of them into defaults to “help” callers and mask migration bugs. Test indexes and uniqueness constraints against `null` and missing fields.

## 8. Detecting and Fixing Already-Corrupted Stored Data

Some lost information **cannot be reconstructed from current records alone**:

- `double` already discarded decimal precision at ingestion.
- Code **"000042"** became integer `42` with no recorded width or formatting rule.
- String **"2026-11-29 09:15"** lacks its source timezone.
- Amount **1200** lost its currency.

Never invent missing timezones, leading-zero widths, currencies, or fractional digits. Without verifiable evidence, mark records as indeterminate and resolve them through business procedures.

### 8.1. Inventory and Identifying Sources of Truth

Before migrating, gather:

1. Affected collections/tables/key prefixes/labels and all serializer versions that wrote them.
2. Actual stored type distribution: `Int32`/`Int64`/`Double`/`Decimal128`/`String`, null/missing counts, varying timestamp precisions.
3. Authoritative sources to reconstruct values: original invoices, payment records, event logs, import files, audit trails, intact backups.
4. Records colliding after normalization, values exceeding numeric bounds, timestamps with unresolvable offsets.
5. Post-migration reconciliation criteria: totals per currency, unique keys, business dates, and transaction states.

Do not just cast column types and mark the fix done. Reconcile against **independent sources** wherever possible.

### 8.2. Phased Changes: Expand – Backfill – Contract

Suppose a legacy record is:

~~~json
{
  "price": 159900.0,
  "paidLocal": "2026-11-29 09:15",
  "code": 42
}
~~~

Target new record:

~~~json
{
  "amountMinor": 159900,
  "currency": "VND",
  "paidAt": "2026-11-29T02:15:00Z",
  "businessDate": "2026-11-29",
  "externalCode": "000042",
  "representationVersion": 2
}
~~~

**Convert only after verifying** that `price` means VND, `paidLocal` is `Asia/Ho_Chi_Minh`, and `code` is strictly 6 characters wide; otherwise flag as unverified and handle separately. Version `2` here is an example schema, not a universal standard.

Phases:

1. **Expand:** add new fields and schema/validation while retaining legacy data.
2. **Controlled dual-read:** readers support both versions, isolate unresolvable fields, and emit dedicated metrics.
3. **Batched backfill:** checkpointed, idempotent, rate-limited, with redacted error logging.
4. **Reconcile:** counts per tenant/partition, stratified sampling, totals per currency, business ID sets, and timestamps.
5. **Canary new-format writes:** only once other consumers/adapters can read them; verify both old-write/new-read and new-write/old-read while rollback remains possible.
6. **Cutover:** switch primary read paths, stop writing old formats, and monitor invariants.
7. **Contract:** drop old fields only after rollback windows close and zero consumers depend on them.

**Application rollbacks do not automatically revert written data.** If a new serializer writes types old code cannot read, prepare schema versioning, backward-compatible expansion, or an explicit recovery plan before rollout.

### 8.3. Collisions When Canonicalizing IDs

If a policy change treats **ab-01** and **AB-01** as identical, legacy data may contain both. Backfill must detect and resolve collisions via business decisions **before creating a unique index**; never silently overwrite or delete one record for convenience.

In Cassandra, changing a partition key typically means creating a new table and migrating/reconciling data—not an in-place `UPDATE`. In Redis, changing key encodings requires a strategy for old keys, TTLs, and traffic still using old serializers. In MongoDB/Neo4j, building unique indexes/constraints over duplicates will fail; treat that as a signal to clean data, not a reason to skip constraints.

## 9. Test Suite to Catch Loss of Semantics

### 9.1. Mandatory Cases for Money

| Test Case | Input | Expected Result |
| --- | --- | --- |
| Exact decimal | `0.1 + 0.2` | `0.3` with string-constructed `BigDecimal` |
| USD scale | `12.34 USD` | `1234` minor units |
| VND scale | `159900 VND` | `159900` minor units |
| Off-policy fractional digits | `12.345 USD` | Rejected or rounded only at an authorized business step, never silently at persistence |
| Unsupported currency | `XYZ` under current policy | Explicit error; never defaults to USD |
| Multi-line order totals | Various quantities/discounts/taxes | Matches exact total per rounding rules |
| Large numeric range | Near `Long.MAX_VALUE` | Checks overflow and JSON client safety |
| Refunds | Contract-valid negative amounts | Not silently coerced to positive |
| Round trip | Java -> MongoDB/Redis/Cassandra/Neo4j -> Java | Currency and amount preserved per policy |

### 9.2. Mandatory Cases for Time

| Test Case | Input / Scenario | Invariant |
| --- | --- | --- |
| UTC vs. Vietnam time | `02:15Z` and `09:15 +07:00` | Same `Instant` |
| Business day | Date of birth or close date | Never shifts forward/backward across timezones |
| Epoch units | Seconds vs. milliseconds | Unit-explicit parsing, rejects implausible ranges |
| DST gap | `02:30` on spring-forward | Nonexistent local time handled per policy |
| DST overlap | `01:30` on fall-back | Offset selected explicitly or extra input required |
| Precision | `Instant` with sub-millisecond nanos | Never falsely claims nanosecond round trips |
| TTL | Key expiry vs. business `expiresAt` | Both rules enforced independently |
| Ordering | Two events in the same millisecond | Uses sequence/version if deterministic order is needed |

### 9.3. Mandatory Cases for Business Codes

| Test Case | Input | Invariant |
| --- | --- | --- |
| Leading zeros | `"000042"` | Never becomes `"42"` |
| Large numeric-looking ID | String exceeding safe `Number` range | No digit loss over JSON |
| Tenant scope | `(A, X1)`, `(B, X1)` | Allowed when uniqueness is per-tenant |
| Duplicate within tenant | `(A, X1)` written twice | Blocked or returns idempotent receipt properly |
| Case policy | `"ab-01"` vs. `"AB-01"` | Handled per contract, never assumed equal/distinct |
| Unicode | Accented strings, varied normal forms | Matched per documented policy |
| Composite collision | `("a:b","c")` vs. `("a","b:c")` | Never produces identical keys for distinct tuples |
| Graph/restore | Neo4j internal IDs change | Business IDs and relationships stay intact |

### 9.4. JUnit 5 Example for the Java Domain

This example uses the `MoneyValue` class defined in Section 3:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class ValueMeaningTest {
    @Test
    void preservesCurrencyScaleAndMinorUnits() {
        MoneyValue amount = new MoneyValue(
            "USD", new BigDecimal("12.34"));
        assertEquals(1234L, amount.toMinorUnitsExact());
        assertEquals(0, MoneyValue
            .fromMinorUnits("USD", 1234L)
            .amount().compareTo(new BigDecimal("12.34")));

        assertThrows(ArithmeticException.class,
            () -> new MoneyValue(
                "USD", new BigDecimal("12.345")));
    }

    @Test
    void keepsBusinessIdentifierAsText() {
        String code = "000042";
        assertEquals("000042", code);
        assertNotEquals(code, Long.toString(Long.parseLong(code)));
    }

    @Test
    void distinguishesInstantFromBusinessDate() {
        Instant paidAt =
            Instant.parse("2026-11-29T02:15:00Z");
        LocalDate businessDate =
            LocalDate.parse("2026-11-29");
        assertEquals(9, paidAt.atZone(
            java.time.ZoneId.of("Asia/Ho_Chi_Minh"))
            .getHour());
        assertEquals(LocalDate.of(2026, 11, 29),
            businessDate);
    }
}
~~~

Java unit tests verify only part of the contract; they do not verify driver mappings. Run integration tests against real versions of MongoDB, Redis, Cassandra, and Neo4j—especially precision, codecs, CQL types, Neo4j temporal properties, transactions, and post-failover reads.

### 9.5. Cross-Serializer Version Testing

When swapping serialization libraries, test all combinations:

~~~text
Old writer -> Old reader  (baseline)
Old writer -> New reader  (backward-read compatibility)
New writer -> New reader  (candidate)
New writer -> Old reader  (rollback compatibility, if required)
~~~

Compare **domain values**, not just raw bytes. However, if bytes are a public contract (like key encodings or shared message formats), test at the byte representation level too. Include historical malformed fixtures to catch compatibility regressions affecting real users.

## 10. Building Guardrails in Code and Operations

### 10.1. Value Objects Instead of Meaningless Primitives

You need not wrap every field in a heavyweight class, yet risky values deserve **validated value objects or DTOs**:

- `Money` holding currency, amount/scale, and safe arithmetic/comparison methods.
- `BusinessCode` holding policy-validated text, never a `long`.
- `BusinessDate` as `LocalDate`, distinct from event `Instant`.
- `ExpirationPolicy` decoupling business deadlines from technical TTLs.
- `Version`/`sequence` as integers with clear invariants, never replacing business IDs.

Example permitting only **uppercase ASCII letters, digits, and hyphens**, length 3–32 (an illustrative policy, not universal across all domains):

~~~java
import java.util.Objects;
import java.util.regex.Pattern;

public record BusinessCode(String value) {
    private static final Pattern ALLOWED =
        Pattern.compile("[A-Z0-9][A-Z0-9-]{2,31}");

    public BusinessCode {
        Objects.requireNonNull(value);
        if (!ALLOWED.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "Invalid business code");
        }
    }
}
~~~

Code **"000042"** is valid and preserved verbatim; **"ab-01"** is rejected under this sample policy. If your domain allows lowercase or Unicode codes, **adjust the contract and tests** rather than copying that regex blindly. Never let validation morph into silent normalization that strips valid user characters.

### 10.2. Guarding Ambiguous Civil Times

When users pick local time in a DST zone, one local datetime can map to **0, 1, or 2 offsets**. Example helper rejecting ambiguous cases:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public final class StrictLocalTimeResolver {
    public static Instant resolve(
        LocalDateTime local, ZoneId zone
    ) {
        List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);
        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                "Ambiguous or nonexistent local time");
        }
        return local.atOffset(offsets.get(0)).toInstant();
    }
}
~~~

This is **one policy**: reject ambiguous/nonexistent times so the user or business clarifies. A scheduling system might pick another policy (earlier/later offset or shift to next valid time), provided it is documented and tested. Never change server timezones to bypass proper interpretation of historical data.

### 10.3. Validate at the API Boundary

At REST/message endpoints, verify:

1. Currency belongs to the supported set; amount has valid scale/precision and stays within bounds.
2. Time strings adhere to appropriate ISO 8601 forms; event timestamps carry offsets/UTC, while business dates are pure dates.
3. Business IDs are strings with clear length, alphabet, scope, and normalization policies.
4. Never coerce numbers, dates, or codes from off-schema JSON types; return validation errors rather than silently rounding or mutating.
5. If consumers include JavaScript, define how large integers and exact decimals are serialized.

**Never log raw financial payloads or unmasked identifiers** for diagnostics. Structured logs need only operation IDs, validation error categories, schema versions, and randomized trace IDs free of user data.

### 10.4. Operational Invariant Metrics

| Metric or Check | Anomaly to Detect |
| --- | --- |
| `money_validation_reject_total` | Spike in amounts violating scale/currency policy |
| `amount_overflow_total` | Integer arithmetic overflowing range |
| `timestamp_parse_error_total` | Malformed timestamps, missing offsets, or wrong epoch units |
| `unknown_timezone_total` | Invalid `ZoneId` or ambiguous local datetimes |
| `business_code_validation_total` | Malformed or improperly coerced business IDs |
| `canonical_key_collision_total` | Two valid distinct IDs collapsing to the same canonical key |
| `old_format_read_total` | Legacy format lingering post-migration |
| `roundtrip_mismatch_total` | Value drift across write/read on a driver version |

These metric names are illustrative examples. Labels should use bounded enums like `operation`, `schema_version`, and `error_category`; never put specific monetary amounts, business IDs, or emails in metric labels.

## 11. Three Case Studies From Real Systems

### Case A: Total Price Off by 100x After Changing Redis Serializer

A service cached prices as the string **"159900"**, representing VND minor units. After swapping serializers, a new client read the price as a number and formatted it as cents of a two-decimal currency. The API began returning **1599.00** instead of **159900 VND**.

**Root cause:** omitting currency/scale from the cache schema forced consumers to guess units. This was a representation contract bug, not Redis corrupting 159900.

**Fix:** require `amountMinor` and `currency` plus an explicit codec version in cache payloads; test golden fixtures written by the old serializer and read by the new one; assert domain values rather than raw JSON equality. For checkout totals, rely on an authoritative pricing source instead of potentially stale caches.

### Case B: Close Date Shifted After Multi-Region Deployment

An app stored accounting close date **2026-11-29** as a timestamp at **00:00 UTC**. Users in negative-offset timezones saw evening **2026-11-28**, causing revenue to bucket into the wrong day.

**Root cause:** confusing a business `LocalDate` with an `Instant`. Storing `00:00Z` imposed an instant the business never meant.

**Fix:** use a native date type or ISO `YYYY-MM-DD` for business dates; when converting to regional day windows, specify `ZoneId`, start/end boundaries, and DST rules. Test across timezones and DST transitions. Never blindly add or subtract one day across all historical records.

### Case C: Duplicate Order Codes After Normalization

Legacy data held **"AB-01"** and **"ab-01"** as distinct codes. A new mapping layer auto-lowercased both before writing, collapsing both into **"ab-01"**.

**Root cause:** altering identity policy without migrating data or checking per-tenant uniqueness.

**Fix:** preserve original representations, decide what canonicalization is truly needed, scan all data for collisions, resolve them per business rules before applying constraints/indexes, and roll out cleanly. If policy requires case sensitivity, remove the erroneous lowercasing from the adapter.

### Quick Diagnostic Matrix

| Symptom | Likely Cause | First Thing to Check |
| --- | --- | --- |
| Totals off by a few minor units | `double`, mismatched rounding, or wrong scale | Parse/serialize path, `BigDecimal` policy, and source data |
| API displays prices off by 100x | Missing currency/scale or wrong minor-unit divisor | Pre/post schema and serializers |
| Timestamps off by decades | Epoch seconds vs. milliseconds mix-up | Field names, units, and conversions |
| Birth date shifted back one day | `LocalDate` stored as `Instant` then zone-shifted | Domain type and display timezone |
| Duplicate or missing appointment times | DST overlap/gap | `LocalDateTime`, `ZoneId`, and offset policy |
| IDs lost leading zeros | Numeric parsing or JSON number coercion | ID contract, codecs, source data |
| Duplicate IDs after migration | Normalization or composite key collisions | Uniqueness scope, canonicalization, full data scan |
| Price queries sort incorrectly | Unnormalized text storage | Field type, query plan, comparison order |
| Redis `GET` returns nil despite key existing | Key serializer format changed | Old vs. new key bytes and codecs |
| Cassandra duplicate `INSERT` raises no error | Confusing primary keys with conditional inserts | CQL `IF NOT EXISTS` and LWT `applied` flag |
| Neo4j fractional amounts drift | Stored as `Float` instead of exact representation | Property schema and Java mapping |

## 12. Hands-On Exercise: Auditing Data Representations in an Order Service

Suppose a Java system uses MongoDB as order source of truth, Redis as cache, Cassandra for event history, and Neo4j for Customer–Order relationships. A legacy record looks like:

~~~json
{
  "orderCode": 42,
  "tenantId": "T1",
  "total": 12.345,
  "currency": null,
  "paidLocal": "2026-11-29 09:15",
  "businessDay": "2026-11-29"
}
~~~

This is **problematic data** lacking sufficient facts for lossless conversion. The exercise assumes the business team supplies documented records confirming: `orderCode` must be 6 characters wide with leading zeros, currency is `USD`, totals settle to 2 decimal places under `HALF_UP`, and `paidLocal` is in `Asia/Ho_Chi_Minh`. Only with such verified evidence may a rule-based backfill run.

### Task 1 — Identify Insufficient Information

Explain why you cannot infer on your own:

- Currency from the number `total`.
- Rounding rule from `12.345` (could be bad input or intermediate precision).
- `ZoneId` from `paidLocal`.
- Width of `orderCode` from integer `42`.

Separate what exists in the record from supplementary facts proven by business documentation; never invent normalization rules.

### Task 2 — Design the Target Schema

Proposed target:

~~~json
{
  "externalCode": "000042",
  "tenantId": "T1",
  "amountMinor": 1235,
  "currency": "USD",
  "paidAt": "2026-11-29T02:15:00Z",
  "businessDate": "2026-11-29",
  "representationVersion": 2
}
~~~

**`amountMinor` 1235** is valid only if `HALF_UP` to 2 decimal places is confirmed for `total` 12.345. Do not apply `HALF_UP` blindly to all money types or other historical periods. In real pipelines, recompute from exact source inputs rather than rounding an already-inaccurate `double`.

### Task 3 — Choose Types per Datastore

Design storage per engine:

1. MongoDB: `Int64` `amountMinor`, `String` `currency`/`externalCode`, BSON `Date` `paidAt` and schema-defined `businessDate`, compound unique index `(tenantId, externalCode)`.
2. Redis: versioned cache payload, exact-parsed `amountMinor`, explicit key codecs and TTL; never use cache as pricing source of truth for payments.
3. Cassandra: `bigint amount_minor`, `text external_code`/`currency`, `timestamp paid_at`, `date business_date`; query-aligned partition key plus LWT if create-once is needed.
4. Neo4j: `Integer amountMinor`, `String externalCode`/`currency`, `datetime paidAt`, `date businessDate`, tenant-scoped constraints, and graph relationships keyed by business IDs.

### Task 4 — Write Unit and Integration Tests

Test at minimum:

- USD values `12.34`, `12.345`, `0`, negatives, and bounds near `Long.MAX_VALUE`.
- UTC timestamps rendered in `+07:00`, calendar dates, epoch units, and millisecond precision.
- Codes `"000042"`, `"42"`, very long IDs, case policies, and per-tenant duplicates.
- Old-write/new-read and new-write/old-read across serializer upgrades.
- Legacy records missing currency or timezone: flagged as insufficient evidence, never silently defaulted.
- Race conditions when two requests create the same business code, verifying datastore-level uniqueness.

### Task 5 — Migration Rehearsal

On synthetic data:

1. Add new fields; implement controlled dual-read.
2. Backfill in checkpointed batches, converting only records with trustworthy metadata.
3. Classify unreconstructible records (`UNKNOWN_CURRENCY`, `UNKNOWN_ZONE`, `AMBIGUOUS_CODE`, `ROUNDING_CONFLICT`).
4. Verify totals per currency, counts per tenant, uniqueness, transaction dates, and PII-free reconciliation logs.
5. Canary new-format writes and test rollback with old consumers.

### Completion Criteria

| Area | Criterion |
| --- | --- |
| Monetary accuracy | Zero floating point for exact amounts; explicit currency/scale/rounding |
| Time handling | Separates `Instant`, `LocalDate`, and `ZoneId` schedules; tests DST/precision/epoch units |
| Business codes | Preserves characters, leading zeros, and uniqueness scope |
| Codecs | Java/driver/JSON round trips preserve semantics |
| Legacy data | Zero guessing when original information was lost |
| Migration | Idempotent backfill, collision checks, rollback plan |
| Observability | Type/precision error metrics without logging sensitive data |

## 13. Self-Check Questions

1. Why does rounding a `double` to two decimals at display time fail to prove money was stored accurately?
2. When are integer minor units better than `BigDecimal`? When do you need `BigDecimal` or integers larger than `long`?
3. Why does converting a stored `double` to `Decimal128` fail to recover the original decimal?
4. For an appointment at `01:30` in a DST-transition region, what extra info or policy is needed?
5. Why does `LocalDate` for a birth date differ from `Instant` for a login timestamp?
6. Can Cassandra `timestamp` or BSON `Date` store every nanosecond of a Java `Instant`?
7. Why should Redis TTL not replace business expiration on critical transactions?
8. If `orderCode = "000042"`, why is storing it as `long` flawed even though every character is a digit?
9. Why can lowercasing all codes cause collisions?
10. Why do Cassandra `PRIMARY KEY` and MongoDB/Neo4j unique constraints behave differently on repeated `INSERT`s?
11. Why is a Neo4j internal element ID not a stable business key?
12. When legacy data lacks currency and timezone, under what condition may you backfill without guessing?
13. Why must you test new-write/old-read before permitting application rollbacks?
14. What test detects JSON number precision loss even when the database stores `Int64` accurately?

## 14. Practical Conclusion

A storage representation is right only when it preserves **committed semantics**, not merely a parseable value. For money, preserve units, precision, scale, and rounding rules. For time, separate instants, calendar dates, local wall times, timezones, and precision. For business codes, preserve characters, canonicalization, and uniqueness scopes.

Across MongoDB, Redis, Cassandra, and Neo4j, type selection always ties into drivers, serializers, schemas, indexes, consistency, and query shapes. Use Java value objects/validation, multi-client round-trip tests, invariant checks, and evidence-backed migrations. When information has already been lost, **never fabricate it by guessing**: verify from business sources or surface the unrecoverable state explicitly. That is how you prevent minor representation bugs from becoming system-wide financial, scheduling, or identity corruptions.
