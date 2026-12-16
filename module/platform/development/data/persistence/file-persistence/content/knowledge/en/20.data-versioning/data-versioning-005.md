# Preserving Meaning When Changing Measurement Units or Time Rules

## 1. Why Can Changing Units or Time Rules Corrupt Data?

A data file does not merely store bytes; it stores the meaning the application assigns to those bytes. The numeric value `12` might mean 12 meters, 12 feet, 12 degrees Celsius, or 12 hours. The time string `09:00` might be local time in a city, a UTC instant, or a time based on a business calendar.

If a schema stores only numbers or strings without storing units, time zones, and interpretation rules, a new application version may read the exact same bytes yet interpret them as a completely different value.

Examples:

- An old version wrote `5` in miles; a new version interprets that field as kilometers.
- A system previously stored local times without a `ZoneId`; after moving servers, the same time string is interpreted under a different time zone.
- Business-day calculation rules change from 00:00 to 04:00; transactions near midnight may shift to a different business date.
- A library updates its timezone database, causing future schedules to resolve to a different `Instant`.

**Data versioning** must preserve data meaning across schema changes, unit changes, time zone changes, and business rule changes. The goal is to know how data was interpreted when written, convert intentionally, and remain able to explain old results.

## 2. Distinguishing Format Version from Semantic Version

A system should distinguish at least two types of versions:

| Version type | Description | Example |
| --- | --- | --- |
| Format/schema version | How bytes and fields are arranged in the file | Adding a `unitCode` field or changing encoding |
| Semantic policy version | How values are interpreted and calculation rules | Changing default unit, time zone, or day-cutoff hour |

Renaming a field or adding a nullable field may be just a schema change. Changing the interpretation of a number from miles to kilometers is a change in meaning. Changing a business schedule from UTC to local time is also a change in meaning, even if the data type remains a string.

Do not increment the schema version and assume all semantic differences have been handled. Metadata needs to specify both the format version and the semantic policy version whenever the two can change independently.

## 3. Always Store Units Alongside Measured Values

Do not store a measurement as a bare number if its meaning depends on units.

Ambiguous design:

~~~json
{
  "distance": 12.5
}
~~~

More self-describing design:

~~~json
{
  "value": "12.5",
  "unitCode": "length.mi",
  "dimension": "length",
  "unitDefinitionVersion": 1
}
~~~

Unit codes must be stable and independent of display language. Do not use UI labels such as `"dặm"`, `"mile"`, or `"mi"` as keys if labels can vary by locale.

A measurement should carry:

- Original value.
- Stable unit code.
- Dimension such as `length`, `mass`, `temperature`, or `duration`.
- Unit definition version if conversion rules can change.
- Source and measurement timestamp if auditing is needed.
- Precision or scale meaningful to the data source.

Dimension prevents errors like adding 5 meters to 3 seconds. Unit code determines how values are converted within the same dimension.

## 4. Choosing a Canonical Unit While Preserving Original Data

A common approach is converting values to a canonical unit for computation. For example, length may be normalized to meters, mass to kilograms, and elapsed time to nanoseconds or seconds.

There are two options:

**Store only the normalized value**

- Simpler schema and calculations.
- Easy to compare sources with different units.
- May lose original representation or original precision if rounded.

**Store both the source value and the normalized value**

- Preserves original data for auditing.
- Allows recomputing normalized values when conversion rules change.
- Uses more space and requires verifying consistency between the two fields.

Example:

~~~json
{
  "sourceValue": "1.5",
  "sourceUnit": "length.mi",
  "normalizedValue": "2414.016",
  "normalizedUnit": "length.m",
  "conversionPolicyVersion": 1
}
~~~

If both are stored, `normalizedValue` is derived data. Explicitly record the conversion version that produced it and ensure it can be regenerated from `sourceValue` and `sourceUnit`.

## 5. Precision and Rounding When Converting Units

Not every unit conversion produces a finite decimal. For example, converting Fahrenheit to Celsius involves dividing by 9; some values produce repeating decimals.

Key principles:

- Do not use `double` for data requiring exact business decimals if `BigDecimal` can be used.
- Construct `BigDecimal` from decimal strings, never `new BigDecimal(double)`.
- Retain sufficient intermediate precision.
- Round only at defined boundaries.
- Store rounding mode and scale if they affect persisted results.
- Do not overwrite the source value after rounding.

Example:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

final class DecimalConversion {
    static final MathContext WORKING_CONTEXT =
            new MathContext(34, RoundingMode.HALF_EVEN);

    static BigDecimal milesToMeters(BigDecimal miles) {
        return miles.multiply(
                new BigDecimal("1609.344"),
                WORKING_CONTEXT);
    }

    static BigDecimal fahrenheitToCelsius(BigDecimal fahrenheit) {
        return fahrenheit
                .subtract(new BigDecimal("32"), WORKING_CONTEXT)
                .multiply(new BigDecimal("5"), WORKING_CONTEXT)
                .divide(new BigDecimal("9"), WORKING_CONTEXT);
    }

    static BigDecimal roundForDisplay(BigDecimal value) {
        return value.setScale(2, RoundingMode.HALF_EVEN);
    }
}
~~~

The example uses a 34-digit `MathContext` for intermediate calculations and only rounds to two decimal places at the display step. If the business requires storing to a specific scale, apply that scale at the commit step and document the rule clearly.

## 6. Conversion Definitions Must Be Versioned

Do not scatter conversion factors as numeric literals throughout the application. Centralize them in a versioned registry.

Example simple registry for length:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;

enum LengthUnit {
    METER("length.m", "1"),
    KILOMETER("length.km", "1000"),
    MILE("length.mi", "1609.344");

    private final String code;
    private final BigDecimal metersPerUnit;

    LengthUnit(String code, String metersPerUnit) {
        this.code = code;
        this.metersPerUnit = new BigDecimal(metersPerUnit);
    }

    String code() {
        return code;
    }

    BigDecimal metersPerUnit() {
        return metersPerUnit;
    }
}

final class LengthConversions {
    static BigDecimal toMeters(BigDecimal value, LengthUnit source) {
        return value.multiply(source.metersPerUnit());
    }

    static BigDecimal fromMeters(
            BigDecimal meters,
            LengthUnit target,
            MathContext context) {
        return meters.divide(target.metersPerUnit(), context);
    }
}
~~~

Unit codes like `length.mi` must have immutable meanings. If a unit's definition changes, create a new code/version rather than editing the old factor and causing historical data to be reinterpreted.

The example only illustrates linear conversions. Do not apply the same formula to every physical or business quantity.

## 7. Offset Units and Context-Dependent Rules

Some unit conversions are not simple multiplications by a factor. Temperature is an example: converting Fahrenheit to Celsius requires subtracting 32 and then multiplying by 5/9. A single factor cannot be used.

There are also context-dependent units:

- Volume may depend on a reference temperature.
- Fuel consumption rates can use L/100 km or km/L; the two quantities have an inverse relationship.
- Currency units require exchange rates, rate sources, and effective timestamps.
- Agricultural or commercial units can vary by region and regulation.

For these cases, the conversion policy must record contextual parameters as well. Do not change historical rules simply because the current registry has new defaults.

If a conversion is affine, it can be expressed as `base = value × factor + offset`. If there are conditions or inverse ratios, use dedicated converters and version those rules.

## 8. Storing Absolute Points in Time with `Instant`

An absolute point in time should be represented with `Instant`. `Instant` is a point on the UTC timeline, independent of display time zone.

In a file format, you can store:

- Epoch second.
- Nano-of-second.

Example:

~~~java
import java.time.Instant;

final class PersistedInstant {
    final long epochSecond;
    final int nano;

    PersistedInstant(long epochSecond, int nano) {
        if (nano < 0 || nano >= 1_000_000_000) {
            throw new IllegalArgumentException("Invalid nano");
        }
        this.epochSecond = epochSecond;
        this.nano = nano;
    }

    static PersistedInstant from(Instant instant) {
        return new PersistedInstant(
                instant.getEpochSecond(),
                instant.getNano());
    }

    Instant toInstant() {
        return Instant.ofEpochSecond(epochSecond, nano);
    }
}
~~~

Storing seconds and nanos avoids losing precision by forcing every timestamp into milliseconds. If a format only supports milliseconds or microseconds, document the truncation or rounding of sub-unit fractions.

Do not use local date-times in place of `Instant` for an event that already happened. `LocalDateTime` lacks an offset or time zone and therefore cannot identify a unique point in time.

## 9. Distinguishing `Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`

The Java Time API provides different types for different concepts:

| Type | Meaning | Use when |
| --- | --- | --- |
| `Instant` | An absolute point on the timeline | Timestamp when an event occurred |
| `LocalDate` | Calendar date without time/time zone | Birthdate, invoice date |
| `LocalTime` | Time of day without date/time zone | Opening hours |
| `LocalDateTime` | Date and time on a local wall clock | Appointment before binding to a location |
| `OffsetDateTime` | Date/time with a specific UTC offset | Messaging that needs to preserve offset |
| `ZonedDateTime` | Date/time, `ZoneId`, and time zone rules | Scheduling tied to a geographic region |

An offset like `+07:00` is not the same as a `ZoneId` like `Asia/Ho_Chi_Minh`. An offset is a concrete shift at one moment. A `ZoneId` represents a region with a set of rules that change over history and policy.

A string `"2026-12-09T09:00:00+07:00"` determines an `Instant`. Yet if you need to know which region's schedule the user selected and what future rules apply, you must store `ZoneId` separately.

## 10. Distinguishing Elapsed Duration from Calendar Period

`Duration` and `Period` are not interchangeable:

- `Duration` represents an amount of elapsed time, usually measured in seconds and nanoseconds.
- `Period` represents a calendar span such as 1 day, 1 month, or 1 year.

A calendar day is not always equal to 24 hours. Across a daylight saving transition in some regions, a wall-clock day can be 23 or 25 hours long.

Example:

~~~java
import java.time.Duration;
import java.time.Period;
import java.time.ZonedDateTime;

ZonedDateTime start = ZonedDateTime.parse(
        "2026-03-28T12:00:00+01:00[Europe/Paris]");

ZonedDateTime after24Hours = start.plus(Duration.ofHours(24));
ZonedDateTime sameLocalTimeTomorrow = start.plus(Period.ofDays(1));
~~~

The two results can differ because `Duration` adds 24 hours on the timeline, whereas `Period` adds one calendar day under time zone rules.

When a schema has a `retentionDays` field, determine whether it means `30 × 24` hours or 30 calendar days in the business time zone. A field name alone is not enough to decide.

## 11. Storing Local Schedules with `ZoneId`

An appointment like "09:00 on April 15 in Paris" is a wall-clock intent. If you simply convert it to UTC and discard `LocalDateTime` and `ZoneId`, the application may lose the ability to explain which rules governed the user's scheduled time.

For future schedules, store:

- The `LocalDateTime` chosen by the user.
- The `ZoneId` of the location or business.
- Policy for nonexistent times when clocks spring forward.
- Policy for repeated times when clocks fall back.
- Resolved `Instant` and offset if the schedule is confirmed.
- Time policy version or timezone database version if decisions must be reproducible.

For events that already happened, `Instant` is the primary data identifying when it occurred. You can also store `LocalDateTime`, `ZoneId`, and original offset as provenance.

## 12. Nonexistent and Repeated Times During DST Transitions

In regions with daylight saving time, wall clocks can jump forward or fall back:

- **Gap:** a range of local times does not exist because clocks jump forward.
- **Overlap:** a range of local times occurs twice because clocks fall back.

For example, local time 02:30 may not exist on the day clocks spring forward to summer time. Another 02:30 may map to two different `Instant` values on the day clocks fall back to standard time.

The application must have explicit policies:

| Situation | Options |
| --- | --- |
| Gap | Reject, move to next valid instant, or shift by the gap duration |
| Overlap | Choose earlier `Instant`, later `Instant`, or ask the user to choose |
| Invalid `ZoneId` | Reject and require valid data |
| Zone rules change | Keep confirmed `Instant` or recompute future schedule per policy |

Do not rely on implicit library defaults if the business requires auditable decisions.

## 13. Resolving `LocalDateTime` Explicitly in Java

`ZoneRules` tells how many valid offsets exist for a `LocalDateTime`. The following example illustrates policies for gaps and overlaps:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;
import java.util.List;

enum GapPolicy {
    REJECT,
    SHIFT_FORWARD_BY_GAP
}

enum OverlapPolicy {
    REJECT,
    EARLIER_INSTANT,
    LATER_INSTANT
}

final class LocalTimeResolver {
    static Instant resolve(
            LocalDateTime local,
            ZoneId zone,
            GapPolicy gapPolicy,
            OverlapPolicy overlapPolicy) {

        ZoneRules rules = zone.getRules();
        List<ZoneOffset> offsets = rules.getValidOffsets(local);

        if (offsets.size() == 1) {
            return local.toInstant(offsets.get(0));
        }

        if (offsets.isEmpty()) {
            ZoneOffsetTransition transition = rules.getTransition(local);

            if (gapPolicy == GapPolicy.REJECT || transition == null) {
                throw new IllegalArgumentException(
                        "Local time falls in a nonexistent gap");
            }

            LocalDateTime shifted = local.plus(transition.getDuration());
            return shifted.toInstant(transition.getOffsetAfter());
        }

        if (overlapPolicy == OverlapPolicy.REJECT) {
            throw new IllegalArgumentException(
                    "Local time is ambiguous; an Instant must be chosen");
        }

        Instant first = local.toInstant(offsets.get(0));
        Instant second = local.toInstant(offsets.get(1));

        Instant earlier = first.isBefore(second) ? first : second;
        Instant later = first.isAfter(second) ? first : second;

        return overlapPolicy == OverlapPolicy.EARLIER_INSTANT
                ? earlier
                : later;
    }
}
~~~

When using the resolver, persist the original local time, `ZoneId`, chosen policy, and resulting `Instant`. If the gap policy shifts the time, also store the shifted local time so the decision can be explained.

This example is a sample policy. Real applications must validate inputs, store the selected offset, and save the policy version alongside the record.

## 14. The Timezone Database Can Change

`ZoneId` relies on the timezone database (`tzdb`). Authorities can change statutory time, DST start/end dates, or historical offsets. When the JDK is updated, the same `ZoneId` and future `LocalDateTime` may resolve to a different `Instant`.

Distinguish:

- Events that already occurred: the recorded `Instant` is historical fact; `tzdb` updates must not silently alter it.
- Future schedules confirmed as an `Instant`: preserve the `Instant` if the contract states the point in time is fixed.
- Future schedules based on local time: may need re-resolution under new rules if the business wants to preserve wall-clock time.
- Recurring schedules: must specify whether each run uses the current `tzdb` or keeps the locked rule set.

If decisions must be reproducible, store the `tzdb` version or runtime/rule-set version metadata. Java can query provider versions via `ZoneRulesProvider.getVersions(zoneId)`. Not all providers format versions identically; storing both `ZoneId` and the resolved result remains important.

## 15. Business Time Rules Need Their Own Versions

Not all time changes come from DST. An application can change:

- Default time zone of a store or branch.
- Business-day cutoff time from 00:00 to 04:00.
- First day of the week from Sunday to Monday.
- Holiday and business-day calendars.
- Billing cycle or due-date calculation rules.
- How billable durations are rounded.
- Rules for handling schedules falling on holidays.

These rules should have a policy ID/version. A transaction should be interpreted using the policy effective at processing time, not the application's latest default.

Example metadata:

~~~json
{
  "eventInstant": "2026-12-09T02:15:00Z",
  "businessZone": "Asia/Ho_Chi_Minh",
  "businessDate": "2026-12-09",
  "cutoffPolicyVersion": 3,
  "calendarVersion": "vn-holiday-2026-r2"
}
~~~

If the business-day cutoff changes, keep the determined `businessDate` along with the old policy version. Do not recompute all history under the new policy unless an approved business migration is run.

## 16. Do Not Confuse Time Unit Changes with Time Rule Changes

Changing from milliseconds to microseconds is a representation change. Changing from UTC to local time is an interpretation change. Changing from 24 hours to one calendar day is a semantic change.

Examples:

| Case | Change type | What to do |
| --- | --- | --- |
| Epoch milliseconds to seconds+nanos | Representation | Convert accurately, check overflow/precision |
| `LocalDateTime` missing `ZoneId` supplemented with `ZoneId` | Semantic assumption | Determine correct zone from trusted source |
| UTC timestamp switched to local display | Presentation | Keep `Instant`, change display only |
| Retention `30 × 24h` changed to 30 calendar days | Semantic policy | Version policy and define effective scope |
| Business-day cutoff changed | Business semantics | Keep policy version for history or migrate in a controlled manner |

Do not blindly attach the server's current time zone to old data missing a `ZoneId`. That is guesswork and can shift events en masse.

## 17. Designing Schemas to Preserve Long-Term Meaning

A record can store measurements and time provenance as follows:

~~~json
{
  "schemaVersion": 4,
  "semanticPolicyVersion": 2,
  "measurement": {
    "sourceValue": "1.5",
    "sourceUnit": "length.mi",
    "unitDefinitionVersion": 1,
    "normalizedValue": "2414.016",
    "normalizedUnit": "length.m"
  },
  "occurredAt": {
    "epochSecond": 1796782500,
    "nano": 0,
    "sourceLocalDateTime": "2026-12-09T09:15:00",
    "zoneId": "Asia/Ho_Chi_Minh",
    "resolvedOffset": "+07:00",
    "timePolicyVersion": 2
  }
}
~~~

The fields in the example only illustrate structure. In a real format, specify:

- Which fields are required.
- Which fields may be absent in older versions.
- How `null` differs from `unknown`.
- How unit codes and `ZoneId` are validated.
- Whether decimals are encoded as text or binary decimal.
- Whether timestamps use seconds+nanos or another precision.
- Which version owns each conversion rule.

If the original unit is unknown, explicitly represent the `unknown` state or reject the record per business rules. Do not assign a default unit just so code can keep running.

## 18. Planning Migrations When Units or Time Policies Change

Migrations must be prepared before writing new data under new semantics.

Workflow:

1. Inventory existing schema versions and semantic policy versions.
2. Identify original data sources, unit codes, time zones, and old policies.
3. Classify the change as representation-only or semantic.
4. Define conversion formulas, precision, rounding, and handling for undetermined values.
5. Create a restorable backup/snapshot.
6. Read data using a reader compatible with the old version.
7. Convert into a new generation, retaining source values and needed provenance.
8. Verify record counts, sequences, checksums, aggregates, and business invariants.
9. Write a migration manifest containing source/target versions, mapping version, counts, and digests.
10. Force output and publish the new generation via atomic manifest/pointer.
11. Retain the old generation during the rollback/fallback window.
12. Delete old data only when retention policy permits.

Do not modify the sole source file directly. Use a new generation so that if migration stops mid-way, old data can still be recovered.

## 19. Representation Migration vs. Semantic Migration

**Representation migration** changes encoding while keeping the same value:

- Epoch milliseconds to epoch seconds + nanos.
- Renaming a field while keeping the same unit.
- Moving text decimals to binary decimals with the same precision.
- Adding a schema envelope or checksum.

**Semantic migration** changes interpretation or calculation:

- Default unit changes.
- Data missing `ZoneId` is assigned a region.
- Retention changes from elapsed duration to calendar period.
- Business dates are recomputed under a new cutoff hour.

Representation migration can usually be verified via round-trip and equality within defined precision. Semantic migration requires business rules, decisions for historical data, and explainability of before/after results.

Do not lump both types into a single unreported script. The migration manifest should clearly record the migration type and applied policy version.

## 20. Idempotent and Rollbackable Migrations

Migrations can be interrupted by process crashes or disk exhaustion. Therefore, they must be safe to rerun without converting data twice.

Principles:

- Each migration has a unique ID.
- Output uses a unique generation ID.
- The manifest records source generation, target generation, and migration ID.
- Output is published only after all data is verified.
- On retry, check whether output is complete or an orphan.
- Do not reapply conversion on `normalizedValue` if `sourceValue` was already converted.
- Retain the source generation until the rollback window ends.

Unsafe example: the first run converts miles to meters and overwrites the `value` field; the second run reads meters, treats them as miles, and multiplies by `1609.344` again.

The safe approach is keeping `sourceValue`/`sourceUnit` or recording a migration marker and only converting from the exact source version.

## 21. Compatible Reads During Transitions

During a rolling upgrade, readers and writers at multiple versions may coexist. Define a compatibility matrix:

| Reader | Old data version | New data version |
| --- | --- | --- |
| Old reader | Readable | Readable only if format is backward-compatible |
| New reader | Readable via legacy adapter | Directly readable |
| Old writer | Can keep writing per old policy | Must not write if it does not understand the new version |
| New writer | Writes old only if explicit compatibility mode exists | Writes new version |

Do not let old writers write to versioned files if they might drop new unit/time policy metadata. Use an expand-contract sequence:

1. Deploy new readers that understand both old and new formats.
2. Upgrade writers to emit the new format.
3. Convert old data.
4. Verify no old readers/writers remain.
5. Finally remove support for the old format.

## 22. Preserving Historical Data and Auditability

Not all historical data should be re-normalized. For data with legal, financial, or operational significance, retain:

- Original value exactly as sent by the source.
- Original unit code or time zone.
- Resolved `Instant` if applicable.
- Policy version and conversion version.
- Migration timestamp and migration ID.
- Derived value after conversion.
- Data source and verification evidence.

When historical semantics must be corrected, create an adjustment record or a new generation linked to the original data. Do not silently overwrite old bytes and lose the ability to explain why past reports differ from current reports.

## 23. Testing Unit and Time Rule Changes

| Scenario | What to verify |
| --- | --- |
| Convert meters ↔ kilometers | Round-trip value within defined tolerance |
| Convert miles to meters | Uses exact unit definition version |
| Convert Fahrenheit to Celsius | Applies offset and factor correctly |
| Repeating decimals | Consistent rounding mode and scale |
| Very large/small values | No silent overflow or precision loss |
| Unknown unit code | Reject or quarantine, do not use default |
| `LocalDateTime` in DST gap | Applies stored gap policy |
| `LocalDateTime` in DST overlap | Chooses right occurrence or rejects |
| `ZoneRules`/`tzdb` change | Past events retain `Instant` |
| Future schedule in local time | Re-resolves per chosen policy |
| `Duration` vs. `Period` | Matches elapsed time/calendar semantics |
| Business cutoff change | History preserves old policy version |
| Crash mid-migration | Old generation remains readable |
| Migration retry | Does not convert twice |
| Old reader meets new version | Rejects safely or uses compatibility path |
| Restore previous generation | Can replay and explain old policy |

Maintain golden test fixtures for each schema and semantic policy version. Save inputs, expected outputs, unit codes, `ZoneId`, and policy versions to verify behavior after JDK or library upgrades.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing measurements without units | Cannot tell what the value represents | Store unit code and dimension |
| Using display labels as unit IDs | Locale changes break mapping | Use stable codes |
| Editing old unit factors in place | Historical data gets reinterpreted | Version definitions |
| Using `double` for exact decimal math | Accumulated binary error | `BigDecimal` and rounding policy |
| Storing only rounded values | Loss of original data | Retain source value when audit is needed |
| Storing `LocalDateTime` as an instant | Cannot pinpoint moment in time | Store `Instant` or attach `ZoneId`/offset |
| Storing offset but dropping `ZoneId` | Loses zone rules for future schedules | Keep `ZoneId` if intent is tied to a region |
| Assuming a day always equals 24 hours | Wrong across DST or local calendars | Distinguish `Duration` and `Period` |
| Using new `tzdb` to alter history | Changes timestamps of past events | Keep committed `Instant` |
| Assigning server timezone to old data | Shifts data by guesswork | Verify source or mark `unknown` |
| Migration overwriting source file | Crash can lose sole copy | New generation, force, and publish |
| Rerunning non-idempotent migration | Multiplies conversions repeatedly | Migration ID and source version |
| Old writer dropping unit/time metadata | Loses meaning during rolling upgrade | Compatibility gate |

## 25. Versioned Write and Read Workflow

A write pipeline can execute:

~~~text
Receive source value
       |
       v
Validate dimension + unit/ZoneId
       |
       v
Attach schemaVersion + semanticPolicyVersion
       |
       v
Retain source value and provenance
       |
       v
Compute normalized value per conversion version
       |
       v
Serialize record + checksum
       |
       v
Append and force per commit policy
       |
       v
ACK caller
~~~

When reading:

1. Read format version and verify checksum/framing.
2. Select decoder corresponding to schema version.
3. Read unit code, `ZoneId`, and semantic policy version.
4. Select the version-matched converter/rule set.
5. Normalize only after metadata is verified.
6. Do not mutate historical values during reads.
7. If the version is unsupported, reject or quarantine rather than guessing.

When migrating:

1. Read immutable source generation.
2. Convert using the defined mapping version.
3. Write target generation to temp files/directories.
4. Force and verify checksums, sequences, and invariants.
5. Publish manifest/pointer.
6. Keep source generation per rollback policy.

## 26. Pre-Deployment Checklist

| Question | Required answer |
| --- | --- |
| Does every measured value have a unit code? | Has stable code and dimension |
| Are unit definitions versioned? | Do not alter historical semantics |
| Is the source value retained? | Yes, when audit/recompute is needed |
| Does conversion have precision rules? | Explicit `MathContext`, scale, and rounding mode |
| Are affine/contextual units handled? | Do not misuse linear factors |
| Which type represents event timestamps? | `Instant` for absolute points |
| Do local schedules include `ZoneId`? | Has zone and gap/overlap policy |
| Are `Duration` and `Period` distinguished? | Accurate elapsed/calendar semantics |
| Are business time policies versioned? | History is reproducible |
| How are `tzdb` changes handled? | Separate rules for past events and future schedules |
| Is schema version separated from semantic version? | The two change types are independent |
| Does migration preserve source generation? | Has rollback/fallback |
| Is migration idempotent? | Retries do not convert twice |
| How do old readers/writers stay compatible? | Clear expand-contract plan |
| Do golden fixtures exist? | Tested across versions and time zones |

Preserving data meaning requires storing both the value and the context that created it. For measurements, context includes unit code, dimension, precision, and conversion version. For time, context includes `Instant` or `LocalDateTime` together with `ZoneId`, offset, and applied policies. By separating format version from semantic policy version, retaining source data, and migrating via immutable generations, an application can change schemas, units, and time rules while still explaining historical data and recovering safely.
