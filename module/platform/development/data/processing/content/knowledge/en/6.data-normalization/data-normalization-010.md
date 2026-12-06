# Designing Idempotent Normalization Steps That Can Run Repeatedly Without Corrupting Data

## 1. The Problem: Right on the First Run, Wrong on the Second

In the **DATA_PROCESSING** module, data passes through multiple stages: ingestion, normalization, filtering, transformation, joining, grouping, and aggregation using Java Collections, the Stream API, or batch, streaming, and distributed systems. In operations, the same record can traverse normalization multiple times: a job retries after failure, a consumer redelivers an event, historical data is backfilled, or a downstream branch consumes data already normalized upstream.

If each normalization pass alters data slightly further, business results will **depend on execution count**, even when the source record did not change.

For instance, a system receives region code `" hcm "` and normalizes it to `"HCM"`. The next pass must keep `"HCM"` unchanged. Conversely, a function that "normalizes" order IDs by appending `"-CLEAN"` turns `"DH01"` into `"DH01-CLEAN"`, and `"DH01-CLEAN-CLEAN"` on a second pass. Those IDs may fail to join with shipping records.

A reliable normalization step requires two properties:

1. **Stable semantics:** outputs belong to a well-defined **canonical form** matching business meaning.
2. **Idempotence of normalization (*idempotence*):** once a value is in canonical form, reapplying the same rule version leaves it unchanged.

For a normalization function `N` over a domain `D` covering both valid inputs and canonical outputs, the essential condition is:

\[
\forall x \in D_{\text{valid}},\qquad N(N(x)) = N(x)
\]

Equality is evaluated over **business-meaningful fields under the published comparison rules**. When byte-exact or JSON-exact comparison is required, explicitly specify field ordering, numeric formatting, encoding, and relevant metadata.

**Idempotence does not mean every pipeline run produces identical overall outputs.** Pipelines also respond to changing sources, join states, sink writes, deduplication, time, and external side effects. This lesson designs safe normalization so downstream stages can depend on a stable data representation.

## 2. From Raw Data to Canonical Form: Designing Boundaries

An illustrative order pipeline includes:

~~~mermaid
flowchart LR
    A["JSON / CSV / event source"] --> B["Parse and keep raw status"]
    B --> C["Validate schema and semantics"]
    C --> D["Normalize N per contract version"]
    D --> E["Canonical form + provenance"]
    E --> F["Filter / join / groupBy / aggregate"]
    C --> G["Contract errors / quarantine"]
~~~

**Parse** reads structure; **validate** checks data validity; **normalize** converts valid values into a standardized representation. All three may live in one software component, yet must stay distinct when specifying conditions and error causes.

Example contract for an order record:

| Field | Accepted source representations | Desired canonical form | Repeatability constraint |
| --- | --- | --- | --- |
| `orderId` | Strings possibly padded with spaces | NFC, boundary whitespace stripped per source rules, **preserve letter case** | Re-normalizing does not alter ID |
| `region` | `" hcm "`, `"Hcm"`, `"HCM"` | `"HCM"` in finalized region catalog | Never generates new region codes on re-run |
| `amount` | Valid decimals such as `120.0` or `120.00` | `BigDecimal("120.00")`, 2 decimal places, no silent rounding | Value and scale remain stable |
| `occurredAt` | Timestamps with explicit offset | UTC `Instant` representing the same real instant | Never re-applies timezone offsets to canonical timestamps |
| Missing/null state | Missing key, explicit null, or present value | Classified per contract before deciding accept/error/default | Never loses meaning from repeated defaulting |

This table is **an illustrative contract**. If `orderId` treats whitespace as significant, never strip whitespace automatically. If the source uses case-sensitive region codes, never uppercase automatically. Normalization exists to apply **rules agreed by data owners**, not to make data "look nicer."

### 2.1. What Properties Should a Canonical Form Have?

- **Explicit:** every field defines its valid domain, data type, encoding, timezone, unit, and null/missing handling rules.
- **Stable:** outputs always lie in the fixed-point set preserved by the same normalizer.
- **Verifiable:** rules translate into concrete input → output examples and invariants.
- **Versioned:** changing normalization rules can change join keys or aggregate groups, so `normalizationVersion` is required for traceability and backfill decisions.
- **Reasonably traceable:** whenever defaults, casing fixes, whitespace stripping, or re-encodings apply, preserve the reason and raw value for investigation.

## 3. Three Properties to Distinguish

| Property | Explanation | Example check |
| --- | --- | --- |
| **Determinism** | Identical data, rule version, and parameters yield identical output on a single call | Two independent calls to `N(x)` return equal results |
| **Idempotence** | Re-normalizing an already-canonical output leaves it unchanged | `N(N(x)) = N(x)` |
| **Replay safety** | Re-running the entire pipeline does not duplicate outputs or side effects | Redelivering the same event does not double revenue |

A function appending a constant suffix `normalize(x) = x + "-OK"` is **deterministic** yet **not idempotent**. Putting `normalizedAt = Instant.now()` inside the canonical record causes two runs to differ; even if the region code matches, the full record differs. Even a completely idempotent string normalizer **does not make** unconditional `INSERT` statements into an output table safe against retries.

Moreover, **idempotence does not imply invertibility**. Both `"Hcm"` and `" hcm "` may map to `"HCM"`; original spelling is lost unless raw data is saved. Normalization may intentionally be many-to-one, yet before applying it to **identifier keys**, confirm the merge never conflates two distinct entities.

## 4. Choosing Normalization Rules That Stay Correct on Re-Runs

### 4.1. Strings, Whitespace, Unicode, and Identifiers

Example rules for **region codes**:

1. Accept only string inputs; never silently coerce numbers or booleans to strings.
2. Convert strings to Unicode **NFC** if permitted by contract.
3. Trim leading/trailing whitespace with `strip()`.
4. Uppercase with `toUpperCase(Locale.ROOT)` so results stay independent of the host's default locale.
5. Verify the normalized code exists in the **versioned region catalog**.

Once the result is `"HCM"`, running those five steps again leaves it unchanged. In practice, **NFC and NFKC are not equivalent**: NFKC merges compatibility characters and can alter the meaning of certain codes. Never apply NFKC or diacritic stripping merely to collapse more strings; confirm whether business rules permit it.

For display names, units, or addresses, internal spaces may carry meaning. Rules that replace all whitespace can corrupt text. Even a deceptively simple rule like:

~~~java
String once = raw.replace("  ", " ");
~~~

can be **non-idempotent**: four consecutive spaces shrink to two spaces on the first pass, then to one space on the second pass. If the contract genuinely requires collapsing whitespace runs, use a single-pass algorithm that hits canonical form immediately and test inputs with long runs of spaces. Never apply one rule across all fields.

### 4.2. Numbers, Currency, and Units

For monetary amounts, quantities, or weights, separate **parsing**, **unit conversion**, **rounding**, and **canonical representation**:

- `"1,234.50"` means one thousand two hundred thirty-four point five zero in one locale yet may be invalid in another. Lock down locale/format at read time.
- If input units are grams and canonical output is kilograms, never divide by 1,000 on every pass. After the first pass, express the unit via data type or explicit field so conversion never repeats endlessly.
- For exact money arithmetic, use `BigDecimal` or integers in minor units per contract. Avoid converting through `double` and rounding across multiple stages.
- If the contract requires two decimal places, use `setScale(2, RoundingMode.UNNECESSARY)` to **reject values requiring rounding**, or specify the rounding mode, **exact rounding boundary**, and rule version.

For instance, `120.0` and `120.00` have equal numeric value, yet `BigDecimal.equals()` distinguishes **scale**. Normalizing both to `120.00` stabilizes both value and scale. Avoid inconsistent scale changes during aggregation when exact record comparisons are needed.

### 4.3. Dates, Times, and Timezones

Inputs `2026-11-29T09:15:00+07:00` and `2026-11-29T02:15:00Z` denote **the exact same instant**; both normalize to `Instant.parse("2026-11-29T02:15:00Z")`. If a subsequent pass treats an `Instant` as local time and applies `+07:00` again, timestamps shift by seven hours.

Clearly separate fields representing **absolute instants** (`Instant`), **local date-times** (`LocalDateTime`), **business dates** (`LocalDate`), and **timezones** (`ZoneId`). Weekly/daily intervals need timezone and DST policies aligned with the source; never rely on the host machine's default timezone.

### 4.4. Nulls, Missing Fields, and Default Values

In JSON events, `{"region":null}` differs from `{}`. If the contract defaults `region = "UNKNOWN"` when **absent** yet treats explicit `null` as an error, the parser must retain field presence before building the canonical record. After applying defaults, record `defaultApplied` or provenance metadata if the business tracks missingness rates.

**Never apply defaults again to already-normalized values.** For example, a downstream stage seeing `"UNKNOWN"` and replacing it with `"HCM"` turns unknown records into bogus regional figures. For partial-update events, missing fields may mean **keep existing value** rather than applying creation defaults.

### 4.5. Deduplication, Join Keys, and Catalog Versions

Key normalization such as uppercasing, stripping hyphens, or dropping prefixes can collapse **two distinct IDs into one**. Before using a normalized key for joins or dedup, confirm entity equivalence. For region or unit lookup tables, pin catalog versions or perform temporal as-of lookups.

If old code `"SG"` maps to `"HCM"` in region catalog v2 while remaining `"SG"` in v1, runs under those two versions follow **two different contracts**. Never look up against "latest" reference tables and expect identical historical re-run outputs.

## 5. Java 17 Illustration: A Pure, Idempotent Normalization Function

This example receives values already parsed into Java types, before string canonicalization and `BigDecimal` scale normalization. The illustrative contract specifies:

- `orderId` is converted to NFC and `strip()`ed while **preserving case sensitivity**.
- `region` is converted to NFC, `strip()`ed, uppercased locale-independently, and must belong to `HCM`, `HN`, `DN`.
- `amount` is non-negative with two decimal places. Values carrying excess fractional precision are rejected rather than silently rounded.
- `occurredAt` is already decoded to `Instant`, without re-shifting timezones.
- The function never reads clocks, APIs, or databases, never mutates inputs, and never generates random IDs.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.Normalizer;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public final class IdempotentNormalization {
    private IdempotentNormalization() {}

    public record Order(
            String orderId,
            String region,
            BigDecimal amount,
            Instant occurredAt) {}

    private static final Set<String> REGIONS = Set.of("HCM", "HN", "DN");

    private static String canonicalId(String value) {
        Objects.requireNonNull(value, "orderId");
        String result = Normalizer.normalize(
                value, Normalizer.Form.NFC).strip();
        if (result.isEmpty()) {
            throw new IllegalArgumentException("Blank orderId");
        }
        return result;
    }

    private static String canonicalRegion(String value) {
        Objects.requireNonNull(value, "region");
        String result = Normalizer.normalize(
                value, Normalizer.Form.NFC)
                .strip().toUpperCase(Locale.ROOT);
        if (!REGIONS.contains(result)) {
            throw new IllegalArgumentException("Unknown region: " + result);
        }
        return result;
    }

    // N accepts and returns the same Order type so N(N(x)) can be verified.
    public static Order normalize(Order input) {
        Objects.requireNonNull(input, "input");
        BigDecimal amount = Objects.requireNonNull(
                input.amount(), "amount")
                .setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }

        return new Order(
                canonicalId(input.orderId()),
                canonicalRegion(input.region()),
                amount,
                Objects.requireNonNull(input.occurredAt(), "occurredAt"));
    }

    public static SortedMap<String, BigDecimal> sumByRegion(
            List<Order> input) {
        Map<String, BigDecimal> amounts = input.stream()
                .map(IdempotentNormalization::normalize)
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO.setScale(2),
                                Order::amount,
                                BigDecimal::add)));
        return Collections.unmodifiableSortedMap(new TreeMap<>(amounts));
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order(
                        "  DH01  ", " hcm ",
                        new BigDecimal("120.0"),
                        Instant.parse("2026-11-29T02:15:00Z")),
                new Order(
                        "DH02", "HCM",
                        new BigDecimal("5.50"),
                        Instant.parse("2026-11-29T02:20:00Z")));

        Order first = normalize(orders.get(0));
        if (!first.equals(normalize(first))) {
            throw new AssertionError("Normalization is not idempotent");
        }

        System.out.println(first);
        System.out.println(sumByRegion(orders)); // {HCM=125.50}
    }
}
~~~

The canonical output for the first order is `orderId = "DH01"`, `region = "HCM"`, `amount = 120.00`, with `occurredAt` preserved. Calling `normalize(first)` returns a record equal to `first`, including `BigDecimal` scale. In `sumByRegion`, every record passes through normalization before grouping; summing with `BigDecimal` avoids common floating-point discrepancies.

**Example limitations:** the region catalog is hardcoded to keep the rules clear. Real systems should bind it to a recoverable catalog version. Inputs are assumed already parsed into `Instant` and `BigDecimal` per contract; missing fields, wrong types, and invalid dates belong in the parse/validation step. To distinguish missing fields from explicit nulls, use a wrapper state type or separate metadata instead of collapsing both into a Java `null`. The function rejects invalid records; the ingestion layer can catch per-record errors for quarantine rather than failing the whole batch.

## 6. Normalization Patterns That Easily Break Idempotence

| Practice | What happens on repeat | Better design |
| --- | --- | --- |
| `id + "-OK"` on every pass | Suffix keeps getting appended | Validate canonical form or separate processing status from ID |
| Replacing exactly two spaces with one per pass | Multiple spaces linger after the first pass | Use a single-pass algorithm that reaches canonical form immediately |
| Dividing `amount` by 100 each pass to convert units | Value keeps shrinking repeatedly | Encode unit in type/metadata and convert to target once |
| Taking current time on each pass | Canonical record mutates by run time | Preserve source timestamp; keep execution time in external metadata |
| Turning `NULL` into a real region code | Corrupts data domain and regional shares | Define explicit missing state and separate defaulting with provenance |
| Rounding at every intermediate step | Rounding error accumulates if rules/order change | Retain sufficient precision; round only at contracted boundaries |
| Hashing with a fresh random salt each pass | Hash output varies across calls | If stability is required, fix key derivation and manage salt versions |
| Joining against the "latest" code table | Same historical input yields a new region | Pin code table version or query by effective validity time |
| Deleting raw data lineage after fixing | Cannot explain drift during re-runs | Retain raw input or required provenance per data policy |

Also distinguish **pure value normalization** from **side-effecting steps**. A pure, idempotent `normalize(x)` can be called safely many times on the same record. Yet writing an audit log, incrementing a counter, emitting an event, or calling an API per invocation still creates duplicates. Place side effects at explicit processing boundaries with keys and retry policies.

## 7. Ordering Pipeline Stages

A practical boundary layout is:

1. **Read source and capture raw state:** preserve missing vs. null presence, encoding, units, and event identity.
2. **Parse/validate:** verify types, required fields, invalid values, time bounds, and allowed catalogs.
3. **Normalize:** apply deterministic functions turning each valid value into canonical form and verify `N(N(x)) = N(x)`.
4. **Deduplicate by event key or version:** handle redeliveries and conflicts per contract. Key normalization does not replace unique-event policy.
5. **Filter/join:** apply business predicates and join on accepted canonical keys; verify joins do not accidentally multiply records.
6. **Group/aggregate:** compute counts and sums over eligible records; check invariants and denominators.
7. **Write outputs:** upsert, replace, or commit by stable business key/version; publish alongside rule versions and data sources.

The ordering between normalization and deduplication can depend on the source. For instance, inspect source-form event IDs **before** transforming strings if the transformation could merge distinct IDs. Practical rules must answer: *which key identifies the event, which identifies the entity, and which is merely a grouping attribute?*

### Illustration of a Join Failure

The orders table stores `region = " hcm "`, while the region catalog stores `region = "HCM"`. Without shared normalization rules, an inner join misses and drops valid orders. Conversely, applying "strip all non-digits" to `orderId` turns both `A-12` and `B-12` into `12`, misjoining two independent orders.

Therefore, **idempotence is necessary for stable normalization, yet insufficient for business correctness**. You must also preserve identity, types, units, and value domains.

## 8. Running in Batch, Streaming, or Distributed Processing

### 8.1. Batch and Backfill

Batch jobs read a data snapshot and normalize before aggregating. Re-running the same snapshot with the same `normalizationVersion`, lookup tables, and parameters must yield identical canonical records. When re-normalizing from **an already-canonical table**, `N(N(x)) = N(x)` prevents distortion.

However, backfilling historical data under a newer rule version can legitimately change outputs—for instance, if a new catalog merges two region codes. Publish a new `resultVersion` or reconcile the impact rather than treating it as a pure retry of the old version.

### 8.2. Streaming, Duplicate Events, and State

Consumers can receive the same event multiple times due to retries and checkpoint recovery. Idempotent normalization stabilizes an event's fields, yet **does not stop an accumulator from adding it twice**. Safety requires `eventId`/version dedup keys, checkpointed aggregate state aligned with source offsets, and sinks supporting idempotent writes or transactions.

For example, event `event_id = E07` has `amount = 120.0`. After normalization, `amount = 120.00` on every delivery. If the application runs `sum = sum + 120.00` whenever E07 arrives, two replays still produce `240.00`. You must track processed E07 state, overwrite results by stable keys, or use system-supported exactly-once sinks.

In windowed processing, normalize event timestamps consistently before assigning windows. Late events can change window results; use watermarks, late-data policies, and revision versioning rather than expecting normalization idempotence to handle lateness.

### 8.3. Distributed, Parallel, and Backpressure

Workers or partitions must use **identical rule versions, catalogs, locales, timezones, and error policies**. If one worker normalizes `"hcm"` to `"HCM"` while another leaves `"hcm"`, identical inputs split across two groups during aggregation.

Changing execution order must not change a record's canonical form. For floating-point sums, parallel summation order can alter low-order bits; use exact arithmetic for money or specify acceptable tolerances. When downstream slows down, backpressure bounds in-flight records; retries and rebalances must never apply extra mutations to the same record.

CPU-heavy normalizations (Unicode, code validation, time parsing) can be profiled, optimized, or cached **keyed by raw input and rule version**. Caches must never serve newer catalog versions to jobs reproducing results under older rules.

## 9. Testing Properly: Single Pass, Repeated Passes, and Environment Changes

Testing a couple of `" hcm " -> "HCM"` examples is not enough. Verify the normalizer's **fixed points**, invalid inputs, and key output invariants.

| Test category | Input / action | Expected outcome |
| --- | --- | --- |
| Leading/trailing whitespace | `" hcm "` | `"HCM"`; unchanged on re-run |
| Uppercase/lowercase | `"Hcm"` and `"HCM"` | Same `"HCM"` if contract permits |
| Multiple spaces | `"A    B"` on fields allowing space collapsing | Canonicalized in one pass; unchanged on pass two |
| Case-sensitive IDs | `"dh01"` and `"DH01"` | Remain distinct if ID rules disallow uppercasing |
| Unicode NFC | Two canonically equivalent strings | Same NFC output if contract permits |
| Null/missing/empty | Distinct JSON states | Never conflated; errors or defaults applied properly |
| Money with different scales | `120.0`, `120.00` | Same `120.00` if business fixes scale 2 |
| Money exceeding precision | `120.005` | Rejected or rounded per approved policy |
| Timestamps with differing offsets | Two strings denoting one instant | Equal instant after parse/normalize |
| Out-of-catalog region code | `"ABC"` | Classified as error; never substituted with another region |
| Calling N twice | `N(N(x))` | Equals `N(x)` |
| Calling N repeatedly | `N^k(x)` for k > 1 | Same result as a single pass for valid inputs |
| Reordering or repartitioning | Same dataset, different execution schedule | Identical canonical outputs by business key |
| Changing default locale | Different OS environments | Canonical code unchanged when using `Locale.ROOT` per contract |
| Changing catalog/version | Same record, newer rules | Versioned change evaluated as a distinct processing run |
| Sink write retries | Same event ID multiple times | No duplicate output rows or double-counted totals |

### 9.1. Property-Based / Metamorphic Testing

Over a set of valid records, generate equivalent variations: leading/trailing spaces, permitted casing changes, different monetary scales, or differing offsets for the same instant. Verify:

\[
N(x) = N(N(x)) = N(N(N(x)))
\]

When the contract defines two representations `a` and `b` as semantically equivalent, verify `N(a) = N(b)`. However, **never** require arbitrary distinct strings to collapse together—that would merge IDs that must stay separate.

On canonical outputs, verify **key preservation**, domain bounds, `Instant` ordering, record counts, and post-normalization monetary sums against business invariants. For errors, verify repeated runs on the same bad input always emit **the exact same error classification**, never alternating between valid and invalid.

### 9.2. Short Test Snippet for the Java Example Above

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

var time = Instant.parse("2026-11-29T02:15:00Z");
var raw = new IdempotentNormalization.Order(
        "  DH01  ", " hcm ", new BigDecimal("120.0"), time);
var normalized = IdempotentNormalization.normalize(raw);

assert normalized.equals(IdempotentNormalization.normalize(normalized));
assert normalized.region().equals("HCM");
assert normalized.orderId().equals("DH01");
assert normalized.amount().equals(new BigDecimal("120.00"));

var all = List.of(raw, normalized);
assert all.stream().map(IdempotentNormalization::normalize)
        .allMatch(normalized::equals);
~~~

This is an illustrative test snippet; to run standalone, place the statements inside a method or JShell. In production, use JUnit rather than relying solely on Java `assert`, since assertions can be disabled in standard JVM runs.

## 10. What Should a Normalization Contract Record?

A concise specification shared among data owners, engineers, and QA:

~~~yaml
normalization:
  name: normalize_order
  version: "2.1"
  input_schema: order-raw-v3
  output_schema: order-canonical-v2
  time_zone_policy: "timestamps-with-offset -> Instant"
  id_policy: "Unicode NFC + strip; preserve case"
  region_policy: "Unicode NFC + strip + upper(Locale.ROOT)"
  region_catalog_version: "regions-v5"
  amount_unit: "agreed currency unit"
  amount_scale: 2
  amount_precision_policy: reject_if_rounding_required
  missing_null_policy: "handled explicitly before canonicalization"
  rejected_record_policy: "quarantine with reason and raw reference"
  guarantees:
    - "N(N(x)) == N(x) for accepted records"
    - "same input + contract version + catalog version => same output"
    - "event id and original data lineage retained outside canonical fields"
~~~

In production, metadata should link to retrievable rule/schema/catalog versions rather than plain text labels alone. When outputs feed **joins and aggregations**, publish counts of input, accepted, rejected, defaulted, conflicted keys, and post-dedup records. Reconciliation invariants must account for redelivered events and quarantined records.

## 11. Practice Walkthrough: Spotting Unsafe Normalization

A pipeline receives three records with `region` values `" hcm "`, `"HCM"`, and `"hn"`. Approved normalization rules: strip boundary whitespace, uppercase via `Locale.ROOT`, verify membership in `HCM` or `HN`. Each record has a unique event ID; the pipeline counts orders by region.

**Question 1:** After one normalization pass, what are the regions? — `HCM, HCM, HN`. Correct counts are **HCM: 2, HN: 1**.

**Question 2:** If the three already-canonical records are normalized again, may the result change? — **No**; all codes are already in canonical form. If outputs change, normalization violates `N(N(x)) = N(x)`.

**Question 3:** If the consumer receives `event_id = E01` twice, does idempotence guarantee `HCM` stays 2? — **Not automatically**. Both normalization passes still yield `HCM`, yet naive accumulation could push `HCM` to 3; you need deduplication or replay-safe sinks/aggregations.

**Question 4:** If tomorrow a new catalog renames `HN` to `HA_NOI`, must re-running the same data under the new version reproduce the old result? — **Not necessarily**. That is a **versioned rule change**; evaluate and publish its impact. Reproducing the old report requires running the old catalog/rule version.

**Question 5:** If someone proposes stripping all hyphens from order IDs to "make joins easier," what should you ask? — Ask **whether two distinct IDs could merge into one**, how the upstream source assigns IDs, and how collisions will be measured. Apply it only if the data owner confirms the transformation preserves identity.

Before shipping any normalization step into a pipeline, explicitly answer: **what are valid inputs, what is canonical form, which rule version applies, does N(N(x)) equal N(x), and who prevents duplicate writes/sums on retry?** Once those conditions are testable, normalization will never distort data when re-running across batch, streaming, or distributed environments.
