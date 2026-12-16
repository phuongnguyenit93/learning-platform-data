# Maintaining Converters Between Legacy and New Models

## Learning Objectives

After this lesson, you will be able to:

- Explain why a **converter/adapter** is a living contract during design migration rather than throwaway field-copying code.
- Distinguish the **domain model**, **storage model**, **DTO/API**, **legacy model**, **new model**, and **compute representation**; place converters at the right boundaries.
- Design **decode, normalize, validate, and encode** operations with clear responsibilities, explicit inputs/outputs, and unhidden errors.
- Identify **lossless conversions, lossy conversions, and impossible conversions**; never arbitrarily round, replace `null` with `0`, or fabricate IDs.
- Build a **Java 17** example for bidirectional conversion of progress data handling missing values, precision, time, and representation bounds.
- Identify invariants to preserve: **IDs, relationships, ordering, access control, versions, snapshots, ownership, precision, and business semantics**.
- Organize **dual-read, dual-write, backfill, shadow comparison, feature flags, rollback, and decommissioning** along a verifiable roadmap.
- Maintain converters via **compatibility matrices, golden fixtures, property-based tests, telemetry, and decision documentation**, even as models continue evolving.
- Apply in **DATA_ORIENTED_PROGRAMMING**: keep the domain core representation-independent, convert AoS/entities to SoA/chunks/batches when needed, and measure conversion cost before optimizing.

This lesson belongs to the **Design Migration** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The module aims for explicit data contracts, limiting shared mutable state, and separating processing from data models, while weighing memory, cache locality, ECS, batching, and SIMD. In a live system, those ideas usually apply **incrementally**, since historical data and application versions cannot all change at once.

## 1. Context: Changing the Model While Still Serving Users

An education platform initially stores progress as:

~~~json
{
  "tenantId": "T-01",
  "studentId": "S-019",
  "courseId": "C-088",
  "progressPercent": "75",
  "updatedEpochMillis": 1765354500000,
  "note": null
}
~~~

This is **LegacyEnrollment V1**: progress is stored as an integer percentage string from `0` to `100`, or `null` if unassessed. The new application wants a more strongly typed representation:

~~~text
CurrentEnrollment V2:
  id:
    tenantId: String
    studentId: String
    courseId: String
  progressBasisPoints: OptionalInt
  updatedAt: Instant
  note: String?        // null and empty string differ
~~~

In V2, **10,000 basis points equal 100%**; e.g., 7,500 basis points is 75%, while 7,545 is 75.45%. The new model offers higher resolution, cleaner numeric computation, and fits batched primitive arrays.

The system cannot drop V1 immediately because:

- Some records on disk are still V1.
- An older application version is still running.
- Legacy APIs or event consumers still expect **progressPercent**.
- A long backfill job has not finished yet.
- Rollback may be needed if the new version hits defects.

So the team introduces converters:

~~~text
LegacyEnrollment V1
         |
         | decode / validate
         v
CurrentEnrollment V2
         |
         | core processes data
         v
New result
         |
         +----> V2 writer
         |
         +----> V1 encoder while compatibility remains
~~~

A converter is truly **maintained** only when it continues handling old data, new data, edge cases, and coexisting versions accurately throughout migration.

### 1.1. Two Goals That Must Not Be Arbitrarily Traded Off

**Correctness goal:** supported consumers keep seeing semantically valid data. Never turn `0` progress into "absent," never leak cross-tenant records, never drop timestamps, and never misattribute ownership.

**Improvement goal:** the new representation is easier to reason about and/or fits hot loops, SoA, ECS, batching, or future schemas.

If a converter is faster while losing information, it is not a successful migration.

### 1.2. Never Mutate Source Data Immediately Upon Reading

A safe pattern is typically:

~~~text
Read legacy record (source version left intact)
      |
      v
Decode to typed, validated value
      |
      v
Run pure operation
      |
      v
Write result / publish new revision
~~~

Never overwrite historical data merely because a decode pass succeeded. Raw data may still be needed for reconciliation, rollback, or reprocessing with a fixed converter.

## 2. Distinguish Model Layers

Calling things "old/new model" often obscures distinct boundaries:

| Layer | Example | What It Must Protect |
|---|---|---|
| **Storage model** | SQL V1 rows, JSON V1 documents, Avro V1 events | Physical schema, keys, historical records |
| **Wire/API model** | JSON requests/responses for older clients | Published communication contract |
| **Domain model** | Enrollment, Progress, completion rules | Business semantics, invariants |
| **Canonical processing model** | Typed `CurrentEnrollment` V2 | Uniform types/units/presence |
| **Physical compute layout** | AoS, SoA, ECS chunks, Arrow buffers | Row mapping, locality, ownership |
| **Derived projection** | Dashboard summaries, search indexes | Freshness, rebuildability, source of truth |

A change may touch **only one layer**. Moving from `List<Enrollment>` to primitive arrays inside a worker does not necessarily require changing external JSON APIs.

### 2.1. Place Converters at Boundaries

~~~text
        Storage V1 ----- decoder V1 ----+
                                        |
        Storage V2 ----- decoder V2 ----+--> Canonical V2
                                        |       |
        API V1 ---------- adapter ------+       v
                                           Pure domain kernels
                                                 |
                                +----------------+---------------+
                                |                                |
                                v                                v
                           encoder V1                       encoder V2
                           when needed                     per contract
~~~

The processing core **needs no knowledge of every on-disk variant**. Adapters translate data into and out of a strongly typed contract.

### 2.2. Adapters, Converters, Mappers, and Anti-Corruption Layers

- **Mapper:** usually maps fields from one structure to another, though validation may still be needed.
- **Converter:** translates types, units, and semantics, such as percent strings to basis points.
- **Adapter:** provides the interface expected by a client or module, potentially calling converters.
- **Anti-corruption layer:** isolates a legacy system's language/model so old assumptions do not bleed into new logic.

These are overlapping design roles, not four mandatory separate classes.

### 2.3. Avoid Uncontrolled Converter Chains

Avoid architectures like:

~~~text
V1 -> V2 -> V3 -> V4 -> V5 -> V6
~~~

when each step applies different rounding or defaults. A V1 record passes through many transformations, making bugs hard to explain.

Usually prefer:

~~~text
V1 ----decoder V1---+
V2 ----decoder V2---+--> Canonical Current
V3 ----decoder V3---+
~~~

with dedicated encoders for versions still supported.

**Trade-off:** each legacy version requires an adapter and tests. Never retain every version forever; maintain an explicit support and decommissioning policy.

## 3. Converters Must Have Explicit Contracts

A converter contract should answer at minimum:

1. Which source schema/version converts into which target model?
2. Which fields are required, which are nullable, and which values are valid?
3. What are the **units**—percentages, basis points, seconds, or milliseconds?
4. How are IDs and tenant boundaries preserved?
5. Is reverse conversion supported? When is reverse conversion impossible?
6. Are values rounded, truncated, case-normalized, or timestamp-normalized?
7. On invalid data, do we **fail**, **quarantine**, or apply a business-approved default?
8. Does decode/encode have **side effects** or depend on current wall-clock time?
9. What are the memory lifetime and ownership of outputs?
10. Who owns converter edits and which consumers are impacted?

### 3.1. Meaningful Functions Beat Generic Helpers

~~~text
decodeLegacyEnrollment(v1) -> Result<CurrentEnrollment, ConversionError>
encodeLegacyEnrollment(current) -> Result<LegacyEnrollment, ConversionError>
decodeCurrentStorage(v2) -> Result<CurrentEnrollment, ConversionError>
~~~

`Result` here illustrates returning either a value or structured error without mandating a specific library. In Java, typed exceptions, sealed results, or another API work as long as the contract is explicit.

### 3.2. Lossless Conversions

For a valid V1 record whose semantics can re-encode to V1, we expect:

\[
E_{V1}(D_{V1}(x))\equiv x
\]

where:

- **D** is the decoder from V1 to canonical.
- **E** is the encoder from canonical to V1.
- **\(\equiv\)** means **contractual equivalence**, not necessarily byte-for-byte equality.

If the decoder trims extra whitespace, normalizes timestamps to UTC, or standardizes field names, raw bytes may differ while business values remain equivalent. Specify whether **byte-level round-trip** or **semantic round-trip** applies.

### 3.3. One-Way or Subset-Only Conversions

V1 supports integer percentages; V2 supports basis points.

~~~text
V1 "75"    -> V2 7,500 bps    -> V1 "75"      valid
V2 7,545   -> V1 ?             cannot represent exactly
~~~

A V2 → V1 encoder must either:

- **Reject** values that cannot be represented exactly, or
- Apply an explicit, **business-approved rounding policy** and label the conversion lossy.

Never silently compute integer **`7545 / 100 = 75`** and claim it is lossless.

### 3.4. Keep Converters Pure Whenever Possible

A pure converter has the form:

~~~text
same input + same versioned rules -> same output/error
~~~

It does not hit the network, read the current clock, or write to a database. This enables:

- Fixture-based unit testing.
- Controlled backfill replays.
- Comparisons across converter versions.
- Isolating conversion CPU/GC from I/O.

If lookup against an external mapping table is needed, pass that table as a **versioned dependency** rather than secretly querying "latest state."

## 4. Modeling Missing, Null, Default, and Sentinel Values

This is where many migrations corrupt data silently without throwing an exception.

### 4.1. Distinct States

Suppose V1 `progressPercent` can be in any of these states:

~~~text
missing field
field = null
field = ""
field = "0"
field = "75"
field = "abc"
~~~

Never collapse all of them into **`0`**.

| Input | Possible Meaning | Contracted Action |
|---|---|---|
| Field absent | Older schema or missing data | Define version and migration rule |
| `null` | Unassessed / unknown | Preserve presence/absence |
| Empty string | Blank, likely invalid | Reject or apply explicit rule |
| `"0"` | Known 0% progress | Keep `0` as a valid value |
| `"75"` | 75% | Convert to 7,500 bps |
| `"abc"` | Not a valid number | Report contextual error |

### 4.2. Defaults Differ from Real Values

If a new `status` field did not exist in V1, you can:

- Assign **`UNKNOWN`** for old records to reflect missing knowledge.
- Derive a value from legacy fields when justified by rules.
- Backfill from a trusted source.
- Reject conversion if `status` is mandatory and cannot be inferred.

Never blindly assign **`COMPLETED`** or **`ACTIVE`** merely because the system wants a non-null enum.

### 4.3. Nulls in SoA

When canonical values move to SoA:

~~~text
progressBasisPoints[] [0, 7500, 0, 10000, ...]
valid[]               [T, T,    F, T,     ...]
~~~

Index `0` has real progress `0`, while index `2` has no value. Arrays must share identical logical length and row alignment. A **validity bitmap** preserves missingness without per-element boxing.

### 4.4. Avoid Arbitrary Sentinels

Using **`-1`** for "missing" works only when the valid domain is `0..10000` and every consumer obeys the sentinel across the entire pipeline. If the domain later expands or an operation skips checking, sentinels leak into sums.

Typed optionals or validity bitmaps usually separate semantics more cleanly; choose based on contract and measured performance.

## 5. Changing Types, Units, and Precision Issues

### 5.1. Integer Percent to Basis Points

For integer percentage `p` in `[0, 100]`:

\[
bps=p\times100.
\]

Examples:

~~~text
0%   ->     0 bps
75%  ->  7500 bps
100% -> 10000 bps
~~~

If V2 holds 7,545 bps, an exact inverse conversion to integer percent does not exist.

### 5.2. Using Floating Point Can Change Semantics

**float/double** suits many algorithms, yet addition, rounding, and comparison have precision limits. Converting fixed-scale integers to float and back does not preserve all values.

For money or fixed-scale units, define explicit scales and policies; never default to `float` everywhere just because SIMD favors floats.

### 5.3. Time: Instants, Local Times, and Timezones

An **epoch milliseconds** timestamp counts milliseconds since the Unix epoch without carrying a display timezone. Java's **`Instant`** represents an absolute point on the timeline.

If a legacy system stored **`"2026-11-01 01:30:00"`** in local time without a timezone/offset, Daylight Saving Time transitions in some zones make that timestamp ambiguous or non-existent.

Never blindly assume local time is UTC. You need:

- The **`ZoneId`/offset** and legacy data rules.
- Published policies for DST gaps/overlaps.
- Handling for records that cannot decode uniquely.

### 5.4. Time Precision Can Be Lost

V1 stores milliseconds; V2 uses **`Instant`** with nanosecond precision. A V2 instant whose nanoseconds are not divisible by 1,000,000 loses sub-millisecond precision when encoded to epoch milliseconds.

When precision must be preserved, the encoder must reject or follow an approved rounding policy. This is the exact same class of problem as basis points.

### 5.5. IDs and Numeric Types

A string **`studentId`** may contain leading zeros:

~~~text
"00042" != "42"
~~~

If an ID is an opaque identifier, parsing it to an integer and formatting back alters identity. Change types only when the ID contract truly allows it.

Key domains like **`tenantId`, `studentId`, `courseId`** must remain distinct; never key converters by `studentId` alone if IDs are not globally unique.

## 6. One-Way vs. Bidirectional Converters and Compatibility Conditions

### 6.1. Decode-Only

In a migration that only reads V1 and writes V2 going forward, you may need only:

~~~text
V1 -> Current
V2 -> Current
Current -> V2
~~~

**Current → V1** is unnecessary if zero V1 consumers remain and rollback does not require writing V1 back.

### 6.2. V1 Encoding Needed While Legacy Writers/Consumers Remain

When the system must serve responses to legacy clients, V2 → V1 encoding becomes part of the active contract.

However, this can **constrain V2 features**. You cannot enable fractional progress if a V1 client demands integer percentages without accepting rounding.

### 6.3. Compatibility Matrix

| Producer | Consumer | Hypothetical Status | Condition |
|---|---|---|---|
| V1 writer | V1 reader | Supported | Legacy contract |
| V1 writer | V2 reader | Supported via V1 decoder | Valid legacy fields |
| V2 writer | V2 reader | Supported | New schema |
| V2 writer | V1 reader | Conditional | New values representable in V1 |
| V3 writer | V1 reader | Undecided | Must audit field map and lossiness |

This matrix is **solely a design example**, representing no deployed system. Every cell must be verified against running builds.

### 6.4. Do Not Confuse API Compatibility with Storage Compatibility

Adding a column to SQL may not break old readers selecting explicit columns. Yet a strict legacy JSON client may reject unknown fields, or a positional event consumer may misdecode fields.

Compatibility must be tested across **actual wire/storage/reader/writer paths**, not Java classes alone.

## 7. Data Ownership and Immutability After Conversion

### 7.1. Never Return a New Object Still Aliasing Mutable Data

Suppose `LegacyEnrollment` holds a mutable **`List<String> tags`**:

~~~java
new CurrentEnrollment(..., legacy.tags());
~~~

If the converter copies only the reference, new code can see the list mutated unexpectedly by old writers. That is not an independent snapshot.

Options:

- **Copy** mutable collections into immutable or privately owned structures.
- Use read-only views only if backing data is guaranteed unchanged for the entire lifetime.
- Transfer ownership explicitly if the source relinquishes write access.

### 7.2. Shallow Copy Differs from Deep Copy

**`List.copyOf`** creates a list unmodifiable through its own API, yet **does not deep-copy mutable elements** inside.

If elements are mutable, verify whether anything else can mutate them. Never label structures "immutable" just because the outer container lacks an `add` method.

### 7.3. Snapshots and Revisions

When converting large datasets to a new layout:

~~~text
Legacy state revision R
         |
         v
Build Current projection R' in separate buffers
         |
         v
Validate row count, checksum, IDs, invariants
         |
         v
Publish revision R'
         |
         v
Readers consume the completed revision
~~~

Never publish a half-converted projection. In SoA, **`ID[i]`, `progress[i]`, `timestamp[i]` must belong to the same row**.

### 7.4. Concurrent Readers and Reclamation

Swapping a reference to a new snapshot is only part of the problem. The system must still ensure:

- Old readers can finish on the old revision.
- Old buffers are not recycled prematurely.
- Publication/visibility obeys the language memory model.
- Zero data races between builder and readers.

Strategies include immutable snapshots, epoch-based reclamation, reference counting, or explicit locks/ownership. Pick and test one clear protocol suited to the system.

## 8. Java 17 Example: Bidirectional Semantically Checked Converter

We build a standalone Java 17 converter demonstrating **explicit boundaries and rejection of unrepresentable data**.

Contract assumptions for this example:

- IDs are non-blank opaque strings preserving leading zeros.
- V1 stores integer percentages as **canonical strings**: `"0"`, `"1"`, ... `"100"`, or **`null`** if missing.
- V1 stores timestamps as `long` **epoch milliseconds**.
- V2 stores **basis points** `0..10000` in `OptionalInt` and timestamps as `Instant`.
- **`note = null`** differs from **`note = ""`**, and both are preserved.
- V2 represents finer progress than V1; encoding back to V1 **accepts only the exactly representable subset**.

### 8.1. Complete Source Code

Save as **`EnrollmentConverters.java`**:

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.OptionalInt;

public final class EnrollmentConverters {
    private EnrollmentConverters() {}

    // Legacy storage / wire shape. Null progressPercent means "unknown".
    public record LegacyEnrollment(
        String tenantId,
        String studentId,
        String courseId,
        String progressPercent,
        long updatedEpochMillis,
        String note
    ) {}

    public record EnrollmentKey(
        String tenantId,
        String studentId,
        String courseId
    ) {
        public EnrollmentKey {
            requireId(tenantId, "tenantId");
            requireId(studentId, "studentId");
            requireId(courseId, "courseId");
        }
    }

    // New canonical value: progress measured in basis points.
    public record CurrentEnrollment(
        EnrollmentKey id,
        OptionalInt progressBasisPoints,
        Instant updatedAt,
        String note
    ) {
        public CurrentEnrollment {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(progressBasisPoints, "progressBasisPoints");
            Objects.requireNonNull(updatedAt, "updatedAt");

            if (progressBasisPoints.isPresent()) {
                int bps = progressBasisPoints.getAsInt();
                if (bps < 0 || bps > 10_000) {
                    throw new IllegalArgumentException(
                        "progressBasisPoints must be in [0, 10000]"
                    );
                }
            }
        }
    }

    private static void requireId(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is blank");
        }
    }

    private static OptionalInt decodeLegacyPercent(String raw) {
        if (raw == null) {
            return OptionalInt.empty();
        }

        // Accept only canonical V1 decimal format.
        // Strings like "00", " 75", "+1", or "" are invalid.
        if (!raw.matches("0|[1-9][0-9]?|100")) {
            throw new IllegalArgumentException(
                "Invalid V1 progressPercent format"
            );
        }

        int wholePercent = Integer.parseInt(raw);
        return OptionalInt.of(wholePercent * 100);
    }

    public static CurrentEnrollment fromLegacy(LegacyEnrollment source) {
        Objects.requireNonNull(source, "source");

        EnrollmentKey id = new EnrollmentKey(
            source.tenantId(),
            source.studentId(),
            source.courseId()
        );

        OptionalInt bps = decodeLegacyPercent(source.progressPercent());
        Instant time = Instant.ofEpochMilli(source.updatedEpochMillis());

        return new CurrentEnrollment(id, bps, time, source.note());
    }

    public static LegacyEnrollment toLegacy(CurrentEnrollment source) {
        Objects.requireNonNull(source, "source");

        // V1 stores millisecond resolution only; reject sub-millisecond loss.
        if (source.updatedAt().getNano() % 1_000_000 != 0) {
            throw new IllegalArgumentException(
                "V2 timestamp cannot be represented exactly in V1 millis"
            );
        }

        String rawPercent = null;
        if (source.progressBasisPoints().isPresent()) {
            int bps = source.progressBasisPoints().getAsInt();
            if (bps % 100 != 0) {
                throw new IllegalArgumentException(
                    "V2 basis points cannot be represented exactly in V1"
                );
            }
            rawPercent = Integer.toString(bps / 100);
        }

        final long millis;
        try {
            millis = source.updatedAt().toEpochMilli();
        } catch (ArithmeticException overflow) {
            throw new IllegalArgumentException(
                "V2 timestamp overflows V1 epoch millis",
                overflow
            );
        }

        return new LegacyEnrollment(
            source.id().tenantId(),
            source.id().studentId(),
            source.id().courseId(),
            rawPercent,
            millis,
            source.note()
        );
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectConversionFailure(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Should have rejected data");
        } catch (IllegalArgumentException expected) {
            // Data error caught rather than silently rounded.
        }
    }

    public static void main(String[] args) {
        LegacyEnrollment original = new LegacyEnrollment(
            "T-01", "S-019", "C-088", "75",
            1_765_354_500_000L, null
        );

        CurrentEnrollment current = fromLegacy(original);
        check(
            current.progressBasisPoints().orElseThrow() == 7_500,
            "75% must equal 7500 basis points"
        );
        check(
            original.equals(toLegacy(current)),
            "V1 -> V2 -> V1 must round-trip when representable"
        );

        LegacyEnrollment zero = new LegacyEnrollment(
            "T-01", "S-019", "C-099", "0",
            1_765_354_500_000L, ""
        );
        check(
            fromLegacy(zero).progressBasisPoints().orElseThrow() == 0,
            "Actual 0 is not missing"
        );
        check(
            zero.equals(toLegacy(fromLegacy(zero))),
            "Must preserve empty string note distinct from null"
        );

        LegacyEnrollment missing = new LegacyEnrollment(
            "T-01", "S-020", "C-088", null,
            1_765_354_500_000L, null
        );
        check(
            fromLegacy(missing).progressBasisPoints().isEmpty(),
            "Null must stay absent"
        );
        check(
            missing.equals(toLegacy(fromLegacy(missing))),
            "Missing progress must round-trip"
        );

        expectConversionFailure(() -> fromLegacy(
            new LegacyEnrollment(
                "T-01", "S-019", "C-088", "075",
                1_765_354_500_000L, null
            )
        ));

        CurrentEnrollment fractional = new CurrentEnrollment(
            current.id(), OptionalInt.of(7_545),
            current.updatedAt(), null
        );
        expectConversionFailure(() -> toLegacy(fractional));

        CurrentEnrollment preciseTime = new CurrentEnrollment(
            current.id(), OptionalInt.of(7_500),
            current.updatedAt().plusNanos(1), null
        );
        expectConversionFailure(() -> toLegacy(preciseTime));

        System.out.println("Conversion contracts verified");
    }
}
~~~

On JDK 17, you can practice with:

~~~text
javac EnrollmentConverters.java
java EnrollmentConverters
~~~

Expected logical output when all checks pass:

~~~text
Conversion contracts verified
~~~

This is an **example of correctness and error boundaries**, not a performance benchmark. Never judge a converter's speed for millions of rows from a single `main` run.

### 8.2. Why Choose `OptionalInt`?

**`OptionalInt.empty()`** represents unrecorded progress; **`OptionalInt.of(0)`** represents 0% progress. Preserve this distinction when:

- Decoding V1 data.
- Computing aggregations.
- Encoding V1 or V2.
- Loading into SoA with a validity bitmap.

A new API may use an explicit presence field instead of `OptionalInt` if required by serialization; **semantics** matter more than the specific Java type name.

### 8.3. Why Reject `"075"`?

The regex enforces **canonical V1 format** so round-tripping reconstructs exact strings. If historical data actually permitted `"075"`, proper policies might be:

- Expanding the parser based on verified data.
- Normalizing to `"75"` and specifying **semantic equality** rather than byte equality.
- Retaining the raw value in an envelope for byte-level auditing.

Never silently change rules just because an unexpected test fails. Verify **the historical contract** first.

### 8.4. Why Keep `note` Nullable?

The example preserves `null` and empty strings for `note` to prevent round-trip loss. Another canonical model could use:

~~~text
NotePresence =
  Absent | Present(String)
~~~

for even sharper clarity. With JSON, you may also need to distinguish **omitted field**, **explicit `null`**, and **empty string**. This simple Java class cannot preserve "field missing" separately once the decode layer collapses it to `null`; production systems must evaluate that boundary.

### 8.5. Do Not Mix Repair Logic Into Core Converters

The example intentionally **does not** repair `"075"`, `"101"`, or bad timestamps. Real systems can route bad records to a separate data-quality pipeline:

~~~text
raw input
   |
   +--> Strict converter -> canonical value
   |
   +--> Data-quality rejection -> quarantine + reason
                                  |
                                  v
                              repair workflow
~~~

Repair rules must be approved, versioned, and audited. If converters silently guess, replaying identical data under a new version alters results mysteriously.

### 8.6. Compute Cost and Testability

The converter above uses regex and `OptionalInt` to demonstrate the contract clearly. On a hot path of tens of millions of rows, regex may not be the fastest parser.

Proper sequence:

1. Verify inputs with a comprehensive test suite.
2. Profile parse/allocation costs on a realistic workload.
3. If parsing is a real hotspot, replace it with a hand-written integer parser enforcing equivalent validation.
4. Re-run the exact same fixtures and property tests.
5. Re-measure end-to-end and keep changes only when beneficial.

Never drop validation or loosen error policies for a few nanoseconds in a microbenchmark.

## 9. Conversion Errors Must Be Categorized

Production converters should classify errors instead of returning `null` or catching everything and skipping rows.

| Error Category | Example | Typical Action to Consider |
|---|---|---|
| **Schema/version mismatch** | V3 field when reader knows only V1 | Fail with context, block rollout, or use matching decoder |
| **Missing required field** | Missing `tenantId` | Reject/quarantine; never fabricate IDs |
| **Invalid value** | Progress `"abc"` | Reject, report error category and source |
| **Out-of-range** | 150% or bps > 10000 | Reject; never silently clamp |
| **Lossy downgrade** | 75.45% to integer V1 | Reject or apply explicit rounding policy |
| **Time ambiguity** | Local timestamp missing offset | Require zone/rule, potentially quarantine |
| **Overflow** | `Instant` overflows `long` epoch millis | Reject with error code |
| **Unknown enum** | New V3 status absent in V1 | Map to `UNKNOWN` if allowed, never `ACTIVE` |
| **Foreign-key mismatch** | `courseId` belongs to another tenant | Enforce at relational/auth boundaries |
| **Unexpected null** | `null` in a required field | Reject or apply approved default |

### 9.1. Structured Errors

A structured error can include:

~~~text
ConversionError:
  sourceSchemaVersion
  targetSchemaVersion
  fieldPath
  errorCode
  sourceRecordId
  retryability
  policyRevision
~~~

Log **enough IDs to reconcile** without logging raw sensitive payloads. Avoid logging full emails, tokens, notes, or PII unnecessarily.

### 9.2. Distinguish Retryable Errors

**V1 data `"abc"`** will never become valid by retrying the same converter: infinite retries are useless.

**Mapping-lookup failures or DB timeouts** may succeed on retry. When converters are pure, I/O errors live in an external adapter/enrichment layer instead of inside decoding.

### 9.3. Fail-Fast, Skip, Quarantine, and Partial Success

No single policy fits every job:

- **Fail-fast:** abort on bad data; fits transactional/critical integrity.
- **Quarantine:** store bad records with error codes for repair and replay.
- **Audited skip:** only when business rules tolerate skipped rows with reconciliation counts.
- **Partial success:** only when output/transaction contracts explicitly represent committed subsets.

Catching exceptions and continuing without counters or audit logs makes jobs report success despite missing data.

### 9.4. Bound Error Counts and Storage Cost

A file with millions of bad rows must never accumulate millions of exception objects in RAM. Stream errors to bounded quarantine storage and enforce a **circuit-breaker threshold** against mass data corruption.

## 10. Choosing Conversion Paths When Multiple Versions Coexist

A system may simultaneously run:

~~~text
Current API V2
Legacy API V1
Storage rows V1/V2
Event stream V1/V2
Projection SoA R
~~~

Maintain a **data-flow map** showing which converter runs where:

| Source | Decoder | Canonical | Encoder / Sink |
|---|---|---|---|
| SQL V1 | `decodeStorageV1` | `CurrentEnrollment` | Analytical projection |
| SQL V2 | `decodeStorageV2` | `CurrentEnrollment` | Current API V2 |
| API V1 request | `decodeApiV1` | Domain command | Canonical storage writer |
| Internal event V1 | `decodeEventV1` | `CurrentEvent` | Index updater |
| Domain result | No decode needed | Current response | `encodeApiV1` if old client |

**Never force distinct domain concepts into one `CurrentEnrollment` class.** An enrollment snapshot, a progress-update command, and a completion event often need distinct types.

### 10.1. Canonical Models Need Not Be ORM Entities

Canonical values can be immutable records or primitive fields sufficient for business logic. They need not participate in dirty checking, lazy loading, or persistence-context lifecycles.

This is especially helpful for batch processing and SoA/ECS layouts.

### 10.2. Schema Versions Must Come from Contracts

Never guess versions from a `null` field, property count, or directory name containing `"v2"` unless explicitly contracted.

Valid version sources include:

- Envelope `schemaVersion` field.
- Kafka/event headers or schema-registry IDs.
- Contracted API route or header versions.
- Table/partition metadata.
- Managed migration history metadata.

If legacy data lacks explicit versions, establish **verified classification rules** and fixtures rather than trusting unverified heuristics.

### 10.3. Renaming a Field Does Not Mean Semantics Match

Example:

~~~text
V1 completionRatio = 0.75
V2 progressPercent = 75
~~~

Same concept, different units. Conversely, two fields both named **`status`** in V1 and V2 may carry different semantics.

Converters must map **semantics**, not merely field names.

### 10.4. Keep V1 Logic Out of the Core

A code smell:

~~~java
if (legacyVersion) {
    // handle String progress inside every kernel
} else {
    // handle progress basis points
}
~~~

Repeating this across modules forces the core to carry the entire schema history. Isolating version differences in decoders/encoders lets the core run on one stable contract while adapters retire cleanly once old consumers exit.

### 10.5. Preserve Rules for Interpreting Historical Data

A record written under V1 should be interpreted using **corresponding V1 rules**, even if V3 code defines a different default today.

If a policy intentionally reinterprets historical data, record a **policy revision** and run an audited backfill/reprocessing job rather than silently altering history upon deployment.

## 11. The Expand–Migrate–Contract Strategy

Safe migrations typically split into phases so **old and new versions coexist safely for a window**.

~~~text
EXPAND
  New readers understand V1 + V2
  Storage/APIs add V2 paths without breaking V1
       |
       v
MIGRATE
  Backfill, shadow compare, canary
  Gradually shift traffic and writers
       |
       v
CONTRACT
  Verify zero V1 dependencies remain
  Remove V1 converters, fields, and write paths
~~~

Phase names do not replace concrete tests; they structure the rollout.

### 11.1. Expand: Upgrade Readers First

V2 readers can handle both:

~~~text
Storage V1 -> decodeV1 -> Current
Storage V2 -> decodeV2 -> Current
~~~

Deploy compatible readers before writing V2 records widely. During this phase, V1 can remain the source of truth.

**Never enable new writers while old readers exist that cannot parse new data**, unless data paths are isolated or dual-write maintains compatibility per your matrix.

### 11.2. Migrate: Shift Data and Traffic Under Control

Typical activities:

- Backfill historical V1 data into V2.
- Run V1/V2 converters in shadow read-compare mode.
- Enable the new read path for a canary tenant/cohort.
- Monitor conversion errors, mismatches, and latency.
- Switch writers by cohort after verifying backward/forward compatibility.

This need not be a single global transaction. Across multiple services, track migration state per service and version.

### 11.3. Contract: Remove Old Paths Based on Evidence

Delete V1 adapters or columns only when:

1. Zero supported binaries/apps/clients need V1.
2. Zero source records within the retention window need the V1 decoder.
3. Backfill and reconciliation meet criteria.
4. Rollback runbooks are updated, noting V1 rollback may no longer be viable.
5. Telemetry confirms V1 paths receive zero calls across a meaningful window.
6. API, event, storage, and operational docs are updated accordingly.

**"No V1 traffic seen today" is insufficient** if monthly jobs or rare-event consumers still rely on V1.

## 12. Dual-Read and Shadow Comparison

### 12.1. Dual-Read Need Not Return Both Results

During validation, run:

~~~text
Request
   |
   +--> Primary read V1 --> normalize --> user response
   |
   +--> Shadow read V2  --> normalize --> compare + metrics
                                         (zero side effects)
~~~

The shadow path exists purely to **compare**, never altering the returned response. This reduces risk while verifying V2.

### 12.2. Define Business Equivalence

Never compare raw JSON byte-for-byte when:

- V1 and V2 use different field names.
- Map/JSON key order is insignificant.
- Timestamps normalize from offsets to `Instant`.
- V2 adds extended metadata.

Compare **canonical values**:

~~~text
same tenantId
same studentId
same courseId
same progress semantics
same timestamp instant
same note/presence rules
same business revision
~~~

If V2 introduces precision V1 cannot express, V1 and V2 cannot always match on new records. Define a **conditional equivalence relation** or separate a "V1-representable" cohort.

### 12.3. Avoid False Mismatches from Skewed Read Times

If two reads execute at different times with a progress update in between, a mismatch reflects newer data rather than a converter bug.

Ways to reduce skew:

- Compare at identical **source revision / event sequence**.
- Read from one consistent snapshot where supported by the DB.
- Carry record versions through both paths.
- Classify **version skew** separately from **conversion** mismatches.

Never tweak converters based on mismatch rates without filtering out version skew first.

### 12.4. Keep Shadow Paths Free of Side Effects

If both old and new commands record payments, send emails, or update progress during shadow comparison, business effects happen twice.

Run only **pure conversion / read-only computation** on shadow paths. For side-effecting workflows, use isolated sandboxes, dry-runs, or intent reconciliation.

### 12.5. Sample Shadow Workloads

Dual-reading 100% of traffic can overload databases. Options:

- A small percentage of requests.
- Specific tenant cohorts.
- Edge cases or representative historical datasets.
- Off-peak windows, provided comparison value remains intact.

Report sampling rate and selection criteria alongside mismatch counts so biased samples are not misinterpreted as system-wide error rates.

## 13. Dual-Write: The Complexity of Two Write Targets

**Dual-write** means maintaining both old and new representations from one logical command/event during transition:

~~~text
Validated domain command
           |
           +----> V1 representation
           |
           +----> V2 representation
~~~

The primary hazard is **one write succeeding while the other fails**.

### 13.1. Single Transaction in the Same Database

When both representations live in the same transactional database:

~~~text
BEGIN
  UPDATE/INSERT V1
  UPDATE/INSERT V2
  write revision/outbox if needed
COMMIT
~~~

One transaction commits or rolls back both together. Still:

- Adds write amplification and lock contention.
- Does not synchronize external systems.
- Breaks down when V2 values cannot fit in V1.
- Must enforce shared business versions and optimistic concurrency.

### 13.2. Two Databases or a Queue in Between

Writing to a database and a search index or event broker generally **cannot share a single local transaction**.

A common pattern:

~~~text
Domain command
      |
      v
Source-of-truth DB transaction
  +-- canonical state
  +-- durable outbox event
              |
              v
      Publisher / CDC
              |
              v
       Derived V1/V2 projections
~~~

An outbox prevents "DB committed without emitting event" when implemented carefully, yet does not eliminate retries/duplicates or guarantee unconditional end-to-end exactly-once delivery.

### 13.3. One Source of Truth

Clarify per phase:

~~~text
Authoritative: V1 (early phase)
Derived:       V2

Authoritative: Canonical V2 (post-cutover)
Derived:       V1 compatibility projection if needed
~~~

Never allow two independent writers to mutate the same field under "last write wins" when strict ordering/versioning is required unless an explicit conflict-resolution policy is tested.

### 13.4. Projection Idempotency

If the same event arrives twice:

~~~text
Event: enrollment S-01 reached 75%
~~~

derived stores should use record versions or event IDs for **idempotent upserts**, never adding 75 points twice. For delta events, enforce **semantic once-only application**, not merely retrying an API call blindly.

### 13.5. Write Ordering

Suppose V2 event revision 12 arrives before revision 11. Blindly overwriting by arrival order regresses state.

Enforce:

- Monotonically increasing versions per business key.
- Consumers discard/defer stale events or process in order.
- Partition routing preserving order where needed.
- Replays/backfills never overwrite newer snapshots.

**Idempotency handles duplicates; it does not automatically solve out-of-order delivery.**

### 13.6. Dual-Write Exposes Downgrade Limits

If V2 accepts 75.45% while V1 supports only integer percentages:

- **Lossless dual-write is impossible** for that record.
- You can **feature-gate the new precision** until V1 consumers retire.
- Or publish a V1 compatibility contract explicitly permitting approved rounding so V1 consumers expect approximations.

Never ship new precision while letting converters silently round on the write path.

## 14. Backfill: Repeatable Migration of Historical Data

**Backfilling** converts pre-existing data from an old schema/layout to a new one.

### 14.1. A Backfill Pipeline

~~~text
Legacy storage V1
        |
        v
Read bounded page/chunk
        |
        v
Decode + validate
        |
        v
Write V2 with source ID/version
        |
        v
Reconcile committed output
        |
        v
Persist durable checkpoint
        |
        +----> Next page
~~~

A chunk may span hundreds or thousands of rows depending on payload sizes and source/sink capacity; no single batch size is optimal everywhere.

### 14.2. Keysets and Stable Keys

Illustrative keyset SQL query:

~~~sql
SELECT enrollment_id, tenant_id, student_id,
       course_id, progress_percent, updated_at
FROM legacy_enrollments
WHERE enrollment_id > :last_committed_id
ORDER BY enrollment_id ASC
LIMIT :page_size;
~~~

If `enrollment_id` is a stable, properly indexed key, keyset pagination avoids large-`OFFSET` degradation. Still:

- If multiple tenants share `enrollment_id`, use the full composite key.
- Concurrent edits/deletes during scanning mean pages do not form one consistent snapshot automatically.
- Late inserts below the checkpoint can be missed.
- Source revisions changing between backfill and live updates require reconciliation.

### 14.3. Checkpoints Must Follow Commits

For a page covering IDs 1001–2000:

~~~text
Decode success
Write V2 success
Sink commit durable
Checkpoint = 2000
~~~

If `checkpoint = 2000` persists **before** sink commit, a crash skips rows 1001–2000 on resume.

If the sink commits before the checkpoint saves, retries replay the page—so the sink needs **idempotent upserts/dedup**.

### 14.4. Backfilling Alongside Live Writes

A common race:

~~~text
T1: backfill reads progress revision 7
T2: live writer persists progress revision 8 to V2
T3: backfill writes revision 7, overwriting revision 8
~~~

Prevent this by:

- Writing **source revisions**.
- Using conditional upserts that reject older revisions.
- Or backfilling from a snapshot and replaying CDC changes up to a watermark.
- Or using appropriate database snapshots/transactions.

Never rely solely on **`updatedAt`** unless timestamps are strictly monotonic and unique per key.

### 14.5. Invalid Records

Backfill encounters an unconvertible row:

~~~text
row_id = 12345
error_code = PROGRESS_INVALID
schema = V1
converter = revision 4
~~~

Never skip it silently and report "100% complete." Maintain:

- Rejected/quarantined counters.
- Record IDs for repair and replay.
- Abort thresholds if error rates spike abnormally.
- Counts of attempted, succeeded, unchanged, and failed rows.
- Clear criteria on whether read cutover is allowed while errors remain.

### 14.6. Reconciliation

Verification checks may include:

- Comparing sets of **composite IDs**.
- Comparing **counts per tenant/course**.
- Comparing progress values and presence via canonical decoding.
- Comparing timestamp instants and note/null semantics.
- Comparing checksums over canonical representations with deterministic sorting and serialization.
- Sampling boundary cases and historical records.

**Matching row counts do not prove matching data:** one missing row and one duplicate row yield the same total count. Checksums also require understanding hash collisions and canonicalization.

### 14.7. Never Hold All N Rows in RAM

Backfills should stream in bounded chunks with retries. Write outputs per page; never collect all V2 records in one giant `List` before committing.

For hot numeric data, converters can populate SoA chunks directly while enforcing row alignment, presence, and buffer ownership.

### 14.8. Deletes and Tombstones

Copying only currently existing rows can leave **deleted records alive in the new projection** if tombstones/delete events are missed.

Specify:

- Are deletes stored as tombstones or hard-deleted?
- In what order do replays deliver deletes?
- How do source and projection reconcile after retention purges?
- What legal/privacy deletion rules apply to personal data?

Never "fix" missing-row counts by resurrecting records that were legitimately deleted.

## 15. Feature Flags and Rollback Conditions

Rollouts may use flags scoped by tenant, endpoint, or cohort:

~~~text
readMode = LEGACY | SHADOW | CURRENT
writeMode = LEGACY | DUAL | CURRENT
~~~

This model is illustrative. Not every flag combination is valid; enforce explicit state-transition policies.

### 15.1. Valid States

| Phase | Read | Write | Condition |
|---|---|---|---|
| Pre-migration | Legacy | Legacy | V1 is source of truth |
| Shadow | Legacy + compare V2 | Legacy or controlled dual | V2 used only for comparison |
| Canary read | Current for small cohort | Dual/compatible | V2 is complete for cohort |
| Current primary | Current | Current | Supported writers/readers ready |
| Legacy retired | Current | Current | V1 no longer needed for rollout/retention |

If `Current` is primary while some records exist only in V1, reads must apply contracted **fallback/version routing** instead of falsely returning "not found."

### 15.2. Test Rollbacks Before Cutover

Rolling back a V2 read canary to V1 is straightforward when V1 stayed fully updated with zero information loss.

However, if you have already:

- Persisted V2-only precision.
- Dropped V1 columns.
- Changed status semantics.
- Discarded raw historical fields.

then V1 rollback may **no longer be safe**. Document the "point of no return" and forward-fix/recovery procedures rather than promising "just toggle the flag."

### 15.3. Data Rollback Contract vs. Code Rollback

Rolling back binaries does not roll back schemas or persisted data. An older binary may fail to decode records written by the new binary.

Test the full matrix:

~~~text
Old binary reads old data?
Old binary reads new data?
New binary reads old data?
New binary reads new data?
~~~

Verify against real storage, events, and APIs—not only converter unit tests.

### 15.4. Keep Flags Out of Inner Loops

If a hot loop checks flags or calls converters per element:

~~~text
for each row:
  if V1: convert
  else: readCurrent
  compute
~~~

and versions are uniform per batch, instead do:

~~~text
Decode batch by version
      |
      v
Uniform canonical batch
      |
      v
Pure hot kernel
~~~

Removing branching and mixed representations from the kernel improves clarity and potentially locality. If batches actually mix versions, decoders must still classify each record accurately rather than assuming one version for the whole batch for speed.

### 15.5. Gated Cutover Workflow

~~~text
State A: legacy read/write
   |
   | V1/V2 decoders ready + tests pass
   v
State B: shadow read, compare
   |
   | mismatches below agreed threshold
   v
State C: canary current read
   |
   | latency/errors/freshness acceptable
   v
State D: expanded current read
   |
   | all supported producers compatible
   v
State E: current write primary
   |
   | historical data reconciled + retention met
   v
State F: retire legacy path
~~~

Every arrow requires **evidence and rollback conditions**, never just elapsed calendar days.

## 16. Decommission Old Converters by Design

V1 converters should not linger forever out of vague caution. Every retained converter adds:

- Code and tests to maintain.
- Error branches and security surface.
- Observability/metric overhead.
- Model and API complexity.
- Risk that new changes silently break legacy support.

### 16.1. Removal Checklist

1. Official contracts no longer support V1.
2. Telemetry confirms zero V1 requests/clients over a long enough window, including rare jobs.
3. Zero V1 events remain readable within retention/replay windows.
4. Storage is fully backfilled and reconciled.
5. No restores from V1-only backups are required without an alternate recovery path.
6. Runbooks and on-call docs are updated.
7. Rolling back to V1 binaries is no longer committed.
8. Legacy flags, metrics, and adapters are removed under reviewed plans.

### 16.2. Archiving Converters for Historical Data?

If legal/audit rules require reconstructing V1 records from multi-year-old backups:

- Keep the V1 decoder as a controlled, versioned artifact.
- Record schemas alongside policy revisions.
- Preserve golden fixtures and replay instructions.
- Isolate it completely from live hot paths.

**Removing from runtime does not mean destroying historical readability.** Distinguish client-support windows from archival data recovery.

### 16.3. Prevent V1 Resurrection

After ending V1 support:

- Remove V1 endpoints.
- Reject obsolete producer schema versions at boundaries.
- Enforce contracts via schema registry and CI checks.
- Alert on unexpected V1 records or events.

Never let an unmonitored legacy job silently re-inject V1 rows after backfill completes.

## 17. Converter Test Suites Must Outlive One Migration

Converters run across multiple releases, so **test contracts must outlast a single migration**. Checking only that `"75"` becomes `7,500` bps is insufficient.

### 17.1. Legacy Golden Fixtures

**Golden fixtures** are curated input/output pairs representing the historical contract:

~~~text
Fixture 1:
  V1 progressPercent = null
  Expected current = absent

Fixture 2:
  V1 progressPercent = "0"
  Expected current = present(0)

Fixture 3:
  V1 progressPercent = "75"
  Expected current = present(7500)

Fixture 4:
  V1 progressPercent = "100"
  Expected current = present(10000)

Fixture 5:
  V1 progressPercent = "101"
  Expected = conversion error
~~~

Ideally, fixtures come from **verified schemas/contracts** and audited historical data variants rather than converter authors' guesses.

### 17.2. Boundary Value Test Matrix

| Case | Input | Expected Output |
|---|---|---|
| Missing progress | `null` | `OptionalInt.empty` |
| Known zero progress | `"0"` | `OptionalInt.of(0)` |
| Known 100 progress | `"100"` | `OptionalInt.of(10000)` |
| Negative string | `"-1"` | Reject |
| Out of range | `"101"` | Reject |
| Empty string | `""` | Reject per example contract |
| Whitespace | `" 75 "` | Reject per example contract |
| Non-numeric | `"xyz"` | Reject |
| Blank ID | `studentId = ""` | Reject |
| Null note | `null` | Preserve `null` |
| Empty note | `""` | Preserve `""` |
| High V2 precision | `7545 bps` | Reject on V1 encode |
| Sub-ms V2 timestamp | Nanos not divisible by 1e6 | Reject on V1 encode |
| Pre-epoch timestamp | Negative epoch millis | Preserved within `long` range |

Never infer from a few passing fixtures that all production history is clean; inspect real historical distributions and anomalies.

### 17.3. Property-Based Testing

Instead of fixed examples alone, generate diverse valid V1 records:

~~~text
For each valid LegacyEnrollment x:
  y = decodeV1(x)
  z = encodeV1(y)
  require semanticallyEquivalent(x, z)
~~~

Under the strict canonical string format in the Java demo, full **`record` equality** holds when all fields round-trip exactly.

The reverse holds only **over the V1-representable subset**:

~~~text
For each CurrentEnrollment y that V1 can represent:
  x = encodeV1(y)
  z = decodeV1(x)
  require semanticallyEquivalent(y, z)
~~~

**Never** assert that property on `CurrentEnrollment` with `7545` bps and patch the test with silent rounding.

### 17.4. Metamorphic Tests

Properties requiring no precomputed exact outputs:

- Decoding twice with identical input/version/policy returns identical results.
- Changing **`note`** never alters progress or ID.
- Any valid V1 integer percentage in `0..100` converts to bps divisible by 100.
- Pure decoders emit zero network calls and never mutate inputs.
- Reordering an input list reorders outputs identically without altering per-ID values when conversions are independent.
- Re-running backfill at the same revision neither grows record counts nor double-counts.

Match properties to the contract. If a converter enriches from external data, fix the dependency revision during tests.

### 17.5. Differential Tests Between Old and New Converters

When optimizing a V1 parser:

~~~text
decodeV1_old(x) = result A
decodeV1_new(x) = result B
~~~

Across valid inputs, A and B must match semantically. On invalid inputs, compare **error codes** rather than fragile wording.

If policy intentionally changes, record which fixtures changed expectations and who approved them. Never silently alter golden fixtures just to turn CI green.

### 17.6. Consumer-Driven Contract Tests

A V1 API client may:

- Reject newly added fields.
- Require exact field names.
- Require specific timestamp units.
- Distinguish `null` from missing keys.
- Enforce integer percentage limits.

Test **serialized wire payloads**, not only `CurrentEnrollment` Java equality. In-JVM decoding can pass while JSON/API responses fail clients.

### 17.7. Migration Integration Tests

Exercise the full chain:

~~~text
V1 source -> converter -> V2 storage
  -> V2 reader -> current API
  -> optional V1 encoder -> V1 consumer
~~~

Verify:

- Transactions and revisions.
- Row counts and composite keys.
- Duplicates and retries.
- Nulls, unknown fields, out-of-range inputs.
- Deleted records.
- Backfills racing against live updates.
- Old and new reader binaries.

Unit tests cannot substitute for integration tests when bugs hide in serialization, DB constraints, or event ordering.

### 17.8. Concurrency Tests

Critical whenever converters output views or SoA:

- Old readers reading revision `R` while builder publishes `R+1`.
- Worker A finishing behind worker B.
- Backfill at revision 7 racing live writer at revision 8.
- Buffers returned to pools before consumers finish.
- One SoA column sorted independently.

Run these under controlled concurrency harnesses with invariants/assertions rather than waiting for races in production.

### 17.9. Fuzzing and Untrusted Inputs

For external JSON/CSV/events:

- Overlong strings/arrays.
- Negatives and overflows.
- Unusual Unicode and encodings.
- Deeply nested objects.
- `null` vs. omitted fields.
- Unknown versions.

Enforce byte and nesting depth limits to prevent memory exhaustion. Test input validation thoroughly, not just clean inputs.

## 18. When the Model Evolves Further from V2 to V3

V1 → V2 migration may still be running when a new requirement arrives:

~~~text
V3:
  progressBasisPoints
  status: NOT_STARTED | LEARNING | COMPLETED | PAUSED
  source: USER | IMPORT | SYSTEM
~~~

The question is not merely "add two fields," but **how V1/V2 records are interpreted when read as V3**.

### 18.1. V3 Adds Fields Missing in V1

If **`source`** did not exist in V1:

- Use **`UNKNOWN`** if semantics allow.
- Infer from verified source metadata.
- Keep optional and handle downstream.
- Backfill from trustworthy historical events.

Never default old records to **`USER`** merely for convenience.

### 18.2. Renames Do Not Automatically Preserve Meaning

~~~text
V1 studentId
V2 learnerId
~~~

If purely renamed with identical domain/identity, mapping is 1-to-1. If **`learnerId`** is a new identity issued by an identity service, maintain a versioned mapping table and unmapped-ID policy.

Never write:

~~~text
learnerId = studentId
~~~

when the two systems define distinct identities.

### 18.3. Splitting Fields

V1:

~~~text
fullName = "Nguyễn Minh An"
~~~

V2:

~~~text
familyName, givenName
~~~

No deterministic rule splits names accurately across all languages by spaces alone. This conversion can be **ambiguous**.

Ask:

- Should raw `fullName` be retained?
- Are reliable auxiliary fields available?
- Can `UNKNOWN` / `PENDING_REVIEW` represent uncertain splits?
- Is user confirmation required?

### 18.4. Merging Fields

V1 stores **`street, city, postalCode`**, while V2 stores only **`displayAddress`**. Merging into a display string and dropping structured fields is rarely cleanly reversible.

If rollback or structured addressing is needed, keep original columns or a reversible representation instead of treating formatted text as canonical data.

### 18.5. Unknown Enums

A V2 reader encounters an unknown V3 status **`PAUSED`**:

- Reject if the contract is a closed enum.
- Or preserve the unknown raw value if format and domain permit.
- Or map to `UNKNOWN` when consumers accept approved detail loss.

Never map `PAUSED` to `COMPLETED` or `ACTIVE` if it changes business meaning.

### 18.6. Event Schema Evolution

For event streams, manage **schema registries**, field tags/IDs, defaults, aliases, reader/writer versions, and retention.

For Protobuf, never reuse field numbers with changed meanings; for Avro, compatibility depends on reader/writer schemas, defaults, and aliases. Never judge compatibility solely by generated class field names.

### 18.7. Avoiding N×M Combinatorial Explosion

With `N` storage/wire versions and `M` consumers, pairwise converters explode quickly.

A canonical contract reduces coupling:

~~~text
V1 decoder --+
V2 decoder --+--> Canonical --> API V1 encoder
V3 decoder --+             --> API V2 encoder
                           --> Analytics projection
~~~

Still, canonical is not always best: pairs with special semantics or raw-byte requirements may merit direct adapters. Aim to **reduce coupling without hiding information**.

### 18.8. Converter Version Differs from Data Version

Reading a V1 record involves multiple versions:

~~~text
Source schema: V1
Decoder implementation: revision 7
Policy: migration-policy-2026-12
Target canonical: V3
~~~

These identifiers are distinct and critical for auditing backfills and replays. Never lump everything into one vague **`version`** field.

## 19. DOP: Converting Entities/AoS to Batched SoA Without Leaking Legacy

When computations scan many numeric records, canonical typed records can feed **Structure of Arrays (SoA)**.

### 19.1. Two Clean Boundaries

~~~text
V1/V2 storage -> converters -> CurrentEnrollment[]
                                      |
                                      v
                                Batch builder
                                      |
                                      v
               keys[] | bps[] | present[] | time[]
                                      |
                                      v
                         Pure statistics kernel
~~~

Never force the kernel to parse `String` `progressPercent` inside hot loops; legacy parsing and rules belong in converters.

### 19.2. A Contracted Batch Layout

~~~text
capacity = B
size = 0..B

keys[]        EnrollmentKey[B]
bps[]         int[B]
present[]     boolean[B]
epochSecond[] long[B]
nanos[]       int[B]
~~~

At every index `i` in `[0, size)`, all columns describe the exact same enrollment. Notice this omits **`note`** because the kernel needs only progress and time: this is an **intentional projection**, not a full representation capable of round-tripping back to `CurrentEnrollment`.

### 19.3. Java 17 Example Building an SoA Batch from Canonical Data

This standalone fragment can follow the records in section 8 (where `CurrentEnrollment` and `EnrollmentKey` are already in scope):

~~~java
public static final class ProgressBatch {
    private final EnrollmentKey[] keys;
    private final int[] bps;
    private final boolean[] present;
    private final long[] epochSeconds;
    private final int[] nanos;
    private int size;

    public ProgressBatch(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        keys = new EnrollmentKey[capacity];
        bps = new int[capacity];
        present = new boolean[capacity];
        epochSeconds = new long[capacity];
        nanos = new int[capacity];
    }

    public void add(CurrentEnrollment value) {
        Objects.requireNonNull(value, "value");
        if (size == keys.length) {
            throw new IllegalStateException("Batch is full");
        }
        int i = size;
        keys[i] = value.id();
        present[i] = value.progressBasisPoints().isPresent();
        bps[i] = present[i]
            ? value.progressBasisPoints().getAsInt() : 0;
        epochSeconds[i] = value.updatedAt().getEpochSecond();
        nanos[i] = value.updatedAt().getNano();
        size++;
    }

    public long sumKnownProgress() {
        long total = 0L;
        for (int i = 0; i < size; i++) {
            if (present[i]) {
                total += bps[i];
            }
        }
        return total;
    }

    public int size() {
        return size;
    }
}
~~~

This snippet relies on **`Objects`** and the records defined in section 8. It illustrates alignment and validity, not a complete production batch API—which would also handle reset/close/leases, memory bounds, access control, and output serialization.

### 19.4. Index `i` Is Part of the Contract

Sorting **`bps[]`** independently without applying the exact same permutation to `keys[]`, `present[]`, and timestamps corrupts data even though every array keeps the same length.

Safer patterns:

- Sort an **index/permutation array** and index columns through it.
- Or swap all columns together for each row.
- Or partition/chunk by key at load time where appropriate.

### 19.5. Presence Bitmaps Affect Aggregations

Given `bps = [0, 7500, 0]` and `present = [true, true, false]`:

~~~text
Known count = 2
Sum bps     = 7500
Average     = 3750 bps = 37.5%
~~~

Dividing by total row count **`3`** instead of known count **`2`** silently treats missing data as `0`. That is a business defect, not an optimization.

### 19.6. Batch Reuse and Ownership

A synchronous pipeline can run:

~~~text
fill batch -> process synchronously -> publish result -> reset -> refill
~~~

When handing batches to asynchronous workers:

~~~text
reader owns buffer
  -> hand-off
worker owns lease
  -> finishes
buffer returned to pool
~~~

Readers must never reset or overwrite buffers while workers/sinks still hold references. **A read-only view over a mutating array is not an immutable snapshot.**

### 19.7. Avoid Cloning Everything Just to Claim "Immutability"

For huge `N`, cloning `N` records per snapshot can spike peak RAM. Use bounded chunks, versioned immutability, ownership transfers, or copy-on-write as appropriate.

Still, never drop copies required for concurrency/snapshot safety merely because profiling shows copying takes time.

### 19.8. ECS and Migration

In ECS, entities can migrate to new archetypes/chunks as component schemas evolve:

~~~text
Legacy components -> typed canonical components
   -> build new archetype chunks
   -> verify entity IDs and generations
   -> publish completed world revision
~~~

Preserve:

- Entity identities and generation/stale-handle checks.
- Component ownership rules.
- `entity → archetype/chunk/offset` mappings.
- Required execution phases/ordering.
- Versioning and rollback capability where required.

Never let two systems mutate old and new layouts concurrently without synchronization and expect converters to resolve the race.

### 19.9. SIMD Comes Only After Correct Conversion

Once `progress` basis points sit in `int[]`, arithmetic kernels may auto-vectorize more readily on suitable JVM/CPU configurations.

Still, SIMD does not guarantee:

- Optimized legacy parsing.
- Accurate validity-bitmap handling.
- Order-invariant results under reordering.
- Sufficient memory bandwidth across threads.
- Lower end-to-end runtime once layout conversion is counted.

Measure conversion and kernel separately, then measure **end-to-end** on real workloads.

## 20. Operating Converters: Telemetry, Alerts, and Reconciliation Rates

Converters living across releases must be **observable**, especially while V1 and V2 coexist.

### 20.1. Essential Metrics

| Metric | Question Answered |
|---|---|
| **`decode_attempts_total`** by source version | How many records/requests still use V1? |
| **`decode_errors_total`** by error code | Where are invalid inputs rising? |
| **`encode_downgrade_rejected_total`** | Which V2 values cannot encode as V1? |
| **`conversion_duration`** histogram | Is conversion becoming a hot path? |
| **`shadow_mismatch_total`** | How many results are non-equivalent? |
| **`version_skew_total`** | Are mismatches due to mixed revisions? |
| **`backfill_processed / failed`** | Historical backfill progress and data health |
| **`projection_lag`** | How far behind the source of truth is V2? |
| **`replay_duplicates / stale_version_rejects`** | Are retries or out-of-order events occurring? |
| **`fallback_reads_total`** | How often do current readers fall back to V1? |

### 20.2. Keep Label Cardinality Bounded

Never place **`studentId`**, **`enrollmentId`**, or raw payloads into time-series metric labels; unbounded cardinality exhausts RAM and storage.

Better labels:

~~~text
source_schema_version = V1 | V2 | V3
target_schema_version = CURRENT
error_code = INVALID_PERCENT | MISSING_ID | LOSSY_DOWNGRADE
route = api_read | backfill | event_consumer
~~~

To investigate individual IDs, use access-controlled, retention-bounded audit logs protecting sensitive data.

### 20.3. Alert on Actionable Signals

Useful alerts:

- Sharp spike in decode errors right after deploy.
- V2 downgrade rejections while V1 consumers remain active.
- Backfill stalled beyond expected schedule.
- Shadow mismatches above approved thresholds.
- Projection lag breaching freshness SLAs.
- V1 fallback reads rising while preparing to contract.

**Never invent universal numbers like 0.1% or 5 minutes.** Set thresholds from real risk, throughput, SLAs, and historical baselines.

### 20.4. Report Both Ratios and Absolute Counts

3 mismatches out of 10 shadow requests is 30%, yet the sample is tiny. 100 mismatches out of 1 million requests is a small percentage, yet still 100 broken records to inspect.

Always report **numerator, denominator, time window, and sampling method**, never an isolated percentage.

### 20.5. Observe Conversion Cost

When converters become hot paths, track:

- Rows/s and bytes/s.
- CPU time and allocated bytes/row.
- Parse/format counts.
- Peak memory and GC.
- Source read latency.
- End-to-end latency.

Never declare "regex converter is slow" just because its name appears in a flame graph; check self/inclusive time and actual wall-clock impact.

### 20.6. Telemetry for Decommissioning

To confirm when V1 can retire:

~~~text
V1 decoder call count
V1 API request count
V1 event consumer count
V1 backfill remaining
V1 data retention/backup requirements
~~~

Never rely on metrics from a single instance when rare jobs or uninstrumented services may still use V1.

## 21. Code Organization: Keep Converters from Becoming Cross-System Couplings

Converters need clear ownership without creating dependency cycles.

### 21.1. Sample Module Split

~~~text
domain-core/
  EnrollmentKey
  CurrentEnrollment
  BusinessRules

adapters-legacy-v1/
  LegacyEnrollmentV1
  LegacyV1Decoder
  LegacyV1Encoder
  LegacyV1Fixtures

adapters-storage-v2/
  StorageV2Row
  StorageV2Decoder
  StorageV2Encoder

compute-layout/
  ProgressBatch
  ProgressStatisticsKernel

application/
  ReadRouter
  MigrationCoordinator
  BackfillJob
  ShadowComparer
~~~

This is an **illustrative structure**, not a requirement to create these directories on disk for this exercise.

Preferred dependency direction:

~~~text
legacy-v1-adapter ----> domain-core <---- storage-v2-adapter
                               ^
                               |
                         compute-layout
                               ^
                               |
                          application
~~~

Languages and architectures vary, yet the goal is **preventing the domain core from importing legacy schema DTOs for daily computation**.

### 21.2. Never Hide Repositories Inside Converters

A helper like:

~~~text
convertV1ToCurrent(value)
  -> query database
  -> fetch latest timezone
  -> adjust progress
  -> emit event
~~~

is hard to replay, benchmark, and test. Separate them:

~~~text
read enrichment context at revision R
         |
         v
convert(value, context R)
         |
         v
persist/publish via application service
~~~

This keeps converters testable over immutable inputs/contexts and separates conversion errors from I/O errors.

### 21.3. Name by Source and Target Version

Names like **`Mapper`**, **`DataConverter`**, or **`convert()`** obscure direction when many versions exist.

Clearer names:

~~~text
LegacyEnrollmentV1Decoder
CurrentToLegacyV1Encoder
StorageV2ToCanonicalAdapter
ProgressBatchBuilder
~~~

Small projects need not create a class per method, yet API names should clarify purpose and conversion direction.

### 21.4. Prevent Dependency Cycles

If:

~~~text
domain-core -> legacy-adapter -> domain-core
~~~

a legacy edit can force changes in the core. Place interfaces/ports at application boundaries or isolate canonical records.

### 21.5. Single Authoritative Interpretation of Historical Schemas

If three services each parse **V1 `progressPercent`** with three different regexes, an edge case may pass service A and fail service B.

Establish:

- A versioned, controlled converter library, or
- A shared protocol/schema compatibility test suite, or
- One owning adapter service where a network boundary fits.

Services need not all link one binary, yet **semantics must pass shared compatibility tests**.

### 21.6. Keep Legacy Rules Out of Domain Invariants

The core should expect:

~~~text
CurrentEnrollment:
  stable key
  progress presence + basis points
  Instant timestamp
~~~

rather than:

~~~text
if input came from V1:
    parse String and handle whitespace specially
~~~

When V1 retires, core logic stays untouched—a major organizational win even with unchanged speed.

## 22. Conversion Performance: Measure Both Cost and Reuse

Converters are never free: they parse, copy, validate, allocate, and rearrange layouts.

### 22.1. Total Cost Model

For `N` rows:

\[
T_{\mathrm{total}}
=T_{\mathrm{read}}+T_{\mathrm{convert}}
+T_{\mathrm{compute}}+T_{\mathrm{write}}+T_{\mathrm{overhead}}.
\]

This simple additive model describes a sequential pipeline. When stages overlap across threads, total wall time depends on queues and critical paths rather than summing stage durations.

### 22.2. Measuring Only the Converter Misses the Main Bottleneck

If **`T_convert`** is 3% of runtime, doubling converter speed saves a tiny slice of the job. If conversion takes 60% of CPU while wall time waits on the DB, inspect both denominators.

Never mix **CPU sample percentages** with **wall-clock shares** inside Amdahl's formula.

### 22.3. Java Microbenchmarking with JMH

When profiles show decoding/encoding on the hot path, measure with JMH:

~~~text
@Setup(Level.Trial): build valid V1 inputs with representative distribution
@Benchmark: decode one input or explicitly sized batch
@Warmup: warm up the JVM
@Measurement: gather multiple iterations
@Fork: run across independent JVMs
~~~

Ensure:

- Outputs are returned/consumed to prevent dead-code elimination.
- Inputs are not trivial constants easily folded away.
- Work units (per item vs. per batch) are explicit.
- Both variants handle identical row counts and equivalent data types.
- **Pure conversion** is separated from database/network I/O when targeting CPU kernels.

### 22.4. Allocation Costs

An immutable `CurrentEnrollment` per row is still an object; large counts elevate allocation rates. An SoA batch avoids per-row objects in hot loops, yet must:

- Store validity.
- Maintain row mappings.
- Manage buffer lifetimes.
- Possibly omit cold fields if projecting a subset.

**Measure bytes/row, GC, peak heap, RSS, and end-to-end**, not just converter method time.

### 22.5. Repeated Conversions in One Request

An anti-pattern:

~~~text
V1 -> Current -> V1 -> Current -> SoA -> Current -> V1
~~~

Chaining these inside a single request causes redundant parsing, formatting, and copying.

Keep the **canonical representation** across internal stages, encoding only at required boundaries. Still, never remove a conversion that genuinely enforces snapshot isolation or ownership needed by a consumer.

### 22.6. Lazy Views vs. Materialized Snapshots

**Lazy adapters/views** avoid immediate copying yet retain references to backing data, risking:

- Source mutation between two reads.
- Backing buffer lifetimes ending early.
- Repeated parsing cost on every field access.
- Accidental reader coupling to V1 schemas.

**Materialized snapshots** pay upfront allocation/copying in exchange for clear lifetimes and semantics. Choose based on size, read count, and concurrency rather than assuming views are always better.

### 22.7. Benchmark Mixed-Version Datasets

If production runs 30% V1 and 70% V2, benchmarking V2 alone misses:

- Version routing.
- V1 parsing.
- Cache/reuse behavior.
- Branch mispredictions.
- Error-record rates.

Test multiple version mixes and batch sizes. As V1 fades, production adapter cost drops naturally; avoid over-optimizing a retiring path when maintenance exceeds gains.

## 23. Common Incidents and Troubleshooting

### 23.1. Records with `0` Progress Treated as Missing

**Symptom:** enrollments with low progress drop after backfill.

**Likely cause:** converter checks **`value == 0 → missing`**.

**How to verify:** test `"0"` vs. `null` fixtures, reconcile known counts, audit decode rules. Never "fix" by defaulting `null` to `0`.

### 23.2. V1 Clients See 75% After V2 Saves 75.45%

**Symptom:** two versions report conflicting figures.

**Likely cause:** V2 → V1 encoder rounds or truncates via integer division silently.

**How to verify:** audit downgrade rules, compatibility policy, and bps not divisible by 100. Never label lossy conversions lossless.

### 23.3. Some Tenants Lose Records on Read Cutover

**Symptom:** current reads return not-found for enrollments still in V1.

**Likely cause:** incomplete backfill, broken version routing, or missing composite tenant key during copy.

**How to verify:** fallback counters, per-tenant row counts, key alignment, checkpoints, and replication lag.

### 23.4. Shadow Samples Mismatch Despite Correct Converters

**Symptom:** mismatch rate climbs during peak traffic.

**Likely cause:** V1 and V2 read at different business revisions.

**How to verify:** inspect source sequences/versions and timestamps; compare at matching snapshots/revisions whenever possible.

### 23.5. Replays Double Numbers

**Symptom:** V2 aggregates grow on page/event retries.

**Likely cause:** consumers apply deltas without deduplication or idempotency.

**How to verify:** event IDs, post-commit checkpoints, revisions, sink transactions, and rebuild logic.

### 23.6. Backfill Overwrites Newer Updates

**Symptom:** progress at revision 8 reverts to revision 7.

**Likely cause:** backfill writes older snapshot data after a live writer.

**How to verify:** revision-based conditional upserts and conflict policies.

### 23.7. Memory Spikes After Introducing Converters

**Symptom:** heap/GC scales linearly with row count.

**Likely cause:** retaining all `CurrentEnrollment` items in a `List`, allocating intermediate objects, or unbounded dual-read caches.

**How to verify:** allocation/heap profiles, batch sizes/bytes, queue depths, retention, and object graphs.

### 23.8. SoA Data Corrupts Sporadically Under More Threads

**Symptom:** row IDs and progress drift out of sync after layout migration.

**Likely cause:** concurrent writers mutating columns, sorting one column alone, or premature buffer pooling reuse.

**How to verify:** row-alignment assertions, ownership protocols, immutable publication, concurrency tests.

### 23.9. Data Only Breaks Around DST Transitions

**Symptom:** `updatedAt` has two interpretations or fails as non-existent.

**Likely cause:** legacy local timestamps lacked zones/offsets and converters assumed UTC.

**How to verify:** historical timezone contracts, DST gap/overlap tests, zone-specific fixtures.

### 23.10. Rollback Binary Runs Yet Misreads Data

**Symptom:** old code fails to parse records just written by new code.

**Likely cause:** binary rollback occurred without backward-compatible data; V2-only features were already enabled.

**How to verify:** compatibility matrix and point-of-no-return markers; once past it, use forward-fix/recovery instead of forcing old binaries.

### 23.11. Cannot Retire V1 Even Though Main App Uses V2

**Symptom:** V1 decoder calls persist.

**Likely cause:** rare cron jobs, historical event consumers, backup restores, or uninstrumented endpoints.

**How to verify:** inventory producers/consumers, retention windows, per-route telemetry, and support contracts.

### 23.12. Converter Passes Once Yet Fails on Replay

**Symptom:** re-running on historical inputs yields different outputs.

**Likely cause:** converter implicitly depends on current clock, host timezone, updated defaults, or mutated mapping tables.

**How to verify:** audit dependencies and policy revisions; keep converters pure and version all required external context.

## 24. Implementation and Maintenance Checklist

1. Clearly define **old model, new model, and migration scope**.
2. List every supported source version and consumer.
3. Designate one **source of truth** per phase.
4. Define stable IDs/composite keys preserving leading zeros.
5. Distinguish **missing, null, empty, 0, and unknown**.
6. Record units, numeric domains, and precision for all numeric fields.
7. Record timezones, epoch units, and timestamp resolution.
8. Mark conversions as **lossless**, **lossy**, or **impossible**.
9. Place decoders/encoders at boundaries, keeping legacy out of the core.
10. Isolate I/O and enrichment from pure conversions wherever feasible.
11. Use typed errors; never drop bad rows silently.
12. Build golden fixtures from verified historical contracts.
13. Verify round-trips across the valid reversible domain.
14. Test wire/serialization contracts beyond in-memory unit tests.
15. Test legacy consumers against data new writers can emit.
16. Keep dual-read/shadow paths free of side effects.
17. Compare matching snapshots/revisions to cut false mismatches.
18. Back dual-writes with transaction/outbox rules and idempotency.
19. Guard live updates against stale backfills via revisions.
20. Persist checkpoints only after sink commits succeed.
21. Reconcile IDs, counts, values, and presence—not counts alone.
22. Propagate deletes/tombstones and enforce retention controls.
23. Bound batches/queues/bytes and preserve buffer ownership.
24. Keep all SoA columns row-aligned.
25. Maintain a **data-compatible** rollback path.
26. Canary by cohort with explicit phase-exit criteria.
27. Monitor decode errors, downgrade rejections, and mismatches.
28. Monitor freshness/lag, fallback reads, and V1 consumer usage.
29. Keep high-cardinality personal IDs out of metric labels.
30. Profile conversion and measure full pipelines before/after tuning.
31. Assign clear owners, reviews, and versioning policies for converters.
32. Document decommissioning alongside retention, backups, and replays.
33. Remove V1 paths from hot loops once contracts permit.
34. Retain historical decoding capability where audits require it.

**A checklist guides decisions; it does not replace risk sign-off for a specific system.** Small apps may need fewer layers, yet never drop data invariants just to shorten the process.

## 25. Practice Exercises

### Exercise 1. Place Converter Boundaries

An app uses an ORM `Enrollment` entity, while an analytics worker needs only `courseId` and `progress`. You want to move the hot loop to SoA.

**Question:** Where should converters sit so the core stays independent of ORM entities?

**Hint:** Build an adapter from persistence/DTOs into canonical typed values, then a builder from canonical to SoA. The kernel receives only normalized batches.

### Exercise 2. Missing vs. Zero

V1 allows:

~~~text
progressPercent = null
progressPercent = "0"
~~~

**Question:** Can `int progress = 0` represent both?

**Answer:** No. Use a presence flag/`OptionalInt` to distinguish absent data from real zero progress.

### Exercise 3. Integer Percent Conversion

V1 `percent = "37"`.

**Question:** What is V2 basis points?

**Answer:** `3700` bps if V1 uses integer percent and V2 uses 100 bps per 1%.

### Exercise 4. Lossy Reverse Conversion

V2 `progress = 7545` bps.

**Question:** Can it encode losslessly to V1 integer percent?

**Answer:** No. `7545` is not divisible by 100; either reject or apply an approved rounding policy marked lossy.

### Exercise 5. Semantic Round-Trip

V1 stores `"075"`, the parser produces `75`, and the encoder emits `"75"`.

**Question:** Does byte-by-byte round-trip hold? Can semantic round-trip hold?

**Hint:** Bytes differ; percentage semantics can match if the contract accepts `"075"` as valid. Define equivalence upfront before testing.

### Exercise 6. String IDs with Leading Zeros

A learner has ID `"00042"`, yet the converter calls `Integer.parseInt` then `String.valueOf`.

**Question:** What is the risk?

**Answer:** The ID becomes `"42"`, potentially colliding with another identity. Preserve opaque IDs per contract.

### Exercise 7. Composite Tenant Keys

Two tenants both use `studentId = "S-01"`. A converter keys records solely by `studentId`.

**Question:** What fails?

**Hint:** Breaks tenant isolation, overwrites records, returns wrong user data. Keys must include the full identity scope alongside authorization checks.

### Exercise 8. Ambiguous Local Timestamps

Legacy timestamp `"2026-11-01 01:30:00"` lacks a timezone. The source operated in a DST region.

**Question:** Should you default to UTC when converting to `Instant`?

**Hint:** No. Obtain the source timezone/offset and DST overlap/gap rules; quarantine records that cannot resolve uniquely.

### Exercise 9. Sub-Millisecond Timestamps

A V2 `Instant` has nanoseconds not divisible by 1,000,000 while V1 stores epoch milliseconds.

**Question:** What must a lossless encoder do?

**Answer:** Reject or target a V1 format capable of carrying full precision; never silently truncate nanoseconds.

### Exercise 10. `OptionalInt` and SoA

V2 has three values: **`present(0)`**, **`present(7500)`**, and **`absent`**.

**Question:** What should `bps[]` and `present[]` contain?

**Answer:** `bps = [0, 7500, 0]`, `present = [true, true, false]`. The third element must never be counted as known progress `0`.

### Exercise 11. Accurate Averages

Using Exercise 10's data, compute mean progress over known values only.

**Answer:** `(0 + 7500) / 2 = 3750` bps = `37.5%`. Do not divide by 3.

### Exercise 12. Unit Tests Are Not Enough

Unit tests converting V1 `"75"` to `CurrentEnrollment` pass, yet the V1 JSON API outputs a wrong field name.

**Question:** Which tests are missing?

**Hint:** Consumer-driven contract/integration tests over actual serialized payloads, not just object equality.

### Exercise 13. Missing Schema Version

V1 events lack `schemaVersion`, while V2 includes it. A reader assumes "if `status` is absent, it must be V1."

**Question:** Is this safe?

**Hint:** Only if proven as a classification rule across contracts and historical data. A missing field can reflect corruption or an optional field; verify carefully.

### Exercise 14. Unknown Enums

V3 adds `PAUSED`, while V1 supports only `ACTIVE`/`COMPLETED`.

**Question:** May you map `PAUSED` to `COMPLETED` to avoid errors?

**Answer:** No, unless business rules permit it. Use `UNKNOWN`/reject downgrade, keep raw values, or update the consumer contract.

### Exercise 15. Splitting Person Names

V1 stores `fullName`, while V2 requires `givenName` and `familyName`.

**Question:** Can a bidirectional converter split by spaces accurately in all cases?

**Hint:** No. Names vary widely across cultures; you need extra data, review policies, or retained raw fields.

### Exercise 16. Shallow Copies

`LegacyEnrollment` has `tags: List<TagMutable>`. The converter uses `List.copyOf(tags)`.

**Question:** Is that a deep immutable snapshot?

**Answer:** No. The container cannot be mutated through its list API, yet `TagMutable` elements can still mutate via aliases.

### Exercise 17. Shadow Reads and Side Effects

You plan to compare V1/V2 logic by calling both score-updating commands.

**Question:** What is the risk and what should replace it?

**Hint:** Double writes or duplicate events. Shadow only pure computations/reads or use controlled dry-runs/sandboxes.

### Exercise 18. False Mismatches

V1 is read at revision 9 and V2 at revision 10, yielding different progress.

**Question:** Is the converter definitely buggy?

**Answer:** No. Compare at the exact same revision/snapshot or classify version skew separately.

### Exercise 19. Dual-Write Partial Failure

Writing V1 succeeds while writing V2 to another DB fails.

**Question:** Can the transaction be considered synchronized?

**Answer:** No. You need outbox/repair protocols, idempotency, and explicit error states.

### Exercise 20. Duplicate Events

A consumer receives `"add 10 bps"` twice and adds both.

**Question:** What is the bug and required mechanism?

**Hint:** Double application. Require event-ID deduplication or versioned idempotent state transitions, plus ordering where needed.

### Exercise 21. Out-of-Order Events

Revision 12 processes before revision 11 without revision checks.

**Question:** How does V2 state corrupt?

**Hint:** Older revisions overwrite newer ones. Conditional writes/sequence handling must block unintended regressions.

### Exercise 22. Checkpointing Before Commit

A job saves checkpoint `2000`, then the V2 sink crashes before committing pages `1001–2000`.

**Question:** What breaks on recovery?

**Answer:** Resuming past `2000` skips uncommitted rows. Persist checkpoints only after durable commits.

### Exercise 23. Sink Commits Before Checkpoint

The sink commits a page, then the worker crashes before updating the checkpoint.

**Question:** How do retries stay safe?

**Hint:** Idempotent upserts/dedup by stable key and version so replays never duplicate data.

### Exercise 24. Backfill Race

Backfill reads revision 7, a live update writes revision 8, then backfill writes revision 7 to V2.

**Question:** How do you prevent this?

**Hint:** Revision-checked conditional upserts, snapshot staging + CDC, or an explicit replay protocol.

### Exercise 25. Tombstones

An enrollment is deleted in V1 while V2 still holds the record.

**Question:** Why is backfilling only existing rows insufficient?

**Hint:** Deletes/tombstones must propagate in order under retention rules; never resurrect deleted rows.

### Exercise 26. Count-Only Reconciliation

V1 has IDs A, B, C; V2 has A, B, B.

**Question:** Do counts match, and are they equivalent?

**Answer:** Counts both equal 3, yet V2 lost C and duplicated B; reconcile composite keys and values.

### Exercise 27. Non-Lossless Rollback

The system enabled `75.45%` and stopped writing V1.

**Question:** Can you roll back to the old binary merely by flipping a flag?

**Hint:** Unlikely; old binaries cannot read/write V2-only values accurately. Assess points of no return and forward recovery.

### Exercise 28. Premature Converter Removal

Zero V1 requests appear for a week, yet a monthly job runs only on the last day of the month.

**Question:** Is there enough evidence to drop V1 readers?

**Answer:** No. Audit all consumers, job cadences, event retention, and backup/restore needs.

### Exercise 29. High-Cardinality Telemetry

A metric label includes every `studentId` to count conversion errors.

**Question:** What is the risk and fix?

**Hint:** Exploding cardinality and storage cost plus potential PII leaks. Label by version/error code/route; keep IDs in secure audit logs.

### Exercise 30. Conversion Benchmarks

A team compares `V1→SoA` vs. `V2→SoA` by timing only the post-conversion array loop.

**Question:** What claim remains unproven?

**Hint:** Parsing, conversion, and allocation were omitted. Measure conversion separately and end-to-end alongside kernel-only.

### Exercise 31. Misaligned Batch Columns

In SoA, a worker sorts `bps[]` without sorting `keys[]` and `present[]`.

**Question:** Which invariant breaks?

**Answer:** At index `i`, columns no longer describe the same logical row. Permute all columns identically or sort a separate index array.

### Exercise 32. Use-After-Return

A builder returns a batch to the pool right after enqueuing it while the worker is still processing.

**Question:** What is the risk?

**Hint:** Buffers can be overwritten mid-read; transfer ownership/leases or copy at the proper boundary.

### Exercise 33. Version Logging

A job logs `"version=3"` without specifying whether it is the source schema or converter revision.

**Question:** How should it log?

**Hint:** Log source schema, target canonical, converter revision, policy revision, and job/source checkpoints separately.

### Exercise 34. Cohort Migration

You plan to switch 5% of tenants to V2 readers before full rollout.

**Question:** What signals and rollback triggers do you need?

**Hint:** Decode errors, same-revision mismatches, p95 latency, missing rows/fallbacks, projection lag, business correctness, and V1 readability of written data.

### Exercise 35. Output Shifts After Deployment

For the same V1 input, V2 outputs differ when deployed on a machine in a new timezone.

**Question:** What is the likely cause and fix?

**Hint:** Implicit reliance on the host default timezone. Pass explicit `ZoneId`/policy versions and test DST/epoch edge cases.

### Exercise 36. Conditional Property Tests

A property test generates arbitrary valid `CurrentEnrollment` values and asserts:

~~~text
decodeV1(encodeV1(current)) == current
~~~

**Question:** Does this hold for all valid `current`?

**Answer:** No, if `current` has progress not divisible by 100 or sub-millisecond `Instant` precision. Restrict the generator to the V1-representable subset or separately test encoder rejection.

## 26. Capstone Exercise: Running a Six-Phase Migration

### 26.1. Problem Statement

You join an education platform team with:

~~~text
Legacy Enrollment V1:
  tenantId, studentId, courseId
  progressPercent: String?
  updatedEpochMillis: long

New Enrollment V2:
  key: (tenantId, studentId, courseId)
  progressBasisPoints: optional int
  updatedAt: Instant

Source database: 50 million rows
Consumers:
  API V1, API V2, dashboard batch, event consumer V1
~~~

Values are **hypothetical prompt parameters**, not a real system. Goal: migrate incrementally to V2 while live reads/writes continue, jobs tolerate faults, and rollback works within defined bounds.

### 26.2. Phase A — Write the Contract

Draft a short spec answering:

- Which store is the source of truth?
- Are IDs unique per tenant or globally?
- How are `null` and `"0"` progress interpreted?
- Which V1 strings are valid?
- Does V2 enable finer precision?
- Are timestamps epoch milliseconds or local times?
- How long must V1 consumers remain supported?
- After what milestone is V1 rollback no longer viable?

Expected deliverable: **schema + invariants + compatibility matrix**.

### 26.3. Phase B — Build Converters and Tests

Implement:

~~~text
decodeV1 -> Current
decodeV2 -> Current
encodeV1 -> Result / rejection
encodeV2 -> V2 payload
~~~

Include tests for:

- `0`, `100`, `null`, invalid/out-of-range inputs.
- Leading-zero IDs and composite tenant keys.
- V1 round-trips on the representable domain.
- V2 `7545` bps rejected by the V1 encoder.
- `Instant` with sub-millisecond nanoseconds.
- Empty vs. `null` `note` if retained.

The Java 17 code in section 8 gives a starting skeleton; production must test actual project schemas and wire formats.

### 26.4. Phase C — Expand and Shadow Read

Deploy a reader supporting both V1 and V2. Shadow-compare a fraction of traffic:

~~~text
Primary V1 read --> normalize -> response
Shadow V2 read  --> normalize -> comparison
~~~

Rules:

- Compare identical revisions/snapshots where possible.
- Emit zero side effects from shadow.
- Separate data mismatches from version skew.
- Report both numerator and denominator for mismatch rates.
- Include a fast kill switch for shadow load.

### 26.5. Phase D — Backfill and Live Sync

Design:

- Bounded keyset pages.
- Stable source keys and snapshot/cutoffs.
- Fixed converter revision per job.
- Conditional upserts preventing stale backfills from overwriting live revisions.
- Durable checkpoints after sink commits.
- Idempotent replays.
- Quarantine for invalid records.
- Tombstone/delete propagation.

Reconcile per tenant, composite ID, known-progress counts, values, timestamps, and deterministic canonical checksums.

### 26.6. Phase E — Canary and Writer Cutover

Pick a small cohort:

- Switch read path to V2.
- Monitor latency, errors, fallback reads, and freshness.
- Enable V2 writers only once active readers are compatible.
- If dual-writing, specify policy for V2 values unrepresentable in V1.
- Rehearse rollback before crossing the point of no return.

Document rollout stop criteria and decision owners.

### 26.7. Phase F — Contract and Retire Legacy

Before removing V1:

1. Confirm zero V1 consumers, requests, or events remain in contract scope.
2. Complete backfill and reconciliation.
3. Verify retention, restores, and backups.
4. Update runbooks, schema docs, and fixtures.
5. Remove flags and V1 hot-path adapters per plan.
6. Retain decoders as isolated, governed artifacts if historical audits need them.

### 26.8. Capstone Acceptance Criteria

| Criterion | Required Evidence |
|---|---|
| **Contract** | Documents source, target, nulls, units, IDs, timestamps |
| **Correctness** | Golden, property, and contract tests pass |
| **No silent data loss** | Lossy cases reject or follow published policy |
| **Sync** | Dual-write/CDC/backfill enforce revisions and idempotency |
| **Recovery** | Checkpoints, retries, and rollback/recovery tests pass |
| **Reconciliation** | Compares IDs, counts, values, and categorizes mismatches |
| **Operations** | Metrics, alerts, job state, decommissioning criteria |
| **Performance** | Measures conversion + kernel + end-to-end and peak memory |
| **Ownership** | SoA/chunks never overwritten while readers still use them |

Never declare a migration complete merely because converter unit tests pass. Gather evidence across **storage, consumers, jobs, history, and operations**.

## Summary

**Maintaining converters between legacy and new models** means maintaining a **time-bounded, verifiable compatibility contract**. Good converters do more than copy field names: they preserve **semantics, identity keys, presence/nulls, units, precision, timestamps, versions, and ownership**. Conversions must explicitly state valid domains and **where lossless round-trips are impossible**. Never silently patch bad data, fabricate defaults, or round values just to avoid exceptions.

During transition, **expand–migrate–contract**, dual-read/shadow comparison, controlled dual-write, batched backfills, post-commit checkpoints, idempotency, revision ordering, and reconciliation keep the system running safely. Rollback is safe only while data stays compatible; **binary rollback never automatically rolls back schemas**. Converters require **golden fixtures, property/contract/integration tests, telemetry, auditing, and owners**, plus clear criteria for retiring legacy versions.

In **DATA_ORIENTED_PROGRAMMING**, isolating converters from the core lets data arrive from legacy ORMs, JSON, or events, normalize into typed representations, and feed **SoA, ECS chunks, or arithmetic batches** suited to the workload. New layouts pay off only while row alignment, snapshots, and lifetimes hold, and conversion costs belong in end-to-end measurements. **Migrate boundary by boundary, keep data accurate across every supported version, prove equivalence through reconciliation, and remove the old bridge only once nobody needs it.**
