# Searching by Minimum and Maximum Duration Thresholds

## Objectives

When investigating performance, searching traces solely by service and time range often returns too many results. Duration filters narrow the list by trace length: finding requests that took at least a certain amount of time, or excluding excessively long requests to focus on a specific latency band.

In Jaeger v2, operators can set minimum (`Min Duration`) and maximum (`Max Duration`) duration thresholds when searching for traces. These two thresholds are search criteria in the Query service. They do not modify stored spans, do not adjust sampling, and do not make requests run faster. They simply select matching traces to display in search results.

This article belongs to the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module, where Jaeger v2 receives traces via OpenTelemetry/OTLP, stores data, and supports analyzing spans, service relationships, sampling, and operational issues. After this lesson, you can:

- Use Min Duration and Max Duration in the Jaeger UI.
- Understand the difference between trace duration and the duration of an individual span.
- Choose units and thresholds appropriate for your investigation question.
- Combine duration filters with service, operation, tags, and time range.
- Call the Trace Search API using `minDuration` and `maxDuration`.
- Interpret results accurately and avoid wrong conclusions from trace duration.

## How is trace duration understood?

A trace consists of multiple related spans. Spans can be nested, run in parallel, or wait on different dependencies. Trace duration represents the overall time span covering the trace's activity, from the earliest start time to the latest end time across the trace's spans.

```text
Time range (ms)        0         300       600       900
frontend server        [==============================] 0-900
inventory client          [==========]                 120-420
inventory server           [=======]                   150-350
payment client                          [==========]   500-820
payment server                            [========]   530-760
```

In this example, the trace begins when `frontend` receives the request and ends when the final operation completes. The inventory and payment spans run inside that interval. Trace duration is the total overall span coverage, not the sum of every span's duration.

For example, if the frontend span lasts 900 ms, the inventory span lasts 200 ms, and the payment span lasts 230 ms, do not add the three values to get 1,330 ms. Child spans occur within the parent span's timeframe and can overlap with each other. Summing the durations of all spans double-counts time.

### Trace duration differs from span duration

| Concept | Meaning | Used to answer |
|---|---|---|
| Trace duration | Time interval covering all spans in the trace | How long did this request or workflow take in total? |
| Span duration | Execution time of one specific operation | How long did this database or HTTP call take? |
| Service latency metric | Aggregated latency distribution by service/operation | Is the service trending slow over a time period? |

Min Duration and Max Duration on the Jaeger search screen apply to the duration of the queried trace, not as independent duration filters for individual spans. If you need to find a database span lasting longer than 500 ms inside traces, search for matching traces first, then open the timeline/span details to inspect that operation. The Trace Search duration filter does not replace span-level queries or metrics histograms.

## Min Duration and Max Duration

The two fields form a duration range:

- **Min Duration:** find only traces with duration greater than or equal to the minimum threshold.
- **Max Duration:** find only traces with duration not exceeding the maximum threshold.
- **Both:** find traces falling within the interval between the two thresholds.

Examples:

| Min Duration | Max Duration | Search goal |
|---|---|---|
| Empty | Empty | No restriction by duration |
| `500ms` | Empty | Traces lasting roughly half a second or longer |
| Empty | `2s` | Traces no longer than roughly two seconds |
| `500ms` | `2s` | Traces with duration between half a second and two seconds |
| `5s` | `30s` | Workflows lasting from 5 to 30 seconds |

These thresholds are filter criteria, not query wait timeouts or application timeouts. If you enter both, ensure Min Duration is less than or equal to Max Duration. An invalid range will not return the expected results and should be corrected before concluding data does not exist.

## Duration units and choosing thresholds

Jaeger accepts duration values in human-readable formats, for example:

- `250us`: 250 microseconds.
- `10ms`: 10 milliseconds.
- `500ms`: 500 milliseconds.
- `2s`: 2 seconds.
- `1m`: 1 minute.

Always use explicit unit suffixes rather than entering a bare number. A value like `500` does not clarify whether it means microseconds, milliseconds, or seconds and may not be accepted by the parser as intended. When using the API, pass duration as a string with units and URL-encode it if necessary.

### Choosing thresholds based on investigation goals

**Finding slow requests:** set Min Duration near the latency threshold under investigation, e.g. `1s`, to retain only traces lasting one second or more. If the endpoint SLO is 300 ms, you can start with `300ms` or a higher threshold to inspect requests exceeding the target.

**Focusing on a specific latency band:** set both Min and Max. For instance, `500ms` to `2s` helps examine moderately slow requests while excluding very short traces and outliers lasting tens of seconds.

**Finding short traces:** set only Max Duration, e.g. `100ms`, to inspect fast-completing requests. This is useful when comparing the span structure of fast requests against slow ones.

**Investigating very long outliers:** set a large Min Duration, e.g. `10s`, then compare returned traces to identify anomalous dependencies, retries, or queue wait times.

Do not pick thresholds based on guesswork. Use SLOs, metric latency percentiles, operation baselines, and incident timestamps to set meaningful search bounds.

## Searching by duration in the Jaeger UI

1. Open the Jaeger UI and go to the **Search** page.
2. Select the service to investigate, for example `checkout-service`.
3. Select an operation if you want to restrict results to a specific endpoint or operation.
4. Select a time range covering the target requests, such as Last 15 minutes or a custom time range.
5. Enter `Min Duration`, `Max Duration`, or both with explicit units.
6. Optionally add tags to filter by status code, request type, or instrumented metadata.
7. Run the search and review matching traces.
8. Open a trace to examine the timeline, span durations, services, attributes, events, and status.

Field labels and layout may vary slightly across Jaeger UI versions. The filter's semantics remain limiting results by trace duration. If you do not see the duration fields, verify you are using a compatible Jaeger UI/Query version and viewing the Search view.

### Latency investigation example

Suppose `checkout-service` has a request completion SLO of 800 ms. An operator notices an increasing rate of slow requests over the last 15 minutes.

- Select service `checkout-service`.
- Set time range to the last 15 minutes.
- Set Min Duration to `800ms`.
- Leave Max Duration empty so longer outliers are not excluded.
- Search traces, then open several traces with the highest durations.

In each trace, check which spans lie on the critical path. If a client span to `payment-service` accounts for nearly the entire trace duration, inspect the corresponding server span, retries, network, and wait times. If a database span is the longest part, examine the query plan, connection pool, and storage latency. The duration filter finds notable traces; it does not identify the root cause by itself.

## Combining duration with other search criteria

Duration filters are most valuable when combined with service and time range. You can also combine them with operation and tags if those attributes are instrumented and searchable in storage.

| Criteria | Investigation question |
|---|---|
| Service + time range + Min Duration | Which service has traces exceeding the threshold during the incident window? |
| Service + operation + Min/Max Duration | Which endpoint has traces within the target latency band? |
| Service + error tag + Min Duration | Which error traces also have long durations? |
| Service + environment tag + Min/Max Duration | How does latency differ between staging and production? |
| Service + time range + Max Duration | Do short requests have a different span structure than slow requests? |

For example, to find error requests lasting at least one second, combine service `checkout-service`, Min Duration `1s`, and a tag indicating error if instrumentation stores such a tag. Specific tag names depend on semantic convention versions and how the application records spans; do not assume all services share identical tags.

If results are empty, relax criteria one at a time: widen the time range, clear operation, lower Min Duration, or remove tags. This approach identifies which condition is filtering out results rather than immediately concluding traces were not stored.

## Using the Trace Search API

Jaeger Query provides an HTTP API for trace search. Parameters `minDuration` and `maxDuration` can be combined with `service`, `operation`, `tags`, `start`, `end`, and `limit`.

Example searching traces of `checkout-service` with duration 500 ms or longer:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'minDuration=500ms' \
  --data-urlencode 'limit=20'
```

Example searching traces between 500 ms and 2 seconds:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'minDuration=500ms' \
  --data-urlencode 'maxDuration=2s' \
  --data-urlencode 'limit=20'
```

`--get` and `--data-urlencode` help curl build the query string properly, especially when values contain characters requiring encoding. In Kubernetes environments, replace `localhost:16686` with the Query Service DNS or an authorized gateway address. If the Query API is protected by authentication, include the appropriate headers/tokens for your environment.

The API time parameters `start` and `end` use timestamp units specified by the Query API, distinct from `minDuration`/`maxDuration` durations. Do not take a duration value and pass it into `start` or `end`. Consult the API docs for your exact deployed Jaeger version before building automated clients.

### Combining tags in the API

Tags can be passed as a URL-encoded JSON object. Illustrative example finding traces with an error HTTP status code:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'minDuration=1s' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'limit=20'
```

Tag names and value types must match data stored in spans and the search capabilities of the storage backend. If the application records status codes as numbers or follows a different semantic convention, adjust the JSON accordingly. Use `--data-urlencode` to prevent issues with braces, quotes, or special characters in JSON.

## Reading results and avoiding misinterpretation

When opening a trace found using a duration filter, analyze at least four dimensions:

1. **Trace duration:** the total time interval covering the trace's activity.
2. **Critical path:** the chain of operations determining request completion time; parallel spans may not add cumulatively.
3. **Span duration:** how long a specific operation took, and whether it includes time waiting on dependencies.
4. **Service relationship:** which service called which, and whether corresponding client/server spans exist.

A long trace may result from a single slow span, multiple sequential operations, queue waits, retries, or dependencies not executing in parallel as expected. Do not just pick the span with the largest duration and conclude it is the root cause. A parent span typically encompasses its child spans' execution times; compare timestamps and parent-child relationships.

A trace might lack a properly instrumented root span or contain asynchronous operations. In such cases, the interval spanned by recorded spans may differ from the end-to-end business duration perceived by users. Inspect instrumentation and workflow semantics before comparing directly with end-to-end SLOs.

## Sampling and limitations of duration search

Duration filters operate only on traces that have been stored and are queryable. If SDK head sampling drops a trace, Jaeger has no data to search. If a filter processor drops spans or the storage exporter fails to write, traces may be incomplete or missing. If retention has deleted the data, searching by duration cannot recover it either.

Head sampling makes its decision before knowing how long a request will take. Therefore, you cannot instruct a head sampler to keep every trace longer than two seconds based on an outcome that has not yet happened. If you need to prioritize slow or error traces, consider tail sampling in the Collector after all spans arrive. Tail sampling requires buffering, wait timeouts, and Trace-ID-based routing when running multiple replicas.

Even when tail sampling is configured to retain slow traces, Jaeger Search still searches only data that was successfully exported and stored. Sampling policies and storage health still affect result completeness.

## Practice: searching traces by duration range

### Preparing data

Create or select an application with service `checkout-service`. Send requests with varying processing times, for example:

- Fast requests completing in under 100 ms.
- Medium requests completing in roughly 300–800 ms.
- Slow requests exceeding one second caused by an intentionally slowed dependency in the test environment.

Ensure sampling is high enough for test traces to reach Jaeger. Locally, you can use 100% sampling; do not modify production sampling merely for exercises.

### Executing searches

1. Open the Jaeger UI and select `checkout-service`.
2. Set the time range covering when requests were sent.
3. Search all traces and note the durations of a few results.
4. Set Min Duration to `500ms` and search again.
5. Also set Max Duration to `2s` to narrow the result band.
6. Change Min Duration to `1s` and clear Max Duration to find long outliers.
7. Open one trace from each group and compare timelines, span durations, services, and statuses.
8. Repeat the same queries via `/api/traces` and compare the results.

### Analysis questions

- How many traces exceeded the 500 ms threshold during the test period?
- What is the duration of the longest trace and which services participated?
- Which spans lie on the critical path of the slow trace?
- Is the longest span the root cause of end-to-end latency, or merely a parent span encompassing child spans?
- When setting Max Duration to `2s`, which traces were excluded from results?
- Do search results change when adding an operation filter or error tag?

**Expected outcome:** learners can use duration ranges to narrow traces, explain how trace duration differs from span duration, and make latency observations backed by timeline evidence.

## Diagnosing when no traces are found

| Symptom | Possible cause | How to check |
|---|---|---|
| No results when Min Duration is set | Threshold too high or traces not stored yet | Clear Min Duration, check time range and service |
| No results when Max Duration is added | Max is lower than durations of existing traces | Increase Max Duration or remove criterion to compare |
| Both Min and Max set, but empty results | Range does not contain trace durations or Min exceeds Max | Re-check units and value range |
| UI rejects duration value | Missing unit or invalid format | Use explicit formats such as `250ms`, `1s`, `2m` |
| API returns different results than UI | Different time range, service, operation, tags, limit, or encoding | Compare query parameters of both queries |
| Expected slow traces missing | Head sampling, filter, export error, or retention | Check sampling, Collector logs, storage, and retention |
| Trace has abnormal duration | Span clock skew, wrong instrumentation, or missing root/child spans | Check timestamps, clock sync, and span relationships |
| Too few results despite active service traffic | Wrong service/operation filter or overly narrow query time range | Relax criteria one by one and verify actual service names |

Isolation workflow:

1. Clear Min Duration and Max Duration while keeping service and time range to confirm traces exist.
2. If still empty, check the SDK exporter, OTLP receiver, pipeline, and storage.
3. Add Min Duration first and note result count.
4. Add Max Duration and confirm the filter range covers observed durations.
5. Compare UI vs. API using identical service, operation, tags, and time range.
6. Open a representative trace to confirm which span interval determines duration.
7. Check clock synchronization if timestamps between services drift abnormally.

## Checklist for using duration filters

- [ ] Selected the right service and time range before evaluating duration.
- [ ] Used explicit units such as `ms`, `s`, or `m`.
- [ ] Min Duration does not exceed Max Duration.
- [ ] Understood that the filter applies to trace duration, not individual span durations.
- [ ] Combined with operation and tags when scope narrowing is needed.
- [ ] Opened representative traces and inspected the critical path rather than looking only at total duration.
- [ ] Did not sum parent and child span durations to calculate total latency.
- [ ] Checked sampling, filters, and storage when expected traces did not appear.
- [ ] When using the API, URL-encoded query parameters and used accurate timestamp units for `start`/`end`.
- [ ] Compared UI and API results under identical search criteria.

## Key takeaways

Min Duration and Max Duration narrow search results by trace duration. Trace duration is the time span covering all spans, not the sum of all span durations and not the duration of one specific span. Choose thresholds based on SLOs or baselines, combine with service/time range/tags, then open traces to analyze the critical path. If traces do not appear, inspect sampling, the pipeline, and storage before concluding that the duration filter is faulty.

## References

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — Jaeger v2 overview and querying capabilities.
- [Jaeger Query Service API](https://www.jaegertracing.io/docs/2.23/apis/) — HTTP trace search API and query parameters.
- [Jaeger UI](https://www.jaegertracing.io/docs/2.23/user-guide/) — Search view, trace details, and reading results.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — traces, spans, timestamps, and duration.
