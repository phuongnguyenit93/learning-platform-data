# Testing Sampling, Network Failures, and Recovery

An OpenTelemetry configuration is only reliable when it behaves properly under both normal conditions and failure conditions. A Java/Spring Boot application may create valid spans yet have the sampler drop data unexpectedly; an exporter may succeed when the backend is healthy yet fail on flaky networks; a Collector may ingest telemetry yet suffer full queues or fail to drain after backend recovery. Testing only a single successful request to the backend hides bugs that only surface under production load or component outages.

Testing must verify three things: sampling retains the right traces per policy; network failures are handled with appropriate timeouts/retries/backoff; and queued data is handled properly during recovery or shutdown. You must distinguish intentional drops from accidental data loss, delayed records, and duplicate deliveries. OpenTelemetry does not provide end-to-end exactly-once guarantees across SDK, Collector, network, and backend; tests must reflect that boundary.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Instrumentation Testing chapter. It covers testing head/tail sampling, W3C propagation, SDK exporters, OTLP networking, Collector retries/queues, persistent storage, graceful shutdown, fault injection, and recovery using identifiable fixtures.

## 1. Testing goals and scope

An instrumentation test suite should cover these layers:

| Layer | What to verify | Failure examples |
|---|---|---|
| Instrumentation | Spans/logs/metrics created properly | Missing span or wrong operation name |
| Context propagation | Trace context crosses HTTP/async/messaging | Downstream span becomes an orphan trace |
| Sampling | Keep/drop per policy | Error traces dropped |
| SDK processor/exporter | Batching, flushing, and timeouts work | SDK queue fills or flush fails to finish |
| Network/OTLP | Connectivity, TLS, protocol, and message limits | Timeout, reset, 401, payload too large |
| Collector | Processors, queues, retries, and routing work | Accidental drops, queue fails to drain |
| Backend | Ingestion and queries work | Rejections, duplicates, or unindexed data |

Do not collapse every failure mode into a single end-to-end test. Unit tests isolate logic; integration tests verify real SDK/Collector wiring; fault-injection tests verify behavior when dependencies fail; load tests confirm queues and throughput have sufficient capacity.

### 1.1 Distinguishing expected outcomes

Each test case should state which status a record falls into:

- **Kept:** record selected by the sampling policy and exported successfully.
- **Sampled out:** record dropped per defined policy.
- **Delayed:** record awaiting retry or queue drain.
- **Dropped:** record lost due to full queue, retry expiry, shutdown, or other errors.
- **Rejected:** receiver/backend refused the record.
- **Duplicated:** the same event was ingested more than once.

Do not assume backend record counts must always equal application-generated counts. Sampling, filtering, aggregation, and retries change counts; expected results must account for each transformation explicitly.

## 2. Designing traceable test fixtures

Use synthetic data with stable identifiers to check each boundary. Example trace fixture:
- Deterministic Trace ID.
- One server span and one child span.
- One span with status `ERROR`.
- One span with duration exceeding the slow threshold.
- One log record sharing the Trace ID/Span ID.
- One metric measurement recorded inside an active span.
- One non-sensitive canary attribute.

Example fixture table:

| Fixture | Trace | Spans | Expectation |
|---|---|---|---|
| `trace-success-001` | Success | 2 spans | Per success sampling policy |
| `trace-error-001` | Error | 2 spans, one `ERROR` span | Retained per error policy |
| `trace-slow-001` | Slow | Duration exceeds threshold | Retained per slow policy |
| `trace-parent-drop-001` | Parent unsampled | Child spans | Respects parent-based policy |
| `trace-async-001` | Async boundary | Parent/child or link | Context propagated accurately |
| `trace-network-001` | Sent during backend failure | Multiple spans | Delayed or dropped per retry window |

Fixtures should include an event ID or canary attribute such as `test.case.id`. Never use real customer data, tokens, or secrets in test telemetry.

### 2.1 Placing assertions at multiple checkpoints

Record observations at:
1. Application instrumentation.
2. SDK processor/exporter.
3. Collector receiver.
4. Collector post-processors.
5. Collector exporter/queue.
6. Backend ingest/query.

If you only assert that the backend has a trace, it is hard to tell whether a failure occurred in the sampler, exporter, receiver, processor, or backend. Use a test sink or debug exporter in an isolated environment to observe output at each tier.

## 3. Unit testing instrumentation with InMemorySpanExporter

The OpenTelemetry Java SDK can be tested without a Collector or backend. Add the OpenTelemetry SDK testing dependency, then use `InMemorySpanExporter` to capture finished spans.

Illustrative JUnit example:

~~~java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(Sampler.alwaysOn())
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();

OpenTelemetrySdk openTelemetry =
    OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .build();

Tracer tracer = openTelemetry.getTracer("orders-test");

Span parent = tracer.spanBuilder("orders.submit").startSpan();
try (Scope scope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("inventory.reserve").startSpan();
    try {
        child.setAttribute("test.case.id", "trace-success-001");
    } finally {
        child.end();
    }
} finally {
    parent.end();
}

List<SpanData> spans = exporter.getFinishedSpanItems();
assertEquals(2, spans.size());

tracerProvider.close();
~~~

This example focuses on span lifecycle and parent-child relationships. In real tests, place cleanup in `@AfterEach` or try/finally so the provider always closes and the exporter resets between tests.

### 3.1 Basic assertions

For each span, check:
- Span name and `SpanKind`.
- Valid Trace ID and Span ID.
- Accurate Parent Span ID.
- Reasonable start/end timestamps and duration.
- Required attributes present with accurate types.
- Events/links added properly.
- Appropriate status and exception events.
- Accurate Resource and instrumentation scope.

Do not check span counts alone. Two spans can exist yet carry wrong parents, wrong Resources, or wrong semantic attributes.

### 3.2 Checking log correlation

Emit a log inside an active span and verify the `LogRecord` carries Trace ID/Span ID. If testing logging via MDC, check MDC both during the request and after request completion to ensure stale Context does not leak to subsequent tasks/threads. If using stdout JSON and Filelog, also verify mapping from JSON fields to `LogRecord` trace context.

### 3.3 Checking metrics

Use a test reader/exporter to collect metric data points. Verify:
- Metric name, type, unit, and aggregation.
- Resource identity.
- Attribute dimensions have controlled cardinality.
- Exemplars appear when permitted by SDK filters/reservoirs and Context.
- No Trace ID/Span ID appears as regular metric labels.

Metrics have their own collection cycle; tests must trigger collection/force flush per reader API rather than assuming metrics export immediately when instruments record measurements.

## 4. Testing head sampling

A head sampler decides when a span starts. Unit tests should verify policies using deterministic cases:

- `alwaysOn`: keeps spans.
- `alwaysOff`: does not record spans.
- `traceIdRatioBased`: selects traces by ratio.
- `parentBased`: child respects the parent's sampled decision per configuration.

For deterministic unit tests, use the two extreme samplers directly to verify processor/exporter paths:

~~~java
Sampler keepAll = Sampler.alwaysOn();
Sampler dropAll = Sampler.alwaysOff();

SdkTracerProvider keepProvider = SdkTracerProvider.builder()
    .setSampler(keepAll)
    .addSpanProcessor(SimpleSpanProcessor.create(keepExporter))
    .build();

SdkTracerProvider dropProvider = SdkTracerProvider.builder()
    .setSampler(dropAll)
    .addSpanProcessor(SimpleSpanProcessor.create(dropExporter))
    .build();
~~~

Expectation: spans created by `keepProvider` arrive at its exporter; spans created by `dropProvider` do not appear in its exporter. The two provider/exporter pairs are separate fixtures so test results do not mix.

Example parent-based sampler configuration:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(sampler)
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();
~~~

The example chooses a 10% rate for root traces; the number is purely illustrative. Parent-based samplers help maintain cross-service consistency when trace context propagates properly.

### 4.1 Do not test ratios with a single trace

With ratio samplers, any given trace may be kept or dropped based on its Trace ID. Never write tests like "10% means every 10 requests must yield exactly 1 trace"; sampling is not round-robin. For unit tests, use deterministic samplers or known Trace IDs to test decisions. For statistical tests, run a large enough sample, set reasonable tolerances, and check trends only.

### 4.2 Testing sampled and unsampled parents

Construct two parent `SpanContext`s:
- Parent with sampled flag set.
- Parent without sampled flag set.

Create child spans with the parent-based sampler and verify child decisions follow configuration. This test catches setups where each service runs an independent sampler, causing broken traces or missing spans.

### 4.3 Testing HTTP propagation

Use the W3C Trace Context propagator to inject and extract the `traceparent` header. Verify:
- Header is injected when an active span exists.
- Server side extracts the right Trace ID and Parent Span ID.
- Child spans preserve the same Trace ID.
- Trace flags are handled properly.
- Malformed headers are handled per propagator rules.

Do not just assert the header exists; parse the context and compare Trace ID/Span ID to verify contents.

## 5. Testing tail sampling in the Collector

Tail sampling decides after the Collector receives a trace's spans and waits for a period of time. Tests should verify policies for error traces, slow traces, normal traces, and incomplete traces.

Illustrative configuration example:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 5s
    num_traces: 10000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: sample-normal
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
~~~

Policy configuration and composition semantics depend on Collector version. Validate the schema with the exact distribution binary and test policy composition with fixtures. Do not assume the example above retains traces exactly as intended without testing it.

### 5.1 Testing trace completeness

The tail sampler must receive related spans before making a decision. Test:
- Spans arriving within the decision wait window.
- A span arriving late after a decision has already been made.
- A span lost on the network.
- Spans with the same Trace ID sent to two Collector instances.
- Multi-service, multi-span traces.

Tail sampling requires trace-aware routing so all spans with the same Trace ID reach the same decision point. If spans split across instances, policies decide on incomplete traces.

### 5.2 Testing decision wait and capacity

Too short a decision wait leads to incomplete traces; too long increases memory held per trace. Raising `num_traces` also raises memory consumption. Test with:
- Low and high concurrent trace counts.
- Spans arriving out of order.
- Traces with large span counts.
- Request bursts.
- Collector restarts while traces await decisions.

Monitor memory, decision cache, dropped spans, and trace completeness during tests.

## 6. Testing exporters and timeouts

Exporters must be tested against both healthy and slow/failing backends. Scenarios:
- Request succeeds within timeout.
- Server responds slower than deadline.
- Connection refused.
- DNS lookup failure.
- Invalid or expired TLS certificate.
- HTTP/gRPC protocol mismatch.
- Backend returns 401/403 due to invalid credentials/permissions.
- Backend throttling or resource exhausted.
- Payload exceeds message size limit.

Too short a timeout causes false errors under normal backend latency; too long holds resources and queues excessively. Set timeouts based on real export-path latency and SLAs.

### 6.1 Distinguishing retryable errors from configuration errors

| Scenario | Behavior to verify |
|---|---|
| `UNAVAILABLE` / connection reset | Retries per policy and backoff |
| `DEADLINE_EXCEEDED` / deadline exceeded | Queue is not held too long |
| `RESOURCE_EXHAUSTED` / throttling | Retries when server indicates retryable |
| `UNAUTHENTICATED` / `PERMISSION_DENIED` | Surfaces configuration error and avoids futile retries |
| `INVALID_ARGUMENT` | Detects malformed payload/configuration |
| TLS validation failure | Reports error and keeps certificate validation enforced |
| Message too large | Shrinks batch/payload or reports clear error |

Do not treat every HTTP 429, 5xx, or gRPC status identically. Retry behavior depends on the OTLP exporter, response metadata, and component/version. Verify the actual implementation and observe retry counts, backoff intervals, queue age, and final failures.

## 7. Fault injection for network errors

Use a test server or local proxy to inject faults deliberately. Never break production networks.

| Fault | How to simulate | What to verify |
|---|---|---|
| Backend unavailable | Stop test backend | Export fails, queue/retries climb |
| Connection refused | Close port | Connection error recorded |
| Network reset | Reset connection via test proxy | Retry/backoff follows policy |
| Slow response | Delay acknowledgement | Timeout and queue behavior |
| DNS failure | Use unresolvable test hostname | Endpoint error identified |
| TLS failure | Use wrong CA/hostname in test | Handshake fails without bypassing validation |
| 401/403 | Test server returns auth error | Credential/permission issue surfaced |
| 429/503 | Test server returns throttle/unavailable | Verify retry policy |
| Oversized payload | Lower test message size limit | Receiver/exporter rejects cleanly |

The test server should log request counts, payload identities, and arrival times to reconcile retries. Use canary IDs; never use real credentials or payloads.

### 7.1 Testing recovery after the backend returns

A recovery scenario:
1. Start the Collector and test backend.
2. Send a set of canary telemetry.
3. Pause/stop the backend.
4. Continue sending a controlled volume of telemetry.
5. Observe SDK exporter and Collector queue/retries.
6. Restart the backend.
7. Measure time for queues to drain.
8. Reconcile sent IDs, received IDs, missing IDs, and duplicate IDs.

Expected outcomes must account for sampling/filtering and retry expiry. Do not demand exactly-once delivery if the architecture does not provide deduplication/idempotency.

~~~mermaid
flowchart TD
    A["Send canary telemetry"] --> B["Backend unavailable"]
    B --> C["SDK / Collector retry and queue"]
    C --> D{"Backend recovers before retry expiry?"}
    D -->|Yes| E["Queue drains"]
    D -->|No| F["Records may be dropped"]
    E --> G["Reconcile missing and duplicate IDs"]
    F --> G
~~~

## 8. Testing SDK batch queues and force flush

`BatchSpanProcessor` batches spans before export. Test:
- Batch exports when reaching batch size.
- Batch exports when schedule delay expires.
- Queue behavior when the exporter is slow.
- Queue full behavior logs or metrics record drops.
- Force flush sends pending data.
- Shutdown completes within deadline.

Example:

~~~java
BatchSpanProcessor processor =
    BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(256)
        .setMaxExportBatchSize(64)
        .setScheduleDelay(1, TimeUnit.SECONDS)
        .setExporterTimeout(5, TimeUnit.SECONDS)
        .build();

SdkTracerProvider provider =
    SdkTracerProvider.builder()
        .addSpanProcessor(processor)
        .build();

// After creating and ending spans:
provider.forceFlush().join(5, TimeUnit.SECONDS);
provider.shutdown().join(5, TimeUnit.SECONDS);
~~~

These values are illustrative test settings. Check the API for your active OpenTelemetry Java SDK version. In queue pressure tests, intentionally slow down the exporter to build a backlog and verify limits.

### 8.1 Queue full

Create a mock exporter that is slow or unresponsive, then emit spans faster than the export rate. Verify:
- Queue depth hits the cap.
- New spans drop per SDK behavior.
- Application heap does not grow unboundedly.
- Dropped span metrics/logs appear if provided by the SDK.
- When the exporter recovers, remaining backlog is flushed.

Do not merely increase queue size to make a test pass. The goal is to know exactly where data loss begins and what the resource bounds are.

## 9. Testing Collector queues and retries

Collector exporters can use a sending queue and `retry_on_failure`. Example:

~~~yaml
exporters:
  otlp/backend:
    endpoint: backend-test:4317
    sending_queue:
      enabled: true
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 5s
      max_elapsed_time: 30s
~~~

Schema and default behavior depend on exporter helper/Collector version. Validate with the exact binary and read Collector internal telemetry. Test:
- Queue accepts data when the backend is temporarily unavailable.
- Retries use backoff.
- Queue drains after recovery.
- Retry window expires.
- Queue fills up.
- Exporter is disabled or misconfigured.
- Multiple exporters have independent success/failure states.

### 9.1 Persistent queue

To survive Collector restarts, use the `file_storage` extension as queue storage:

~~~yaml
extensions:
  file_storage/queue:
    directory: /tmp/otelcol-test-queue

exporters:
  otlp/backend:
    endpoint: backend-test:4317
    sending_queue:
      enabled: true
      queue_size: 1000
      storage: file_storage/queue

service:
  extensions: [file_storage/queue]
~~~

This is a local test example. In production, use persistent volumes, proper permissions, disk alerts, and protection for data stored on disk. Persistent queues do not protect against data loss when disks fail, fill up, or volumes are deleted.

### 9.2 Testing restarts

1. Send canaries to the Collector while the backend is stopped.
2. Verify the queue holds data.
3. Restart the Collector cleanly.
4. Verify the queue restores from storage.
5. Start the backend.
6. Reconcile that canaries were exported.
7. Repeat with a memory queue to confirm the difference.
8. Test disk-full/permission errors in an isolated environment.

Do not assume restart recovery works merely because a queue file exists. Verify the exporter actually reads back and drains the data.

## 10. Testing graceful shutdown

Applications and Collectors may stop while telemetry is still pending. Test:
- Stop accepting new requests.
- Wait for in-flight requests to complete.
- Call `forceFlush()`.
- Call `shutdown()`.
- Wait for results up to a deadline.
- Reconcile exported span/log/metric counts.
- Restart and verify no old provider holds lingering threads/resources.

In Spring Boot, manage provider lifecycle via bean destroy hooks or lifecycle integrations. Never close the provider before in-flight requests/tasks finish. If the orchestrator sends `SIGTERM` and kills the process after a grace period, verify flush completes within that deadline.

### 10.1 Graceful vs. abrupt termination

Compare two scenarios:
- Graceful shutdown: provider flushes and shuts down before process exit.
- Abrupt termination: process is killed before flush completes.

An in-memory SDK queue can lose data if the process is killed. A Collector persistent queue can preserve data already flushed to disk, but cannot rescue data that never reached the Collector. Tests must distinguish data sitting in the app SDK from data inside the Collector queue.

## 11. Testing logs and metrics during sampling/network failures

Traces are not the only signal to test:
- Logs may export through an appender/separate Logs SDK.
- Metrics typically export on a `MetricReader` interval.
- One signal may succeed while another fails due to distinct endpoints or pipelines.

Test all three signals:
- Traces are sampled per policy.
- Logs preserve Trace ID/Span ID when inside an active span.
- Metrics preserve accurate Resource and dimensions.
- Export failure on one signal does not silently break other signals.
- Collector maintains separate pipelines and exporter status is monitored.
- Metric temporality/aggregation does not change unintentionally after recovery.

For metrics, do not assume every data point replays identically to a span queue. Retention behavior depends on reader, temporality, exporter, and backend. Verify with actual test data points and timestamps.

## 12. Checking duplicates and at-least-once behavior

When a sender transmits a batch and the acknowledgement is lost, retries can cause the backend to receive previously accepted data again. Tests should:
- Generate stable event IDs/canary IDs.
- Drop the response after the test backend writes records.
- Observe sender retries.
- Count unique IDs versus total records.
- Document whether the backend performs deduplication.

OpenTelemetry/OTLP does not guarantee exactly-once delivery across all hops by default. Base assertions on real system semantics:
- Duplicates may be acceptable within a known bound.
- Deduplication may occur in the backend if supported.
- Duplicates must never silently corrupt business metrics or audit data.

If a log/metric serves as an audit record with strict guarantees, use an audit system built with appropriate semantics; do not rely on a telemetry pipeline as a substitute.

## 13. Test matrix for sampling, networking, and recovery

A test matrix helps ensure critical cases are not missed:

| Category | Scenario | Key assertions |
|---|---|---|
| Head sampling | Always on/off | Span counts match policy |
| Ratio sampling | Many Trace IDs | Ratio falls within tolerance |
| Parent-based | Parent sampled/unsampled | Child decisions remain consistent |
| Tail sampling | Error/slow/success | Kept/dropped per policy |
| Propagation | HTTP `traceparent` | Trace ID and parent accurate |
| Network | Timeout/reset/DNS/TLS | Errors classified, retries bounded |
| Auth | 401/403 | No infinite futile retries |
| Throttle | 429/`RESOURCE_EXHAUSTED` | Backoff and queue behavior accurate |
| Queue | Slow backend/full queue | No unbounded resource growth |
| Recovery | Backend recovers | Queue drains, canaries arrive |
| Persistent queue | Collector restart | Persisted data re-read and drained |
| Shutdown | Graceful/abrupt | Flushes within deadline or loss measured |
| Duplicate | Ambiguous acknowledgement | Duplicates counted and semantics verified |
| Metrics/logs | Export per signal | Resource/context and independent signals accurate |

## 14. Telemetry to observe during testing

Monitor telemetry from both the application and the Collector:
- SDK dropped spans/log records.
- Export success/failure counts and duration.
- Collector receiver accepted/refused data.
- Processor errors/dropped records.
- Exporter queue size/utilization.
- Enqueue failures.
- Retry counts and retry age.
- Persistent queue disk usage/errors.
- Collector memory/CPU.
- Backend ingestion/rejection/indexing delay.

Specific metric names vary by SDK/Collector version. Inspect internal telemetry of your deployed distribution and verify metric names before writing alerts. Never rely on an old dashboard as proof that a new component exposes the same metric names.

### 14.1 Reconciling counts

Record counts at every stage:

| Boundary | Counts to record |
|---|---|
| App generated | Spans/logs/measurements before sampling |
| Post-sampling | Retained records |
| SDK exporter | Export attempts and success/failure |
| Collector receiver | Accepted/refused |
| Collector processors | Kept/dropped/transformed |
| Collector exporter | Sent/failed/enqueued |
| Backend | Ingested/rejected/queried |

If counts differ, explain the delta via sampling, filtering, aggregation, or retries. Do not treat every discrepancy as a bug, yet never ignore unconfigured drops.

## 15. Load testing and soak testing

Unit/integration tests verify logic; load tests verify capacity. Generate production-like traffic in terms of:
- Request rate.
- Spans per request.
- Attribute/event/link size.
- Error rate.
- Log volume.
- Metric cardinality.
- Backend latency.

Step load progressively:
1. Baseline with no telemetry or minimal profile.
2. Expected sampling and instrumentation.
3. Short bursts.
4. Slow backend.
5. Backend unavailable followed by recovery.
6. Extended soak test to catch memory/disk leaks.

Measure application CPU/heap/GC, Collector queues, network bytes, backend ingestion, and dropped telemetry. Do not measure application throughput alone; instrumentation can affect latency and resource usage.

### 15.1 Soak testing

Run long enough for queues, persistent storage, and periodic metrics export to cycle multiple times. Monitor:
- Whether queues grow continuously.
- Whether memory returns to baseline after draining.
- Whether file storage grows unboundedly.
- Whether exporter retries hold connections/threads too long.
- Whether log/metric volumes drift upward over time.
- Whether shutdown/restart completes cleanly after soaking.

## 16. Testing in CI and staging

A pipeline structure can include:

- **Unit tests:** span attributes, parent-child, samplers, propagation, log context.
- **Component tests:** SDK processor/exporter and Collector config with a test sink.
- **Integration tests:** Spring Boot app + Collector + mock backend.
- **Fault tests:** network timeouts, auth failures, queue full, restarts.
- **Staging tests:** load, canary, and dashboard verification.

Keep CI tests deterministic. Statistical sampling tests can run separately or use wide enough tolerances. Do not depend on a production SaaS backend to validate every commit; use a local test collector or fake OTLP server.

### 16.1 Validating Collector config

Use the exact Collector distribution/version in CI:

~~~bash
otelcol-contrib validate --config=./collector-test.yaml
~~~

`validate` checks syntax and component/config support; it does not prove retries, queues, or recovery work properly. Run integration/fault tests to verify behavior.

### 16.2 Avoiding flaky tests

- Use bounded timeouts and deadline-based assertion retries.
- Avoid long fixed sleeps when you can wait on conditions.
- Reset in-memory exporters and test backends between tests.
- Use random ports and isolated networks.
- Set small queue sizes in controlled queue-full tests.
- Use fixed Trace IDs/event IDs for fixtures.
- Separate statistical tests from deterministic unit tests.
- Close providers, servers, and Collectors after tests.

## 17. Procedure when tests fail

When an assertion fails:
1. Confirm whether the record was created.
2. Check the sampling decision.
3. Check Context/Trace ID and parent relationship.
4. Check SDK queue and exporter results.
5. Check network response/status.
6. Check Collector receiver and processors.
7. Check exporter queue/retries.
8. Check backend ingest/query.
9. Classify as sampled out, delayed, dropped, rejected, or duplicated.
10. Fix the exact boundary and re-run the minimal fixture before running the full matrix.

Do not bump retries, queues, and timeouts all at once before diagnosing the failure. Changing multiple variables simultaneously hides root causes and can permanently mask misconfigurations.

## 18. Recovery acceptance checklist

### Sampling and propagation
- [ ] Always-on/off and ratio samplers tested.
- [ ] Parent-based sampling preserves decisions across services.
- [ ] Error/slow traces retained per policy.
- [ ] Tail sampling tested with missing spans and late arrivals.
- [ ] Trace-aware routing delivers same Trace ID to the same decision point.
- [ ] W3C `traceparent` inject/extract works accurately.

### Network and exporter
- [ ] Timeout, reset, DNS, and TLS failures tested.
- [ ] Auth errors distinguished from transient errors.
- [ ] Retries/backoff are bounded.
- [ ] Message-too-large handled cleanly.
- [ ] Queue full does not cause unbounded resource growth.
- [ ] Backend recovery drains the queue.

### Persistence and shutdown
- [ ] Memory queue and persistent queue behavior distinguished.
- [ ] Collector restart test confirms persisted data survives.
- [ ] Disk-full/permission failures tested in isolation.
- [ ] Graceful shutdown calls flush/shutdown.
- [ ] Abrupt termination loss is measured.
- [ ] Kubernetes termination grace period is long enough.

### Data correctness and operations
- [ ] Canary IDs reconciled across every boundary.
- [ ] Sampled-out records distinguished from lost records.
- [ ] Duplicate behavior measured and understood.
- [ ] Traces, metrics, and logs tested independently.
- [ ] SDK/Collector internal telemetry monitored.
- [ ] Load/soak tests reveal no abnormal queue/memory/disk growth.
- [ ] CI validates Collector config and runs integration/fault tests.

Testing sampling, network failures, and recovery must prove both policy compliance and behavior under outages. Use identifiable fixtures to confirm which traces are kept, test retries/timeouts with controlled network faults, fill queues and recover backends, and measure missing/delayed/duplicate records at each boundary. When tests span SDK, OTLP, Collector, and backend, the team knows exactly which telemetry is kept by policy, where data can be lost, and how long the system takes to recover.
