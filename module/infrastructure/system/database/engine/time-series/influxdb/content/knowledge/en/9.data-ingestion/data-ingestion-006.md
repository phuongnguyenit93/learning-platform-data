# Handling Error Responses, Partial Writes, and Rejected Data

> **Chapter:** Data Ingestion. **Scope:** Processing HTTP write API results and recovering metrics, sensors, and events when InfluxDB rejects part or all of a batch. The main lab uses **InfluxDB OSS 1.8.x** with `POST /write`; comparisons distinguish InfluxDB OSS 2.x, InfluxDB Cloud (TSM), and InfluxDB 3 Core. This lesson focuses on **response semantics, rejected points, retries, replay, and reconciliation**; detailed line protocol syntax and schema design are assumed as prerequisites.

## 1. Why doesn't sending an HTTP request guarantee all data was written?

A collector sends a 1,000-point batch of CPU, temperature, and device state measurements. The server returns HTTP `400`. Did all 1,000 points fail? Not necessarily. In certain versions and scenarios, InfluxDB accepts the valid points while rejecting a subset due to field type conflicts, timestamps, or retention policies; the response reports `partial write` and the count of dropped points. If the client ignores the response body and retries the whole batch, valid points may be rewritten while bad points keep failing.

Conversely, an HTTP `204 No Content` from synchronous InfluxDB OSS means the batch was accepted and is queryable; in an asynchronous cloud service, `204` may only confirm validation and queuing, while certain points can still be rejected during downstream processing.

Thus, an ingestion pipeline needs **three distinct answers**:

1. **Did the server process the request?** Determined from HTTP status, headers, and body.
2. **How many points were accepted and how many were rejected?** Read partial write / rejected point details and reconcile data.
3. **Is it safe to resend?** Classify the error, fix the data or wait for service recovery, then replay only what is needed.

### Learning objectives

After this lesson, you can:

- Distinguish HTTP request-level failures, point syntax/schema errors, and partial write outcomes.
- Interpret status codes and bodies across InfluxDB 1.x, 2.x, and 3 Core without mixing up rules across endpoints.
- Recognize common failure causes: syntax, timestamp precision, type conflicts, retention, permissions, resources, and payload limits.
- Design retries with backoff, partial replay, dead-letter queues (DLQs), and reconciliation after lost responses.
- Build an InfluxDB 1.8.x lab sending a batch with two valid points and one type-mismatched point, then inspect actual stored data.
- Monitor write success rates, rejected point counts, backlogs, and ingest quality to catch data loss early.

## 2. Interpreting a write response accurately

### 2.1. One request contains many points

The HTTP write API usually receives a body containing multiple line protocol lines. Each line represents a point; a batch is the set sent in one request. Server processing can yield:

| Outcome | Meaning | Client action |
|---|---|---|
| All valid | Every point in the batch was accepted | Record success; proceed to next batch |
| Partially valid | Some points were written, some rejected | Record accepted count; repair/replay only rejected subset |
| Entirely rejected | Request or batch failed under endpoint rules | Fix root cause before retrying |
| No response received | Client cannot tell how far the server got | Mark status as **unknown**; reconcile before resending |

Never interpret an HTTP status in isolation from **server version and endpoint**. For example, HTTP `400` indicates partial writes in some paths, while on a compatibility endpoint in InfluxDB 3, `400` can mean the whole batch was rejected.

### 2.2. Two layers of information to record

**HTTP response** provides request-level results:

- Status code: `204`, `400`, `401`, `404`, `413`, `422`, `429`, `500`, `503` depending on server/edition.
- Headers: e.g., `Retry-After` if the service asks callers to wait before retrying.
- Body: error message, error type, rejected lines, dropped count, or permission/resource details.

**Point-level result** identifies which data failed:

- Line number or raw content of rejected lines (if provided by the endpoint).
- Measurement/table, field, data type, or timestamp involved.
- Rejected point count, e.g., `dropped=1` or `1 out of 6 points rejected`.
- Reason: parse error, type conflict, invalid timestamp, retention violation, schema limit...

In InfluxDB 1.x, error bodies are typically JSON with an `error` key. In InfluxDB 2.x, error bodies may carry `code` and `message`, with rejected point info inside `message`. InfluxDB 3 Core `/api/v3/write_lp` returns an error list containing line details under `data`. Never write parsers tied to one rigid message string; retain status, sanitized raw body (secrets stripped), and version-specific parsers.

### 2.3. `204` does not always provide the same guarantee

| Deployment | Meaning of `204` |
|---|---|
| InfluxDB OSS 1.x | Write succeeded per v1 endpoint; empty response body |
| InfluxDB OSS 2.x | Synchronous write; all request data was written and is queryable |
| InfluxDB Cloud (TSM) | Request validated and queued; processed asynchronously, rejected points may still occur post-ACK |
| InfluxDB 3 Core with `no_sync=false` (default) | Acknowledged after data flushes/persists to WAL under default mechanism |
| InfluxDB 3 Core with `no_sync=true` | Early acknowledgment before WAL persistence completes; lower latency but weaker durability |

Therefore, dashboards counting only HTTP `204` cannot verify all deployment types. Know whether you target OSS, Cloud, or Core, which endpoint is called, and whether async/`no_sync` modes are active.

## 3. Responses and partial writes across generations

### 3.1. InfluxDB OSS 1.x — `POST /write`

v1 endpoint:

```http
POST /write?db=telemetry&rp=raw_7d&precision=ns
Content-Type: text/plain

cpu,host=edge-01 usage_user=18.5 1735689600000000000
cpu,host=edge-02 usage_user=21.0 1735689600000000000
```

Key status codes:

| Status | Meaning in v1 write API | How to handle |
|---|---|---|
| `204` | Write succeeded | Record request and sent point count |
| `400` | Bad request: line protocol syntax or type conflict; some point-level errors report `partial write` | Read body; look for `partial write` and `dropped=N`; do not infer whole-batch success/failure solely from status |
| `401` | Authentication failed | Check user/password and auth settings |
| `404` | Database does not exist | Verify `db` parameter and database creation |
| `413` | Request too large | Shrink batches, check client/server/proxy limits |
| `500` | Internal server error; e.g., nonexistent retention policy | Check server logs, RP name, and service health |

**1.x quirk:** a message like:

```json
{
  "error": "partial write: field type conflict: input field \"temperature_c\" on measurement \"sensor\" is type string, already exists as type float dropped=1"
}
```

indicates at least one point was dropped due to a field type conflict. If the batch contained other valid points, do not assume all were rejected. Read the `dropped` count, then **query to reconcile** which valid points landed. Even for whole-request parse errors lacking partial details, avoid guessing data state without checking.

Common partial write errors in 1.x:

- `field type conflict`: field key received a type differing from existing shard type.
- `points beyond retention policy dropped=N`: timestamps of some points fall outside the RP retention window.
- `invalid field name` or `invalid tag key`: illegal key, e.g., using `time` as a field/tag key.
- `max series per database exceeded` or cache/engine limits: some points rejected for breaching limits.

**Note:** `dropped=N` gives the count of dropped points in the message, not failed request count, nor does it identify which exact lines succeeded if unlisted. When accuracy matters, query the destination by known timestamps/tags/measurements.

### 3.2. InfluxDB OSS 2.x — `POST /api/v2/write`

InfluxDB OSS 2.x processes writes synchronously. Response rules differ from 1.x:

| Status | Meaning | Batch outcome |
|---|---|---|
| `204` | Success | Whole request written and queryable |
| `400` | Bad request, e.g., first line protocol line fails syntax | **Entire batch rejected**, zero points written |
| `401` | Missing/invalid token or no write permission on bucket | Nothing written |
| `404` | Organization/bucket does not exist | Nothing written |
| `413` | Request too large | Nothing written |
| `422` | Syntactically valid request, but some or all points rejected due to semantic, schema conflict, or retention errors | Valid points still written and queryable; body describes errors |
| `500` | Internal server error | Check logs and health |
| `503` | Service temporarily unable to accept writes | Honor `Retry-After` if present; bounded retry |

Crucially, **`400` and `422` are not interchangeable** in InfluxDB OSS 2.x: `400` indicates a malformed request rejecting the whole batch; `422` can be a partial write where accepted points remain written. When a `422` body has a `message` mentioning `partial write`, read error reasons and rejected counts before replaying.

In InfluxDB Cloud (TSM), writes are queued and processed asynchronously. A `204` response can mean the request was queued yet still produce rejected points during processing. Cloud provides a `rejected_points` measurement in the `_monitoring` bucket to track dropped points; this monitoring setup **should not be assumed present by default in OSS deployments**.

### 3.3. InfluxDB 3 Core — distinguishing native and compatibility endpoints

InfluxDB 3 Core exposes multiple line protocol write endpoints. Partial write behavior depends on the **endpoint**:

| Endpoint | Behavior when one line errors |
|---|---|
| `POST /api/v3/write_lp` | Default `accept_partial=true`: writes valid lines, returns `400` with list of rejected lines. With `accept_partial=false`: rejects whole batch |
| `POST /api/v2/write` (compatibility) | All-or-nothing: if one line fails, whole batch rejected with `400`; `accept_partial` is ignored |
| `POST /write` (v1 compatibility) | All-or-nothing per current Core docs; if any line fails, whole batch rejected with `400` |

With `/api/v3/write_lp`, the body may contain:

```json
{
  "error": "partial write of line protocol occurred",
  "data": [
    {
      "original_line": "home,room=Sunroom temp=\"hi\" 1735549200",
      "line_number": 2,
      "error_message": "invalid column type for column 'temp', expected float, got string"
    }
  ]
}
```

`accept_partial=true` is the native endpoint default; valid lines are written. `accept_partial=false` guarantees that if any line fails, **zero points in the batch are written**. This helps when a batch is an atomic business unit that must not partially apply, though it increases replay volume if just one point fails.

InfluxDB 3 Core can also return `422 Unprocessable Entity` when writes breach schema limits (database, table, column, tag column, or field counts); a partial write hitting those limits may also return `422`. Do not treat 3 Core `422` identically to OSS 2.x `422` without checking the body and endpoint.

**`no_sync` is a durability decision:** `no_sync=true` can return responses before WAL sync completes. Never use it simply to lower latency for irreplaceable events, transactions, audits, or telemetry requiring strict persistence.

## 4. Classifying causes of rejected data

### 4.1. Data errors: fix before replaying

| Error group | Examples | Symptoms | Remediation |
|---|---|---|---|
| Line protocol parse | Missing field, bad delimiter, invalid escaping | `unable to parse`, malformed line | Fix encoder/serializer; inspect raw line |
| Timestamp/precision | Unix seconds sent while API expects ns; out-of-range timestamp | `bad timestamp`, time outside range, data lands near 1970 | Align precision, timezone, and clocks; replay with right timestamp |
| Field type/schema | Float field sent as string; tag/field conflict | `field type conflict`, schema conflict | Normalize producer; if schema change is intentional, run planned migration |
| Retention | Point older than RP/bucket allows | `points beyond retention policy dropped=N` | Pick right RP/bucket; review backfill windows and retention |
| Schema/cardinality limit | Too many tag values, exceeding allowed series/columns | `max series...`, schema limit | Redesign tags/fields; cut cardinality or raise limits carefully |
| Batch too large | Body exceeds proxy/server limit | `413` or client/proxy connection close | Shrink points/bytes per batch; compress if endpoint supports it |

Data errors usually **never self-heal on retry**. Resending the same type-mismatched line 100 times only floods logs, queues, and CPU. Fix the data or route it to a DLQ.

### 4.2. Permission and resource errors: not fixed by changing line protocol

| Error group | Common symptoms | Action |
|---|---|---|
| Authentication | `401`, missing/invalid token | Verify credentials, token expiry, headers; rotate secret if leaked |
| Authorization | `403` or permission error in body | Verify write rights on exact database/bucket |
| Resource not found | `404` | Check database, bucket, organization, RP, or endpoint names |
| Rate/quota | `429` on rate-limited services | Respect `Retry-After`, cut concurrency/rate, check quotas |
| Service unavailable | `503`, possibly with `Retry-After` | Backoff, health-check, retain data in durable buffer |
| Internal error | `500` | Check server logs, disk space, WAL, shards/engine, infrastructure faults |
| Network timeout/reset | No HTTP status or client timeout | Outcome **unknown**; reconcile before replaying |

A `401` should not be continuously retried with the same token. A `404` cannot be solved with backoff if the database/bucket genuinely does not exist. A `503` is transient and retryable, yet must remain bounded to avoid retry storms.

### 4.3. Distinguishing rejected, dropped, missing, and duplicate

- **Rejected point:** server received the request and refused the point under a defined rule; response may specify line/reason.
- **Dropped point:** server discarded the point, often citing `dropped=N`; identify whether caused by retention, schema, or engine limits.
- **Missing point:** query finds no data. Could stem from ingest lag, rejection, wrong DB/RP/bucket, wrong timestamp/precision, or wrong query window; does not guarantee a rejected response occurred.
- **Duplicate point:** identical measurement, tag set, and timestamp written again. InfluxDB may merge field sets and overwrite matching keys; retries may not create a new point, yet altered payloads can mutate existing values.

Never use "dropped" as a catch-all term for missing data. Record exact server reasons and reconciliation findings.

## 5. Workflow for handling a failed batch

```mermaid
flowchart TD
    A["Send batch and wait for response"] --> B{"HTTP response received?"}
    B -->|No| C["Mark UNKNOWN<br/>keep batch and reconcile"]
    C --> D{"Determine already-written points?"}
    D -->|Yes| E["Replay only missing subset"]
    D -->|Unclear| F["Query/investigate by key & timestamp<br/>no blind retries"]
    B -->|Yes| G{"Status and body"}
    G -->|204| H["Record success per version semantics"]
    G -->|Partial / rejected| I["Split accepted and rejected"]
    I --> J["Record accepted"]
    J --> K["Fix rejected, DLQ if unfixable yet"]
    K --> L["Replay repaired points"]
    G -->|Auth / resource| M["Fix credentials or resource"]
    G -->|429 / 503 / transient| N["Backoff and bounded retry"]
    G -->|Payload / schema| O["Fix producer or batch"]
```

### Step 1 — Save request context before sending

Each batch should have a record at the collector/ingest gateway layer:

| Field | Purpose |
|---|---|
| `batch_id` | Application-level batch identifier |
| `source_id` | Collector, gateway, or sending device |
| `database/bucket` and `measurement set` | Identifies write target |
| `server_version`, `endpoint` | Selects right parser/semantics |
| `first_timestamp` / `last_timestamp` | Data time span |
| `point_count`, `payload_bytes` | Volume and size reconciliation |
| `attempt`, `sent_at` | Tracks retries and latency |
| `payload_hash` | Integrity verification without duplicating sensitive payloads in logs |

To support replay, keep the original payload or normalized equivalent in a durable queue/DLQ. Never discard source points while storing only the error message.

### Step 2 — Read status, headers, and body

Use an HTTP client that preserves the response body on non-2xx statuses. With `curl`:

```bash
curl -sS -i -XPOST \
  'http://localhost:8086/write?db=telemetry&rp=raw_7d&precision=ns' \
  --data-binary @batch.lp
```

`-i` shows status and headers; `--data-binary` preserves batch line breaks. In application code, never check only exceptions or a boolean `success` flag; parse the response body according to the endpoint. Never log tokens, passwords, or sensitive payload data into shared logs.

### Step 3 — Classify errors and split the dataset

When a partial response reports line numbers or a rejected list, map lines back to source records and partition them:

- `accepted`: acknowledged by server; no need to resend once reconciled.
- `rejected_permanent`: syntax, schema, precision, or retention errors; fix data or quarantine.
- `retryable`: server temporarily unavailable, rate limited, recoverable network errors.
- `unknown`: no response, client disconnect, or timeout after sending; needs reconciliation.

If the server returns only `dropped=N` without listing individual lines, use smaller batches or split batches in half to locate failing points. **Binary splitting** sends the first/second halves turn by turn, subdividing failing subsets until bad points are isolated. Apply this only to reproducible data errors; never use it to bypass quotas or hammer an overloaded server.

### Step 4 — Fix the root cause, not just the response

Examples:

- `temperature_c` is float but producer sends string: fix casting at the source.
- Timestamps are seconds while request declares `ns`: fix `precision` rather than guessing multipliers on timestamps.
- Points fall outside retention: decide whether to backfill into another RP/bucket or drop per policy; never extend production retention just to hide a bug.
- Token lacks permission: grant exact write permission or fix target; never switch temporarily to an admin token.
- Payload too large: split batches and cap concurrency; never bypass proxy limits.

### Step 5 — Replay and verify

Resend **only repaired or unwritten points**. Whenever possible, keep stable timestamps and tag sets for idempotent replay. Then query readback across the relevant time span, measurement, tags, and fields, comparing counts and values against source records. Mark a batch complete only when:

1. All points are confirmed written; or
2. Rejected points are durably stored in the DLQ per policy with an assigned owner; or
3. Points are intentionally discarded with documented justification and an audit record.

## 6. InfluxDB OSS 1.8.x lab: batch with two valid points, one dropped point

**Prerequisites:** InfluxDB OSS 1.8.x running at `http://localhost:8086`; `influx` CLI, `curl`, and Bash shell. Run only inside a dedicated **lab database**, never in production. This exercise uses historical 2025 timestamps and an infinite retention policy so data is not expired regardless of when learners run it.

### 6.1. Create database and RP

From shell:

```bash
influx -precision rfc3339
```

In InfluxDB CLI:

```sql
CREATE DATABASE "write_feedback_lab"
USE "write_feedback_lab"
CREATE RETENTION POLICY "lab_infinite" ON "write_feedback_lab" DURATION INF REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "write_feedback_lab"
```

Confirm `lab_infinite` is the default RP with infinite duration. These commands are for InfluxDB 1.x; do not use `CREATE RETENTION POLICY` in 2.x/3.x labs.

### 6.2. Seed baseline schema with a float field

In the CLI:

```sql
INSERT sensor,device=baseline temperature_c=28.0 1735689600000000000
SHOW FIELD KEYS FROM "sensor"
```

Expect `temperature_c : float`. The baseline point ensures measurement `sensor` already defines `temperature_c` as float in the shard covering 2025-01-01.

### 6.3. Send a batch containing one type-mismatched point

In Bash, create `batch.lp`:

```bash
cat > batch.lp <<'EOF'
sensor,device=d-01 temperature_c=29.0 1735689600000000000
sensor,device=d-02 temperature_c="too-hot" 1735689660000000000
sensor,device=d-03 temperature_c=30.0 1735689720000000000
EOF
```

Send all three points in one request:

```bash
curl -i -XPOST \
  'http://localhost:8086/write?db=write_feedback_lab&rp=lab_infinite&precision=ns' \
  --data-binary @batch.lp
```

**Expected result on InfluxDB 1.8.x:** HTTP `400` with a body like `partial write: field type conflict ... dropped=1`. Point `d-02` is rejected because `temperature_c` is a string while the field is already float. The two valid points `d-01` and `d-03` may have been written.

Do not judge solely from status `400`. `partial write` and `dropped=1` in the body are point-level signals. Verify actual stored data:

```sql
SELECT "temperature_c"
  FROM "lab_infinite"."sensor"
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time < '2025-01-01T00:04:00Z'
  ORDER BY time ASC
```

Expect baseline, `d-01`, and `d-03`; `d-02` should be absent. If results differ, read the full response and server logs, verify database/RP/timestamp, and proceed carefully.

### 6.4. Fix and replay only the rejected point

Change the string to float and resend only point `d-02`:

```bash
curl -i -XPOST \
  'http://localhost:8086/write?db=write_feedback_lab&rp=lab_infinite&precision=ns' \
  --data-binary 'sensor,device=d-02 temperature_c=29.5 1735689600000000000'
```

Expect HTTP `204 No Content`. Query again:

```sql
SELECT "temperature_c"
  FROM "lab_infinite"."sensor"
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time < '2025-01-01T00:04:00Z'
  ORDER BY time ASC
```

All four devices/points should now appear: baseline, `d-01`, `d-02`, `d-03`. This lab shows why **you do not retry the whole batch when two points already succeeded**; replaying only the repaired point minimizes duplicate writes and simplifies reconciliation.

### 6.5. Conceptually testing timestamp/retention errors

If a request carries Unix seconds without `precision=s`, InfluxDB 1.x defaults to nanoseconds. Points land near 1970 and get dropped under finite retention policies. If the body reports `points beyond retention policy dropped=N`, verify:

- The `precision` query parameter matches the payload.
- Timestamps represent event time vs. ingest time.
- Target `db` and `rp` are correct.
- Current RP and shard groups cover the backfill range.

Never extend production retention before verifying actual timestamps; wrong precision creates anomalous historical timestamps or heavy replay load.

## 7. Retries, idempotency, and write ordering

### 7.1. Retry decision matrix

| Condition | Retry immediately? | Recommended action |
|---|---|---|
| `204` with synchronous semantics | No | Mark batch succeeded; periodic reconciliation still advisable |
| `400` syntax/type error in v1 or v2 | Do not retry same payload | Fix lines/schema; isolate and replay rejected points |
| `422` partial in OSS 2.x | Do not retry whole batch | Read body; replay rejected points after fixing |
| `400` partial in v3 `/api/v3/write_lp` | Do not retry whole batch | Use `data[].line_number`/`error_message`; fix and resend rejected lines |
| `400` on v3 `/api/v2/write` or `/write` compatibility | No | Whole batch rejected; fix batch and resend |
| `401` / `403` | No | Fix authentication/authorization |
| `404` | No | Verify target resource/destination |
| `413` | Do not resend same size | Split payload smaller |
| `429` / `503` with `Retry-After` | Yes, after wait | Honor header; cap concurrency and retries |
| `500` | Conditionally | Bounded backoff; check server logs and health |
| Timeout / disconnect without response | Blind retry prohibited | Mark `unknown`; query to reconcile or replay via idempotency key |

### 7.2. Exponential backoff and retry limits

For recoverable faults, use exponential backoff with jitter so collectors do not retry in lockstep:

```text
delay_n = min(max_delay, base_delay * 2^attempt) + random_jitter
```

Illustrative policy: `base_delay=1s`, `max_delay=60s`, plus random jitter; attempt counts and total retry duration must fit data SLAs. If the response includes `Retry-After`, prioritize the server-requested delay. Once retry budgets exhaust, move the batch to a durable queue/DLQ and alert instead of dropping silently.

Never retry the same batch concurrently in parallel; this spikes load, scrambles time ordering, and causes duplicates/overwrites. With synchronous InfluxDB OSS, wait for the prior request's response before sending the next if ingestion ordering matters.

### 7.3. Idempotency and duplicate points

InfluxDB identifies points by **measurement + tag set + timestamp**. Writing the same point again usually merges field sets, with newer matching field keys overwriting older values. Consequences:

- Retrying a metric with identical timestamp, tags, and field values generally does not create a second logical point.
- If timestamps are server-generated (omitted from line protocol), retries create distinct points at different times.
- If the same timestamp/tag set carries modified payloads, retries can overwrite old fields or merge new fields.
- Events whose timestamps are rounded to seconds/milliseconds can collide in identity with separate events; adding `event_id` as a field does **not** alter point identity.

Designing safe retries:

1. Assign stable source timestamps when exact replay is needed; store original timestamps and precision.
2. Track `batch_id` and source offset/event ID in the ingest/queue layer rather than relying solely on InfluxDB to track delivery.
3. On timeout, query by known measurement, tags, time range, and fields to check whether the point landed.
4. For events requiring zero loss and zero duplication, maintain an idempotent event ledger/queue; InfluxDB is a time-series query store, not an end-to-end exactly-once transaction engine.

### 7.4. Write ordering and late-arriving data

Sending a new request before receiving the prior response makes processing/ACK ordering hard to reason about. When event order matters, wait for acknowledgments before committing offsets or sending the next batch in the same partition. Late-arriving data can still be written if timestamps fall within retention and schema matches; however, real-time queries/alerts may have already evaluated that window. Distinguish **event time**, **ingest time**, and **processing time**.

## 8. Dead-letter queues and replaying rejected data

### 8.1. When to use a DLQ

A DLQ durably stores records/batches that failed after classification. Use it when:

- Data errors require producer or operator fixes.
- A batch had invalid points while the valid portion was already accepted.
- The service failed to recover within retry limits.
- Responses cannot be parsed to identify accepted points; keep originals for reconciliation.

A DLQ record should contain:

| Field | Content |
|---|---|
| `source_event_id` / `batch_id` | Source and batch identifiers |
| `payload` or encrypted payload | Original data needed for replay |
| `endpoint`, `server_version` | Target and semantics |
| `database/bucket`, `rp` if applicable | Intended write destination |
| `http_status`, redacted `response_body` | Failure evidence |
| `line_number` / `point_key` | Position of rejected point if known |
| `first_seen`, `last_attempt`, `attempt_count` | Retry lifecycle |
| `reason_code`, `owner`, `resolution` | Root cause, assignee, and resolution |

Never store API tokens, passwords, private keys, or unnecessary raw PII inside DLQs. Encrypt stored payloads, restrict read access, enforce DLQ retention, and audit exports/replays.

### 8.2. Pipeline state machine

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> InFlight: send batch
    InFlight --> Accepted: all points accepted
    InFlight --> Partial: some points rejected
    InFlight --> RetryWait: transient error
    InFlight --> Unknown: no response
    Partial --> Repaired: fix invalid points
    Partial --> DeadLetter: cannot repair yet
    RetryWait --> Pending: backoff elapsed
    Unknown --> Reconciled: query/ledger confirms result
    Unknown --> Pending: safe replay confirmed
    Repaired --> Pending: replay rejected subset
    DeadLetter --> Repaired: operator/producer fixes
    Accepted --> [*]
    Reconciled --> [*]
```

**Offset commits:** With Kafka or message brokers, commit/ack offsets only once data is accepted per endpoint semantics or failed records are durably persisted to the DLQ. Committing immediately upon sending the HTTP request risks losing data on timeouts or partial writes before consumers can reconcile.

### 8.3. Replaying without corrupting valid data

Replay workflow:

1. Read a group of DLQ records by reason/tenant/measurement.
2. Check current schema versions and transformation rules.
3. Build a clean payload preserving source event IDs and required timestamps.
4. Send small batches; capture response bodies; verify accepted/rejected counts.
5. Query readback and reconcile; mark DLQ records resolved only after verification passes.
6. If errors persist, update reason/attempts and return to DLQ without infinite replay loops.

For historical backfills, partition by time range/measurement and rate-limit traffic; never replay an entire month in one request. If the RP already purged raw data or timestamps exceed retention, make a business storage/backfill decision before resending.

## 9. Monitoring write quality and detecting data loss

### 9.1. Metrics to track

| Metric | Interpretation | Signal to investigate |
|---|---|---|
| `write_requests_total` by status | Count of 2xx/4xx/5xx requests | Abnormal spike in 400/422/401/503 |
| `points_sent_total` | Total points sent by client | Compare against accepted/rejected |
| `points_accepted_total` | Points confirmed or reconciled written | Lower than sent volume |
| `points_rejected_total` by reason | Rejected points by syntax/schema/retention | Sudden jump in one reason |
| `write_latency` | Server response time | p95/p99 climb, timeouts |
| `retry_attempts_total` | Retry count | Retry storm or stuck batches |
| `dlq_depth` and `oldest_dlq_age` | Backlog and age of failed records | DLQ grows steadily with no owner acting |
| `ingest_lag` | Difference between event time and ingest time | Data arriving late |
| `queue_lag` / buffer usage | Whether collector/gateway keeps up with source | Full buffers, client-side drop risk |
| `readback_gap` | Gap between source and queryable data | HTTP success yet missing points |

Counting successful requests never substitutes for counting successful points: one request may carry thousands of points, or some points may be rejected.

### 9.2. Tracking rejected points by deployment

- **InfluxDB 1.x:** collect error bodies/server logs; `partial write` and `dropped=N` messages help categorize errors. Pair with collector metrics and reconciliation queries.
- **InfluxDB OSS 2.x:** synchronous handling; read `422`/`message` and track rejected points at the client/ingest gateway layer.
- **InfluxDB Cloud (TSM):** due to async writes, monitor the `rejected_points` measurement in `_monitoring` alongside responses per Cloud docs.
- **InfluxDB 3 Core:** on `/api/v3/write_lp`, store `data[].line_number` and `error_message`; on compatibility endpoints, apply all-or-nothing semantics.

Do not lump every error into a single `write_error_total` counter. Break down at least by status, reason, endpoint, database/bucket, and producer version so on-call engineers can pinpoint what to fix.

### 9.3. Alerting based on data impact

- Rejected CPU/temperature metrics leave dashboard gaps; alert if no fresh samples arrive within expected intervals.
- Missing samples skew counter rates/deltas; check ingest lag and sample counts before reporting throughput.
- Rejected alert or audit events require DLQ and priority triage; do not ignore them just because aggregate dashboards still render.
- If the server returns `204` yet readback gaps persist on an async Cloud tier, inspect rejected points/monitoring and queue states rather than retrying infinitely.

## 10. On-call runbook checklist

When data loss or write errors appear:

1. Identify **server version, edition, endpoint**, and target database/RP/bucket.
2. Save HTTP status, headers, and body; redact credentials/secrets before logging or ticketing.
3. Look for `partial write`, `dropped=N`, `line_number`, `message`, or `Retry-After`.
4. Determine request-level vs. point-level failure; separate accepted, rejected, retryable, and unknown.
5. Inspect syntax, field types/schemas, timestamp precision, retention, resources, permissions, and payload size.
6. Stop retrying deterministic data errors; move unfixed records to the DLQ.
7. For timeouts/lost responses, reconcile before replaying; use stable timestamps/point keys.
8. Replay rejected or unwritten subsets; verify accepted/rejected counts.
9. Query readback for exact measurement, tags, time range, DB/RP/bucket; compare with source.
10. Update the incident record with lost/recovered counts, root cause, producer fix, and prevention steps.

## 11. Reinforcement exercises

### Exercise 1 — Reading a 1.x partial write message

InfluxDB OSS 1.8.x returns:

```json
{
  "error": "partial write: field type conflict: input field \"temperature_c\" on measurement \"sensor\" is type string, already exists as type float dropped=2"
}
```

The batch held 100 points. Explain what is known, what is unknown, and the next step.

**Answer:** We know at least 2 points were dropped due to a field type conflict; we must not conclude all 100 points failed. The response does not identify which two points succeeded or dropped, so query to reconcile by timestamp/tags or split/replay carefully. Fix the producer so `temperature_c` stays float, then resend only rejected points.

### Exercise 2 — Distinguishing InfluxDB 2.x `400` and `422`

One `/api/v2/write` request has a malformed line, and another has a field type conflict. In OSS 2.x, which status typically matches each? Can you immediately retry the original batch?

**Answer:** A malformed request returns `400` and rejects the whole batch. Semantic/schema conflicts can return `422`; valid points still write while rejected points are detailed in the body. Never blindly retry either batch; inspect the response, repair, and replay only rejected subsets.

### Exercise 3 — InfluxDB 3 Core endpoints

A batch has three lines, and line two violates the schema. Compare `/api/v3/write_lp?accept_partial=true`, `accept_partial=false`, and `/api/v2/write`.

**Answer:** `write_lp` with `true` (default) writes valid lines and returns `400` with an error list; with `false`, it rejects the whole batch. The compatibility endpoint `/api/v2/write` does not support partial writes, returning `400` and writing zero lines if any line fails.

### Exercise 4 — Lost response after sending

A client sends a batch and times out after 10 seconds with no status or body. Name two steps to take before retrying.

**Answer:** Mark the batch `unknown`, keep payload and batch ID; check server/network logs and query readback by measurement/tag/timestamp to determine whether points landed. Replay only missing points after reconciling or when reliable idempotency is in place.

### Exercise 5 — Designing retries for three error types

Choose actions for: (a) `401 Unauthorized`; (b) `503 Service Unavailable` with `Retry-After: 10`; (c) `partial write: points beyond retention policy dropped=5`.

**Answer:** (a) stop retrying, fix token/permissions; (b) wait at least 10 seconds, bounded retry with backoff while keeping buffer; (c) do not resend whole batch, inspect RP/timestamps and fix destination or quarantine the 5 dropped points.

### Exercise 6 — Idempotency when replaying events

An event is sent twice with the same measurement/tag set, but the client omits timestamps. Why can this create two points? What changes if a fixed timestamp is sent?

**Answer:** Without timestamps, the server assigns receive time on each write; two sends can produce two points at different timestamps. With a fixed timestamp and identical measurement/tag set, duplicate writes can merge field sets/overwrite matching keys. This stabilizes retries but is not an exactly-once transaction; pipelines still need event IDs/ledgers and reconciliation.

## 12. Takeaways and reference docs

- **Never infer partial write behavior from HTTP status alone.** Always inspect the body and check endpoint/version semantics.
- InfluxDB 1.x reports `partial write` and `dropped=N` in responses; HTTP `400` can accompany point-level drops.
- InfluxDB OSS 2.x: `204` means full batch success; `400` malformed request rejects the whole batch; `422` can partially reject semantic errors.
- InfluxDB 3 Core: native `/api/v3/write_lp` accepts partial batches by default; compatibility `/api/v2/write` and `/write` are all-or-nothing.
- **Retrying broken data does not make it valid.** Classify permanent/transient/unknown faults, fix schemas or precision, use backoff and DLQs.
- **Never retry blindly on timeout.** Reconcile first; keep timestamps/identities stable to avoid duplicates and unintended overwrites.
- Monitor **point-level accepted/rejected counts**, ingest lag, retries, DLQs, and readback gaps rather than just counting successful HTTP requests.

Official documentation:

1. [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/) — `POST /write` statuses, `db`, `rp`, precision, and request limits.
2. [InfluxDB OSS 1.x — Error messages](https://docs.influxdata.com/influxdb/v1/troubleshooting/errors/) — parse errors, type conflicts, retention, and `partial write`.
3. [InfluxDB OSS 1.x — Write data guide](https://docs.influxdata.com/influxdb/v1/guides/write_data/) — sending line protocol via API and `curl` examples.
4. [InfluxDB OSS 2.x — Troubleshoot issues writing data](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — `204`, `400`, `422`, rejected points, and `Retry-After`.
5. [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/) — `/api/v2/write` endpoint and responses.
6. [InfluxDB Cloud (TSM) — Troubleshoot writes](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/) — asynchronous writes, rejected points, and the `rejected_points` measurement.
7. [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — precision, `accept_partial`, `no_sync`, and per-endpoint responses.
8. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — accepted/rejected lines and partial write options.
9. [InfluxDB 3 Core — Troubleshoot writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — statuses, rejected lines, schema, and ingest limits.
