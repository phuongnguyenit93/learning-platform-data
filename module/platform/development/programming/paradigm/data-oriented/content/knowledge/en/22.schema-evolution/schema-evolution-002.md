# Changing a Field's Type and Semantics

A data field can keep the same name while changing its **business meaning**, or change its representation type while keeping its meaning unchanged. These two kinds of changes are easily confused when a system stores multiple versions of data, has multiple services reading/writing together, or must recover historical events. For example, the `amount` field used to be a string `"12.50"` meaning **12.50 USD**, while the new version wants to store an integer `1250` meaning **1,250 cents**. Merely changing the type from `String` to `long` while keeping the name `amount` can cause the system to silently multiply or divide money off by a factor of 100.

In **Data-Oriented Programming (DOP)**, data is treated as an explicit contract between processing steps. Changing a contract requires separating **storage / wire data**, **domain meaning**, and **conversion functions**. We do not have to replace every object with SoA, ECS, or SIMD to solve schema evolution. However, the same mindset around types, units, missing states, ownership, and pure transformations preserves correctness throughout the data pipeline.

This lesson belongs to the **Schema Evolution** chapter of the `DATA_ORIENTED_PROGRAMMING` module: exploring data-centric programming, reducing uncontrolled mutable state, separating processing from representation, and considering layout, locality, batching, and performance based on real evidence. The topic here is **changing a field's type and semantics** (*field type and semantic evolution*) in a way that can be deployed, verified, and rolled back.

After this lesson, you will be able to:

1. Distinguish changes in physical type, value domain, units, requiredness, and **semantics**.
2. Determine compatibility across producers, consumers, storage, and historical data.
3. Design an **expand → migrate → contract** process without breaking running versions.
4. Convert monetary data from major-unit decimal strings to minor-unit integers using Java 17 and `BigDecimal`, without implicit rounding.
5. Distinguish deterministic, exact conversions from ambiguous or unrecoverable data.
6. Plan backfill, dual-read/dual-write, monitoring, testing, and rollback appropriately.

## 1. A Data Type Is Not a Field's Complete Contract

A field only truly has meaning when multiple attributes are defined together:

| Attribute | Question to answer | Example |
| --- | --- | --- |
| **Name and identifier** | What does this field identify? Is an old name reused? | `amountUsd`, `amountMinor` |
| **Representation type** | String, integer, decimal, enum, timestamp, object...? | `"12.50"`, `1250L` |
| **Unit and scale** | USD or cents? Seconds or milliseconds? | `durationSeconds`, `durationMillis` |
| **Value domain** | Are negative numbers valid? Is there a maximum bound? | Non-negative money, `long` bounds |
| **Missing state** | Are absent, `null`, `0`, and empty string distinct? | Unmeasured differs from a measurement of 0 |
| **Default** | Who sets it and when? | Defaulting `false` can turn "unknown" into "no" |
| **Business semantics** | Current price, price at purchase time, or total refunded? | `currentPrice` differs from `chargedPrice` |
| **Source and point in time** | Where does the value come from and when is it effective? | `occurredAt` differs from `processedAt` |
| **Conversion rules** | Is there an information-preserving two-way mapping? | Decimal USD ↔ cents when ≤2 decimal places |
| **Contract version** | Which producers/consumers understand this interpretation? | `schemaVersion = 1` or `2` |

A **type change** can simply be a representation change: `int` → `long` to increase range while measuring the same unit. A **semantic change** can happen without changing the type: `active: boolean` used to mean "allowed to log in" and now becomes "has paid subscription." These are two different concepts despite sharing the `boolean` type.

### 1.1. Four Levels of Change to Distinguish

1. **Representation:** JSON string `"1250"` to JSON number `1250`, or `int` to `long`.
2. **Unit / scale:** seconds to milliseconds, USD to cents; measuring the same quantity but changing scale.
3. **Domain / presence:** previously always present, now optional; or adding an enum state that never existed before.
4. **Semantics:** "current state" to "state when event occurred," "activated" to "paid."

Two changes can happen simultaneously. When they do, **flag each difference** to avoid treating a type cast as a complete solution.

### 1.2. Example: Changing Type While Preserving Meaning

Suppose `durationSeconds` was previously `int`, but very long durations can exceed the `int` limit. Switching to `long durationSeconds` keeps the same unit and duration definition. If an older consumer only reads `int`, widening the range can fail when numbers exceed its bounds. Thus, a "wider type" **does not automatically guarantee wire compatibility**.

### 1.3. Example: Changing Units

If `durationSeconds = 5`, converting to `durationMillis = 5000` requires multiplying by `1000`. In Java, you can use `Math.multiplyExact((long) seconds, 1000L)` to detect overflow when the input range is large. Do not simply rename the field and keep the value `5`: the data would be type-valid yet wrong in duration by a factor of 1000.

### 1.4. Example: Changing Meaning While Keeping the Same Type

The field `isActive` was used to indicate an account is **allowed to log in**. Later, a team wants to use that same field for **paid subscription active**. Unpaid users can still log in under a free tier, so the two concepts are not equivalent.

You cannot write an accurate converter for all accounts from the old `isActive` value alone. You must:

- Create two separately named fields, such as `canLogin` and `subscriptionPaid`.
- Source billing status from an authoritative source, not infer it from login permission.
- Define an **unknown/pending** value if unverified.
- Preserve historical data and provenance rather than overwriting with a plausible-looking guess.

**Rule:** Never reuse a field name to describe a different fact if old consumers could misinterpret it without failing.

## 2. Running Example: Invoices From USD String to Cents

Assume invoice system version 1 has a clearly documented contract:

- `invoiceId` is a stable invoice identifier.
- `amountUsd` is a non-negative decimal string in **USD**, representing at most two digits after the decimal point.
- The decimal separator is `.`; commas or thousands separators are rejected.
- The field cannot be absent; `null`, NaN, or currency symbols inside the string are rejected.

Example V1 wire payload:

```json
{
  "schemaVersion": 1,
  "invoiceId": "INV-001",
  "amountUsd": "12.50"
}
```

Version 2 aims to explicitly represent the smallest currency unit and currency code:

```json
{
  "schemaVersion": 2,
  "invoiceId": "INV-001",
  "amountMinor": 1250,
  "currencyCode": "USD"
}
```

`amountMinor = 1250` means 1,250 **cents**, equivalent to **12.50 USD**. We **do not** call the new field `amount` to avoid having one name with two interpretations. The currency code is explicit because the new design may support multiple currencies later.

**Crucial historical condition:** convert V1 to USD only if the contract and historical data prove all V1 records truly used USD. If `amountUsd` previously held both USD and EUR despite its name, you cannot assign `USD` to all records with a default and still preserve meaning.

### 2.1. Why Choose `long` for Minor Units?

`long` holds a signed 64-bit integer. For money, minor-unit representation eliminates a class of `double`/`float` rounding errors in many counting and addition operations, but:

- **Integer overflow** can still occur when adding/multiplying very large amounts.
- Not every currency uses two decimal places.
- Exchange rates, taxes, allocations, and rounding rules must be defined separately.
- `currencyCode` is part of the contract: do not directly add USD and EUR.

For calculations requiring different precision or width, `BigDecimal` or a domain money type may still be appropriate. The goal is **clear units and transformation preservation**, not assuming every financial application must use `long`.

### 2.2. Conversion and Exactness Conditions

With V1 using USD and at most two digits after the decimal point:

\[
\text{amountMinor}=\text{amountUsdDecimal}\times 100
\]

For example: `"12.50" → 1250`; `"0" → 0`; `"0.01" → 1`. However, `"12.345"` is **invalid under the V1 contract** and must not be rounded to `1235` without an explicit business requirement.

A conversion must specify behavior for invalid inputs:

| V1 Input | Result | Reason |
| --- | --- | --- |
| `"12.50"` | `1250` | Valid, exact conversion. |
| `"0"` or `"0.00"` | `0` | Zero is a valid value. |
| `"12.3"` | `1230` | One decimal digit is accepted. |
| `"12.345"` | Reject | Exceeds declared precision. |
| `"-1.00"` | Reject | Outside the example's non-negative domain. |
| `"1,50"` | Reject | Wrong format; do not guess locale. |
| `null` / absent field | Reject | Do not turn missing into 0. |
| Value overflowing `long` after ×100 | Reject | No truncation or wraparound. |

## 3. Structural Compatibility Differs From Semantic Compatibility

**Structural/schema compatibility** asks whether a reader can decode values and obtain the fields it needs. **Semantic compatibility** asks whether the decoded result is still understood accurately according to the business contract.

For example, an older reader might ignore the new `currencyCode` field and still parse JSON; if it continues treating `amountMinor` as major-unit USD, the result is wrong. Conversely, a parser might reject V2 because `amountUsd` is gone; that failure is far less dangerous than **decoding successfully while misinterpreting money**.

### 3.1. Producer–Consumer Matrix

| Producer | Consumer | Result without an adapter |
| --- | --- | --- |
| V1 | V1 | Understands `amountUsd` per old contract. |
| V1 | V2-only | May miss `amountMinor`; parser/validation must detect. |
| V2 | V1-only | May miss `amountUsd` or not understand `schemaVersion=2`. |
| V2 | V2 | Understands `amountMinor` with validated `currencyCode`. |

A **V2-capable** consumer should have adapters to read V1 **and** V2 if old data still exists in the system; however, that is a deployment decision and does not mean every V2 producer must send both forms in a single message.

### 3.2. Backward and Forward Compatibility

When saying "backward-compatible," always specify the **read direction**:

- **New reader reading old data:** commonly called backward compatibility in schema registry systems.
- **Old reader reading new data:** commonly called forward compatibility.
- **Both directions:** full compatibility if supported by the protocol definition.

The exact meaning of these labels also depends on the technology (JSON Schema, Avro, Protobuf, databases, REST). Do not assume changing `string` to `long` under the same field name is automatically compatible simply because a schema registry accepted some other change.

### 3.3. Change Guidance Table

| Change | Risk | Approach |
| --- | --- | --- |
| Add optional field | Old reader may ignore it; new reader needs valid default | Verify default and reader semantics. |
| Change `int` to `long` | Old parser may fail on large values; protocol limits differ | Use a new field or versioned representation when needed. |
| Change decimal `string` to integer cents | Unit, parser, and overflow behavior all change | New name, validated converter, versioned rollout. |
| Change `null` to `0` | Loses "unknown" information | Preserve presence bit / optional state. |
| Add enum value | Old consumer may fail or misinterpret | Unknown policy, adapters, fallback tests. |
| Change `isActive` semantics | Parser runs without error, business result is wrong | New field with distinct name and authoritative source. |
| Change local timestamp to UTC instant | Timezone/DST ambiguity | Convert only with known timezone/offset and historical rules. |

## 4. Why Must Versions and Field Names Be Explicit?

A schema version helps readers choose the right decoding rules. However, a version **does not replace** field names that describe units and semantics.

There are typically three version layers to consider:

1. **Wire/event version:** payload format of an event or API.
2. **Storage schema version:** table or document structure persisted on disk.
3. **Domain contract version:** business semantics, rounding rules, and value ranges.

They can evolve at different cadences. A database table can temporarily hold both V1 and V2 columns while API V1 still serves legacy clients and API V2 is already released. A single `schemaVersion` number cannot replace an entire compatibility plan.

### 4.1. Avoid Silently Reusing Field Names

A dangerous design:

```json
{"amount": 1250}
```

Without version, unit, and currency, a consumer cannot know whether `1250` is USD, cents, VND, or another accounting unit. For a field with years of history, silently changing its meaning is even riskier.

A clearer design:

```json
{"schemaVersion": 2, "amountMinor": 1250, "currencyCode": "USD"}
```

Renaming a field is not always mandatory, but it is especially helpful when **the old name could produce a type-valid yet business-wrong interpretation**.

### 4.2. Not Every Rename Is a Semantic Change

`userId` → `accountId` may just be a rename if both keys truly identify the exact same entity. However, if users and accounts have a one-to-many relationship, that is a relational model change, not an arbitrary rename. You must check uniqueness, foreign keys, history, and how consumers use the key.

## 5. Designing Versioned Readers and Domain Representation

One way to keep processing consistent is to convert every wire/storage version into **one normalized domain representation** (*canonical domain representation*), and only then execute business logic.

```mermaid
flowchart LR
    V1["Wire V1: amountUsd string"] --> A1["Adapter V1: parse + validate + ×100"]
    V2["Wire V2: amountMinor + currency"] --> A2["Adapter V2: validate"]
    A1 --> C["Canonical Invoice: minor + currency"]
    A2 --> C
    C --> P["Domain processing"]
    P --> O["Versioned writer / serializer"]
```

Adapters can be **pure functions of their input**, querying no databases and depending on no global mutable state. That makes testing, replay, and batch conversion easier.

### 5.1. Why Not Put Version Branches in Every Business Function?

A hard-to-maintain design:

```java
// Every place has to remember two formats:
if (schemaVersion == 1) {
    // parse string USD
} else {
    // read minor + currency
}
```

If these branches appear across 30 calculation functions, a parsing or rounding bug can happen anywhere. It is better to confine version-specific logic to the **ingestion/egress boundary**. The business core receives only a validated type with explicit units.

### 5.2. Missing Values and Primitive Types

For a JSON decoder, using a primitive `long` directly for V2 `amountMinor` may cause some libraries to default it to `0` when the field is absent (depending on configuration). A record missing an amount could then be interpreted as a 0-cent invoice.

At the decoding boundary, use a **presence-aware** approach (such as boxed `Long`, schema validation, or a decoder API reporting presence), and only convert to primitive `long` after validating non-absence. Do not leave this to runtime defaults.

## 6. Java 17: Exact V1/V2 Money Conversion Adapter

The following example can be saved as `InvoiceEvolutionDemo.java` in a learning project and run with JDK 17. It does not use a JSON library: we simulate DTOs after decoding using separate `record` types and the `Invoice` domain representation. A real application needs the parser to verify JSON types, required fields, and schema version **before** constructing DTOs.

Contract:

- V1 uses USD only and `amountUsd` is always a non-negative decimal string with at most two decimal places.
- V2 uses `amountMinor` in cents and `currencyCode`; the example **supports USD only** so two-decimal rules are not applied to other currencies.
- `invoiceId` is non-blank. Missing or malformed values are rejected, never defaulted to 0.
- Every decimal → cent conversion must be exact and fit in `long`.
- Normalized data holds no mutable references from input DTOs.

### 6.1. Standalone Java 17 Code

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class InvoiceEvolutionDemo {
    sealed interface WireInvoice permits WireV1, WireV2 {
        int schemaVersion();
        String invoiceId();
    }

    record WireV1(
        int schemaVersion,
        String invoiceId,
        String amountUsd
    ) implements WireInvoice {}

    // Use Long to detect missing/null JSON fields at the boundary.
    record WireV2(
        int schemaVersion,
        String invoiceId,
        Long amountMinor,
        String currencyCode
    ) implements WireInvoice {}

    record Invoice(String invoiceId, long amountMinor,
                   String currencyCode) {
        Invoice {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException("Blank invoice ID");
            }
            if (amountMinor < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
            // Example supports USD only; other currencies need separate rules.
            if (!"USD".equals(currencyCode)) {
                throw new IllegalArgumentException("Unsupported currency");
            }
        }
    }

    static long parseUsdToMinor(String raw) {
        if (raw == null ||
            !raw.matches("(0|[1-9][0-9]*)(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException(
                "Invalid USD decimal format: " + raw);
        }
        try {
            // Do not go through double; no rounding when converting to cents.
            return new BigDecimal(raw)
                .movePointRight(2)
                .longValueExact();
        } catch (ArithmeticException failure) {
            throw new IllegalArgumentException(
                "Value exceeds long range or has fractional cents",
                failure);
        }
    }

    static Invoice normalize(WireInvoice wire) {
        Objects.requireNonNull(wire, "wire");

        if (wire instanceof WireV1 v1) {
            if (v1.schemaVersion() != 1) {
                throw new IllegalArgumentException("V1 invalid schemaVersion");
            }
            return new Invoice(
                v1.invoiceId(),
                parseUsdToMinor(v1.amountUsd()),
                "USD");
        }

        if (wire instanceof WireV2 v2) {
            if (v2.schemaVersion() != 2) {
                throw new IllegalArgumentException("V2 invalid schemaVersion");
            }
            if (v2.amountMinor() == null) {
                throw new IllegalArgumentException(
                    "Missing amountMinor");
            }
            return new Invoice(
                v2.invoiceId(),
                v2.amountMinor(),
                v2.currencyCode());
        }
        throw new IllegalArgumentException("Unsupported wire version");
    }

    static WireV2 toV2(Invoice invoice) {
        Objects.requireNonNull(invoice, "invoice");
        return new WireV2(
            2, invoice.invoiceId(),
            invoice.amountMinor(), invoice.currencyCode());
    }

    static void expectInvalid(WireInvoice wire) {
        try {
            normalize(wire);
            throw new AssertionError("Should have rejected: " + wire);
        } catch (IllegalArgumentException expected) {
            // Correctly followed error policy instead of guessing a value.
        }
    }

    public static void main(String[] args) {
        Invoice fromOld = normalize(
            new WireV1(1, "INV-001", "12.50"));
        Invoice fromNew = normalize(
            new WireV2(2, "INV-001", 1250L, "USD"));

        if (!fromOld.equals(fromNew) ||
            fromOld.amountMinor() != 1250L) {
            throw new AssertionError("V1/V2 semantics mismatch");
        }
        if (!toV2(fromOld).equals(
            new WireV2(2, "INV-001", 1250L, "USD"))) {
            throw new AssertionError("Invalid V2 serialization");
        }

        expectInvalid(new WireV1(1, "X-01", "12.345"));
        expectInvalid(new WireV1(1, "X-02", "-1.00"));
        expectInvalid(new WireV1(1, "X-03", "1,50"));
        expectInvalid(new WireV1(1, "X-04", null));
        expectInvalid(new WireV1(
            1, "X-05", "92233720368547758.08"));
        expectInvalid(new WireV2(2, "X-06", null, "USD"));
        expectInvalid(new WireV2(2, "X-07", 1250L, "EUR"));
        expectInvalid(new WireV2(3, "X-08", 1250L, "USD"));

        System.out.println(fromOld);
        // Invoice[invoiceId=INV-001, amountMinor=1250,
        //         currencyCode=USD]
    }
}
```

### 6.2. Key Decisions in the Code

**Use `BigDecimal(String)`, not `new BigDecimal(double)`.** Converting a string via `double` can fail to represent decimal fractions accurately in binary. In the example, `movePointRight(2)` multiplies by 100 exactly in decimal, and `longValueExact()` rejects overflow.

**No implicit rounding.** A record `"12.345"` is rejected under the V1 format. If the product decides to allow rounding under a new policy, `RoundingMode`, calculation rules, and the contract version must be explicitly defined rather than silently changing the converter.

**Do not default missing to 0.** `Long amountMinor` in the V2 DTO preserves the distinction between `null` and `0L`. After validation, the canonical `Invoice` type uses primitive `long` because a valid record is guaranteed to have an amount.

**Do not automatically accept undefined currencies.** V2 includes `currencyCode`, yet the demo accepts USD only. If expanding to JPY, KWD, or other currencies, minor-unit digits and division/allocation rules must follow each currency's contract rather than hardcoding `2`.

**Same input → same output or deterministic error.** The `normalize` function performs no I/O and has no shared mutable state. This makes rerunning backfills, replaying events, testing boundary data, and comparing results across versions straightforward.

### 6.3. Limitations of the Example

DTOs are constructed in Java rather than coming from a real JSON parser; a decoder might coerce types or apply unwanted defaults. In production, configure strict decoding and test JSON numbers, strings, `null`, missing fields, extra fields, unsupported versions, and huge payloads.

The demo also contains no transactions or database logic. It only proves that **value conversion and validation** can be separated from I/O. Concurrency and rollout issues must be handled in the storage/orchestration layer.

## 7. Semantic Changes That Cannot Be Converted by Casting

Not every field has a simple transformation like USD → cents.

### 7.1. Current State vs. Historical State

V1 `status = "ACTIVE"` represents the **current account status**. V2 wants to store the status **at the time the customer placed the order**. Same `String` type, same enum values, yet different observation points in time.

You cannot construct the historical state from the current state alone once changes have occurred after the event. You need audit logs, historical events, or another source recording status at the required time. If no source exists, mark `unknown` or reject migration per business rules—do not blindly record `ACTIVE`.

### 7.2. Local Time vs. UTC Instant

V1 `createdAt = "2026-03-29 02:30"` records no timezone. V2 wants a UTC `Instant`. Some timezones have skipped or repeated hours due to DST; a local string alone does not uniquely identify an instant.

You must find the original timezone/offset source, DST rules, and when the data originated. Do not append `Z` and call it UTC without evidence.

### 7.3. Changing Score Scales

V1 `score` is an integer `0–100`; V2 `riskScore` is a float `0–1`. Dividing by `100` alone fails if V2 also **inverts the meaning** (1 means high risk instead of 1 meaning high quality). Direction, range, thresholds, and classification rules must all be documented.

### 7.4. A New Field Requiring Multiple Data Sources

V1 has `customerName` without an ID; V2 needs a stable `customerId`. You cannot create a canonical ID merely by hashing names because multiple customers can share a name and a customer can change names. Entity resolution against an authoritative source is required; unmatched cases must be handled separately.

**Signal to stop automatic conversion:** if an assignment requires "guessing," consulting external data, or has multiple valid outcomes, it is no longer a type cast. It is a **semantic recovery and source-of-truth problem**.

## 8. Safe Rollout via Expand → Migrate → Contract

A running system cannot assume every producer/consumer and every data row upgrades simultaneously. **Expand–migrate–contract** is a phased rollout strategy allowing versions to coexist temporarily.

```mermaid
flowchart TD
    A["Baseline: only V1 fields exist"] --> B["Expand: add V2 fields, new readers accept both"]
    B --> C["Write path: write new data under control"]
    C --> D["Backfill historical V1 in batches + reconcile"]
    D --> E["Cutover: consumers use V2, monitor"]
    E --> F{"Ready to contract?"}
    F -->|"Not yet"| G["Keep V1, fix errors / rerun backfill"]
    G --> D
    F -->|"Yes"| H["Contract: stop writing and drop V1 fields when safe"]
```

### 8.1. Phase 0 — Inventory Dependencies

Before editing schemas, list:

- Every writer: APIs, batch jobs, imports, scheduled tasks, admin tools, CDC, event consumers.
- Every reader: other services, reports, data warehouses, mobile apps, ETL, ML models.
- Historical data locations: tables, event logs, replicas, backups, caches.
- Running software versions and allowed upgrade windows.
- Replay and retention needs: could old data be re-read years later?

Missing one old writer means it may keep writing V1 after backfill finishes. Missing one old consumer means dropping the V1 field will break production.

### 8.2. Phase 1 — Expand

Keep the old field and add new fields in an optional/non-required state:

```text
Storage during transition:
invoice_id | amount_usd (V1) | amount_minor (V2) | currency_code
INV-001    | "12.50"         | 1250              | "USD"
INV-002    | "3.00"          | null              | null
```

New readers must distinguish two cases: V2 records that already have the new fields and V1 records that only have the old field. Do not apply a default of "0 cents" when the new column is `NULL`.

Do not immediately enforce `NOT NULL` on the new column while old rows still lack values and old writers cannot supply them.

### 8.3. Phase 2 — Choose One Source of Truth and Rollout Order

Decide which field is the **source of truth** at each stage.

- While V1 writers remain: if both fields exist, define reconciliation rules and reject conflicts.
- When switching writers: one code path can normalize to a canonical invoice, then write both V1 and V2 columns in **the same transaction** temporarily if legacy readers must be served.
- Once all writers have switched: V2 becomes the primary source; keep V1 only until no dependent consumers remain.

Do not let two independent code paths write the two fields without synchronization rules, as they can diverge after an update.

### 8.4. Phase 3 — Migrate/Backfill Historical Data

Backfill reads rows lacking V2, parses V1 using the tested converter, updates V2 in batches, and logs errors separately. Require:

- **Idempotency:** rerunning the same batch does not alter outcomes or duplicate data.
- **Checkpointing:** know which rows converted and how many failed.
- **Concurrency control:** avoid overwriting newer updates from active writers.
- **Rate limit/batch size:** avoid long locks, transaction log pressure, or excessive heap spikes.
- **Reconciliation:** compare record counts, totals by currency, and converted values.
- **Audit:** retain metadata, converter version, and reasons for unconvertible records.

"Backfill finished" does not mean a script merely exited; you must prove every eligible row was converted **correctly**.

### 8.5. Phase 4 — Cutover Readers, Then Contract

After no V1 writers remain and V2 is thoroughly verified:

1. Readers switch to V2 or the canonical representation.
2. Monitor parse errors, discrepancies, latency, and any newly appearing V1 data.
3. Ensure old consumers upgraded or moved to dedicated V1 endpoints/topics.
4. Retain rollback capabilities long enough per policy.
5. Delete old columns, API fields, or events only when all dependencies have departed.

Contract is the **last step**, not the first. Dropping old fields can be irreversible if backups are absent and the conversion lost information.

## 9. Illustrating Migration in a Relational Database

Suppose the `invoices` table initially has `invoice_id`, string `amount_usd`, and `row_version` for optimistic concurrency control. The following SQL statements illustrate the idea in **PostgreSQL**; adjust for your actual DBMS, data, and migration tools.

### 9.1. Expand Schema

```sql
ALTER TABLE invoices
  ADD COLUMN amount_minor BIGINT,
  ADD COLUMN currency_code VARCHAR(3);

-- Do not SET NOT NULL yet because V1 rows are not backfilled.
ALTER TABLE invoices
  ADD CONSTRAINT chk_amount_minor_nonnegative
  CHECK (amount_minor >= 0) NOT VALID;
```

A `NULL` value does not violate PostgreSQL's `CHECK (amount_minor >= 0)` because the expression evaluates to unknown; this is why full data verification is still needed before setting `NOT NULL`. `NOT VALID` is PostgreSQL-specific syntax, not portable across all DBMSs.

### 9.2. Backfill Using Checked Conversion

A worker reads `invoice_id, amount_usd, row_version`, converts `amount_usd` using Java's `parseUsdToMinor`, and writes conditionally:

```sql
-- :parameter syntax denotes client binding, not SQL literals.
UPDATE invoices
SET amount_minor = :calculated_minor,
    currency_code = 'USD',
    row_version = row_version + 1
WHERE invoice_id = :invoice_id
  AND row_version = :expected_row_version
  AND amount_minor IS NULL
  AND currency_code IS NULL;
```

The worker must check the **number of updated rows**:

- `1`: row was backfilled under expected conditions.
- `0`: row may have changed, already been processed, or been deleted; re-read to distinguish before retrying.

`row_version` helps only if **all relevant writers** follow the version-update rule; if an old writer updates `amount_usd` without incrementing `row_version`, the condition above does not prevent lost updates. In such systems, adjust the write path, transaction/locking, or consistency mechanism before backfilling.

Do not use SQL casts through floating-point types and multiply by `100` to process arbitrary strings. Type conversion, scale, locale, overflow, and invalid values must follow **one tested rule**; this can run in an application job or in the DB with an equivalent exact decimal function if verified.

### 9.3. Transitional Writer Updating Both Fields

If a new writer must serve V1 consumers, it can write both representations in **one transaction**:

```sql
UPDATE invoices
SET amount_usd = :canonical_formatted_usd,
    amount_minor = :amount_minor,
    currency_code = 'USD',
    row_version = row_version + 1
WHERE invoice_id = :invoice_id
  AND row_version = :expected_row_version;
```

`canonical_formatted_usd` must be generated from the minor amount via exact decimal division matching the documented V1 format; do not call `Double.toString(minor / 100.0)` and hope the string always matches business formatting. The example supports USD only; if the system adds EUR/JPY, it cannot keep writing a field named `amount_usd` as if all invoices were in USD.

Dual-writing increases synchronization requirements: if writing the old column succeeds and writing the new column fails across separate transactions, data can diverge. You need a transaction on the same database, or an explicit eventual-consistency strategy with reconciliation if using two stores.

### 9.4. Reconcile Before Dropping the Old Column

```sql
SELECT COUNT(*) AS missing_v2
FROM invoices
WHERE amount_minor IS NULL OR currency_code IS NULL;

SELECT COUNT(*) AS invalid_v2
FROM invoices
WHERE amount_minor < 0 OR currency_code <> 'USD';
```

These two queries catch only certain classes of errors; they **do not prove** `amount_minor` equals `amount_usd × 100`. Reconcile values through an exact converter, compare by ID or comprehensive test sets, verify totals per currency, and handle invalid data per policy. If a real system supports multiple currencies, queries restricting to `USD` must be replaced with validation against the valid currency and scale set.

Once all rows are valid and old writers have stopped, you can consider `VALIDATE CONSTRAINT`, adding `NOT NULL`, updating indexes, and finally dropping `amount_usd` in an independent deployment. Each step can cause table locks/scans or affect query plans; test in a production-like environment.

## 10. Schema Evolution for APIs and Event Streams

Changing database columns alone does not resolve API/event contracts.

### 10.1. API Versioning

If V1 clients expect `amountUsd` as a string, a new API should not simply replace it with `amountMinor` at the same endpoint without compatibility checks.

Options include:

- V1 endpoint/representation continues returning `amountUsd` for old clients.
- V2 endpoint/representation returns `amountMinor` and `currencyCode`.
- The internal domain layer uses only canonical `Invoice`; V1/V2 serializers are separate adapters.

The V1 serializer is valid only when lossless reverse conversion exists. If new data includes currencies other than USD or different scales, you cannot arbitrarily output V1; reject unsupported versions or define explicit behavior.

### 10.2. Event Versioning and Replay

Old events can remain in logs longer than one deployment cycle. A new consumer may encounter both V1 and V2 during replay:

```text
2025: InvoiceCreatedV1(invoiceId, amountUsd)
2026: InvoiceCreatedV2(invoiceId, amountMinor, currencyCode)

Replay adapter:
  V1 -> validate + normalize
  V2 -> validate + normalize
  unknown version -> reject/quarantine/route, do not guess
```

If writing to a shared topic, use an envelope with explicit version and schema, or a schema registry with appropriate compatibility rules. If emitting both V1 and V2 events for two consumer groups, mind **idempotency and duplicate processing**: consumers must not double-count the same invoice simply from receiving two representations.

### 10.3. Outbox and Consistency Between DB and Events

Writing to a DB and publishing a message directly are actions on two different systems. If the DB transaction succeeds and publishing fails, stored data can differ from emitted events. The **transactional outbox** stores the event/outbox record in the same DB transaction, and a worker publishes it later; consumers must still be idempotent since delivery may repeat.

An outbox does not make a schema migration automatically compatible. Events inside the outbox still require explicit versions, converters, and semantic policies.

### 10.4. How Much Can a Schema Registry Check?

A schema registry can verify certain **structural** compatibility rules of a wire format. It generally cannot infer that `amountMinor` is cents, `amountUsd` is dollars, or `status` changed from "can login" to "paid."

Keep semantic rules in contract documentation, test fixtures, converter code, and consumer-driven contract tests. Do not equate "the schema registry allowed publishing" with "consumers will understand it correctly."

## 11. Nulls, Defaults, Enums, and Changes Prone to Data Loss

### 11.1. Missing Differs From Null Differs From Zero

A field can be in three distinct states:

1. **Absent:** the field is not in the payload, possibly because an old producer did not support it.
2. **Explicit null:** the producer knows the field and declares no value yet.
3. **Concrete value:** such as `0`, which is a real value.

If the domain distinguishes these three states, enough information must be preserved across decoders and migrations. A primitive `long` cannot hold `null`; a default of `0` can corrupt correctness when reading historical data.

In columnar data, you can use a parallel `boolean[] present` or bitmap alongside `long[] amountMinor`. When compacting, filtering, or reordering, the validity mask must stay aligned with rows. This connects schema evolution directly to SoA correctness.

### 11.2. Changing Enums and Unrecognized States

Suppose V1 only has `NEW`, `PAID`, `CANCELLED`. V2 adds `REFUNDED`. An older reader may:

- Fail when parsing an unknown enum.
- Fall back to a default like `NEW` if poorly coded.
- Drop the record.
- Record an "UNKNOWN" state under a defined policy.

If `REFUNDED` carries monetary meaning, mapping it to `CANCELLED` or `NEW` is not equivalent. Fallbacks must be decided and tested at the business level, not merely to silence parser exceptions.

### 11.3. Dirty Historical Data Must Not Become Valid Silently

If actual records contain `amountUsd = ""`, `" 12.50 "`, `"12,50"`, or `"12.345"` violating the contract, backfill may fail. There are three paths:

- **Reject/quarantine** for manual resolution.
- **Authoritative repair** if meaning can be verified from source documents or other records.
- **New approved migration policy**, versioned and audited, if the business authorizes cleaning under explicit rules.

Do not trim, guess locales, or silently round and then claim data was preserved; that is a business modification, not a pure type conversion.

## 12. How to Test to Prove a Change Is Correct

A migration needs tests for **values, semantics, historical durability, and deployability**, not just that a script exits without errors.

### 12.1. Unit Tests for Converters

| Group | Test | Expectation |
| --- | --- | --- |
| Normal values | `"12.50"`, `"12.3"`, `"0"` | `1250`, `1230`, `0` |
| Format boundaries | `"12.345"`, `"1,50"`, `"1e3"` | Reject per chosen V1 format. |
| Value domain | `"-0.01"`, very large strings | Reject, no silent wraparound. |
| Presence | `null`, missing field, empty string | Reject, do not turn into zero. |
| Version | V1 with version 2, V2 with version 3 | Reject. |
| Currency | Valid V2 USD, unsupported EUR | Accept/reject per example. |
| Round-trip | V1 → canonical → V2 | Same ID, currency, and minor unit. |
| Semantic shift | current status → historical | Do not guess if historical source is missing. |

### 12.2. Property-Based and Metamorphic Tests

For every non-negative `minor` in the valid domain, generate a USD string with exact two decimal places via exact decimal division, then verify:

\[
\operatorname{parseUsdToMinor}(\operatorname{formatUsd}(minor))=minor.
\]

This condition applies only to V1 money with currency USD and scale 2. Do not generalize it to "every currency multiplies/divides by 100." Also test values near `long` limits to catch overflow.

Another useful test: V1 and V2 DTOs describing the same invoice and amount must normalize into equal `Invoice` values. That tests **semantic equivalence**, not just parse success.

### 12.3. Integration and Version-Matrix Tests

Cover this matrix:

- Old writer + old reader.
- Old writer + new reader.
- New writer + new reader.
- Old reader + new writer while V1 is still supported.
- Pre-backfill old rows, mid-backfill rows, post-cutover new rows.
- Mixed-order V1 and V2 events during replay.
- Two writers contending on the same `invoiceId`; version/locks prevent lost updates.
- Backfill batch retries, mid-run crash, and checkpoint resumption.

Database-level tests should verify **updated row counts**, stable foreign keys/IDs, and post-crash state. Do not check only `amount_minor IS NOT NULL` row counts.

### 12.4. Golden Data and Reconciliation

Create a representative dataset covering normal cases, malformed formats, boundary values, historical quirks, and past bugs. Save V1 inputs alongside **business-approved** V2 results. If the converter changes, diff outputs to detect changes.

During rollout, measure:

- V1/V2 record percentages and unbackfilled row counts.
- Parse errors by cause (missing, malformed, overflow, unsupported currency).
- Count of records with inconsistent V1/V2 representations.
- Monetary totals by currency and reporting period before/after migration.
- Backfill throughput, retry count, transaction conflicts, and lock durations.
- Percentage of active legacy consumers and newly emitted V1 events.
- p95/p99 latency and CPU/GC if extra conversions add load.

**Matching totals are not enough:** two errors in opposite directions can cancel out in a sum. Reconcile by ID, by group, and across comprehensive sample sets.

## 13. Rollback: What Is Reversible?

Rolling back code does not mean rolling back data.

### 13.1. When Conversion Is One-to-One

For USD data with at most 2 decimal places within `long` bounds, you can convert:

`"12.50" ↔ 1250 cents`

under standardized formatting rules. However, original string formatting like `"12.5"` or `"012.50"` is not necessarily recovered byte-for-byte. **Reversing business value** differs from **reversing original representation**.

If exact payloads must be preserved for audits or digital signatures, store original payloads/metadata rather than assuming string-exact round-tripping.

### 13.2. When Conversion Loses Information

Examples include dropping timezones, rounding numbers, collapsing multiple enums into one value, or switching `isActive` to a different concept. These operations can be **many-to-one**, making it impossible to recover V1 from V2 alone.

Before contracting:

- Retain old columns/fields or copies per retention policy.
- Define rollback windows and decision owners.
- Ensure new writers can still serve old readers if rolling back.
- Log converter version, source, and data-cleaning rules.
- Have a restore or data-reconstruction plan when conversion is irreversible.

### 13.3. Phased Rollback

| Phase | Reversibility | Constraints |
| --- | --- | --- |
| Expand | Usually can stop using V2 fields | Do not recklessly delete data written to V2. |
| Dual-read | Can revert readers to V1 if writers still emit full V1 | Must verify new V2 data has V1 equivalents. |
| Backfill | Usually can pause and resume | Do not undo valid results unnecessarily; manage checkpoints. |
| Cutover writer | Needs strategy to resume writing V1 | Hard if V2 starts using currencies/semantics V1 cannot express. |
| Contract/drop column | Much harder to reverse | Depends on backups, retention, and reconstruction ability. |

**Principle:** the moment to delete old representations must come after you are certain the system no longer needs to understand or reconstruct them.

## 14. Data-Oriented Design, Batching, SoA, and Migration Costs

Schema evolution does not force rewriting memory layouts, but a DOP mindset helps separate responsibilities:

1. **Ingest/decode:** version-aware, reads correct types and preserves presence.
2. **Validate/normalize:** a rule-explicit transformation producing canonical domain values.
3. **Process:** computes over canonical data, free of V1/V2 branches in every loop.
4. **Store/publish:** adapters emit the version matching each consumer's contract.

```mermaid
flowchart LR
    A["V1/V2 storage or events"] --> B["Version-aware decode"]
    B --> C["Exact normalization"]
    C --> D["Canonical immutable data"]
    D --> E["Batch / SoA / ECS / transforms"]
    E --> F["Version-aware output"]
```

### 14.1. Batch Conversion

Backfills typically run in batches to bound memory and transactions. With millions of invoices, you can:

- Read a page of data with a stable checkpoint.
- Convert `amountUsd` to `amountMinor` per contract, logging errors separately.
- Write valid rows in version-checked batches.
- Commit and update the checkpoint once results are durable.

Do not hold the entire dataset in heap before writing. Yet overly tiny batches increase DB round-trips; choose batch sizes from measurements, transaction limits, and rollback considerations.

### 14.2. SoA and Missing Values

If an analytics pipeline uses `long[] amountMinor` and `String[] currencyCode`, both arrays must stay aligned in the exact same invoice order. If some V1 rows are unnormalized, you may need `boolean[] present` or separate error flags so missing rows are not treated as 0.

When sorting/compacting, every column and validity mask must share the exact same permutation. When invoices have multiple currencies, aggregation algorithms must group by currency rather than summing across currencies. SoA improves hot-loop locality, yet **does not guarantee schema compatibility or semantic correctness**.

### 14.3. ECS and SIMD Do Not Fix Bad Schemas

In ECS, components can be stored column-wise; changing `HealthPercent` to `HealthPoints` may require scaling or a different data source. You cannot simply change the component type and update millions of entities with SIMD if the new semantics are undefined.

SIMD can help with arithmetic unit conversions over primitive arrays, whereas string parsing, format validation, and error handling are usually poor fits. Before optimizing, measure conversion cost, cache/bandwidth, GC, and end-to-end time; prioritize **contract correctness first, optimization second**.

## 15. Common Mistakes

| Mistake | Why it is dangerous | How to handle |
| --- | --- | --- |
| Changing `amount` from string USD to integer cents while keeping the name and no version | Readers may misinterpret by 100× without parse errors | Names carrying explicit units and clear representation versions. |
| Using `double` to parse money | Can lose decimal precision | `BigDecimal(String)` or exact decimal types. |
| Rounding `12.345` to `1235` without a policy | Changes business rules rather than just types | Reject, or explicitly define and version rounding. |
| Treating missing as 0 | Fabricates financial data | Presence-aware decoding and validation. |
| Assuming adding a field is always backward-compatible | Default/required/enum semantics can break readers | Producer–consumer matrix and contract tests. |
| Redefining `isActive` as "paid" | Same boolean, different truth | Create a new field and use the billing source of truth. |
| Migrating local timestamps by appending `Z` | Can produce wrong instants across timezones/DST | Locate timezone/offset and historical rules. |
| Backfilling without controlling concurrent writers | Can overwrite fresh updates | Versioning/CAS or locks and checking affected rows. |
| Dual-writing in two transactions without reconciliation | Two representations drift apart | Single transaction or explicit sync mechanism. |
| Counting non-null rows and declaring migration valid | Values may be wrong despite populated columns | Reconcile by ID, unit, and exact values. |
| Deleting V1 immediately upon deploying new writers | Old readers and replay may break | Contract only after verifying all dependencies. |
| Replaying both V1 and V2 without idempotency | Writes/counts the same event twice | Deduplicate by event ID and version policy. |
| Running converters only inside a hot loop | Version logic duplicated across codebase | Normalize at boundaries, process canonical values. |
| Treating registry checks as sufficient | Registry does not understand business semantics | Contract docs + semantic regression tests. |

## 16. Checklist for Planning a Field Change

```text
V1/V2 field names, owner, and source of truth:
Representation type, unit, scale, domain, and nullable/default:
Are old and new semantics equivalent:
Is exact conversion possible or is an external source needed:
Should the field be renamed or explicitly versioned:
Data samples including invalid/missing/duplicate/overflow:
Affected producers/consumers/ETL/backups/replay:
V1/V2 adapters and canonical representation:
Conversion tests, semantic equivalence, and golden cases:
Expand schema/API before new writers emit data:
Dual-read/dual-write policy, source of truth, and consistency:
Batched backfill, checkpoints, idempotency, and CAS/locking:
Reconciliation by ID, currency, value, totals, and error records:
Metrics: missing, conflicts, parse errors, drift, throughput:
Rollout/cutover window and contract criteria:
Data rollback capability and retention policy:
Performance/GC tests if data and layout change:
```

**Hands-on Exercise.** A telemetry platform stores 3 million V1 records consisting of `{deviceId, measuredAtLocal, durationSeconds, temperatureText}`. V2 wants to convert to `{deviceId, measuredAtUtcMillis, durationMillis, temperatureCelsius}`. V1 has no timezone; `temperatureText` is sometimes `""`, `"0"`, or `"N/A"`.

1. Create a V1/V2 contract table for each field: type, unit, point in time, value domain, and missing state. State which parts are type changes and which are semantic changes.
2. Write a `durationSeconds → durationMillis` converter with overflow checks. Distinguish valid `0` from missing duration.
3. Explain why `measuredAtUtcMillis` cannot be determined for every row from `measuredAtLocal` alone. Propose timezone sources and how to handle rows lacking evidence.
4. Define semantics for `temperatureText = ""`, `"N/A"`, and `"0"`; do not round or equate missing with 0.
5. Design a canonical record model and two versioned adapters; write golden tests for boundaries, overflow, null/missing, and malformed input.
6. Plan expand–migrate–contract, how to coordinate parallel writers, and batched backfill.
7. If data is loaded into SoA, design `long[] measuredAtUtcMillis`, `long[] durationMillis`, `double[] temperatureCelsius`, and a validity bitmap; describe how to keep rows aligned during sorting/filtering.
8. State criteria prohibiting contracting V1 and how to roll back if 2% of records are discovered to lack source timezones.

**Conclusion:** Changing a field's type is safe only when **business semantics, units, value domains, missing states, and all conversions** are clearly defined. A seemingly simple change like `"12.50"` → `1250` can corrupt data if readers do not know USD changed to cents. Use versioned adapters, normalize data at boundaries, roll out via expand–migrate–contract, reconcile historical data, and ensure rollback readiness before removing old representations. In DOP, data contract correctness is the foundation for applying layout, locality, ECS, batching, and SIMD reliably.
