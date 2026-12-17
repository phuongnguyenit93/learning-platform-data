# Safe Retries, Duplicate Points, and Limits of Exactly-Once Guarantees

> **Chapter:** Data Ingestion  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Designing retry and replay mechanisms when writing metrics, sensors, and events into InfluxDB; understanding point identity, duplicate handling across editions, coordinating queues/Telegraf with write APIs, and accurately defining achievable delivery guarantees.

## 1. The classic failure: the server wrote the data, but the client never received a response

A gateway sends a temperature reading from sensor `s-17` to InfluxDB. The server accepts and stores the point, but the network drops before the HTTP response returns to the gateway. The client only sees a timeout. It cannot tell whether the request was written.

If the client resends:

- If the first request never reached the server, the retry gets the data stored.
- If the first request already succeeded, the retry may write a duplicate point.
- If the retry uses a fresh timestamp or omits the timestamp, it can create a second point as a new reading even though only one event occurred.
- If the two sends contain different field values, the final outcome depends on the InfluxDB version's duplicate-point rules.

This is an **ambiguous client-side outcome** after a network fault: a timeout does not prove the server failed to write. Thus, safe retries require stable point identities, replayable payloads, and clear understanding of how InfluxDB handles duplicate points.

After this lesson, learners can:

1. Distinguish **at-most-once**, **at-least-once**, **exactly-once delivery**, and **idempotent effect**.
2. Determine whether a point is considered duplicate based on measurement/table, tag set, and timestamp.
3. Compare duplicate point rules between InfluxDB OSS 1.x/2.x and InfluxDB 3 Core.
4. Design retries/backoff, replay, and timeout handling without accidentally shifting event time.
5. Coordinate Telegraf output buffers, disk buffers, and tracking metrics with MQTT/Kafka/AMQP queues.
6. Recognize the gap between InfluxDB write acknowledgments and source offset/ACK commits.
7. Build verification checks, reconciliation processes, and partial-batch handling workflows.

This lesson focuses on **correctness when resending data**. It does not replace overall schema design, cardinality tuning, retention setup, or introductory line protocol syntax.

## 2. Four concepts to keep separate

### 2.1. Event, write attempt, point, and delivery

| Concept | Meaning | Example |
| --- | --- | --- |
| **Logical event** | A business/measurement event occurring at the source | Sensor `s-17` measures 26.4°C at 10:00:00 |
| **Write attempt** | A single client request sent to InfluxDB | Initial send, second retry, replay after restart |
| **Point** | A time-series record identified by the edition's key | Measurement/table + tag set + timestamp |
| **Delivery** | Moving a message from source through pipeline to destination | Kafka record processed and acknowledged by consumer |

One logical event may trigger multiple write attempts. Multiple attempts may be treated by InfluxDB as **one duplicate point**, or as multiple distinct points if timestamps/tags change. Consequently, counting HTTP requests does not equal counting events, and counting stored points does not necessarily equal source emissions.

### 2.2. Three delivery guarantee levels

| Level | Meaning | Trade-off |
| --- | --- | --- |
| **At-most-once** | A message is processed zero or one time; can be lost if a fault happens before target acceptance | Few duplicates, risk of data loss |
| **At-least-once** | Source keeps sending until ACKed; messages can be delivered multiple times | Minimizes data loss, requires handling duplicates |
| **Exactly-once** | Each logical event takes effect once within defined system boundaries | Requires coordinated transactions, identifiers, and deduplication; never automatic from HTTP retries alone |

**At-least-once** is usually the practical choice for critical telemetry: retain messages in a queue until output succeeds, accepting that redelivery can occur if a process stops at an awkward moment.

### 2.3. Exactly-once delivery vs. idempotent effect

- **Exactly-once delivery** means a message is delivered and processed strictly once.
- **Idempotent effect** means executing the same operation multiple times produces the same final state as executing it once.

For instance, rewriting the exact same point with identical measurement, tags, timestamp, and field values can yield an **equivalent final state to writing once** on certain InfluxDB versions. That does not prove the message was delivered once, nor does it mean InfluxDB separately counted each event.

A system can pair **at-least-once delivery + idempotent operations** to achieve a near-once effect on time-series state. However, the boundaries of that effect depend on duplicate-point rules, payload immutability, and transaction scopes across components.

## 3. When are two points considered duplicates?

### 3.1. Point key in InfluxDB OSS 1.x/2.x

In TSM, a point is uniquely identified by:

**measurement + entire tag set + timestamp**

Example of two lines:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=61.2 1765000000000000000
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=61.2 1765000000000000000
~~~

They share the same measurement, tags, and timestamp, so they share the same point identity. Resending the identical line does not create an extra independent reading in time-series query results.

Changing either the timestamp or a tag value changes the point key:

~~~text
# Different timestamp: different point
sensor_readings,device=s-17,site=plant-a temperature_c=26.4 1765000000000000001

# Different tag set: different point
sensor_readings,device=s-18,site=plant-a temperature_c=26.4 1765000000000000000
~~~

This is why timestamps and tags must remain invariant across retries. Never substitute the retry wall-clock time for the original event time.

### 3.2. Point key in InfluxDB 3 Core

In InfluxDB 3 Core, a point is identified by:

**table + tag set + timestamp**

Matching table, tag set, and timestamp share the same row identity; field sets are merged. However, when duplicate writes set **the same field key to different values**, **InfluxDB 3 Core does not guarantee which value wins**. Outcomes can depend on buffers, snapshots, compactions, and ingest nodes.

### 3.3. The field set is not part of the identity key

A common mistake is thinking adding a new field turns a duplicate write into a separate point. It does not.

~~~text
sensor_readings,device=s-17 temperature_c=26.4,humidity_pct=61.2 1765000000000000000
sensor_readings,device=s-17 temperature_c=26.4,battery_pct=86.5 1765000000000000000
~~~

Both lines share the same point identity. In TSM 1.x/2.x and 3 Core, field sets can merge. Adding a field is not a way to create a new event identity.

## 4. Duplicate-point rules by version

### 4.1. OSS 1.x and OSS 2.x: merge fields, conflicts take the later write

When two points share measurement, tag set, and timestamp:

1. Field keys from both writes merge into one field set.
2. If a field key appeared only in the first write, it remains present after the subsequent write.
3. If the same field key appears in both writes, the value from the later write wins under TSM duplicate-point semantics.

Example:

~~~text
# First write
environment,device=s-17 temperature_c=26.4,humidity_pct=61.2 1765000000000000000

# Retry same point but payload only includes temperature_c
environment,device=s-17 temperature_c=26.4 1765000000000000000

# Another write updating temperature at the same timestamp
environment,device=s-17 temperature_c=27.0 1765000000000000000
~~~

Result under OSS 1.x/2.x duplicate-point semantics:

~~~text
environment,device=s-17 temperature_c=27.0,humidity_pct=61.2 1765000000000000000
~~~

The humidity field remains because field sets are merged. This matters if a writer sends partial payloads: **omitting a field on retry does not delete the earlier field**.

### 4.2. InfluxDB 3 Core: merges fields, but no deterministic last-write-wins

Core also merges field sets for duplicate keys, yet when the same field key carries conflicting values, there is no guarantee the later write wins.

~~~text
# First write
device_status,device_id=sensor01 status="active",temperature=72.5 1765000000000000000

# Later write sharing table, tags, timestamp with changed values
device_status,device_id=sensor01 status="inactive",temperature=73.1 1765000000000000000
~~~

Never assume queries will reliably return **inactive / 73.1**. Either version could appear in results; do not rely on overwrites to manage latest status.

### 4.3. Comparison table

| Scenario | OSS 1.x / OSS 2.x (TSM) | InfluxDB 3 Core |
| --- | --- | --- |
| Resend same point, same values | One point identity; equivalent field state | One row identity; matching field values |
| Same key, adding new field | Field sets merge | Field sets merge |
| Same key, same field key with different value | Later write wins per TSM semantics | Retained value not guaranteed |
| Need to retain two events at same instant | Must differentiate point identity (consider tags/timestamps) | Use append-only with unique timestamps or a different data model |
| Using same key to update "last value" | Possible via last-write-wins within TSM semantics, though retry/ordering control needed | Unreliable; use append-only and query the latest record |

**Note:** These table rules describe product duplicate-point behavior, not an end-to-end exactly-once guarantee from HTTP APIs or queues.

## 5. Why timeouts create an unguessable problem

### 5.1. Two sequences that look identical to the client

~~~mermaid
sequenceDiagram
    participant C as Client
    participant I as InfluxDB
    C->>I: POST point P
    alt Server never received request
        I--xC: Connection fails before write
        Note over C: Client sees timeout
        C->>I: Retry point P
        I-->>C: 204 / success
    else Server wrote data, response lost
        I->>I: Accept and write P
        I--xC: Response never reaches client
        Note over C: Client also sees timeout
        C->>I: Retry point P
        I-->>C: 204 / success
    end
~~~

In both branches, the client observes only a timeout. No local check proves the first request never wrote. Retrying with **the exact same point identity and payload** lets the system tolerate the resend. Minting a new timestamp risks recording two points.

### 5.2. Queue ACKs also have a failure window

~~~mermaid
sequenceDiagram
    participant Q as Durable queue
    participant T as Telegraf / consumer
    participant I as InfluxDB
    Q->>T: Deliver message M
    T->>I: Write point P
    I-->>T: Success response
    Note over T: Process stops before ACKing source
    T--xQ: ACK not sent/committed
    Q->>T: Redeliver message M
    T->>I: Retry point P
    I-->>T: Success response
    T-->>Q: ACK / commit offset
~~~

A queue can redeliver a message if the consumer crashes after writing to InfluxDB but before committing the offset/ACK. This is proper at-least-once behavior: prioritizing zero message loss at the cost of occasional redelivery.

Eliminating this window requires an atomic transaction spanning **source commit** and **destination write**, or destination-side idempotency/deduplication. InfluxDB's HTTP write API does not participate in distributed transactions with Kafka, MQTT brokers, or business databases.

## 6. Designing safe retries

### 6.1. Core rule: replay the same event, never create a new event

For each event, keep an immutable record:

| Field | Example | Purpose |
| --- | --- | --- |
| `event_id` | `evt-20261207-000184` | Identifies logical event in source/queue |
| `source_id` | `sensor-s-17` | Identifies originating source |
| `event_time` | `2026-12-07T08:15:30.123Z` | Time event occurred |
| `source_sequence` | `184` | Monotonic source sequence if available |
| `payload` | `temperature_c=26.4` | Event content |
| `attempt` | `1, 2, 3...` | Tracks send attempts; never use as a point tag |

On every retry, preserve **event_time**, source, tags, field values, and precision. Attempt counts belong strictly in client logs/metrics; never put them in the tag set, or every retry becomes a distinct point.

Example point serialized once and replayed:

~~~text
sensor_events,device=s-17,site=plant-a temperature_c=26.4,source_sequence=184i,event_id="evt-20261207-000184" 1796631330123000000
~~~

Here **event_id** is a string field for traceability, **source_sequence** is an integer field, and the timestamp is event time converted to `ns`. Placing `event_id` in a field **does not make the point identity unique**; the key stays measurement + tag set + timestamp.

### 6.2. Never omit timestamps when retrying historical events

If the payload omits timestamps, InfluxDB stamps server receive time. The initial write and retry receive different timestamps:

~~~text
# Two sends of the same event without timestamps:
sensor_events,device=s-17 temperature_c=26.4
sensor_events,device=s-17 temperature_c=26.4
~~~

These two sends can generate two points at different receive times. For late arrivals or queue replays, keep the **original event timestamp**. You may store **ingest_time** in a separate field if measuring lag; never overwrite event time with retry time.

### 6.3. Precision must remain consistent

Two timestamps representing the same calendar instant serialized at different precisions can yield different point identities. Conversely, two distinct events rounded down to the same millisecond can collide if measurement and tag sets match.

- Lock down one precision in the writer contract, e.g., **ns**.
- Store source timestamps as exact integers or sufficiently precise time types.
- Avoid converting through floating-point numbers where digits can be lost.
- Verify endpoint precision, especially when mixing OSS 2.x clients and native v3 endpoints.
- If a source only provides `ms`, do not assume multiplying by one million to `ns` creates true nanosecond accuracy; it merely expresses the same millisecond instant.

### 6.4. Backoff and error classification

Retrying every failure at a fixed rapid rate worsens outages when servers struggle. Classify faults first:

| Outcome | Recommended handling |
| --- | --- |
| **Timeout / connection reset** | Outcome uncertain; retry with identical point identity and immutable payload |
| **429 Too Many Requests** | Throttle rate, backoff, honor `Retry-After` if present |
| **5xx** | Bounded retry with exponential backoff and jitter; keep event in queue |
| **400 / 422 due to payload or schema** | Do not retry broken payload; quarantine and repair data |
| **401 / 403** | Stop rapid retries; fix token/permissions before resending |
| **404 target/path** | Verify endpoint, bucket/database; do not loop bad requests |
| **413 payload too large** | Split into smaller batches, preserving each point's identity |
| **2xx/204 success** | Mark write attempt succeeded per API contract; advance ACK/commit step |

Exponential backoff can follow:

\[
delay_n = \min(delay_{max}, delay_0 \times 2^n) + jitter
\]

where **n** is retry count, **delay0** is initial delay, and **delaymax** is the cap. Jitter prevents clients from retrying together. Bound retry attempts/duration; upon exhaustion, retain messages in queues, route to dead-letter/quarantine, or alert per policy—never drop silently.

### 6.5. Keep payloads invariant across attempts

A subtle bug occurs when a client rebuilds payloads from live state instead of replaying the original message. For instance, attempt 1 writes **temperature=26.4**; after a timeout, the sensor updates to **temperature=26.8**. If retrying the old event pulls the live state, the client silently alters the logical event.

Persist the serialized payload or immutable source data alongside the event ID before sending. To report a new state, emit a new event with a new event time rather than mutating a retry into a different reading.

## 7. When does a retry become a duplicate point?

### 7.1. Same key, same content

~~~text
# Attempt 1
environment,device=s-17 temperature_c=26.4 1796631330123000000

# Attempt 2: exact replay
environment,device=s-17 temperature_c=26.4 1796631330123000000
~~~

Both attempts share the exact key and values. On TSM, the final point state stays unchanged after replay; on Core, the writes do not conflict on values. Still, InfluxDB does not keep a separate counter tracking "received twice". This is an **idempotent state effect**, not exactly-once delivery.

### 7.2. Same key, different field values

~~~text
# Attempt 1
environment,device=s-17 temperature_c=26.4 1796631330123000000

# Attempt 2 with altered payload
environment,device=s-17 temperature_c=27.1 1796631330123000000
~~~

- OSS 1.x/2.x: newer value wins under TSM semantics.
- InfluxDB 3 Core: conflicting values lack a guaranteed winner.

This is no longer a pure retry of an immutable payload. Investigate why the same event identity produced two values. Never rely on server arrival order as a reliable versioning scheme.

### 7.3. Same timestamp, different events

Two messages from the same sensor may occur within the same millisecond while the source reports only `ms` precision. If the writer scales both to identical `ns` timestamps by multiplying by 1,000,000, both events share measurement/tag set/time and collide as duplicates.

Handling depends on data semantics:

- If both readings must remain distinct, capture finer source timestamp resolution whenever possible.
- If business logic intentionally combines readings within a tick, aggregate explicitly before writing.
- If every distinct event must be preserved, design an intentional event-level key and evaluate cardinality, or use a dedicated event store.
- Never silently increment timestamps by 1 ns without documenting that timestamps were artificially shifted.

### 7.4. An `event_id` field does not make points unique

~~~text
sensor_events,device=s-17 event_id="evt-A",temperature_c=26.4 1796631330123000000
sensor_events,device=s-17 event_id="evt-B",temperature_c=26.5 1796631330123000000
~~~

Both lines share measurement, tag set, and timestamp. Changing **event_id** inside a field does not alter the point key; field sets merge and `event_id` collides per edition rules. To include event ID in identity, place it as a tag or use another event model—noting that unique per-event tags spike cardinality in TSM.

## 8. Handling duplicate events without corrupting data

### 8.1. Choose strategy by goal

| Goal | Suitable approach | Limitations |
| --- | --- | --- |
| Need only latest device state | Append-only by event timestamp; query latest record | Never overwrite same timestamp on Core |
| Safely replay an identified metric | Preserve measurement, tags, timestamp, fields, and values | State equivalence holds only when duplicate semantics fit |
| Count each business event exactly once | Use an external event ledger/dedupe store keyed on `event_id` | InfluxDB enforces no unique constraint on an `event_id` field |
| Preserve two readings at identical instant | Increase real timestamp resolution or controlled event identifiers | Unique tag IDs increase TSM cardinality |
| Strip completely identical repeated metrics | Dedup at source/processor if semantics allow | Never dedup if repeated readings carry real distinct meaning |
| Store logs/traces needing per-event lookup | Dedicated event/log/trace store; InfluxDB holds aggregated metrics | Avoid forcing TSM into a transactional event store |

### 8.2. InfluxDB 3 Core: prefer append-only for change history

Core recommends against reusing table + tag set + timestamp to overwrite state. Each change should be a new point with a **unique event timestamp**; retrieve the latest value with SQL:

~~~sql
SELECT
  device_id,
  status,
  temperature,
  time
FROM device_status
WHERE time >= NOW() - INTERVAL '7 days'
  AND device_id = 'sensor01'
ORDER BY time DESC
LIMIT 1;
~~~

Append-only example:

~~~text
device_status,device_id=sensor01 status="active",temperature=72.5 1796631330123000000
device_status,device_id=sensor01 status="active",temperature=73.1 1796631630123000000
device_status,device_id=sensor01 status="inactive",temperature=73.1 1796631930123000000
~~~

To filter "changed since when", store a separate **last_change_timestamp** field. That field aids business queries without **altering point identity**. Preserve true event timestamps; if two events share a timestamp, enforce explicit source rules rather than relying on overwrites.

### 8.3. OSS 1.x/2.x: understand last-write-wins without abusing it

In TSM, field conflict semantics favoring the newer write help when replaying the exact same point to fix a value. Yet do not use it as a concurrent state-update mechanism across multiple producers:

- Two producers may deliver events out of order.
- A delayed retry can overwrite a fresher state.
- Fields omitted from a retry payload remain attached via field-set union.
- A lost HTTP response leaves the client unsure which write won.

When ordered updates are required, emit timestamped/sequenced event points and query the latest under clear rules; when conditional/transactional updates are needed, use a dedicated state store.

## 9. Event IDs, tag cardinality, and where to deduplicate

### 9.1. Event ID as field or tag?

| Placement | Impact on point identity | Best fit |
| --- | --- | --- |
| **String field** | Does not differentiate points | Attaching ID for cross-referencing; not a unique key |
| **Tag** | Alters tag set, creating distinct point identity | Event-level lookups needing ID filters when cost is acceptable |
| **Timestamp** | Part of point identity | Unique event times with sufficient resolution |
| **External dedupe ledger** | Leaves point key unchanged | Counting/deduplicating event IDs in business logic |

In OSS 1.x/2.x TSM, unique tag values per event spawn endless series keys, exploding cardinality and index memory. Never put **request_id**, **message_id**, or UUIDs into tags merely to dodge duplicate points if every value appears only once.

In InfluxDB 3 Core, the engine handles high tag cardinality better than TSM, yet every column, value, and row still incurs storage, query, and management costs. Put event IDs in tags only when event-level queries require it and the schema has been benchmarked.

### 9.2. Why isn't an `event_id` field enough to deduplicate?

InfluxDB enforces no unique constraint on an `event_id` string field. Two points can share an `event_id` at different timestamps and remain two points; two points sharing timestamp and tags with different `event_id` fields merge into one point.

When an event must be counted strictly once, deduplication must check **`event_id` in a store offering unique keys/constraints or equivalent idempotency**. You can maintain a ledger table of processed event IDs, yet you must consider atomicity between updating the ledger and writing to InfluxDB; without a shared transaction across both systems, a crash window still exists between them.

### 9.3. When do you need a separate event store?

If requirements include:
- looking up individual events by ID;
- guaranteeing zero loss and zero double-counting;
- auditing who sent what and when;
- conditional state updates;
- preserving event ordering and offset-based replay;

keep the source of truth in a **durable event log, queue, or transactional database**. Let InfluxDB ingest a copy for time-series analytics: metrics, rollups, latencies, sensor trends, and historical state. Never use a time-series dashboard store as your sole transactional ledger.

## 10. Telegraf: buffers, retries, and tracking metrics

### 10.1. How do output buffers handle destination errors?

Each Telegraf output plugin has its own buffer. When a target is unreachable, metrics wait in the buffer and retry on subsequent flushes. Key parameters:

- **metric_batch_size:** max metrics in one batch.
- **flush_interval:** flush cadence if the batch has not filled.
- **metric_buffer_limit:** max metrics held per output buffer.
- **buffer_strategy:** buffer storage backend, e.g., `memory` or `disk`.

Per Telegraf documentation, buffers default to memory: when full, oldest metrics are dropped to make room for new ones, and RAM buffers vanish when Telegraf stops. Setting **disk** writes each output's buffer to a write-ahead log and resumes flushing after restart, though file growth is uncapped; monitor the buffer directory to prevent filling disks.

### 10.2. Illustrative disk buffer config

~~~toml
[agent]
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "sensor_raw"
~~~

This example uses the **OSS 2.x output**; adjust target, token, and paths for your environment. Disk buffers preserve pending metrics across Telegraf restarts, yet **do not automatically guarantee exactly-once**. If a write succeeds right before a crash before Telegraf records completion, metrics may be re-sent.

### 10.3. Tracking metrics with queue-based inputs

Some input plugins like Kafka, MQTT, or AMQP support **tracking metrics**. For supported internal plugins, Telegraf tracks metrics from input through the pipeline and ACKs messages to the source only once delivered to outputs. If Telegraf stops beforehand, the source can redeliver the messages.

Illustrative Kafka consumer configuration expecting line protocol payloads:

~~~toml
[[inputs.kafka_consumer]]
  brokers = ["kafka-1:9092", "kafka-2:9092"]
  topics = ["sensor-events"]
  consumer_group = "telegraf-sensor-metrics"
  offset = "oldest"
  max_undelivered_messages = 1000
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "sensor_raw"
~~~

**max_undelivered_messages** limits messages read from Kafka awaiting output delivery. Size it alongside **metric_batch_size**, throughput, and target capacity. Too high creates continuous batch pressure; too low throttles flushing efficiency.

Tracking metrics **are not exactly-once**: a crash window remains after output writes succeed and before queue ACK/offset commit. Additionally, Telegraf docs note ACK tracking applies strictly to **internal plugins**; external plugins may ACK metrics regardless of output status. Verify plugin and Telegraf version capabilities before relying on it.

### 10.4. Two distinct layers of protection

| Mechanism | What it protects | What it does NOT protect |
| --- | --- | --- |
| Output memory buffer | Holds metrics briefly on transient output faults | Restarts, buffer overflow, duplicate side effects |
| Output disk buffer | Preserves pending metrics across restarts | Disk exhaustion, atomic source ACK, exactly-once |
| Tracking metrics | Ties source ACK to output delivery | Post-write pre-ACK crash window, external plugin limits |
| Durable queue | Stores messages and replays via offsets/ACKs | Deduplication inside InfluxDB |
| Stable point identity | Makes replaying identical points idempotent | Counting separate deliveries; resolving conflicting writes |
| Dedupe ledger | Blocks already-processed event IDs if atomic | Shared transaction with InfluxDB if external |

## 11. Batching, partial writes, and controlled replay

### 11.1. A batch is not one atomic event

An HTTP request can pack hundreds or thousands of points. A **batch ID** tracks the request without turning inner points into an atomic transaction. When one line fails, partial acceptance versus full rejection depends on endpoint/product and API parameters.

Before retrying a batch:

1. Store an immutable payload or keyed point list.
2. Inspect status codes and response bodies; log failed lines/reasons if provided.
3. Check whether the endpoint allows partial writes.
4. If uncertain which lines succeeded, query/reconcile by point key or replay lines with verified idempotent semantics.
5. Never alter timestamps or tags when splitting/retrying batches.

With **InfluxDB 3 Core**, the native write API offers **accept_partial**; in smoke tests, set **accept_partial=false** if you want the entire batch rejected on any error and your API/version supports it. Never pass this flag to v1/v2 APIs if unsupported.

### 11.2. Splitting batches must never alter point identities

Original batch example:

~~~text
environment,device=s-17 temperature_c=26.4 1765000000000000000
environment,device=s-18 temperature_c=31.2 1765000000000000000
environment,device=s-19 temperature_c=24.9 1765000000000000000
~~~

If split into three requests, every line keeps its exact measurement, tags, fields, and timestamp. If retrying request two, retry only `s-18`'s point or replay with stable keys; never assign fresh current timestamps to the batch.

### 11.3. Reconciling after partial writes

For sources with event IDs, compare:
- messages read from the queue;
- messages ACKed/committed;
- points reported written by responses;
- event IDs in the ledger or DLQ;
- points read back by time range and tags.

You cannot rely solely on **`COUNT(points)`** in InfluxDB to prove exact event delivery counts, since duplicate points can merge. Event-level reconciliation requires source event IDs or a suitable ledger.

## 12. Recommended telemetry pipeline architecture

~~~mermaid
flowchart LR
    A["Sensor / Application"] --> B["Event ID + event_time + sequence"]
    B --> C["Durable queue / event log"]
    C --> D["Consumer / Telegraf"]
    D --> E["Validate + serialize immutable point"]
    E --> F["InfluxDB write API"]
    F --> G["Response / retry"]
    G -->|Success| H["ACK / commit source offset"]
    G -->|Transient failure| C
    G -->|Invalid payload| I["DLQ / quarantine"]
    F --> J["Readback / reconciliation"]
    J --> K["Metrics, dashboards, alerts"]
~~~

A robust operational flow breaks down into seven steps:

1. **Source emits event:** generate stable event ID, event time, and sequence if available; payload stays invariant across attempts.
2. **Durable queue:** retain messages until consumer confirms per broker semantics; size retention, replication, and ACKs properly.
3. **Consumer:** parse and validate schema; log/track event ID metadata; serialize line protocol deterministically.
4. **Write:** send batches with stable point identities; classify errors and retry with backoff.
5. **ACK:** confirm source only after output succeeds per consumer contract; plan for redeliveries across failure windows.
6. **DLQ:** isolate invalid or non-retryable messages; never silently drop.
7. **Reconciliation:** cross-check offsets, event IDs, write logs, and query results to catch backlogs, duplicates, or missing events.

If **exactly-once business processing** is required, explicitly define where dedup state lives and how atomic commits occur. The outbox pattern prevents lost events between business transactions and queue publishing; however, outbox + queue + InfluxDB still span separate systems. Without a sink transaction or idempotent sink effect, crashing between writing InfluxDB and committing dedup state still triggers replays. Never advertise such a pipeline as strictly exactly-once merely because an outbox exists.

## 13. Hands-on checks for duplicates and retries

### 13.1. Experiment on OSS 2.x

Assume bucket **retry_lab** exists and the token holds write/read permissions. Write the same point twice with identical timestamps:

~~~text
retry_probe,device=s-17 value=26.4 1765000000000000000
retry_probe,device=s-17 value=26.4 1765000000000000000
~~~

Expect just one point identity at that timestamp. Now write the same key with a different field value:

~~~text
retry_probe,device=s-17 value=27.1 1765000000000000000
~~~

Under OSS 2.x semantics, the newer field value replaces the old one. Try adding another field:

~~~text
retry_probe,device=s-17 value=27.1,battery_pct=86.5 1765000000000000000
~~~

Field sets merge, so `battery_pct` joins the point.

Read back with Flux:

~~~flux
from(bucket: "retry_lab")
  |> range(start: 2025-12-06T00:00:00Z, stop: 2025-12-07T00:00:00Z)
  |> filter(fn: (r) =>
    r._measurement == "retry_probe" and
    r.device == "s-17"
  )
~~~

The example range is illustrative; choose a range actually covering your test timestamps. Never query relative to `now` when timestamps are hardcoded in the past.

### 13.2. Experiment on InfluxDB 3 Core

Write two points sharing table/tag set/time with different field values:

~~~text
retry_probe,device=s-17 value=26.4 1765000000000000000
retry_probe,device=s-17 value=27.1 1765000000000000000
~~~

Core treats them as one row identity. **Never write tests expecting `27.1` to always win**: conflict resolution is nondeterministic. To model changes, write append-only with distinct event timestamps:

~~~text
retry_probe,device=s-17 value=26.4 1765000000000000000
retry_probe,device=s-17 value=27.1 1765000060000000000
~~~

Query the latest record:

~~~sql
SELECT time, device, value
FROM retry_probe
WHERE time >= TIMESTAMP '2025-12-06T00:00:00Z'
  AND device = 's-17'
ORDER BY time DESC
LIMIT 1;
~~~

### 13.3. Simulating timeouts and client replay

In a lab environment, simulate dropped responses with a proxy or test client:

1. Client sends point `P` with a fixed timestamp.
2. Proxy forwards the request to InfluxDB but drops the response returning to the client.
3. Client observes a timeout and retries **the exact payload `P`**.
4. Query readback to verify point identity and value.
5. Repeat with a differing field value to observe TSM vs. Core differences.

Never run this experiment in production or on real data lacking reconciliation plans. The goal is verifying that the application preserves event times and payloads across retries.

## 14. Diagnostic table for common issues

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| Query shows one point despite queue reporting two deliveries | Both deliveries shared the same point identity and merged | Reconcile event IDs at source rather than counting requests |
| Same event appears at two timestamps | Retry omitted timestamp; server assigned new ingest time | Preserve original `event_time` and precision |
| Older value overwrites newer value on Core | Duplicate point with field conflict, nondeterministic resolution | Switch to append-only with unique timestamps |
| Old field still present after shorter retry payload | Field sets merged; no implicit field deletion | Document semantics; use new status/field versions or separate model |
| Telegraf loses metrics on restart | Default memory buffer is non-persistent | Consider disk buffer with capacity monitoring |
| Telegraf queue redelivers after crash | Crashed after output success before ACK/offset commit | Design idempotent replay and reconciliation |
| Buffer fills while server remains down | `metric_buffer_limit` reached | Increase destination capacity, adjust queues/buffers, alert on drops |
| Retries overload server further | Synchronized retries lacking backoff/jitter | Exponential backoff, jitter, rate limiting |
| Batch errors yet some points appear | Endpoint supports partial writes or response misread | Check API semantics and reconcile point-by-point |
| Two distinct events collapse into one point | Timestamp resolution too coarse or tag set lacks distinction | Capture finer event timestamps, aggregate deliberately, or use event store |
| Different `event_id` fields still merge | Fields do not affect point identity | Use external ledger or intentional event-level key |
| `event_id` tag explodes series count on TSM | Each event spawns a new tag set | Move ID to field/ledger or use appropriate store |

## 15. Pre-production retry design checklist

| Question | Passing criterion |
| --- | --- |
| Does each event have a stable ID? | Same logical event keeps the same ID across all attempts |
| Is event time preserved? | Retries never generate new timestamps |
| Is precision consistent? | All writers serialize using the same contract |
| Is the payload immutable? | Never pull newer live values during a retry |
| Are duplicate semantics known? | Distinguished TSM vs. InfluxDB 3 Core behavior |
| Does retry policy classify errors? | Data 4xx faults not blindly retried; 429/5xx backed off |
| Are partial batches handled? | Explicitly know whether the endpoint accepts partial writes |
| When does queue ACK occur? | After output success per tracking/consumer contract |
| Is the buffer durable? | Understand memory vs. disk, limits, and alerting |
| Is a DLQ operational? | Invalid payloads retained for repair and replay |
| Is reconciliation in place? | Compare offsets, event IDs, write logs, and readbacks |
| Where is exactly-once defined? | System boundaries, dedup keys, and transactions explicitly stated |

## 16. Self-check exercises with answers

**Exercise 1 — Post-write timeout.** A client sends a point, InfluxDB writes it successfully, and the response is lost. Should the client mint a new timestamp on retry?

**Answer:** No. Retrying the same event must preserve measurement/table, tag set, timestamp, precision, and fields. A new timestamp turns the resend into a distinct point.

**Exercise 2 — Event counting.** Kafka reports one record was delivered twice, yet Flux sees only one point. Was Kafka wrong?

**Answer:** No. Both deliveries may have written identical measurement + tag set + timestamp and merged in InfluxDB. Delivery count and stored point count are separate metrics.

**Exercise 3 — Field ID.** Two lines share measurement, tags, and timestamp, but differ in field `event_id`. Are they two points?

**Answer:** No. Fields do not participate in point identity. Field sets merge; an `event_id` field does not create a unique key.

**Exercise 4 — TSM vs. Core.** Two writes share the same key and field key with differing values. How do outcomes differ?

**Answer:** OSS 1.x/2.x TSM retains the later write under duplicate-point semantics; InfluxDB 3 Core makes no guarantee which value survives. Core should use append-only for change history.

**Exercise 5 — Source ACK.** A consumer writes to InfluxDB successfully and crashes before committing the offset. The queue redelivers. Is this a bug or normal at-least-once behavior?

**Answer:** This is the normal redelivery window of at-least-once delivery. The sink must handle replay safely; you cannot claim the queue misdelivered.

**Exercise 6 — Telegraf disk buffer.** Does switching from memory to disk buffer guarantee exactly-once?

**Answer:** No. Disk buffers keep pending metrics across restarts, but they do not establish an atomic transaction between InfluxDB output writes and source ACKs. Replays can still occur.

**Exercise 7 — Reducing cardinality.** A team adds a fresh `request_id` tag to every event to prevent duplicate collapse. What is the risk on TSM?

**Answer:** Every request ID creates a new tag set, rapidly inflating cardinality and index overhead. Prefer fields + an event ledger or a dedicated event store.

**Exercise 8 — Partial batch.** A 100-point batch has one invalid line. Can you assume zero lines were written?

**Answer:** No. Check the endpoint's partial-write semantics, read the response body, and reconcile points. If the v3 API supports it, set `accept_partial=false` for all-or-nothing batches.

## 17. Official version-specific references

1. [InfluxDB OSS 1.x — Frequently asked questions: duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — point keys and field merging.
2. [InfluxDB OSS 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — field union, later-write overwrite, keeping distinct points.
3. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — duplicate points, nondeterministic overwrites, and append-only design.
4. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/) — batching, duplicate data, and write performance.
5. [Telegraf — Metrics and tracking metrics](https://docs.influxdata.com/telegraf/v1/concepts/metrics/) — buffering, tracking, and ACKs for queue-based inputs.
6. [Telegraf — The data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/) — output buffers, retries, memory/disk buffer strategies.
7. [Telegraf — Kafka consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/kafka_consumer/) — `max_undelivered_messages` and tracking metrics.
8. [Telegraf — MQTT consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/) — persistent sessions, QoS, and tracking.

> **Operational principle:** Safe retries start by preserving the logical event, event time, precision, and point identity. At-least-once minimizes lost messages at the expense of potential replays; InfluxDB enforces engine-specific duplicate rules. Use idempotent replay where appropriate, append-only writes for state history in InfluxDB 3 Core, and an authoritative event/dedupe source whenever business requirements truly demand exactly-once.
