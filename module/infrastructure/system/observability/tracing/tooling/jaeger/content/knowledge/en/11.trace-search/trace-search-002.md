# Relative Time Ranges, Absolute Time Ranges, and Timezones When Searching

When searching for a trace in Jaeger v2, the time condition determines the dataset that the Query service needs to search. A trace may have been ingested and stored successfully yet fail to appear because the search window is too narrow, the operator picked the wrong date, the browser displays a different timezone, or the clock on the span-producing service is skewed. Reading time ranges accurately helps narrow results, compare multiple runs, and avoid mistakenly concluding that a trace was lost.

Jaeger supports looking up traces by time range. Users often choose relative ranges such as "Last 15 minutes" or absolute ranges with specific start and end timestamps. Relative ranges are convenient for ongoing investigations; absolute ranges are suitable when reproducing a past incident or correlating with logs, metrics, and deployment events. Either way, you must clearly identify the timezone, timestamp precision, and when data actually arrives in storage.

## 1. How is time represented in a trace?

A span has a start time and an end time. OpenTelemetry represents span timestamps in Unix epoch nanoseconds in the OTLP data model. The Unix epoch is `1970-01-01T00:00:00Z`; the `Z` suffix denotes UTC. Each span also has a duration, typically calculated as end time minus start time.

For example, a span starting at `2026-12-08T09:15:20+07:00` and ending at `2026-12-08T09:15:21.250+07:00`:

- The start time corresponds to `2026-12-08T02:15:20Z`.
- The end time corresponds to `2026-12-08T02:15:21.250Z`.
- The duration is 1,250 ms.

The first two representations refer to the exact same instant in time. `+07:00` indicates the offset from UTC; `Z` means UTC. Timezone does not change the actual instant, but it changes the wall-clock time the reader sees.

A trace can contain spans created across multiple hosts, containers, or geographic regions. Each process gets time from its system clock. If clocks are not synchronized, timestamps between spans can drift, making the timeline look as if a child span started before its parent or producing nonsensical durations. Therefore, time-based lookups require checking both timezone and clock quality.

## 2. Relative time ranges

Relative time ranges are calculated based on the current time when the query executes. For example:

| Selected range | Meaning |
|---|---|
| Last 5 minutes | From current time minus 5 minutes to current time |
| Last 15 minutes | From current time minus 15 minutes to current time |
| Last 1 hour | From current time minus 1 hour to current time |
| Last 6 hours | From current time minus 6 hours to current time |
| Last 24 hours | From current time minus 24 hours to current time |

Preset names and options may vary across Jaeger UI versions. The key point is that the end boundary continues shifting over time. If you run the same "Last 15 minutes" query at two different times, the two queries do not cover the same data window.

### When should you use a relative range?

- Investigating errors that just occurred or are ongoing.
- Checking a deployment that just completed.
- Verifying that an application just sent sample traces.
- Monitoring a service experiencing rising latency or error rates.
- Gradually expanding the search window when the exact incident time is unknown.

For example, after sending a test request, select the last 15 minutes, filter by service name, and search for traces. If no results appear, widen to 1 hour and verify the clock of the trace-generating machine. Do not immediately conclude OTLP ingest failed when the search window might simply have missed the request's timestamp.

### Limitations of relative ranges

Relative ranges shift with query time and do not automatically save fixed timestamps. When sharing investigation findings, record the query execution time and the corresponding absolute range. For example, instead of writing only "searched last 30 minutes", write "queried at 10:30 UTC+07, covering 10:00 to 10:30 UTC+07 on 2026-12-08".

Relative ranges also do not guarantee data readiness. An application may create a span at time T, but the exporter, Collector, Kafka, or storage may finish writing it several seconds or minutes after T. If querying immediately does not return the trace, wait a reasonable moment, retry, and check exporter/storage errors.

## 3. Absolute time ranges

An absolute range uses two fixed timestamps: start and end. For example:

~~~text
Start: 2026-12-08 09:00:00 +07:00
End:   2026-12-08 09:30:00 +07:00
Timezone: Asia/Ho_Chi_Minh
~~~

This range is equivalent to:

~~~text
Start: 2026-12-08T02:00:00Z
End:   2026-12-08T02:30:00Z
~~~

Use absolute ranges when:

- Investigating an incident with recorded start and end times in an incident timeline.
- Correlating traces with logs, metrics, audit events, or deployment schedules.
- Comparing the same interval between two application versions.
- Saving a query in an incident report so others can rerun it.
- Analyzing data from a specific day or on-call shift.

When entering timestamps, always specify the timezone. The string `2026-12-08 09:00:00` contains no timezone information and can be interpreted differently across user machines, browsers, servers, and conversion tools. Use timestamps with an offset like `2026-12-08T09:00:00+07:00` or UTC `2026-12-08T02:00:00Z` to avoid ambiguity.

### Choosing time boundaries intentionally

If an incident was recorded from 09:12 to 09:18, start with a wider window such as 09:07 to 09:23. Once you find traces, narrow down to examine relevant spans. Adding buffer time compensates for clock skew, long request durations, ingest delays, and differences in how tools round timestamps.

Do not set start and end to the same value or too close together when you do not yet know the timestamp precision or how the Query service handles boundaries. If a narrow window shows no traces, widen it before adjusting sampling or storage.

## 4. Timezones: UTC, local time, and offset

UTC is a convenient standard for exchanging timestamps across multiple systems. Local time is how time is displayed according to a region's rules. An offset like `+07:00` expresses the difference from UTC at a specific instant.

| Notation | Example | Meaning |
|---|---|---|
| UTC with Z | `2026-12-08T02:00:00Z` | UTC timestamp |
| Fixed offset | `2026-12-08T09:00:00+07:00` | Same instant, displayed with +07:00 offset |
| IANA timezone name | `Asia/Ho_Chi_Minh` | Region and timezone rules per the timezone database |
| Local time without offset | `2026-12-08 09:00:00` | Ambiguous if the source's timezone is unknown |

IANA timezone names are useful when handling historical or future dates subject to daylight saving time (DST) rules. A fixed offset `+01:00` cannot replace a zone name like `Europe/Paris`, because the zone's offset can change seasonally. Vietnam currently uses UTC+07:00 without DST, but traces can come from services in other regions.

### Which timezone does the Jaeger UI display?

The web interface may display times in the browser's timezone or according to the UI version's formatting behavior. Do not assume everyone viewing the screen sees the same clock hour. When comparing screenshots or sharing results:

1. Record the timezone of the machine/browser being used.
2. Include timestamps with offsets or UTC in incident notes.
3. If the UI has a timezone selector, state the selected option explicitly.
4. Compare absolute instants rather than comparing displayed clock strings alone.

Two people in different timezones may see different wall-clock hours while looking at the exact same trace. Compare trace IDs and UTC timestamps to confirm.

## 5. Daylight saving time and repeated or non-existent hours

Some regions shift clocks for DST. When transitioning to summer time, a local hour window may not exist; when returning to standard time, a local hour window may occur twice. For example, in some European regions, `02:30` on a transition day might not exist or might correspond to two different absolute instants depending on the transition direction.

If you only write `2026-10-25 02:30`, readers may not be able to tell which instant is meant. You should record:

- Local date and time.
- IANA timezone name.
- Offset at that instant.
- Corresponding UTC timestamp when correlating across multiple systems.

For incidents in regions with DST, do not manually add or subtract one hour to convert timezones. Use a timezone library with up-to-date IANA data to convert. If a log source records local time without an offset, find the host or application timezone configuration before correlating it with traces.

## 6. Converting timestamps for correlation

### JavaScript example

JavaScript `Date` represents an absolute instant. `toISOString()` returns a UTC string:

~~~javascript
const localWithOffset = "2026-12-08T09:00:00+07:00";
const instant = new Date(localWithOffset);

console.log(instant.toISOString());
// 2026-12-08T02:00:00.000Z
~~~

Do not construct a `Date` from a local time string without an offset if reproducibility across machines is required. Parsing timezone-less strings can depend on the runtime environment.

### PowerShell example

~~~powershell
$local = [DateTimeOffset]::Parse("2026-12-08T09:00:00+07:00")
$local.UtcDateTime.ToString("o")
~~~

`DateTimeOffset` preserves the offset along with the instant, making it suitable for converting between local time and UTC. Avoid using `DateTime` without an explicit `Kind` when handling multi-timezone data.

### Java example

~~~java
OffsetDateTime local = OffsetDateTime.parse("2026-12-08T09:00:00+07:00");
Instant utc = local.toInstant();

System.out.println(utc);
// 2026-12-08T02:00:00Z
~~~

If regional DST rules must be applied, use `ZonedDateTime` with a `ZoneId` such as `ZoneId.of("Europe/Paris")`, rather than hardcoding a fixed offset.

## 7. Time ranges in the Jaeger UI

Basic lookup workflow:

1. Open the Jaeger UI for the environment under investigation.
2. Select the service to search.
3. Select an operation if the endpoint or action is known.
4. Choose a relative range or enter an absolute range.
5. Set additional conditions such as duration, tags, or status if supported by the interface.
6. Run the search and inspect the trace list.
7. Open a trace and inspect the timestamps of the root span and child spans.
8. Record the trace ID along with the time range used.

If you do not know the exact timestamp yet, start with a wide relative range. Once you find a matching trace, record the root span's timestamp and convert it into an absolute range with an offset for reproducibility.

When a trace traverses multiple services, the root span's start time is usually a useful reference point. However, not every trace has an observable root span: part of the trace may be sampled out, context propagation may be broken, or the trace may originate in an external system. Search by child services as well and widen the window if needed.

## 8. Query API and timestamp units

The Jaeger Query API exposes time parameters to bound results. In the traditional trace search API, `start` and `end` are commonly expressed in Unix epoch microseconds; `lookback` is a relative duration. Exact usage, units, and endpoints must be verified against the deployed Jaeger v2 API version.

Illustrative query format:

~~~text
GET /api/traces?service=orders-java&start=<start-unix-microseconds>&end=<end-unix-microseconds>&limit=20
~~~

Do not pass Unix milliseconds or nanoseconds into parameters expecting microseconds. Using the wrong unit shifts timestamps by factors of thousands or millions and returns empty results. Do not guess the unit solely by counting digits; read the API documentation for the exact release or inspect the requests sent by the UI.

Some endpoints support `lookback` or duration/tag filters; syntax may vary across versions. If the UI finds a trace but a custom API query does not, compare:

- Endpoint and API version.
- `service`/`operation` filters.
- `start`/`end` or `lookback`.
- Timestamp units.
- URL encoding of parameters.
- Authentication, tenant headers, or query limit.

### Calculating Unix timestamp microseconds

Java example:

~~~java
Instant instant = Instant.parse("2026-12-08T02:00:00Z");
long epochMicros = instant.getEpochSecond() * 1_000_000L
        + instant.getNano() / 1_000L;
~~~

JavaScript example:

~~~javascript
const epochMicros = BigInt(Date.parse("2026-12-08T02:00:00Z")) * 1000n;
console.log(epochMicros.toString());
~~~

JavaScript `Date` has millisecond precision; multiplying up to microseconds does not create true microsecond precision. Use this approach to convert millisecond-resolution instants, not to recover lost microsecond fractions.

## 9. Timestamp precision and duration

Systems may record time at different precisions:

- Applications may generate nanosecond timestamps.
- Logs may only record milliseconds.
- The UI may display milliseconds or fewer digits.
- The Query API may accept microsecond parameters.
- Storage may index or compare at its own resolution.

When comparing timestamps, retain the highest precision available from the original source and round only for display. If a log records `09:15:20.123` while a trace records `09:15:20.123456789`, both timestamps may refer to the same event; the difference may simply come from log resolution.

Duration is computed from timestamps of the same span. If start/end come from different clocks or timestamps were converted with wrong units, duration can become negative or abnormally large. Do not use an anomalous duration as the sole proof of a system error; check clock synchronization, instrumentation, and timestamp sources.

## 10. Clock synchronization and clock skew

Distributed traces rely on clocks across multiple machines. Use NTP or an organization-supported time synchronization service and monitor sync status across nodes, VMs, and hosts. Containers typically share the host kernel clock, yet virtualized environments or unhealthy nodes can still drift.

Signs of clock skew:

- A child span has a start time unreasonably earlier than its parent.
- The trace timeline appears out of order even though parent-child relationships are valid.
- Span durations are negative or fail to match application logs.
- Traces for the same request appear outside the expected incident window.
- Multiple pods on the same node exhibit similar time offsets.

When encountering these signs:

1. Record the specific timestamps and trace ID.
2. Check UTC time and NTP status on the involved hosts.
3. Compare application logs, metrics, and traces using UTC timestamps.
4. Inspect process/container timezones and how the application generates timestamps.
5. Fix the clocks or instrumentation before re-interpreting latency.

Do not manually add a fixed offset to every span to "fix" a trace during an investigation without identifying the source of skew. Doing so can mask the root bug and corrupt historical interpretation.

## 11. Ingest delay, retention, and search ranges

When a span is created is not necessarily when the trace becomes queryable. Data may pass through the SDK queue, OTLP receiver, processors, Kafka, ingester, storage write, and indexing. Latency at any stage causes a trace to appear later than the span's timestamp.

When investigating:

- If a request just happened, wait briefly and query again.
- If Kafka is in use, check consumer lag and when the ingester writes to storage.
- If the exporter is retrying, inspect errors and queues.
- If storage has indexing delay, distinguish write success from query visibility.
- If data has passed retention, querying the exact right time still returns no results.

Retention limits how long traces remain available in the backend. An absolute range older than retention returns empty even if earlier ingest succeeded. An overly wide relative range can also increase query load and make results harder to analyze. Choose a window suited to retention and investigation goals.

Do not confuse query time range with retention. Narrowing the search range only restricts returned results; it does not delete data. Changing retention is a separate storage configuration and can affect stored data.

## 12. Investigation workflow when a trace is not found

When a trace does not appear, follow this sequence:

1. **Pinpoint event time:** obtain the timestamp from logs or the incident timeline and note the timezone explicitly.
2. **Convert to UTC:** keep both the local time with offset and the corresponding UTC timestamp.
3. **Widen the window:** use a broad relative range or an absolute range with buffers before and after the event.
4. **Verify filters:** ensure `service.name`, operation, and tags are right; try removing conditions.
5. **Check trace ID:** if the application or logs contain a trace ID, search directly by ID when supported by the API/UI.
6. **Check sampling:** determine whether an SDK head sampler or Collector tail sampler could have dropped the trace.
7. **Check ingest:** inspect receiver accepted/refused metrics, exporter failures, Kafka lag, and storage writes.
8. **Check clocks:** compare timestamps across services and nodes.
9. **Check retention/indexing:** confirm data is still stored and ready to query.
10. **Save a reproducible query:** record UTC start/end, display timezone, filters, trace ID, and execution time.

A trace may start before the search window yet have spans falling inside it. How the Query service filters by time depends on implementation and query parameters; when uncertain, expand the window to cover the entire request rather than assuming every query checks only the root span's start time.

## 13. Practical example: correlating an incident in local time

Suppose operations receives a report "checkout failed around 09:10 AM on 2026-12-08" from a user in Vietnam. The investigator should:

1. Confirm the report uses Vietnam time (UTC+07:00).
2. Choose an initial range of 09:00–09:20 UTC+07:00.
3. Record the corresponding UTC range of 02:00–02:20Z.
4. Select service `checkout-api`, look for checkout-related operations, and filter by status/error if supported by the interface.
5. If no results appear, widen to 08:50–09:30 UTC+07:00.
6. Correlate checkout, payment, and database logs in UTC.
7. Once a trace is found, save the trace ID, root span timestamp, and the absolute range used to find it.

If payment runs in a region with DST or logs from another system record local time without an offset, identify that source's timezone before correlating. Do not assume every log timestamp is in Vietnam time simply because the reporter is in Vietnam.

## 14. Checklist when documenting a query

A reproducible query record should include:

| Field | Example |
|---|---|
| Jaeger environment | `production-eu` |
| Service | `checkout-api` |
| Operation | `POST /checkout` |
| Time range type | Absolute |
| Start | `2026-12-08T02:00:00Z` |
| End | `2026-12-08T02:20:00Z` |
| Display timezone | `Asia/Ho_Chi_Minh` |
| Filters | `status=ERROR`, duration if used |
| Trace ID | ID taken from results |
| Query time | Timestamp when query was run |
| Retention context | Backend still retains data for this window |

Before sharing UI screenshots, explicitly note the display timezone and UTC range. If you only share screenshots showing local time without an offset, others may search the wrong data window.

## 15. Common pitfalls

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Newly sent trace is missing | Search window ended before ingest/indexing finished | Wait briefly, widen time range, and check exporter/storage |
| Trace appears only when widening window | Initial window too narrow or timestamp skewed | Use an absolute range with buffer, check clocks |
| Two people see different hours | UI displays according to different timezones | Compare UTC and browser timezones |
| API query returns empty while UI has data | Wrong `start`/`end` units or different filters | Check API version, microsecond units, and UI requests |
| Midnight-spanning incident split into wrong date | Timezone mix-up or local time without offset | Convert using IANA timezone and record UTC |
| Trace has out-of-order timeline | Clock skew or wrong instrumentation timestamps | Check NTP and timestamp sources |
| Old traces can no longer be found | Data passed retention | Check retention and backend |
| Overly broad query is slow | Too much data to scan or overloaded index/backend | Narrow time window and add service/operation filters |
| Results differ between two "last 15m" runs | Relative range shifted | Save absolute start/end from the first run |

## 16. Operations checklist

Before concluding a trace does not exist:

- Identify clearly whether the query uses a relative or absolute range.
- Record start/end with offset or in UTC.
- Confirm the timezone of the browser and log sources.
- Check DST if data comes from regions with seasonal clock changes.
- Verify timestamp units when using the Query API.
- Widen the window to account for ingest delay, clock skew, and request duration.
- Verify service, operation, tags, and trace ID.
- Confirm sampling did not drop the trace before storage.
- Check backend retention and indexing.
- Save the query and trace ID for others to reproduce.

## 17. Conclusion

Relative ranges support rapid investigation of ongoing incidents; absolute ranges help save and reproduce queries. Both are accurate only when operators understand timestamps, offsets, and timezones. Use UTC when exchanging data between systems, record IANA timezones or offsets when interpreting local times, and check DST for data from regions with clock shifts.

When a trace does not appear, widen the window first, verify filters and timestamp units, then trace through sampling, ingest, storage, and retention. Recording UTC start/end, display timezone, trace ID, and query execution time enables other teams to reproduce the exact results without depending on the original investigator's clock or timezone.
