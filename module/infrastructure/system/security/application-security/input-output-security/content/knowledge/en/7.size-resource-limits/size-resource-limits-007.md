# Measuring the Impact of Rejecting Oversized Inputs

Rejecting oversized inputs is a critical control to protect CPU, memory, bandwidth, processing queues, filesystems, and downstream services. However, returning a `413` error alone does not prove the application was protected effectively. The server may have already read and buffered the entire body into RAM, decompressed data, written temporary files, or tied up a worker for a long time before discovering the request was too large.

To evaluate this control, you must measure both the **rejection outcome** and the **cost incurred prior to rejection**. This lesson covers how to place measurement points, choose metrics, analyze resource and user impact, test thresholds, and use measured data to improve where and how rejections happen.

## 1. Measurement Goals

A size-limiting policy should answer four questions:

1. Which requests were rejected, due to which limit, and at which layer?
2. How many resources did the system consume before making the decision?
3. Does rejection protect the service under normal traffic and attack loads?
4. How many legitimate requests are affected by the thresholds or implementation?

Simply counting `413` responses is insufficient. Two rejected requests can incur vastly different costs:

- Request A declares a `Content-Length` above the threshold and is rejected by the proxy while reading headers. The application allocates zero memory for the body.
- Request B streams its body or declares a smaller size than reality. The application reads several megabytes, ties up a worker, and potentially writes temporary files before a counter detects the exceedance.

Both are rejections, yet their consumption of bandwidth, CPU, memory, and processing time differs sharply. Measurements must capture that difference.

## 2. Identifying Limits and Rejection Points

Before instrumenting, list all input types and applicable limits. Not every limit is a total body limit.

| Input | Potential Limits Needed | Example Impact if Unbounded |
|---|---|---|
| HTTP headers | Total header size, per-header size, header count | Parser memory bloat, slower handling, or connection exhaustion |
| Query and path | URL length, query parameter count, per-value length | CPU-heavy parsing, bloated logs, abnormal cache keys |
| JSON/XML body | Body size, nesting depth, element count, string length | Large memory allocations, CPU-heavy parsing, deep-nesting overload |
| Multipart/form | Total body, part count, per-field and per-file size | Many small fields, huge files, or metadata exhausting resources |
| File upload | Per-file size, total upload size, file count, content type | Disk usage, memory, scanning CPU, and processing time |
| Compressed content | Decompressed size, compression ratio, decompression duration | A small body expands into huge data volumes |
| Batch/API collection | Record count, total size, operations per request | Heavy load on databases or downstream services |

Thresholds should reflect product contracts and service resource budgets. For example, a search API might need only a tiny body, whereas a document upload endpoint may allow larger files but enforce separate caps on file count, total size, receive time, and decompressed content.

Also identify where checks occur:

- A CDN or gateway can block requests before they enter the application network.
- A reverse proxy can limit headers, bodies, and receive times.
- An HTTP server or framework can bound bodies while reading streams.
- JSON, multipart, or file processors can enforce dedicated limits on parsed structures.
- Storage services or background workers need limits when receiving subsequent data.

When a request traverses multiple layers, know which layer rejected it. If a proxy rejects early, the application may never record the request. Thus, dashboards built solely from application logs will undercount total edge rejections.

## 3. Measuring Declared Size vs. Actual Size

### Content-Length Is Only Initial Information

For requests with a valid `Content-Length`, proxies or servers can compare that value against the limit immediately upon receiving headers. This enables early rejection, avoiding reading and buffering large bodies.

However, you cannot rely on `Content-Length` alone:

- Requests may use streaming or transfer framing without `Content-Length`.
- Header values may be invalid or conflicting.
- Proxies and applications might interpret framing differently if configurations diverge.
- For compressed content, `Content-Length` typically reflects wire transmission size, not decompressed size.

Therefore, separately measure declared size, actual bytes received, and decompressed bytes whenever endpoints accept compressed payloads.

### Counting Bytes While Streaming

For streaming bodies, servers should count bytes while reading and stop immediately upon crossing the threshold. Do not wait to read the whole body before comparing.

Illustrative JavaScript example:

~~~javascript
async function readLimitedBody(stream, maxBytes) {
  const reader = stream.getReader();
  const chunks = [];
  let bytesRead = 0;

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      bytesRead += value.byteLength;

      if (bytesRead > maxBytes) {
        await reader.cancel("Request body too large");
        throw new PayloadTooLargeError();
      }

      chunks.push(value);
    }

    return {
      body: concatenateChunks(chunks),
      bytesRead
    };
  } finally {
    reader.releaseLock();
  }
}
~~~

This example demonstrates where to count and abort a stream. In production, use the HTTP server/framework APIs to abort or reset the request body per protocol rules, handle client disconnect errors, and avoid concatenating all chunks in RAM for large content. For uploads, stream into quota-bounded temporary storage and delete partial data on rejection.

Measurements should distinguish:

- **declared_bytes:** client-declared size, if present.
- **received_bytes:** total body bytes actually read by the server or proxy.
- **bytes_at_reject:** bytes received at the moment the rejection decision was made.
- **decoded_bytes:** bytes after decompression or decoding when applicable.
- **stored_bytes:** bytes written to memory buffers, temporary files, or object storage before rejection.

Never set `received_bytes` equal to `Content-Length` if the server has not actually read the entire body. Keeping these distinct prevents underestimating actual cost and consumed capacity.

## 4. Measuring Resources Consumed Before Rejection

A useful metric set reflects every resource an oversized request can exhaust.

| Category | Metrics | Meaning |
|---|---|---|
| Traffic | Request bytes received, response bytes sent | Bandwidth consumed in both directions |
| Memory | Heap/RSS, peak memory, buffer bytes, live buffer count | Cost of body buffering and parsing |
| CPU | CPU time per request or endpoint class, parse/decompression time | Processing cost prior to rejection |
| Time | Time to reject, connection hold time, body read time | How long the request occupies resources |
| Concurrency | Active body streams, busy workers, queued requests | Impact on serving capacity |
| Storage | Temp files created, bytes written, remaining capacity, partial file count | Upload and cleanup cost |
| Downstream | DB/API calls, spawned jobs, persisted operations | Whether the request triggered downstream work before rejection |
| Service quality | p95/p99 latency of valid requests, error rate, timeouts | Impact on other users |

Not every system can measure exact per-request CPU or RAM. You can combine tracing or sampling in test environments with aggregate endpoint-class metrics in production. Explicitly document which metrics are direct measurements and which are allocated estimates.

A key measurement is **rejection cost**: resources consumed from request arrival until rejection. Analyze this by endpoint class and request size to catch cases where huge bodies are nearly read to completion before being rejected.

For instance, if a request exceeds a 10 MB limit yet the server already read 9.8 MB, returning `413` is protocol-correct, but the control saved little bandwidth or receive time. If the proxy blocks the request via `Content-Length` before reading the body, application cost approaches zero—though proxy overhead still requires measurement.

## 5. Choosing Metrics and Labeling Practices

Start with the following counters and histograms:

| Suggested Metric | Type | Appropriate Labels |
|---|---|---|
| `http_requests_total` | Counter | route template, method, status class |
| `http_rejections_total` | Counter | reject reason, enforcement layer, route class |
| `request_declared_bytes` | Histogram | route class, content type class |
| `request_bytes_received` | Histogram | route class, enforcement layer |
| `request_bytes_at_reject` | Histogram | reject reason, enforcement layer |
| `request_reject_duration_seconds` | Histogram | route class, reject reason |
| `request_body_buffer_bytes` | Gauge/Histogram | service, parser class |
| `request_active_body_streams` | Gauge | service, ingress layer |
| `request_temp_storage_bytes` | Gauge | service, upload class |
| `request_parse_duration_seconds` | Histogram | parser class, route class |
| `request_decompression_ratio` | Histogram | content encoding class |
| `valid_request_latency_seconds` | Histogram | route class, status class |

Metric names are illustrative; adapt them to your observability platform. Use route templates or endpoint classes rather than full URLs. Never place raw URLs, filenames, user IDs, IPs, query values, or user-submitted content in metric labels—they create high cardinality and risk leaking data.

Useful bounded labels:

- **reject_reason:** `body_limit`, `header_limit`, `field_limit`, `file_limit`, `decoded_limit`, `depth_limit`.
- **enforcement_layer:** `edge`, `proxy`, `http_server`, `application`, `file_processor`.
- **route_class:** `search`, `json_api`, `upload`, `batch`.
- **content_type_class:** `json`, `multipart`, `form`, `other`.

Avoid generating labels from input values. To investigate a specific request, record correlation IDs in traces or controlled logs rather than metric labels.

## 6. Distinguishing Size Rejections from Other Errors

Not every request terminating early is a size-limit rejection.

Classify separately:

- **413 Content Too Large:** request content exceeds enforced limits.
- **400 Bad Request:** invalid request framing or syntax, such as malformed size headers.
- **408 Request Timeout:** client sends data too slowly or hits policy timeouts.
- **429 Too Many Requests:** rate limit or request quota exceeded.
- **Client abort:** client actively closes the connection or cancels the request.
- **Upstream failure:** proxy, application, or downstream service fails.
- **Internal processing limit:** parser or processor rejects due to depth, element count, or internal caps.

Accurate classification avoids falsely concluding every dropped request was caused by an oversized body. In HTTP, `413` fits oversized request content; response payloads should explain the limit helpfully without exposing sensitive internal configuration.

When a proxy rejects a request, the application may not see it at all. Correlate edge/proxy metrics with application metrics using request IDs or trace context whenever possible. Avoid double-counting the same request when summing rejections across layers.

## 7. Measuring the Effectiveness of Early Rejection

The closer a checkpoint sits to ingress, the better it prevents cost in downstream layers. Still, each layer sees only part of the payload and enforces its own bounds.

Example flow:

~~~text
Client
  |
  v
CDN / Gateway
  |  header and body limits when metadata is available
  v
Reverse Proxy
  |  request body and receive-time limits
  v
HTTP Server
  |  actual byte counting during streaming
  v
Application Parser
  |  depth, field count, and element count limits
  v
File / Database / Downstream
     receives only data passing applicable limits
~~~

To quantify early-rejection gains, compare the same request class in tests or before/after changes:

- Bytes received prior to rejection.
- Elapsed time from receive start to rejection.
- CPU time and peak memory.
- Held workers or streams.
- Created temporary files and written bytes.
- Downstream calls already triggered.
- p95/p99 latency of valid requests under the same load.

For example, if moving body limits down to the reverse proxy sharply reduces bytes read by the application before rejection and stabilizes valid API p99 latency under load tests, that demonstrates reduced application-layer cost. Still verify whether the proxy has become a new bottleneck.

### Early Rejection Must Still Respect Protocol Rules

Upon detecting an oversized body, the server must terminate reading cleanly per protocol and framework semantics. In HTTP/1.1, deciding whether to drain remaining body bytes or close the connection affects bandwidth and connection reuse. Draining an unbounded body forces the server to consume resources on an already rejected request. In HTTP/2, stream resets typically need stream-level handling supported by the server to avoid disrupting sibling streams on the same connection.

Use mechanisms provided by your framework or proxy, and test keep-alive, timeout, and cancellation behavior. Never write custom infinite body-draining loops just to keep connections open.

## 8. Compressed Bodies and Decompressed Size

A small body on the wire can expand massively after decompression. If an endpoint accepts `Content-Encoding`, limit:

- Compressed bytes received.
- Decompressed byte size.
- Ratio between decompressed and compressed size.
- Decompression CPU time.
- Nested compression layers or structures if supported by the format.

Do not check compressed body size alone. A request can stay under network limits yet generate decompressed data exceeding memory or CPU budgets.

For multipart and file uploads, measure individual parts as well as the total. A request can pack many small fields, several medium files, or huge metadata; limiting individual file size alone misses aggregate cost. Also bound part count, field count, structural depth, and name/metadata sizes.

For files extracted or processed post-upload, enforce dedicated limits on entry count, total decompressed size, per-entry size, entry paths, and processing duration. Never let workers extract an entire archive to disk before checking quotas and path policies.

## 9. Measuring Impact on Legitimate Users

Thresholds set too low can block valid requests like large reports, documents, high-resolution images, or batch APIs. Thresholds set too high can allow resource-exhausting requests. Evaluate both sides.

Quality metrics to monitor:

- Rejection rate of valid requests by endpoint and content type.
- Count of `413` errors from authenticated clients or official client apps, if groupable safely.
- Ratio of completed uploads vs. rejected or client-aborted uploads.
- p95/p99 latency and error rate of other endpoints under heavy oversized-request traffic.
- Client retry counts following `413` responses.
- Support tickets or integration errors tied to size limits.

Never put personal data or customer IDs into metric labels. If analyzing specific customer groups or integrations is necessary, use controlled internal classifications with proper access controls and short retention.

When tuning thresholds, test in staging with representative data and concurrent load. For percentage-based traffic rollouts, compare before/after cohorts with matching endpoints, sizes, and load states. Do not lower or raise thresholds globally based on a single anomalous request.

## 10. Building Dashboards and Alerts

Dashboards should visualize traffic volume, rejection outcomes, resource cost, and service quality. Organize them into four panels:

| Dashboard Panel | Content |
|---|---|
| Inbound traffic | Request count, bytes received, size percentiles, content types |
| Rejections | Total and `413` rate by layer/reason/route class; bytes at rejection |
| Resource cost | CPU, memory, active streams, buffers, temp storage, parse/decompression time |
| Service impact | Valid request p95/p99 latency, timeouts, error rate, queue depth, upload success |

Alert conditions can be based on:

- Sudden spikes in `413` rate relative to an endpoint's baseline.
- Elevated bytes read prior to rejection.
- Active body streams or held workers exceeding operational thresholds.
- Unusual rises in memory, CPU, temp disk, or queue depth coinciding with rising rejections.
- Degrading valid-request p95/p99 latency alongside bursts of large requests.
- Rising rejection rates for legitimate integrations following configuration changes.

Do not alert on a single `413` request. Use time windows, baseline thresholds, and endpoint classification. Dashboards should distinguish a legitimate upload surge from bulk oversized-body traffic.

## 11. Designing Load Tests and Boundary Tests

Test suites should include below-threshold, at-threshold, and over-threshold cases:

| Test Case | Example | Observations Needed |
|---|---|---|
| Below threshold | Body smaller than limit | Request processes normally; metrics record accurate bytes |
| At threshold | Body equal to limit | Boundary rules enforced consistently |
| One byte over | Body one byte larger than limit | Rejected properly; bytes-at-reject and duration measured |
| Large `Content-Length` | Header declares exceedance | Rejected early at header-inspecting layer |
| Streaming without `Content-Length` | Send chunks until limit crossed | Actual byte counter halts stream right at threshold |
| Declared/body mismatch | Inconsistent framing or length | Server/proxy handles per protocol without parser disagreement |
| Multi-part multipart | Many small fields and multiple files | Aggregate, per-part, and part-count limits enforced |
| High compression ratio | Small compressed body, huge decompressed output | Decoded bytes and decompression CPU bounded |
| Slow client | Moderately large body at trickle rate | Timeouts and active streams not held indefinitely |
| Concurrent requests | Many limit-exceeding bodies simultaneously | CPU, memory, queues, and valid-request latency remain within budget |
| Mid-stream client cancel | Abort upload before completion | Client aborts distinguished from server rejections; temp files cleaned up |
| Retry after `413` | Client resends reduced request | Retries do not loop or duplicate operations |

During load tests, ramp concurrency gradually and sustain load long enough to observe memory, garbage collection, connection pools, and temp disk. Run mixed workloads combining valid requests and over-limit requests to measure impact on other users. Perform stress tests only in authorized environments with controlled load limits and test data.

### Before-and-After Measurement

Establish a baseline for the same configuration:

- Valid workload without oversized requests.
- Mixed workload with a defined percentage of over-limit requests.
- Oversized workload ramping in size and concurrency.

After changes, compare:

- Do valid requests maintain target throughput and latency?
- Did bytes received by the application before rejection decrease?
- Did peak memory, CPU, and held workers decrease?
- Did connection resets, client retries, or orphaned temp files increase?
- Did proxy or gateway CPU, memory, or queues increase?

A change is effective only if it reduces overall cost or shifts cost to a layer better equipped to handle it without creating a new bottleneck.

## 12. Interpreting Metrics and Avoiding False Conclusions

Common analytical pitfalls:

| Misinterpretation | Why It Is Wrong | Better Assessment |
|---|---|---|
| High `413` rate means strong protection | May be falsely rejecting valid requests or detecting too late | Combine rejections with bytes-at-reject, latency, and false-positive rate |
| Zero `413`s in app means no large requests | Proxy may already block before reaching app | Inspect edge and proxy metrics |
| `Content-Length` equals bytes received | It is only the declared size | Measure actual bytes read by the server |
| Small body means low cost | Compression or complex structures can drive huge cost after decode/parse | Measure decoded bytes, CPU, and structural depth |
| Fast rejection means zero resource cost | Buffering or file writes may occur before timers start | Measure from ingress to rejection, including buffers and I/O |
| Stable average memory means safety | Short spikes can trigger OOMs or GC stalls | Track peaks, percentiles, buffer hold times, and concurrency |
| Measuring total rejections alone is enough | Fails to show which endpoint or layer pays the cost | Break down by route class and enforcement layer |

Define measurement intervals precisely. Application processing time, for instance, may exclude proxy queuing or client body transmission time. For before/after comparisons, keep timing boundaries consistent.

Also distinguish directly observed metrics from estimates. Process-wide CPU time cannot automatically be attributed accurately per concurrent request. Use staging tracing, sampling, or isolated benchmarks to estimate per-request cost, then use aggregate metrics to track production trends.

## 13. Operational Workflow and Checklist

An impact-measurement workflow can follow these steps:

1. Inventory endpoints, input types, and limits for headers, URLs, bodies, fields, files, batches, and decompressed data.
2. Identify each enforcement layer and how requests blocked at that layer are recorded.
3. Instrument declared size, actual received bytes, bytes at rejection, and decompressed size where applicable.
4. Measure rejection time, CPU, memory/buffers, active streams, temp disk, and downstream calls.
5. Tag metrics with low-cardinality labels excluding raw inputs or sensitive data.
6. Build baselines for valid and mixed loads; test below, at, and above thresholds.
7. Compare costs before and after moving rejection points or changing thresholds.
8. Verify false positives, client aborts, retries, cleanup, and impact on sibling endpoints.
9. Set up dashboards, alerts, and runbooks for rejection surges or rising pre-rejection cost.
10. Review thresholds whenever API contracts, file types, or product requirements change.

Implementation checklist:

- [ ] Each endpoint defines clear limits matching the input types it accepts.
- [ ] Early `Content-Length` checks run where possible, while actual streaming bytes are still counted.
- [ ] Bodies abort immediately on crossing thresholds; never fully buffer before rejecting.
- [ ] Limits cover decompressed size, multipart part counts, field counts, and structural depth as needed.
- [ ] Metrics separate declared bytes, received bytes, bytes at rejection, and written bytes.
- [ ] Rejection duration, CPU, memory/buffers, concurrency, and temp disk are measurable.
- [ ] Rejection telemetry covers both edge/proxy and application so early blocks are visible.
- [ ] `413` responses are distinguished from parse errors, timeouts, rate limits, and client aborts.
- [ ] Logs exclude raw bodies, tokens, or sensitive data; metrics avoid high-cardinality labels.
- [ ] Baselines and load tests run with concurrent valid and oversized requests.
- [ ] False positives, retries, upload success rates, and valid-request latencies are monitored.
- [ ] Stream cancellation, connection reuse, and temp file cleanup are tested.
- [ ] Dashboards and alerts reflect both rejection rates and pre-rejection cost.

Measuring the impact of rejecting oversized inputs must show where requests were blocked, how many resources the system spent prior to that point, and whether legitimate users were impacted. Combining early limits, actual byte counting, per-layer resource measurement, and mixed-load testing confirms rejections are genuinely protecting the application's serving capacity.
