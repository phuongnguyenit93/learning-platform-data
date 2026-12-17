# Duplicate Points, Overwritten Fields, and Mismatches from Data Keys

This lesson focuses on how InfluxDB identifies a point and why writes can either merge or split data. Overwrite behavior describes TSM-based InfluxDB OSS 1.x/2.x; InfluxDB 3 is covered separately because its field conflict resolution differs.

## 1. What Makes Up a Point Key?

In InfluxDB 1.x and 2.x, a point's key is measurement + tag set + timestamp. The field set is not part of the key.

~~~text
temperature,site=hcm,device_id=sensor-01 value=31.2 1735689600000000000
~~~

| Component | Example | Part of point key? | Role |
|---|---|---|---|
| Measurement | `temperature` | Yes | Logical grouping of data |
| Tag set | `site=hcm,device_id=sensor-01` | Yes | Indexed series identity/attributes |
| Timestamp | `1735689600000000000` | Yes | Point instant |
| Field set | `value=31.2,quality="good"` | No | Values stored at the point |

In InfluxDB 1.x and 2.x, a series is defined by measurement and tag set; a point is a timestamp position within that series:

~~~text
series key = measurement + tag set
point key  = series key + timestamp
~~~

Field keys and field values do not create additional series and do not make a point an independent record. For instance, `value=31.2` and `quality="good"` can belong to the same point. If another write sends the same measurement, tag set, and timestamp with only the `value` field, InfluxDB still treats it as a write to the existing point.

The tag set is the complete set of key/value pairs, not the tag order in the line protocol line. These two lines have the same key:

~~~text
temperature,site=hcm,device_id=sensor-01 value=31.2 1735689600000000000
temperature,device_id=sensor-01,site=hcm value=31.2 1735689600000000000
~~~

Changing a tag value, adding a tag, dropping a tag, or changing the measurement creates a different series/point. Tags and measurements are case-sensitive; `device_id=sensor-01` and `device_id=Sensor-01` are two distinct values. Omitting `site` altogether also differs from writing `site=hcm`.

## 2. How InfluxDB 1.x and 2.x Handle Duplicate Points

In the TSM model of InfluxDB OSS 1.x and 2.x, when writing a point with the same measurement, tag set, and timestamp as an existing point, InfluxDB takes the union of the old and new field sets:

- Field keys present only in the old point are retained.
- Field keys present only in the new point are added.
- If both field sets share the same field key, the new write's value replaces the old value.

This is intentional behavior. For example, these two requests do not create two points:

~~~text
# First write
device_status,device_id=sensor-01 status="active",temperature=72.5,battery=91i 1735689600000000000

# Second write: same measurement, tag set, and timestamp
device_status,device_id=sensor-01 status="inactive",temperature=73.1 1735689600000000000
~~~

After both writes in InfluxDB 1.x/2.x, the point has a field set equivalent to:

~~~text
device_status,device_id=sensor-01 status="inactive",temperature=73.1,battery=91i 1735689600000000000
~~~

`status` and `temperature` take values from the second write. `battery` remains because the second write did not send that field. This explains two common symptoms:

1. A field value changes even though the application thought it was writing a new event.
2. An old field keeps showing up even after the producer stopped sending it; a write omitting a field does not delete the old field from the point.

### 2.1. A Newer Write Is Not Necessarily a Newer Event

In TSM, “newest value wins” refers to field conflicts among writes sharing the same point key. It does not mean InfluxDB compares two events' timestamps and picks the event with a newer business time. The timestamp is part of the key; processing/write order and storage mechanics decide which field value wins on duplicate keys.

If two producers write concurrently to the same key, do not design business logic around one producer deterministically winning. If event order matters, give each event a distinct key or store history using an append-only model.

### 2.2. Duplicates Can Be Semantically Right or Wrong

Field merging is valid when two complementary components belong to the same sample:

~~~text
weather,station=west temperature=28.4 1735689600000000000
weather,station=west humidity=76.0 1735689600000000000
~~~

If both lines truly represent two attributes of one measurement sample, a single point having both `temperature` and `humidity` is the desired result.

Conversely, if two lines represent two independent events—such as two state transitions on the same device at the same timestamp—merging can lose one state. In that case, the producer must supply a distinguishing component in the key or adopt a suitable append-only model.

## 3. Why Two Writes Accidentally Share the Same Key

### 3.1. Timestamp Rounded Too Coarsely

This is a very common cause. If multiple samples from the same device are sent within one second while the client records timestamps in seconds, samples collide onto the same timestamp. With identical measurement and tag set, they become duplicates.

Example of two samples measured 200 ms apart:

~~~text
temperature,device_id=sensor-01 value=30.1 1735689600
temperature,device_id=sensor-01 value=30.8 1735689600
~~~

If the request specifies `precision=s`, both timestamps represent the exact same second. The second write overwrites the point's `value` field in TSM.

Timestamp granularity must match the API/SDK `precision` parameter:

| Precision | Timestamp unit |
|---|---|
| `ns` | Nanoseconds |
| `us` | Microseconds |
| `ms` | Milliseconds |
| `s` | Seconds |

Same instant examples:

~~~text
# Nanosecond
1735689600123456789

# Millisecond
1735689600123

# Second
1735689600
~~~

Do not send nanosecond numbers while declaring second precision; InfluxDB will read that number as seconds and place the timestamp far outside the expected range. Conversely, sending second timestamps while declaring nanosecond precision puts points near 1970.

InfluxDB 1.x recommends using the coarsest precision possible to reduce processing overhead, balanced against sampling frequency. “Coarsest” does not mean always using seconds. Choose a unit fine enough that two independent events in the same series do not collide on the same timestamp.

### 3.2. Timestamps Generated from Receipt Time Instead of Event Time

When no timestamp is sent, InfluxDB uses the server host's UTC time at receipt. When multiple producers or batches write data, receipt time may not reflect when the sensor actually measured the value. During data replays, a fresh receipt timestamp can also place old data into the present.

Send observed timestamps from the device or application whenever possible. Normalize timezones to UTC and synchronize source clocks with NTP/PTP as required by the system. If device clocks are untrustworthy, record receipt time in a separate field for latency debugging; do not confuse receipt time with the event's key.

### 3.3. Two Producers Sharing the Same Measurement and Tag Set

Suppose two gateways send data for one device:

~~~text
temperature,device_id=sensor-01 value=30.1 1735689600000000000
temperature,device_id=sensor-01 value=30.8 1735689600000000000
~~~

If both readings must be preserved, the current tag set lacks distinguishing metadata. You can add a tag with business meaning and bounded values, such as `gateway=edge-a` or `source=primary`. Before adding a tag, verify whether both sources truly represent two distinct series or merely two duplicate copies of the same event.

Never add a random tag to every retry. Doing so turns a repeated write into a new series, prevents duplicates from merging, and inflates cardinality.

### 3.4. Replays, Retries, or Re-Sent Batches

Retries are necessary to prevent data loss during network disruptions. If a retry sends the exact same measurement, tag set, field set, and timestamp, InfluxDB 1.x/2.x usually yields an idempotent outcome in terms of values. However, if the payload changes between retries, shared field keys can be replaced; if a new timestamp is generated on each retry, one event can appear as multiple points.

Common scenarios:

- A consumer re-reads a message after a timeout and generates a new timestamp instead of using the original event time.
- Two instances process the same message due to misconfigured consumer groups or idempotency locks.
- A backfill job rewrites historical data with a different precision than the initial batch.
- Telegraf or an application runs two outputs writing to the same bucket.
- A batch is resent after a client missed the response, even though the server already processed the first request.

Keep the event timestamp stable across retries. If each business event needs a unique identifier, store `event_id` for application-level reconciliation; remember that an `event_id` field does not participate in the point key.

### 3.5. Inconsistent Tag Sets Split Data Apart

Not all key mismatches cause overwrites. An added or missing tag splits data into two separate series:

~~~text
temperature,device_id=sensor-01 value=30.1 1735689600000000000
temperature,device_id=sensor-01,site=hcm value=30.8 1735689600000000000
~~~

These two lines are not duplicates because their tag sets differ. Queries filtering `site=hcm` will miss the first line; queries grouping by tags can create separate series or rows with missing tag columns. Variations such as `site=HCM`, `site=hcm`, `device=sensor-01`, and `device_id=sensor-01` also produce different keys.

Audit tag key/value normalization across all producers. Standardize key names, casing, value conventions, defaults, and handling of missing tags. Do not insert tags with empty values; in line protocol, empty tag values are not a valid representation of “unknown”.

## 4. Distinguish Duplicate Points from Field Type Errors

A field overwritten by a duplicate key differs from a data type conflict error. A field sharing the same key with an incompatible type can cause writes to be rejected rather than overwritten.

Example:

~~~text
sensor,device_id=sensor-01 temperature=28.5 1735689600000000000
sensor,device_id=sensor-01 temperature=28i 1735689601000000000
~~~

The first line writes `temperature` as a float. The second uses the `i` suffix, making it an integer. In InfluxDB 1.x, a field type cannot change within the same shard; writing a different type into that shard triggers a `field type conflict`. InfluxDB 2.x can also return partial write/schema conflicts when a batch or bucket contains a field in the same series with another type. This is a schema error to fix at the producer, not a way to create a new point.

Line protocol represents numeric types as follows:

~~~text
value=12.5       # float
value=12         # default float in line protocol
value=12i        # integer
value=12u        # unsigned integer
value="12"       # string
value=true       # boolean
~~~

Do not let the same field key alternate between numbers and status strings. If data semantics change, intentionally introduce a new field key or measurement/schema. In InfluxDB 1.x, `SHOW FIELD KEYS FROM measurement` inspects recorded field types; note that type discrepancies across shards can make `SELECT *` queries confusing. In InfluxDB 3 with explicit schemas, fields/tags must match declared types and columns; schema conflicts can be rejected.

Another schema mistake is using the same name for both a tag key and a field key in the same measurement/table. In InfluxDB 1.x, query results may display one column with a `_1` suffix; to disambiguate, use `::tag` or `::field` cast syntax in InfluxQL. In InfluxDB 3 Core, tags and fields become columns in the same table, so duplicate column names cause a column conflict and reject writes. Keep tag and field names distinct from the outset in your schema contract.

## 5. Key Differences in InfluxDB 3

Do not apply the “last write wins” conclusion of InfluxDB 1.x/2.x TSM to InfluxDB 3 Core.

In InfluxDB 3 Core, a point is identified by **table + tag set + timestamp**. Duplicate-key writes merge into one point and combine field sets. However, when multiple writes set the same field key, InfluxDB 3 Core **does not guarantee which value is retained**. Queries can return any of the values, and the persisted long-term value may also be any of the versions. Outcomes depend on write rate, buffers/snapshots, compaction, and—in multi-ingest-node clusters—which node received the write.

Therefore:

- Do not use duplicate writes to update current state in InfluxDB 3 Core.
- Do not add `version=1`, `version=2` fields hoping to make points unique; fields are not part of the key.
- Do not rely on sleeping a few seconds between two writes to enforce ordering; flushes and compaction do not follow fixed delays.
- Use an append-only model: each change is a new point with a unique timestamp, then query the latest point.

Example storing state history:

~~~text
device_status,device_id=sensor-01 status="active",temperature=72.5 1735689600000000000
device_status,device_id=sensor-01 status="active",temperature=73.1 1735689900000000000
device_status,device_id=sensor-01 status="inactive",temperature=73.1 1735690200000000000
~~~

Query the latest state with SQL:

~~~sql
SELECT device_id, status, temperature, time
FROM device_status
WHERE device_id = 'sensor-01'
ORDER BY time DESC
LIMIT 1;
~~~

If you need to filter changes since a business timestamp, you can store an additional `last_change_timestamp` field on each append-only point. This field aids filtering/querying, though by itself it still does not make points unique.

In InfluxDB 3 Enterprise and other InfluxDB 3 products, check the documentation for the exact product/version. Some clustered services attempt to favor the latest write, yet ordering is still not guaranteed if duplicates flush simultaneously. The safe rule for data needing history is append-only.

## 6. Diagnostic Workflow When Fields Are Replaced or Data Splits

### Step 1: Collect the Actual Line Protocol

Capture the final payload sent by the client, not just the object prior to serialization. Record:

- Measurement/table after escaping.
- All tag keys/values after normalization.
- Field keys, values, and data types.
- Original timestamp.
- Precision declared in query parameters, SDK, or Telegraf output.
- Endpoint, bucket/database, RP, and producer identity.
- Event ID, batch ID, retry count, and send time.

Never write tokens, passwords, or auth headers into diagnostic logs. If payloads contain sensitive data, log only keys and data types needed or use anonymized fixtures.

### Step 2: Compute the Point Key for Each Line

Normalize each line into the tuple:

~~~text
(measurement, sorted_tag_set, timestamp_after_precision_conversion)
~~~

Compare two suspected lines. If all three components match, in InfluxDB 1.x/2.x they refer to the same point. If at least one component differs, investigate why data split instead of overwriting.

Example:

| Write | Measurement | Tag set | Timestamp | Conclusion |
|---|---|---|---:|---|
| A | `temperature` | `device_id=sensor-01` | `1735689600000000000` | Key A |
| B | `temperature` | `device_id=sensor-01` | `1735689600000000000` | Same key A |
| C | `temperature` | `device_id=sensor-01,source=edge-a` | `1735689600000000000` | Different key |
| D | `temperature` | `device_id=sensor-01` | `1735689600000000001` | Different key |
| E | `temperature_raw` | `device_id=sensor-01` | `1735689600000000000` | Different key |

### Step 3: Check Timestamps and Precision

Compare the source timestamp against the value after SDK serialization. Check:

1. Is the source timestamp unit ns, us, ms, or s?
2. Does the request/SDK declare the exact same precision?
3. Is anything truncating timestamps to the start of a second, minute, or bucket window?
4. Is current time used on retry instead of the original event timestamp?
5. Are both machines properly time-synced and timezone-aligned?

If many points fall right on second/minute boundaries or timestamps end in many trailing zeros, check timestamp truncation/rounding code and writer precision.

### Step 4: Check Tag Sets and Producers

Compare post-serialization tag sets across producers. Look for differences:

- Missing tags on some lines.
- One producer using `device`, another using `device_id`.
- Different casing or whitespace in tag values.
- One producer adding `source`, `region`, or `tenant` while another omits them.
- Two instances processing the same event, or Telegraf running two outputs feeding the same target.

Check `SHOW TAG KEYS` for the measurement and query by individual tag values to spot split series. To inspect existing series, use `SHOW SERIES` with appropriate tag predicates; avoid listing all series unrestricted on high-cardinality systems.

InfluxQL example on InfluxDB 1.x:

~~~sql
SHOW TAG KEYS FROM "temperature"
SHOW SERIES FROM "temperature" WHERE "device_id" = 'sensor-01'
~~~

### Step 5: Check Field Sets and Field Types

In InfluxDB 1.x:

~~~sql
SHOW FIELD KEYS FROM "device_status"

SELECT *
FROM "telemetry"."autogen"."device_status"
WHERE "device_id" = 'sensor-01'
  AND time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
~~~

In InfluxDB 2.x, query the bucket with Flux:

~~~flux
from(bucket: "telemetry")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:01:00Z)
  |> filter(fn: (r) => r._measurement == "device_status")
  |> filter(fn: (r) => r.device_id == "sensor-01")
  |> keep(columns: ["_time", "_measurement", "_field", "_value", "device_id"])
~~~

Flux usually represents each field as a separate row with `_field` and `_value`. Therefore, a single point with three fields appears as three rows in long-format Flux output; do not mistake that for three duplicate points.

Match field types against line protocol. If requests fail with field type conflicts, inspect old and new types in the same measurement/series/shard or bucket schema.

Never work around type conflicts by randomly altering timestamps; that only hides schema inconsistency.

### Step 6: Distinguish Producer, Ingest, and Query Bugs

| Indicator | First place to inspect |
|---|---|
| Raw payload already contains duplicate timestamps | Producer, scheduler, clock, or retries |
| Payloads differ yet share identical keys | Producer field set and key generation logic |
| Payloads have differing tag sets | Tag/schema normalization in producer |
| Server reports partial write/type conflict | Field types, schema, and shard/bucket |
| Bucket has data, dashboard misses it | Query filters, time range, tags, DBRP/bucket |
| InfluxDB 3 returns unstable duplicate values | Append-only design; do not rely on overwrites |

A successful HTTP response only indicates the request was accepted under the endpoint's rules. It does not prove the application created an independent point as expected. Always inspect point keys and query results.

## 7. Remediation by Root Cause

### 7.1. If Two Independent Events Merged in InfluxDB 1.x/2.x

Choose a strategy to make the keys of the two events distinct:

**Use sufficiently fine event timestamps.** If two samples genuinely occurred at different times, send real timestamps with adequate precision. Never round to seconds if a device can emit multiple samples per second.

**Add a meaningful distinguishing tag.** For instance, `source=edge-a` and `source=edge-b` if separate series are required for two sources. InfluxDB 2.x docs also suggest adding a unique tag or incrementing timestamps to keep two duplicate values separate. However, random per-event tags raise cardinality and can create inconsistent point schemas. Add a tag only when it is genuinely a queryable analytical dimension.

**Use separate measurements when data semantics differ.** Never overload one measurement with two event types having different schemas/meanings just to avoid collisions.

**Use a dedicated event store if every event requires UUID identity and lookup by event ID.** You can store UUIDs as fields for reconciliation, keeping in mind fields do not alter TSM point keys. If every UUID must be guaranteed an independent record, design an appropriate InfluxDB key or use an event storage system with suitable primary keys.

### 7.2. If Old Fields Persist After New Writes

In TSM, writes omitting a field do not delete the old field. If the goal is updating the same point, send the complete intended field set and recognize omitted fields remain. If the goal is removing an erroneous point completely, perform a narrowly scoped delete and rewrite the complete point under controlled procedures.

Overwritten field values cannot be recovered merely by querying InfluxDB. Retrieve them from the original source, event logs, message queues, backups, or pre-overwrite exports. Once accurate data is verified, repair affected points.

When repairing existing data:

1. Identify the exact bucket/database, RP, measurement, tag set, and timestamp.
2. Export/back up affected data before deleting or rewriting.
3. Identify other fields on the same point so valid data is not accidentally wiped.
4. Use the narrowest delete predicate/time range supported by the system.
5. Rewrite the complete point with accurate timestamp, precision, and field types.
6. Re-query and compare against source records.

### 7.3. If Tag Sets Are Inconsistent

Fix the shared tag normalizer across producers. Establish a schema contract for measurements, tag keys, tag value formatting, and field types. For example, require all producers to use lowercase `device_id`, `site`, and `source`. For historical data already split across multiple series, query/reconcile and decide whether to rewrite or retain history; fixing producers alone will not merge old series automatically.

### 7.4. If Precision Was Wrong

Fix it directly where serialization or API declaration occurs:

~~~bash
# Timestamp in milliseconds:
curl --request POST \
  "http://localhost:8086/write?db=telemetry&precision=ms" \
  --data-binary 'temperature,device_id=sensor-01 value=30.8 1735689600123'
~~~

Never convert timestamps twice. If the app already converted `time.Time` to nanoseconds, do not multiply by `1_000_000` again or declare `precision=ms`. Write unit tests for epoch conversion and integration tests using a known timestamp.

### 7.5. If Running InfluxDB 3

Switch from in-place updates to append-only. Each change gets its own timestamp; query current state using `ORDER BY time DESC LIMIT 1` or an equivalent selector. To retain when the change occurred for “changed since” queries, store `last_change_timestamp` as an extra field on each point.

Never use a `version` field as a key. If events sharing the same physical instant must remain separate, consider an appropriate distinguishing tag, high-resolution monotonic timestamps, or an event log system with dedicated IDs. When using per-event unique tags, evaluate tag value counts, index/schema size, and query impact. Avoid relying on sleep intervals between writes to force overwrites.

## 8. Designing Producers to Avoid Duplicates and Data Loss

A sound producer ensures three properties:

1. **Stable timestamps:** retries for the same event always reuse the initial event timestamp.
2. **Stable tag sets:** the same series type always uses consistent tag keys and value conventions.
3. **Intentional payloads:** fields within one point genuinely describe a single observation; never use fields to differentiate events that must be stored separately.

Example producer event:

~~~json
{
  "event_id": "evt-7f31",
  "device_id": "sensor-01",
  "observed_at": "2025-01-01T00:00:00.123Z",
  "temperature": 30.8
}
~~~

On retry, preserve `observed_at` and `event_id`. You can log `event_id` to trace duplicate transmissions, remembering that storing `event_id` as a field does not separate points. Promote `event_id` to a tag only when distinct keys are truly required and cardinality impact has been assessed; unique per-point event IDs can cause cardinality to explode in InfluxDB 1.x/2.x.

With Telegraf, inspect output precision, timestamp-modifying processors, aggregators, and plugins that can emit multiple measurements in one interval. If Telegraf reads from a message queue, verify message timestamps survive parsers/processors. If two outputs write to the same bucket, verify whether it is intentional or a duplicate config.

With SDKs, prefer APIs accepting strongly typed timestamps (`time.Time`, `Instant`, `DateTimeOffset`) and matching precision declarations. Avoid string-concatenating timestamps or scaling epochs with unchecked multiplications.

## 9. Hands-On Example: Reproducing and Fixing Duplicates

### Scenario

A gateway sends two temperature readings within one second. The client converts timestamps to seconds and sends `precision=s`.

~~~text
temperature,site=hcm,device_id=sensor-01 value=30.1 1735689600
temperature,site=hcm,device_id=sensor-01 value=30.8 1735689600
~~~

In InfluxDB 1.x/2.x, both lines share the same key. Queries return one point with `value=30.8`; `30.1` is no longer a field value of that point.

### Diagnosis

1. Pull both raw payloads from gateway logs.
2. Confirm measurement is `temperature`.
3. Compare tag sets; both share `site=hcm,device_id=sensor-01`.
4. Compare timestamps; both equal `1735689600`.
5. Confirm the request declares `precision=s`.
6. Conclude two independent samples were collapsed onto the same point key.

### Fix

If the source has millisecond timestamps, keep millisecond timestamps and declare `precision=ms`:

~~~text
temperature,site=hcm,device_id=sensor-01 value=30.1 1735689600123
temperature,site=hcm,device_id=sensor-01 value=30.8 1735689600323
~~~

Because the two points have different timestamps, TSM stores them separately. On InfluxDB 3, an append-only pattern with unique timestamps is likewise the right choice; never write two states to the same timestamp expecting the last value to win.

## 10. Quick Decision Table

| Symptom | Key check | Expected behavior in TSM 1.x/2.x | Resolution |
|---|---|---|---|
| Field value changed | Measurement, tag set, timestamp identical | Matching field takes new write's value | Check retries, producer, and timestamps |
| Old field still remains | Same key, new write omits old field | Old field retained in union | Send complete field set or controlled delete/rewrite |
| Two series exist for same device | Tag sets differ | Two separate series | Standardize tag keys/values |
| Two samples in one second become one | Timestamp rounded to seconds | Duplicate point | Use precision matching sample rate |
| Write rejected | Field in same series has different type | Type conflict/schema error | Standardize field types |
| InfluxDB 3 returns unstable duplicate values | Same table, tag set, timestamp | Overlapping field has no deterministic winner | Append-only, unique timestamps |
| Added version field yet value still lost | Fields are not part of point key | Still a duplicate | Change timestamp/tag key or data model |

## 11. Things Never to Do

- Do not insert short sleeps hoping one write deterministically beats an earlier write, especially in InfluxDB 3.
- Do not add `version`, `retry_count`, or `event_id` fields expecting them to make points unique.
- Do not change timestamps to current time on every retry; that creates new records for the same event.
- Do not add random tags to each send to evade duplicates; cardinality and queryability will degrade.
- Do not arbitrarily switch a field between float and string or integer to represent states.
- Do not assume a successful write means data was written as a separate point.
- Do not drop an entire measurement or series just to fix one point without assessing blast radius.

## 12. References

- [InfluxDB OSS v1 — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — point identity, field set union, and handling duplicate fields.
- [InfluxDB OSS v1 — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — line protocol, duplicate points, duplicate tag/field keys, and data types.
- [InfluxDB OSS v1 — Line protocol tutorial](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_tutorial/) — timestamp precision and per-shard field types.
- [InfluxDB OSS v2 — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — field set union, duplicate field values, adding tags, or incrementing timestamps to keep points separate.
- [InfluxDB OSS v2 — Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — line protocol components, timestamps, and duplicate keys.
- [InfluxDB OSS v2 — Troubleshoot issues writing data](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — partial writes, field type conflicts, and retention violations.
- [InfluxDB OSS v2 — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — tag/field selection and cardinality impact.
- [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — non-deterministic duplicate points and append-only patterns.
- [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — column limits and tag/field naming rules.
- [InfluxDB 3 Clustered — Optimize writes](https://docs.influxdata.com/influxdb3/clustered/write-data/best-practices/optimize-writes/) — duplicate writes, write ordering, and flushing.
