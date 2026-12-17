# Duplicate keys and the impact of changing tags or timestamps

> **Chapter:** Line Protocol. **Scope:** How InfluxDB identifies a data point, handles writes with duplicate identities, and the consequences of changing tags or timestamps. This lesson compares InfluxDB 1.x, InfluxDB 2.x OSS/TSM, and InfluxDB 3 Core. HTTP v3 examples use InfluxDB 3 Core; v1/v2 syntax is labeled by corresponding API.

When an agent resends the same CPU sample after a timeout, or a sensor transmits the same reading twice, InfluxDB may treat the subsequent write as a **duplicate point**. In InfluxDB 1.x and 2.x OSS, the fields from both writes are merged and colliding field keys are overwritten by the newer write. In InfluxDB 3 Core, non-conflicting fields are still merged, yet colliding field values have **no guaranteed write-order winner**. A minor change in a tag or timestamp gives the point a different identity, potentially creating a new series or adding a new point.

To avoid losing data or spawning two unwanted series, understand the exact identity key before modifying any payload.

## 1. Learning objectives

After this lesson, you will be able to:

1. Determine a point's identity key from measurement/table, full tag set, and timestamp.
2. Predict the outcome when rewriting a point with the same key and identical or different field sets.
3. Distinguish duplicate point behavior between InfluxDB 1.x/2.x OSS and InfluxDB 3 Core.
4. Explain why changing a tag value/key creates a different series or tag set, whereas changing a timestamp creates another point within the same series.
5. Choose approaches for retries, corrections, backfills, and simultaneous events without relying on unsafe overwrites.
6. Verify consequences with line protocol examples and version-appropriate queries.

## 2. Identifying key of a data point

### 2.1. What makes up a point?

Example:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4,humidity_pct=61.2 1735689600000000000
~~~

| Component | Example | Role |
| --- | --- | --- |
| Measurement (InfluxDB 1.x/2.x) or table (InfluxDB 3) | `temperature` | Groups data of the same kind |
| Tag set | `site=plant-a,device=sensor-01` | Identifies source and classification dimensions |
| Field set | `temp_c=25.4,humidity_pct=61.2` | Measured values at that instant |
| Timestamp | `1735689600000000000` | Measurement instant, here in Unix nanoseconds |

In the line protocol model, a point has one measurement/table, one tag set, one field set, and at most one timestamp. Tag keys and tag values are strings; field values may be numbers, booleans, or strings. The timestamp is Unix time interpreted per the write API/client precision.

### 2.2. Point key

To compare two writes, normalize the components as follows:

~~~text
point identity = measurement/table
               + full tag set
               + timestamp
~~~

Where:

- **Measurement/table** must match, including letter case.
- **Full tag set** must match: exact same tag keys and exact same values. Tag write order in line protocol does not alter the meaning of the tag set.
- **Timestamp** must represent the exact same instant at the same precision after the API interprets units.

**The field set does not participate in point identity.** Changing a field value, adding a field, or omitting a field in a new write does not create an independent point if measurement/table, tag set, and timestamp remain identical.

For example, the three lines below share the same point key:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000000000
temperature,device=sensor-01,site=plant-a humidity_pct=61.2 1735689600000000000
temperature,site=plant-a,device=sensor-01 temp_c=25.7,humidity_pct=61.2 1735689600000000000
~~~

The second line reorders tags; the third line alters a field value and adds another field. All still point to the same point identity.

### 2.3. Point key vs. series key

The traditional series key in InfluxDB 1.x/2.x TSM is the combination **measurement + tag set**. Timestamp identifies each point along that series.

~~~text
temperature + site=plant-a,device=sensor-01
  |
  +-- time=10:00:00 -> point A
  +-- time=10:00:10 -> point B
  +-- time=10:00:20 -> point C
~~~

Therefore:

- Changing the tag set can create a different series key.
- Keeping the tag set while changing the timestamp creates a new point on the same series.
- Keeping both tag set and timestamp while changing the field set remains the same point identity.

In InfluxDB 3 Core, a point is identified by **table + tag set + timestamp**. The measurement concept from earlier generations corresponds to a table in Core; internal storage has changed, yet the point identity principle in line protocol remains clear.

## 3. What happens on duplicate point writes?

### 3.1. InfluxDB 1.x and InfluxDB 2.x OSS/TSM

In standard TSM editions, if two writes share the same measurement, tag set, and timestamp:

1. InfluxDB merges (unions) the old field set and new field set.
2. Fields present only in the earlier write remain.
3. If the same field key appears in both writes, **the newer write's value is used**.

Example first write:

~~~text
web,host=api-01,region=ap-southeast-1 first_byte_ms=24.0,dns_lookup_ms=7.0 1735689600000000000
~~~

Second write sharing the same measurement, tag set, and timestamp, sending only one field:

~~~text
web,host=api-01,region=ap-southeast-1 first_byte_ms=15.0 1735689600000000000
~~~

Logical result in InfluxDB 1.x/2.x:

~~~text
web,host=api-01,region=ap-southeast-1 first_byte_ms=15.0,dns_lookup_ms=7.0 1735689600000000000
~~~

`first_byte_ms` is updated from `24.0` to `15.0`; `dns_lookup_ms` is preserved because the second write did not mention it. Omitting a field from a new payload **does not delete the old field**.

Crucial note: "newer value wins" refers to the **order in which writes are processed**, not that a larger timestamp automatically wins. Replaying an old sample after a corrected sample with the same point identity can revert the field value back to stale data in TSM.

### 3.2. InfluxDB 3 Core

In InfluxDB 3 Core, the same table, tag set, and timestamp still form a single point identity. Field sets of duplicate writes are merged. However, if two writes set **the same field key to different values**, Core **does not guarantee which value is kept**. Queries may return either version, and either value may be persisted long-term.

Example:

~~~text
device_status,device_id=sensor-01 status="active",temperature=72.5 1700000000000000000
device_status,device_id=sensor-01 status="inactive",temperature=73.1 1700000000000000000
~~~

Both lines share the same point identity. Never assume the second line is guaranteed to become the final state. Waiting a few seconds between requests also creates no overwrite-order guarantee in Core; the outcome depends on buffers, snapshots, compaction, and—in multi-ingester deployments—which node received the data.

**Do not use duplicate overwrites in InfluxDB 3 Core to maintain a "last value" record.** Write each change as an append-only point with its own timestamp, then query the latest record.

### 3.3. Comparing behavior across versions

| Behavior for same point identity | InfluxDB 1.x OSS | InfluxDB 2.x OSS/TSM | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Field only in earlier write | Kept in merged field set | Kept | Field sets are merged |
| New previously unseen field | Added | Added | Added |
| Same field key with different values | Newer write's value wins | Newer write's value wins | No guarantee which value wins |
| Using overwrite to update latest state | Usable with write-order awareness | Usable with write-order awareness | Unsafe; use append-only |
| Adding a `version` field to distinguish writes | Does not create a new point | Does not create a new point | Does not create a new point |

This table covers InfluxDB OSS/TSM and InfluxDB 3 Core per their respective documentation. Do not generalize Core's overwrite rules to all InfluxDB 3 products; check the exact edition and version deployed.

## 4. Impact of changing tags

### 4.1. Changing a tag value creates a different tag set

First write:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000000000
~~~

Next write changes `device`:

~~~text
temperature,site=plant-a,device=sensor-02 temp_c=25.7 1735689600000000000
~~~

Although measurement and timestamp match, the tag set differs because `device=sensor-01` became `device=sensor-02`. These are **two distinct point identities**, and in the TSM series-key model they are also two separate series. InfluxDB does not automatically recognize this as "renaming" sensor-01 to sensor-02; historical data remains attached to the old tag value.

### 4.2. Adding or removing a tag also changes the tag set

~~~text
# Old point: no firmware tag
temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000000000

# New point: adds firmware tag
temperature,site=plant-a,device=sensor-01,firmware=v2 temp_c=25.4 1735689600000000000
~~~

These are two distinct tag sets: one has two tag pairs, the other adds `firmware=v2`. Do not treat an omitted tag as an empty value; when a tag is absent, the tag set actually lacks that pair. Therefore, matching timestamp and field still do not make these two lines duplicate points.

### 4.3. Consequences of changing tags

- **Increases series key count:** a new tag value or new tag combination can create a new series in TSM/TSI.
- **Splits query results:** queries with `GROUP BY device`, `GROUP BY site`, or tag filters separate old and new values.
- **Does not migrate historical data:** new tags apply only to points written with the new tag set. Old points keep their old tags.
- **Can produce inconsistent schemas:** if some points carry tag `firmware` while others omit it, query results may show nulls or split groups.
- **Changes cardinality:** tags with near-unique values like request IDs, UUIDs, or timestamps can rapidly inflate tag sets; impact depends on engine and workload.

If `host=web-01` is changed to `host=web-01a`, dashboards filtering `host=web-01` will not automatically show new data. Update queries/dashboards, or run a controlled data migration if old and new history must share one logical identity.

### 4.4. When is changing a tag the right choice?

Changing a tag is right when the **identity or classification dimension genuinely changes**: a sensor is replaced with a different physical unit, a machine moves sites, an interface is re-identified, or the system needs to separate two measurement sources. When merely correcting a wrong measurement value, do not change a tag to dodge duplicate points; doing so creates a new series and fragments the data.

If you change a tag solely to keep two records at the same timestamp in InfluxDB 1.x/2.x, adding a distinguishing tag works, but understand the trade-off: the schema gains a new dimension, series keys grow, and queries must account for that tag. Do not attach random tags to routine metric samples unless individual event separation is truly required.


## 5. Impact of changing timestamps

### 5.1. A new timestamp creates a new point on the same series

Keep measurement and tag set fixed, change timestamp:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000000000
temperature,site=plant-a,device=sensor-01 temp_c=25.7 1735689660000000000
~~~

Both lines share series key `temperature + site=plant-a,device=sensor-01` yet have two different timestamps, so they are **two separate points**. Advancing the timestamp is the natural way to store consecutive readings over time.

Rewriting the exact timestamp of an old sample triggers the duplicate point case in section 3. Therefore, late-arriving data or retries must preserve the original event timestamp; do not assign current wall-clock time to an old reading when preserving accurate history is the goal.

### 5.2. Omitting timestamp: server assigns receive time

Timestamp is an optional part of line protocol. When omitted, InfluxDB uses the receiving server's UTC system time. Example:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4
~~~

Each resend of that line can receive a different timestamp. If a client retries after a timeout when the server already recorded the first write, the retry may become a **new point** because the server-assigned timestamp changed. In that case, retries are no longer idempotent by point identity.

For metrics with a clear observation instant, send the sample's timestamp. For events, distinguish `event_time` (when the event occurred) from `received_at` (when InfluxDB ingested it); if both are required, store `event_time` as the point timestamp and `received_at` as a field or suitable metadata.

### 5.3. Timestamp precision can cause two measurements to collide

Timestamps are transmitted as Unix integers and must be interpreted with the matching precision. The two values below represent the same instant:

~~~text
1735689600                 # epoch seconds
1735689600000000000        # epoch nanoseconds
~~~

Yet only when the write request declares the right unit. For example, sending `1735689600` when the API expects nanoseconds places the stored instant near the Unix epoch instead of 2025. Conversely, sending nanosecond integers while declaring seconds exceeds valid timestamp bounds or gets rejected.

Another case: a source emits two events 300 microseconds apart, yet the client rounds both to the same millisecond. After precision conversion, both points carry identical timestamps. If their tag sets also match, they become duplicate points. Consequences:

- In InfluxDB 1.x/2.x, colliding field names can be overwritten by the later write; non-colliding fields are merged.
- In InfluxDB 3 Core, colliding field names have no guaranteed overwrite order.
- One measurement may no longer be observable as an independent point.

Use precision fine enough to separate readings that need separation, and declare precision explicitly in the write API/SDK. Adding digits to a timestamp does not manufacture clock accuracy; it only preserves the resolution the source actually provides.

### 5.4. Does changing timestamp change the series key?

| Change | Series key (TSM) | Point identity | Result |
| --- | --- | --- | --- |
| Same measurement/tags, different timestamp | Unchanged | Different | Adds a new point to the same series |
| Same measurement/tags/time, different field value | Unchanged | Same | Duplicate point; resolution depends on engine |
| Same measurement/time, different tag value | Different | Different | New point on a different series |
| Same tags/time, different measurement | Different | Different | New point in another measurement/table |
| Same epoch value with different declared precision | May differ due to different interpreted time | Usually different | Data can land at the wrong time |

Compare the **API-interpreted instant**, not merely the raw digit string at the end of line protocol.

## 6. Distinguishing duplicate points from duplicate key names

"Duplicate keys" is sometimes confused with **a tag key and a field key sharing the same name**. These are two distinct issues:

- Duplicate point: same measurement/table, tag set, and timestamp; field sets are merged per engine rules.
- Duplicate key name: a schema uses the same name for both a tag key and a field key, such as tag `location` and field `location`. This is a naming/column-representation problem, not two points sharing identity.

In InfluxDB 1.x documentation, if a measurement has a tag key and field key with the same name, query outputs may display one column with a `_1` suffix (e.g., `location` and `location_1`). You may have to disambiguate using `::tag` and `::field` syntax in InfluxQL. To avoid confusion and client/version discrepancies, **never reuse the same name for a tag key and a field key** within one measurement/table.

Confusing design example:

~~~text
environment,location=warehouse-1 location="north wing",temperature_c=25.4
~~~

Here `location` is both a tag key and a field key. Pick role-clear names instead:

~~~text
environment,site=warehouse-1 location_name="north wing",temperature_c=25.4
~~~

`site` is a tag for filtering/grouping, while `location_name` is a descriptive field.

## 7. Designing safe write patterns by goal

### 7.1. Retrying a previously sent metric sample

If a client receives no write API response, it may not know whether the server recorded the data. For stable retries:

1. Preserve the exact measurement/table, full tag set, timestamp, and field values of the original sample.
2. Use the same precision and target database/bucket.
3. Never change tags or generate a new timestamp just because the previous attempt timed out.
4. If the payload was recomputed with different field values, treat it as a **correction**, not an identical retry.

In InfluxDB 1.x/2.x OSS, retrying the same point identity with identical field values normally leaves data semantics unchanged; if field values differ, the newer write can overwrite colliding fields. In InfluxDB 3 Core, retrying an identical payload resends the same point, yet **do not rely on retries to fix changed field values** because overwrites are non-deterministic.

### 7.2. Correcting a historical value

Suppose temperature at 10:00 was written as `25.4`, and the device later confirms the true value was `24.9`.

- With InfluxDB 1.x/2.x TSM, you can rewrite the same measurement, tag set, and timestamp with `temp_c=24.9` to update that field. Other fields on the point remain preserved if omitted from the correction write.
- With InfluxDB 3 Core, do not rely on overwriting the same point expecting the corrected value to win. Choose an append-only correction workflow or a delete/rewrite procedure supported by your edition and operations; do not assume a new line protocol write lacking a field deletes that field.

If a correction sends only `temp_c`, the existing `humidity_pct` field is not deleted under TSM's union model. If the goal is to replace the entire point, verify the version's delete/rewrite policy before acting; never assume a line protocol write omitting a field deletes it.

### 7.3. Storing latest state in InfluxDB 3 Core

For device state that changes over time, write each state transition as a point with its own timestamp:

~~~text
device_status,device_id=sensor-01 status="active",temperature=72.5 1700000000000000000
device_status,device_id=sensor-01 status="active",temperature=73.1 1700000300000000000
device_status,device_id=sensor-01 status="inactive",temperature=73.1 1700000600000000000
~~~

All three points share the same table and tag set, yet have distinct timestamps. Query the latest state with SQL:

~~~sql
SELECT device_id, status, temperature, time
FROM device_status
WHERE device_id = 'sensor-01'
  AND time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 1;
~~~

Or use InfluxQL on a supporting endpoint:

~~~sql
SELECT LAST(status), LAST(temperature)
FROM device_status
WHERE device_id = 'sensor-01'
  AND time >= now() - 7d
GROUP BY device_id;
~~~

The timestamp must be **when the event actually occurred**. If state transitions share the same timestamp due to source resolution limits, disambiguate events at the source or use a deliberate identifier. Do not artificially bump timestamps without evaluating the impact on ordering and business timing.

### 7.4. Multiple events sharing the same event time

Two events can occur at the exact same timestamp at the supported resolution, such as two button presses within the same millisecond. Options for handling this:

| Approach | How it works | Trade-off |
| --- | --- | --- |
| Increase timestamp resolution | Keep microseconds/nanoseconds if the source supplies them | Does not help if the source clock has coarser resolution |
| Add an event ID tag | Each event carries a distinguishing tag value so point identity differs | Increases tag cardinality; use selectively for events, never attach UUIDs to routine metrics |
| Adjust timestamps systematically | Produce distinct timestamps within a tiny bounded offset | Alters represented timestamp; use only if business rules allow and original event time can be kept |
| Store event ID as a field | Allows querying event ID upon read | Does **not** alter point identity; two key-colliding points are still duplicates |

Specifically in InfluxDB 3 Core, adding a `version`, `sequence`, or `event_id` field does **not** create a new point if table, tags, and timestamp remain identical. The new field still belongs to the same point and may merge/overwrite under duplicate rules. If an event ID must participate in identity in InfluxDB, it must be part of the tag set or the timestamp must differ; choosing a tag requires weighing cardinality and query cost.

### 7.5. Using a unique tag to preserve duplicates in TSM

InfluxDB 2.x docs describe adding an optional tag with unique values to turn two timestamp-colliding points into two distinct tag sets:

~~~text
web,host=api-01,region=ap-southeast-1,uniq=1 first_byte_ms=24.0,dns_lookup_ms=7.0 1559260800000000000
web,host=api-01,region=ap-southeast-1,uniq=2 first_byte_ms=15.0 1559260800000000000
~~~

Both points are preserved, though their schemas differ because the second point carries a different `uniq` tag. Queries and `GROUP BY` clauses must account for this tag. This technique is for cases where **two separate points are genuinely required**, not a default way to avoid duplicates. For periodic metrics, accurate timestamps and stable tags are preferable.

### 7.6. Field for tracking change timestamps in Core

When filtering records modified since a given point in time, InfluxDB 3 Core suggests storing an additional `last_change_timestamp` field alongside the point timestamp:

~~~text
device_status,device_id=sensor-01 status="active",last_change_timestamp=1700000000000000000i 1700000000000000000
device_status,device_id=sensor-01 status="inactive",last_change_timestamp=1700000600000000000i 1700000600000000000
~~~

Query:

~~~sql
SELECT device_id, status, time
FROM device_status
WHERE last_change_timestamp >= 1700000000000000000
ORDER BY time DESC;
~~~

This field helps filter by change timestamp, yet it is still not part of point identity. Each state in the example has its own timestamp, keeping writes append-only.


## 8. Hands-on test for duplicate points on InfluxDB 3 Core

This lab uses InfluxDB 3 Core running at `http://localhost:8181`, `curl`, and a read/write token in the `INFLUX_TOKEN` environment variable. Run against a test database; never execute deliberate conflicting writes in a production database.

### Step 1. Write the initial point

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=duplicate_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'web,host=api-01 first_byte_ms=24.0,dns_lookup_ms=7.0 1735689600000000000'
~~~

The point has table `web`, tag set `host=api-01`, two fields, and the specified timestamp. The v3 Core API uses explicit `precision=nanosecond` so the server interprets the epoch integer accurately.

### Step 2. Rewrite the same point identity with only one field

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=duplicate_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'web,host=api-01 first_byte_ms=15.0 1735689600000000000'
~~~

Both requests share the same table, tag set, and timestamp. Field `dns_lookup_ms` appeared only in the first write; field `first_byte_ms` conflicts. Core merges field sets, yet does not guarantee whether the final `first_byte_ms` will be `24.0` or `15.0`. The aim of this step is recognizing the risk, not verifying a deterministic winner.

### Step 3. Change a tag, then change the timestamp

~~~bash
# Same timestamp, but adds region tag: different tag set, different point identity.
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=duplicate_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'web,host=api-01,region=ap-southeast-1 first_byte_ms=16.0 1735689600000000000'

# Same initial tag set, but new timestamp: new point on the old series.
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=duplicate_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'web,host=api-01 first_byte_ms=17.0,dns_lookup_ms=6.0 1735689600000000001'
~~~

Starting from an empty database and assuming all four requests succeed, there will be three point identities:

1. `web + host=api-01 + time=1735689600000000000` (the first two writes share identity).
2. `web + host=api-01,region=ap-southeast-1 + time=1735689600000000000` (new tag set).
3. `web + host=api-01 + time=1735689600000000001` (new timestamp).

There were four requests yet only three point identities. That is the difference between **send count** and **point count**.

### Step 4. Read the written points

~~~bash
influxdb3 query \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database duplicate_lab \
  "SELECT time, host, region, first_byte_ms, dns_lookup_ms
   FROM web
   WHERE time >= '2025-01-01T00:00:00Z'
     AND time < '2025-01-01T00:00:01Z'
   ORDER BY time, host, region"
~~~

Expected structural result is rows distinguished by tag set or timestamp. The first two writes sharing identity are stored as one point; do not expect a specific `first_byte_ms` value since Core does not guarantee overwrite order. Because the `region` column was absent on the initial point, results may show null/empty for that row depending on output format.

**What to observe:** changing a tag adds a new group/series; changing a timestamp adds a new point on the existing tag group; changing a field value at the same key does not add a point. Inspect actual timestamp and tag set values in the query output rather than inferring from request count.

## 9. Decision table: keep the key or create a new key?

| Need | Suitable write pattern | Why |
| --- | --- | --- |
| Retry a sent payload when server receipt is unknown | Resend exact same measurement/table, tags, timestamp, precision, and field values | Preserves point identity; avoids creating extra points from new timestamps |
| Update an existing field in InfluxDB 1.x/2.x TSM | Rewrite same identity, only when union/last-write-wins rules are acceptable | Colliding field is replaced by newer write; other fields are kept |
| Update state in InfluxDB 3 Core | Write new point with distinct event timestamp; query latest | Duplicate overwrite is non-deterministic |
| Store two different readings sharing the same timestamp | Increase resolution if source supports it; if still colliding, use a deliberate distinct identifier | Must create distinct point identities while still reflecting business truth |
| Machine or sensor genuinely changes identity | Use new tag value and manage query/history transition | New data belongs to a new series/tag set |
| Fix only a field value without changing measurement source | Keep tag set and timestamp; apply correction per engine rules | Avoids creating a new series merely to dodge duplicates |
| Add a field to record a new version of the same point | Do not use a field as a key | Fields do not participate in point identity |

## 10. Diagnosing common symptoms

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Sent two requests yet query shows only one point | Both requests share measurement/table, full tag set, and timestamp | Compare the three identity components; field sets do not make new points |
| Old field remains even though later write omitted it | InfluxDB 1.x/2.x merges field sets | Compare fields in before/after payloads; omitting a field is not a delete command |
| Field value after retry reflects wrong order | Stale retry wrote after newer data in TSM; or Core had non-deterministic overwrite | Compare payloads and processing timestamps; avoid duplicate overwrites in Core |
| Data split across two series | Tag value/key changed or tag set has missing/extra tags | Inspect all tag keys/values, not just one tag |
| Dashboard misses new data | Dashboard still filters on old tag value | Check filters, group by, and tag value spelling |
| Two closely spaced events collapse into one point | Timestamps rounded to same precision with identical tag sets | Compare epochs after converting to a common unit |
| Retried data appears as a new point at current time | Payload omitted timestamp so server assigned a new receive time | Send original event timestamp and explicit precision |
| Write fails when correcting a field | Same field key with different data type, e.g., float to string | Inspect schema field types; duplicate points cannot change field types |
| Query shows `location` and `location_1` columns | InfluxDB 1.x has tag key and field key with identical names | Rename schema keys or use `::tag`/`::field` syntax |

### Pre-release checklist for schema or retry changes

- [ ] Verified measurement/table and full tag set of payloads.
- [ ] Verified whether timestamp represents event time or receive time.
- [ ] Verified precision units in both client and write API.
- [ ] Confirmed duplicate behavior for the exact engine: TSM vs. InfluxDB 3 Core.
- [ ] When changing tags, assessed new series creation and impact on queries/dashboards.
- [ ] When changing timestamps, verified the new point reflects the true business instant.
- [ ] Not relying on `version` or `event_id` fields as if they automatically create distinct point identities.
- [ ] For Core, using append-only writes for state transitions requiring ordered history.

## 11. Self-check exercises

### Exercise 1 — Same tags, same timestamp, different fields

Two writes:

~~~text
cpu,host=web-01 usage_user=12.0,usage_system=3.0 1735689600000000000
cpu,host=web-01 usage_user=15.0 1735689600000000000
~~~

How many point identities are there? What happens to the two fields?

**Answer:** One point identity because measurement, tag set, and timestamp match. `usage_system` appears only in the first write; `usage_user` conflicts. InfluxDB 1.x/2.x OSS merges both field sets and keeps the `usage_user` value from the newer write. InfluxDB 3 Core merges field sets yet does not guarantee the final value of `usage_user`.

### Exercise 2 — Changing a tag value

~~~text
cpu,host=web-01 usage_user=12.0 1735689600000000000
cpu,host=web-02 usage_user=12.0 1735689600000000000
~~~

Are these two lines duplicates?

**Answer:** No. Their tag sets differ (`host=web-01` vs. `host=web-02`), so their point identities differ; in the TSM model they belong to two separate series keys.

### Exercise 3 — Changing the timestamp

~~~text
cpu,host=web-01 usage_user=12.0 1735689600000000000
cpu,host=web-01 usage_user=13.0 1735689600000000001
~~~

Are these two lines in the same series? Are they the same point?

**Answer:** Same series key because measurement and tags are unchanged; two distinct points because the timestamps differ.

### Exercise 4 — Does adding an ID field resolve duplicates in Core?

~~~text
device_status,device_id=sensor-01 status="active",version=1i 1700000000000000000
device_status,device_id=sensor-01 status="inactive",version=2i 1700000000000000000
~~~

Why does `version` not turn these two lines into two points?

**Answer:** The field set does not participate in point identity. Both lines still share the same table, tag set, and timestamp. In Core, `version` itself also collides; neither version is guaranteed to persist. A distinct timestamp or a deliberate event-identifying tag is needed.

### Exercise 5 — Retrying after timeout

An agent sends a point with event timestamp 10:00 and hits a timeout. The agent does not know whether the server recorded it. On retry, it drops the timestamp so the server assigns receive time. Why is this design unsafe?

**Answer:** The retry's timestamp will differ from the first attempt because the server assigns a new receive time. The retry may create a second point instead of matching the original point identity. The agent should preserve the original timestamp, tag set, and precision across all retries.

### Exercise 6 — Choosing how to store latest state

A sensor transitions from `active` to `inactive`. The system runs InfluxDB 3 Core and must reliably query the latest state. Should you overwrite at the same timestamp or write a new point?

**Answer:** Write each change as an append-only point with its own event timestamp, then query with `ORDER BY time DESC LIMIT 1` or an appropriate `LAST` function. Core does not guarantee overwrite order on duplicate points, so never use overwrites to maintain last-value state.

## 12. Takeaways

- Point identity is **measurement/table + full tag set + timestamp**. The field set does not participate in the key.
- In InfluxDB 1.x/2.x OSS TSM, duplicate points merge field sets; colliding field keys take the newer write's value. Fields omitted on resend may still remain.
- In InfluxDB 3 Core, duplicate points also merge field sets, yet colliding field values have **no guaranteed write-order outcome**. Do not rely on overwrites for last-value updates.
- Changing a tag value, adding a tag, or removing a tag changes the tag set; new data enters a different point identity/series, and old history does not migrate automatically.
- Keeping tags while changing timestamp creates a new point on the same series. Omitting timestamp lets the server assign receive time; retries may become new points.
- Use explicit precision and preserve stable event timestamps across retries. `version` or `event_id` fields do not separate points on their own; if multiple events share a timestamp, pick a deliberate identifier and weigh cardinality.
- Before altering schemas or rewriting data, verify the behavior of the exact engine/edition and test against a staging/test database.

## Official references

1. [InfluxDB 3 Core — Line protocol: point identity, duplicate points, non-deterministic overwrites, and append-only patterns](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
2. [InfluxDB 2 OSS — Handle duplicate data points: union field sets, unique tags, and incrementing timestamps](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/)
3. [InfluxDB 2 OSS — Line protocol: measurement, tag set, field set, and timestamp](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
4. [InfluxDB 1 OSS — FAQ: how duplicate points are handled](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/)
5. [InfluxDB 1 OSS — Line protocol reference: duplicate points and duplicate tag/field keys](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)

*Duplicate behavior in this lesson explicitly distinguishes InfluxDB 1.x/2.x OSS TSM from InfluxDB 3 Core per InfluxData documentation. Verify the exact version/edition before running correction or overwrite procedures in production. This lesson has not yet undergone the specialized Content QA pass of STEP 6 NEW.*
