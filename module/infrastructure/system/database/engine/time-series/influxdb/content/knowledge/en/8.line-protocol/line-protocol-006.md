# Explicit timestamp, default timestamp, and the precision parameter

> **Chapter: Line Protocol — InfluxDB.** This lesson belongs to module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, focusing on organizing and querying time-series data for metrics, sensors, and events. This lesson dives into timestamps in line protocol: **explicitly written timestamps, default timestamps assigned by InfluxDB, and the `precision` parameter controlling how time integers are interpreted**. Tags/fields, schema design, DBRP, late arrival handling, and retention management are only mentioned when needed to clarify timestamps.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish an explicit timestamp in line protocol from the default timestamp assigned by the server when a write line omits a timestamp.
2. Explain Unix epoch, UTC, and the units seconds, milliseconds, microseconds, and nanoseconds.
3. Choose the right `precision` matching timestamp values across the write APIs of InfluxDB 1.x, 2.x OSS, and 3 Core.
4. Identify unit mismatch errors that place points near 1970, unexpectedly in the future, or outside query windows.
5. Preserve timestamps from sensor payloads when collecting with Telegraf.
6. Design deterministic timestamp write/readback tests, distinguishing an HTTP write success from data landing at the right point in time.

## 2. Where does the timestamp sit in line protocol?

A line protocol line has the structure:

```text
measurement[,tag_key=tag_value...] field_key=field_value[,field_key=field_value...] [timestamp]
```

Each component plays a different role:

| Component | Example | Meaning |
|---|---|---|
| Measurement | `sensor_temperature` | Groups points of the same type. |
| Tags | `site=hcm,device_id=s01` | String metadata for filtering/grouping. |
| Fields | `value_c=28.4` | Measured value stored. |
| Timestamp | `1796119200` | Instant of the point, expressed in Unix epoch; unit depends on request precision. |

Example:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
```

The number `1796119200` does not by itself state whether it is seconds or nanoseconds. Interpretation depends on the **HTTP write request's precision parameter**. Sending this number without precision on v1/v2 APIs causes the server to default to nanoseconds; the point lands near early 1970 instead of the intended date.

**Rule:** the timestamp in line protocol is a **Unix epoch integer**, not an RFC3339 string placed directly after the field set. An ISO-8601 string like `2026-12-01T10:00:00Z` can be converted by a Telegraf parser into a timestamp before generating line protocol, or used in queries; it does not replace the epoch integer at the end of a line protocol line.

## 3. Unix epoch, UTC, and time units

Unix epoch counts elapsed time from `1970-01-01T00:00:00Z`. An epoch represents an absolute instant, carrying no local timezone. When displayed in Vietnam (UTC+07:00), the wall-clock hour shifts forward by 7 hours, yet it is not a different timestamp.

Suppose a measurement takes place at **2026-12-01 10:00:00 UTC** (17:00:00 in Vietnam):

| Unit | Common symbol | Corresponding epoch value |
|---|---|---:|
| Seconds | `s` | `1796119200` |
| Milliseconds | `ms` | `1796119200000` |
| Microseconds | `us` or `u` depending on API | `1796119200000000` |
| Nanoseconds | `ns` | `1796119200000000000` |

These four values represent **the exact same instant**, differing only in counting unit. Never change precision while keeping the numeric value fixed, or change the numeric value while forgetting to change precision.

### 3.1. Precision is the interpretation unit, not clock accuracy

`precision` answers: **how much time does one unit of the timestamp integer represent?** It does not:

- Synchronize a device clock with NTP.
- Create physical measurement accuracy that a sensor cannot measure.
- Fix timestamps affected by wrong timezones or clock skew.
- Automatically read a field named `measured_at` to replace the trailing timestamp.
- Make a reading more accurate just because the number has more digits.

A sensor sampling every 10 seconds can still emit epoch nanoseconds; that does not mean the sensor measures with nanosecond physical accuracy.

### 3.2. Timestamps in queries differ from precision in write APIs

Queries can use RFC3339 timestamps:

```text
2026-12-01T10:00:00Z
2026-12-01T17:00:00+07:00
```

Both strings represent the same instant. Meanwhile, `precision=s` or `precision=ns` is a **write API** parameter used to interpret integer timestamps in line protocol. Do not add precision to InfluxQL/Flux/SQL queries just because the query uses RFC3339.

## 4. Explicit timestamp: when should it be sent?

When an application or sensor knows when the event actually happened, send an explicit timestamp:

```text
# Measured at 2026-12-01T10:00:00Z; epoch seconds.
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
```

Benefits:

- Preserves measurement time when the network drops and devices backfill later.
- Correlates readings with logs/events from other systems on the same UTC timeline.
- Queries over time windows reflect the measurement time supplied by the producer.
- Makes a data window reproducible and verifiable in testing.

However, an explicit timestamp is only as trustworthy as the **time source quality**. If a sensor clock drifts by 3 minutes, InfluxDB still stores whatever timestamp the client sends. Audit clocks at sources/gateways; never alter timestamps arbitrarily and claim they represent true measurement time.

### 4.1. Sensor sample with an explicit timestamp

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=28.4,humidity_pct=66.0 1796119200000000000
```

This line uses nanoseconds. If the API is called with `precision=ns`, it accurately represents `2026-12-01T10:00:00Z`. If the same number is sent while declaring `precision=s`, the server interprets it as seconds — a value far beyond typical timestamp bounds that may be rejected.

### 4.2. Omitting timestamp: server assigns current time

Line protocol allows omitting the timestamp:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4
```

In this case, InfluxDB uses the **server's current time when processing the write** (represented in UTC). This suits cases where the goal is "when the server observed the sample", such as certain host-local metrics gathered immediately by a collector.

Unsuitable when:

- A sensor goes offline for 30 minutes and then backfills; old points would be stamped with new times if event timestamps are not kept.
- Queues build up a backlog; charts would reflect replay processing time rather than occurrence time.
- Readings must be joined with events from other systems by measurement time.
- History needs to be reproduced from replay/backfill data.

**A default timestamp is not the device's timestamp.** It is the server-assigned timestamp for the point. If both instants are needed, use event time as the point timestamp and record receive time/lag as metadata with clear semantics, or emit separate receive metrics.

### 4.3. Comparing the two write approaches

| Criterion | Explicit timestamp | Omitted timestamp |
|---|---|---|
| Time reference | Supplied by client/source | Assigned by server upon processing |
| Requires source clock | Yes, if accurate event time is needed | Not strictly required |
| Backfilling old data | Preserves original timestamps | Loses history; points receive current time |
| Joining with other logs/events | Accurate if standardized on UTC | Reflects only server arrival time |
| Primary risk | Clock skew, wrong epoch unit, wrong precision | Semantic time distortion on retries/backfills |
| Best fit | Timestamped sensors, event streams | Host-local metrics, data needing only arrival time |

## 5. The precision parameter across InfluxDB generations

The precision parameter lives in the **query string of the HTTP write API**. It applies to integer timestamps across the entire request, not per field or per individual line. If a batch combines multiple sources with different units, normalize to one unit before sending or split into separate requests.

### 5.1. InfluxDB 1.x OSS — `/write`

Common v1 endpoint:

```text
POST /write?db=<database>&precision=<unit>
```

- Default if `precision` is omitted: **nanoseconds**.
- Common symbols: `ns`, `u` (microseconds), `ms`, `s`, `m`, `h`.
- Sending epoch seconds requires `precision=s`.
- Database/RP must be selected per v1 rules; precision does not select DB/RP.

Example:

```bash
# InfluxDB 1.x OSS, epoch seconds 1796119200.
curl -i -X POST \
  "http://localhost:8086/write?db=sensors&precision=s" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200'
```

If the server has authentication enabled, add credentials per actual configuration. Never use unauthenticated local examples on public endpoints.

### 5.2. InfluxDB 2.x OSS — `/api/v2/write`

V2-native endpoint:

```text
POST /api/v2/write?org=<org>&bucket=<bucket>&precision=<unit>
```

- Default precision: **nanoseconds**.
- Common values: `ns`, `us`, `ms`, `s`, `m`, `h`.
- Request requires a token authorized to write to the bucket.
- `org` and `bucket` route v2 resources; precision specifies timestamp unit.

Example sending milliseconds:

```bash
# InfluxDB 2.x OSS; epoch ms 1796119200000.
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors&precision=ms" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200000'
```

The v1-compatible API on 2.x uses `/write?db=...&rp=...` and DBRP mappings; do not confuse it with the v2-native API. When using legacy clients, verify mappings and credentials separately. DBRP does not alter timestamps.

### 5.3. InfluxDB 3 Core — native v3 write and compatibility APIs

Native line protocol endpoint:

```text
POST /api/v3/write_lp?db=<database>&precision=<unit>
```

For the **InfluxDB 3 Core native v3 API**, the default precision is `auto`. Explicit values:

| v3 precision value | Timestamp unit |
|---|---|
| `auto` | Server infers unit from timestamp magnitude |
| `second` | Seconds |
| `millisecond` | Milliseconds |
| `microsecond` | Microseconds |
| `nanosecond` | Nanoseconds |

Native v3 example with epoch seconds:

```bash
# InfluxDB 3 Core; database sensors and token already exist.
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors&precision=second" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  -H "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200'
```

While `auto` is convenient for typical current epoch values, production and integration tests should **declare precision explicitly**. For synthetic timestamps, near-epoch data, small values, or unusual ranges, magnitude-based inference may not match producer intent.

V1/v2 compatibility APIs on Core (such as `/write`, `/api/v2/write`) preserve the contract of their respective endpoints; do not mechanically apply native v3 long unit names `second`/`millisecond` there. Choose precision per the exact endpoint and documentation of the running version.

### 5.4. Quick selection table

| Server / endpoint | URL path | Default precision | Epoch seconds example |
|---|---|---|---|
| InfluxDB 1.x OSS | `/write` | `ns` | `precision=s` |
| InfluxDB 2.x OSS native | `/api/v2/write` | `ns` | `precision=s` |
| InfluxDB 2.x OSS v1-compatible | `/write` | `ns` | `precision=s` |
| InfluxDB 3 Core native | `/api/v3/write_lp` | `auto` | `precision=second` |
| InfluxDB 3 Core v1/v2-compatible | `/write` or `/api/v2/write` | Per corresponding compatibility contract | Use v1/v2 endpoint precision symbol |

Do not see "InfluxDB 3" and blindly use `precision=second` for every request; native v3 and compatibility endpoints use **different precision names**.

## 6. Consequences when precision mismatches

Precision is an interpretation multiplier. The same integer can point to vastly different moments in time if the wrong unit is chosen.

Intended value is **1796119200 seconds**:

| Sent value | Server-interpreted precision | Result |
|---|---|---|
| `1796119200` | `s` | 2026-12-01T10:00:00Z — correct |
| `1796119200` | `ns` | 1970-01-01T00:00:01.796119200Z — near epoch |
| `1796119200000` | `ms` | 2026-12-01T10:00:00Z — correct |
| `1796119200000` | `ns` | 1970-01-01T00:29:56.119200Z — wrong |
| `1796119200000000000` | `ns` | 2026-12-01T10:00:00Z — correct |
| `1796119200000000000` | `s` | Exceeds valid timestamp range — may be rejected |

### 6.1. Warning signs

- Dashboard is empty when querying `now() - 15m`, yet points actually sit near 1970.
- Points appear far in the future because nanoseconds were interpreted as seconds.
- Write API returns HTTP 204 yet queries over the expected RFC3339 range find no points.
- Batches from the same producer land at strange times because one batch sends ms and another sends ns.
- Retention drops points because timestamps were interpreted as too old.
- Two values from the same instant get written to two different timestamps due to inconsistent precision.

### 6.2. Debugging procedure

1. Determine the source unit at the producer; do not guess solely from digit count.
2. Inspect the integer value before serializing line protocol.
3. Choose the `precision` matching the endpoint or normalize all timestamps to one unit.
4. Write a test point with a fixed timestamp and query the exact RFC3339 range.
5. Only after readback matches should you send large batches.
6. If bad data was already written, identify the time range and retention, then plan correction/deletion/re-ingestion via supported tools; never try to "fix" it by tweaking query precision.

## 7. Batches and precision rules

An HTTP write request typically contains multiple lines:

```text
sensor_temperature,device_id=s01 value_c=28.4 1796119200
sensor_temperature,device_id=s02 value_c=29.1 1796119210
sensor_temperature,device_id=s03 value_c=27.9 1796119220
```

The `precision=s` parameter applies to **the entire batch**. Never send line 1 in seconds, line 2 in milliseconds, and line 3 in nanoseconds in the same request expecting the server to infer each line individually. Even native v3's `auto` is not a good excuse to mix units.

When handling multiple differing sources:

- Normalize timestamps to one unit at the collector.
- Document the unit in the schema contract/API spec; do not tack arbitrary suffixes onto field names.
- Split batches by precision if normalization is not yet possible.
- Keep each line's timestamp accurate; line order within a batch does not substitute for timestamps.
- When the API returns an error, read the error body and verify actual stored data per endpoint semantics.

Example batch standardized on seconds:

```bash
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary @sensor-batch.lp
```

The file `sensor-batch.lp` contains lines with epoch seconds. If one line omits its timestamp, the server assigns current time to that line; existing timestamps are still interpreted per the request's precision.

## 8. Telegraf: timestamp parsers and input precision

Telegraf can extract timestamps from JSON payloads or create metrics using collection time. For MQTT sensors, distinguish **measurement time** inside the payload from agent receive time.

Example payload (Unix milliseconds UTC):

```json
{
  "device_id": "s01",
  "measured_at_ms": 1796119200000,
  "temperature_c": 28.4
}
```

`json_v2` input configuration:

```toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://localhost:1883"]
  topics = ["factory/sensors/+/readings"]
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_temperature"
    timestamp_path = "measured_at_ms"
    timestamp_format = "unix_ms"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "device_id"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"
```

`timestamp_format = "unix_ms"` tells the parser that the payload carries epoch milliseconds. Telegraf converts that value into the metric's internal timestamp before the output plugin serializes line protocol. Omitting `timestamp_path` may stamp the metric with input/agent creation time — no longer the measurement time in the payload.

**Two layers to distinguish:**

- `timestamp_format`: how Telegraf reads the input timestamp field.
- HTTP API `precision`: how InfluxDB interprets integer timestamps in the request.

When using official output plugins, the plugin serializes metrics and manages protocol precision automatically. Do not manually override URL precision outside plugin configuration unless you understand the exact Telegraf version's behavior.

### 8.1. RFC3339-formatted payloads

If a payload contains:

```json
{
  "measured_at": "2026-12-01T17:00:00+07:00",
  "temperature_c": 28.4
}
```

that instant equals `2026-12-01T10:00:00Z`. The `json_v2` parser can use Go's reference time layout:

```toml
[[inputs.mqtt_consumer.json_v2]]
  measurement_name = "sensor_temperature"
  timestamp_path = "measured_at"
  timestamp_format = "2006-01-02T15:04:05Z07:00"
```

Do not use Java-style `yyyy-MM-dd HH:mm:ss` formats for the Go parser. If a string lacks an offset/timezone, you must know the source timezone to interpret it accurately.

## 9. Verifying write/readback with deterministic timestamps

To avoid testing errors caused by `now()` or retention, use a concrete instant still within the retention window. The `2026-12-01T10:00:00Z` timestamp below is purely illustrative; when practicing at a different date, pick a timestamp closer to the present or adjust retention for your test database/bucket.

### 9.1. InfluxDB 1.x OSS

Write epoch seconds:

```bash
curl -i -X POST \
  "http://localhost:8086/write?db=sensors&precision=s" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200'
```

Read back with InfluxQL:

```sql
SELECT "value_c"
FROM "sensor_temperature"
WHERE time >= '2026-12-01T09:59:00Z'
  AND time < '2026-12-01T10:01:00Z'
  AND "device_id" = 's01'
```

### 9.2. InfluxDB 2.x OSS

Write epoch milliseconds:

```bash
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors&precision=ms" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200000'
```

Read back with Flux:

```flux
from(bucket: "sensors")
  |> range(
    start: 2026-12-01T09:59:00Z,
    stop: 2026-12-01T10:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_temperature" and
    r._field == "value_c" and
    r.device_id == "s01"
  )
```

### 9.3. InfluxDB 3 Core native API

Write epoch seconds:

```bash
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors&precision=second" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200'
```

Read back with SQL:

```sql
SELECT time, device_id, value_c
FROM sensor_temperature
WHERE time >= '2026-12-01T09:59:00Z'
  AND time < '2026-12-01T10:01:00Z'
  AND device_id = 's01'
ORDER BY time
```

**PASS criterion:** the point `value_c=28.4` appears with exact timestamp `2026-12-01T10:00:00Z` inside the chosen database/bucket. If HTTP returns `204` yet the query finds nothing, inspect precision, write target, read token, retention, and time window before concluding a storage failure.

## 10. Timestamps and common misconceptions

### 10.1. Timezone is not precision

Epoch is seconds/milliseconds/... elapsed since the UTC epoch. Never add 7 hours to an epoch value just because users are in Vietnam. If a payload reads `2026-12-01T17:00:00+07:00`, the parser already sees the offset; the result is `2026-12-01T10:00:00Z`.

Common mistakes:

- Taking local `17:00` and appending `Z`, introducing a +7 hour skew.
- Taking epoch milliseconds while declaring `precision=s`.
- Taking epoch seconds while omitting `precision` on v1/v2 APIs.
- Applying timezone conversion at both producer and collector, accidentally shifting twice.

### 10.2. Precision is not sampling interval

A device emitting samples every 10 seconds can use nanosecond timestamps; the gap between two points remains 10 seconds.

- **Sampling interval:** collection frequency, e.g., 10s.
- **Timestamp precision:** integer unit representing time, e.g., ns.
- **Clock accuracy:** clock drift relative to reference time, e.g., ±50ms.

These three quantities must be designed and monitored separately.

### 10.3. Two points with the same timestamp can merge into one logical point

InfluxDB identifies points by measurement/table, tag set, and timestamp. Two lines matching on all of these are duplicate points; field sets may be merged per version rules. Wrong precision can cause two values from the same instant to be written at **two different timestamps**, or collapse distinct samples onto the same timestamp if the producer rounds too coarsely.

Choose a precision fine enough for the sampling cadence and data contract. For instance, a 10-second sensor does not need nanoseconds to separate samples, yet using default ns remains valid if the client serializes ns properly. What is essential is **uniformity across producers**.

### 10.4. Backfilled data must keep event timestamps

When a sensor goes offline and backfills later, keep the original measurement timestamp if the payload provides a trustworthy one. Do not omit the timestamp just to let the server stamp receive time; if lag measurement is needed, store receive time/lag separately. Proper precision does not fix a wrong event time.

## 11. Workflow for choosing timestamp and precision for a new source

1. **Define semantics:** does the timestamp represent measurement time, event emission time, or collector receive time?
2. **Lock down input format:** epoch integer or RFC3339 string with timezone/offset.
3. **Lock down epoch unit:** s, ms, us, or ns; record it explicitly in the schema contract/API.
4. **Choose endpoint:** v1 `/write`, v2 `/api/v2/write`, Core native `/api/v3/write_lp`, or compatibility endpoint.
5. **Declare precision:** never rely on implicit defaults in production code; Core native should use explicit units rather than `auto`.
6. **Validate batches:** every timestamp in a request shares one unit; split batches if sources are not yet normalized.
7. **Write a test point:** use a fixed timestamp and isolated tags to avoid polluting live data.
8. **Query readback:** verify UTC timestamp, value, measurement/table, bucket/database, and retention.
9. **Test failure modes:** simulate wrong precision in staging and confirm monitoring flags near-epoch/far-future timestamps.
10. **Document:** record unit, timezone, clock source, parser format, endpoint, and retry rules.

## 12. Practice exercises with solutions

### Exercise 1 — Same instant, different precisions

A sensor measures at `2026-12-01T10:00:00Z`. Fill in the timestamp values:

| Unit | Answer |
|---|---:|
| seconds | `1796119200` |
| milliseconds | `1796119200000` |
| microseconds | `1796119200000000` |
| nanoseconds | `1796119200000000000` |

### Exercise 2 — Finding a default precision bug

A v2 client sends:

```text
sensor_temperature,device_id=s01 value_c=28.4 1796119200
```

The request has no `precision`. Around what date/time is the point interpreted?

**Answer:** v2 defaults to nanoseconds. That integer becomes roughly `1970-01-01T00:00:01.796119200Z`, not 2026. Fix by adding `&precision=s` or converting the timestamp to nanoseconds.

### Exercise 3 — Picking the right v3 API parameters

An application writes epoch milliseconds `1796119200000` to InfluxDB 3 Core:

- Native `/api/v3/write_lp`: use `precision=millisecond`.
- Compatibility `/api/v2/write`: use the symbol per v2 contract, e.g., `precision=ms`.
- Never use `precision=s` or `precision=second` when the number is in milliseconds.

### Exercise 4 — Default or explicit timestamp?

A gateway receives an MQTT packet at 10:01:10; the payload contains `measured_at=10:00:10 UTC`. If you need to plot sensor measurement history, which timestamp should be used?

**Answer:** keep **event time 10:00:10 UTC** as the point timestamp; if lag tracking is needed, store receive time or `observed_lag_ms` separately. Omitting the timestamp makes InfluxDB assign server processing time near 10:01:10, shifting the measurement history.

### Exercise 5 — One batch with two units

A client has three lines: epoch seconds, milliseconds, and nanoseconds. Can they be sent together in a single request using Core native `precision=auto`?

**Answer:** avoid doing so. Precision is a request-wide contract; even `auto` does not replace data normalization. Convert all timestamps to one unit before sending in one batch, or split batches by unit.

### Exercise 6 — Why is the query empty?

HTTP write returns `204` when writing timestamp `1796119200`. A dashboard querying `now() - 5m` sees no point.

**Answer:** if a v1/v2 endpoint omitted precision, the server defaulted to ns and placed the point near 1970. If native v3 used `auto`, check how it inferred the unit. Query the RFC3339 range covering the actual stored instant to diagnose; then fix the producer and handle the misplaced data according to plan.

## 13. Timestamp/precision handoff checklist

- [ ] Determined whether timestamps represent event time or receive time.
- [ ] Explicit timestamps use epoch integers; no RFC3339 strings inserted into line protocol.
- [ ] Unit s/ms/us/ns is documented.
- [ ] Accounted for default ns on v1/v2 APIs and default auto on native v3 Core.
- [ ] Endpoint and precision parameter names match the version.
- [ ] No mixing of timestamp units within the same batch.
- [ ] Telegraf parser reads `timestamp_path` and `timestamp_format` accurately.
- [ ] Timezone/offset is normalized to UTC exactly once.
- [ ] Write test uses a fixed timestamp and readback verifies exact UTC.
- [ ] Monitoring exists for near-epoch or far-future timestamps.
- [ ] Retries/backfills preserve event timestamps when the source is trustworthy.
- [ ] Producer documentation records exact InfluxDB and Telegraf versions.

## 14. Conclusion

Explicit timestamps let InfluxDB preserve **the instant determined by the producer**, suited for sensors, metrics, and events requiring historical analysis. When timestamps are omitted, the server assigns **write-processing time**, fitting cases where that arrival instant is the desired observation time. The `precision` parameter specifies which unit the integer timestamp counts in; it does not fix source clocks and does not automatically rescale numeric values.

Treat timestamp and precision as part of the **data contract**: the producer defines semantics and unit; the parser converts accurately; the API receives the matching precision; and readback queries verify UTC. **InfluxDB 1.x/2.x write APIs default to nanoseconds, whereas native InfluxDB 3 Core `/api/v3/write_lp` defaults to `auto`** — document this distinction clearly in configurations and tests.

## Official InfluxData references

1. InfluxDB 1.x — *Line protocol reference*, timestamps and precision: https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/
2. InfluxDB 1.x — *Write data HTTP API*, `precision` parameter: https://docs.influxdata.com/influxdb/v1/api/write/
3. InfluxDB 2.x — *Line protocol*, timestamps and Unix epoch: https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/
4. InfluxDB 2.x — *Write data HTTP API*, default precision and parameters: https://docs.influxdata.com/influxdb/v2/api/write-data/
5. InfluxDB 2.x — *InfluxDB 1.x compatibility API*, write endpoint: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/write/
6. InfluxDB 3 Core — *Write line protocol*, native v3 endpoint and precision: https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/
7. InfluxDB 3 Core — *Line protocol reference*, timestamps and data types: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
8. Telegraf — *JSON v2 input data format*, `timestamp_path` and `timestamp_format`: https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/
9. InfluxDB 3 Core — *Write data with Telegraf*: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/
