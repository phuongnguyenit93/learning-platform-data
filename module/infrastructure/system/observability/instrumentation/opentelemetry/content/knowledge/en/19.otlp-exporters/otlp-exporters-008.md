# Partial Success, Rejected Data, and Delivery Guarantee Limits

## Learning objectives

After this lesson, learners can:

- Explain partial success in OTLP and distinguish it from full-request transport errors.
- Identify the rejected-item counter fields for traces, metrics, and logs.
- Handle partial success responses without resending the entire batch and duplicating data.
- Distinguish data accepted by a receiver from data durably persisted in a backend.
- Describe retries, exponential backoff, timeouts, queues, and risks of lost or duplicated telemetry.
- Configure retries and sending queues appropriately in the OpenTelemetry Collector.
- Design alerts and diagnostic procedures for rejected data.
- Evaluate the limits of delivery guarantees in an OTLP pipeline from Java/Spring Boot to the backend.

## 1. Why does OTLP need to represent partial success?

OTLP is the protocol for transferring telemetry between SDKs, agents, the OpenTelemetry Collector, and ingest systems. A single export request can carry many spans, metric data points, or log records. A receiver may process most of the data yet have to reject a subset due to resource limits, invalid data, quotas, or ingestion policies.

If a receiver could only return success or failure for the whole request, the client could hardly tell whether part of the data had already been accepted. OTLP provides a `partial_success` structure so the receiver can inform the client that the request was partially processed and report how many items were rejected.

Partial success is the outcome of an export attempt. It neither means the entire request failed nor means all data was persisted. Clients must interpret the response properly to avoid resending portions the receiver already accepted.

~~~text
SDK / Java agent
      |
      | Export request: multiple telemetry items
      v
OTLP receiver
      |
      +--> accepts a portion
      |
      +--> rejects a portion
      |
      v
OTLP response: partial_success
      |
      +--> rejected count
      +--> descriptive message
~~~

In Java/Spring Boot applications, exporters typically send telemetry in batches. A partial success response may reflect multiple spans or data points within a single export call, rather than corresponding to one single business request.

## 2. Partial success across the three signals

OTLP defines separate responses for traces, metrics, and logs. Each response uses a field counting the specific type of rejected items.

| Signal | Response field | What is counted |
|---|---|---|
| Traces | `rejected_spans` | Number of rejected spans |
| Metrics | `rejected_data_points` | Number of rejected metric data points |
| Logs | `rejected_log_records` | Number of rejected log records |

The `error_message` field can provide a human-readable explanation of the reason or status of partial success. This is diagnostic context for humans; clients should not parse this string to drive programmatic retry logic or machine error classification.

### 2.1. Traces

The trace export response has a `partial_success` field. Its `rejected_spans` subfield reports how many spans the receiver rejected in that request.

Example response in protobuf JSON:

~~~json
{
  "partialSuccess": {
    "rejectedSpans": 3,
    "errorMessage": "Some spans were rejected by the receiver"
  }
}
~~~

If a request carried 100 spans and the receiver reports `rejectedSpans` equal to 3, 3 spans were not accepted in that export. The response does not necessarily identify which specific span IDs were rejected. Consequently, the client cannot automatically reconstruct and resend just those three spans.

### 2.2. Metrics

The metrics response uses `rejected_data_points`. The unit counted is the data point, not the number of metric instruments or time series.

~~~json
{
  "partialSuccess": {
    "rejectedDataPoints": 5,
    "errorMessage": "Some metric data points were rejected"
  }
}
~~~

A single metric can have many data points across resources, scopes, attributes, or time intervals. If some data points are rejected, do not assume the entire metric instrument was dropped.

### 2.3. Logs

The logs response uses `rejected_log_records` to count rejected log records.

~~~json
{
  "partialSuccess": {
    "rejectedLogRecords": 2,
    "errorMessage": "Some log records were rejected"
  }
}
~~~

Log records may be rejected due to invalid data, size limits, or ingestion policies. Do not resend the entire batch just because a few records were rejected; the remaining records may already have been accepted.

## 3. Distinguishing partial success from full-request errors

These two outcomes carry different semantics:

| Outcome | Meaning | General action |
|---|---|---|
| Full success response | Receiver accepted the request per export contract | Complete the export call |
| Partial success response | Receiver processed part and rejected part | Record rejected count; do not retry whole request |
| RPC/HTTP error | Request was not processed successfully per protocol response | Apply retryable/non-retryable classification |
| Timeout or disconnect | Client cannot tell how far the receiver processed | Retrying may be needed but risks creating duplicate records |

Partial success is a valid OTLP response. With OTLP/HTTP, it can accompany a successful HTTP status with the response body containing `partial_success`. With OTLP/gRPC, the RPC can complete successfully while the response message contains `partial_success`.

Full-request errors are represented by protocol errors, such as an HTTP error status or a non-OK gRPC status. The client classifies those errors according to the exporter's retry policy.

Do not treat every HTTP 200 response as proof that every item was accepted. When a response carries a body, decode `partial_success` per the protocol. Similarly, a gRPC `OK` status does not guarantee the response lacks partial success.

## 4. Why not retry an entire partial success request?

When a receiver returns partial success, part of the data has already been accepted. If the client resends the whole request, already-accepted items may be recorded a second time.

Example:

~~~text
Batch sent: A, B, C, D, E

Receiver:
  accepts: A, B, D
  rejects: C, E

Response:
  partial_success
  rejected = 2

If client resends whole batch:
  A, B, D risk appearing as duplicates
  C, E will likely still be rejected
~~~

An OTLP exporter must treat partial success as a processed outcome and must not retry the whole request merely because the rejected count is greater than 0. The response only reports how many items were rejected, without supplying an identifier list sufficient for the client to selectively resend failed items.

Retrying the full batch can:

- Create duplicate spans in the trace backend.
- Skew counts or aggregations if the backend processes duplicates.
- Re-ingest log records that were already accepted.
- Add load to a receiver that is already hitting limits or rejecting data.
- Complicate investigations because the same telemetry item can appear multiple times.

If rejected data must be recovered, fix the cause at the receiver or design a storage-and-replay mechanism capable of identifying failed items. Never try to infer which items were rejected solely from the rejected count.

## 5. What is `error_message` used for?

`error_message` provides diagnostic context that may explain why the receiver rejected a portion of data. For example:

- Some spans were invalid.
- Data points failed backend limits or rules.
- The receiver enforced a quota or size limit.
- Some log records were unsupported.

This message is intended for operators and can vary by receiver, version, or configuration. You should not:

- Parse the string to decide whether to retry.
- Rely on a fixed substring to ignore errors.
- Copy the raw message into metric labels.
- Assume the message is always present or pinpoints individual items.

Use the rejected count and response type to detect partial success; use `error_message` as supporting diagnostic context. If the receiver exposes additional logs or internal metrics, use those signals to find the exact cause.

## 6. Why do receivers reject part of the data?

Causes can originate at multiple layers:

| Cause category | Examples | Handling |
|---|---|---|
| Invalid data | Wrong field type, invalid value, or malformed structure | Check SDK, instrumentation, and OTLP payload |
| Size limits | Request or item exceeds receiver limits | Shrink batch size, cap attributes, or raise limits carefully |
| Quotas | Tenant or project exceeded quota | Check quotas and usage |
| Cardinality | Too many metric series or label values | Normalize attributes and reduce cardinality |
| Ingestion policy | Backend rejects disallowed data types or resources | Check receiver and backend configuration |
| Version/schema | Data uses incompatible fields or semantics | Check SDK, Collector, and backend versions |
| Resource pressure | System lacks capacity to process all data | Check queues, CPU, memory, and throughput |

Not every partial success case is solved by raising batch size or enabling retries. If the cause is cardinality or invalid data, retrying only resends bad data and can make the situation worse.

## 7. Retrying on protocol errors

Retries are used when the client receives a potentially transient error, such as an unavailable receiver, overload, or request timeout. The exporter must distinguish transient errors from configuration errors or unprocessable payloads.

Scenarios typically retryable under OTLP/exporter policies:

| Transport | Examples of retryable errors |
|---|---|
| HTTP | 429, 502, 503, 504 |
| gRPC | `UNAVAILABLE`, `DEADLINE_EXCEEDED`, `RESOURCE_EXHAUSTED` |

The exact list and behavior depend on the exporter version and retry configuration. With HTTP, if the receiver sends `Retry-After`, the client should honor the requested delay per protocol rules.

Errors such as malformed requests, non-existent endpoints, failed authentication, or insufficient permissions usually cannot be resolved by repeated retries. Fix the payload, endpoint, credentials, or policy.

### 7.1. Exponential backoff and jitter

Retrying continuously on a fixed interval can cause many applications to resend simultaneously, creating a retry storm. Exponential backoff lengthens the wait after each failure; jitter adds randomness to spread out retry timing.

~~~text
Attempt 1: failed
       |
       v
Short wait + jitter
       |
       v
Attempt 2: failed
       |
       v
Longer wait + jitter
       |
       v
Attempt 3: failed
       |
       v
Continue up to retry/time limit
~~~

Retries need time bounds, queue bounds, and a policy when the time budget runs out. Never hold data indefinitely in heap waiting for a backend to recover.

### 7.2. Timeouts and indeterminate outcomes

A timeout does not always prove the receiver failed to receive the data. The receiver may have processed the request while the response was lost on the return path. The client sees a timeout and retries; the receiver may receive the same telemetry a second time.

This is one reason duplicates can appear even when the client retries properly. OTLP does not provide a general exactly-once guarantee for telemetry export.

## 8. Delivery guarantee limits

OTLP should not be treated as a protocol guaranteeing every telemetry item is stored exactly once. Actual outcomes depend on the SDK, exporter, Collector, queues, network, and backend.

| Mechanism | Can help with | Does not guarantee |
|---|---|---|
| Retries | Recovering from some transient errors | Avoiding duplicates |
| Exponential backoff | Reducing pressure on overloaded receivers | Eliminating data loss |
| In-memory queue | Decoupling data generation rate from export briefly | Surviving a process crash |
| Persistent queue | Preserving pending data across some restarts | Exactly-once delivery or immunity to storage corruption/loss |
| Export success response | Confirming receiver accepted request per protocol | Proving the backend durably persisted data |
| Partial success response | Reporting that some data was rejected | Identifying exactly which items to resend |

### 8.1. At-most-once and at-least-once in practice

A pipeline without retries can avoid some retransmission duplicates, but it can lose data on transient errors. That behaves close to at-most-once at that boundary.

A pipeline that retries until success can reduce data loss on transient errors, yet if the response is lost after the receiver accepted the request, data may be resent and duplicated. That is characteristic of at-least-once delivery.

These describe pipeline behavior, not an exactly-once promise made by OTLP. Bounded queues, timeouts, shutdowns, partial success, and backend errors can all cause lost or duplicated data.

### 8.2. Acceptance does not equal durable persistence

A Collector may return a success response as soon as its receiver places the data into memory or a queue. Downstream backends may still be processing it or may not yet have flushed it to durable storage.

Therefore, distinguish:

1. SDK created telemetry.
2. Exporter sent the request.
3. Receiver accepted the request or part of the request.
4. Collector forwarded data to the downstream exporter.
5. Backend received and stored the data.
6. Data remains retained under the retention policy.

A success status at an earlier step does not automatically prove all subsequent steps completed.

## 9. Queues and retries in the OpenTelemetry Collector

The Collector can use a sending queue and retries to decouple ingesting telemetry from sending to the backend. When an exporter encounters a transient failure, the queue holds requests to retry as configured.

An illustrative configuration:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp:
    endpoint: backend.example:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
~~~

This example must be adapted to your running Collector and exporter version. The `file_storage` extension requires write permissions and sufficient disk space. In containers, the storage directory must sit on a volume with an adequate lifecycle; storing on an ephemeral filesystem will not protect data across container replacements.

### 9.1. In-memory queues vs. persistent queues

An in-memory queue keeps requests in the Collector's RAM. It helps when the backend is briefly slow, but pending data can be lost if the process is killed, the host loses power, or the container is replaced.

A persistent queue uses a storage extension to persist queue state on disk. It helps recover pending data across certain restarts, though you must manage:

- Volume capacity and alerting thresholds.
- Read/write permissions for the Collector process.
- Disk I/O speed and filesystem resilience.
- Backup, encryption, and retention policies.
- Behavior when the queue fills or storage errors occur.

A persistent queue does not turn a pipeline into exactly-once. When an export outcome is ambiguous, retries can still resend data previously accepted by the backend.

### 9.2. Full queues

When a queue reaches its limit, the Collector cannot continue buffering every request. Depending on the receiver, exporter, and configuration, new data may be refused or dropped when enqueueing fails. Monitor queue size, capacity, and enqueue failures.

Increasing queue size can absorb short traffic spikes, but it does not solve a backend whose sustained throughput is lower than the telemetry generation rate. Address the root cause by scaling backend capacity, reducing telemetry volume, lowering cardinality, or tuning sampling.

## 10. Partial success inside the Collector pipeline

A Collector acts as a receiver for the SDK and simultaneously as an exporter to the backend. Two separate ingestion boundaries therefore exist:

~~~text
Java SDK
   |
   | OTLP export
   v
Collector receiver
   |
   | processors / batch / queue
   v
Collector exporter
   |
   | OTLP export
   v
Backend receiver
~~~

The SDK receives partial success from the Collector receiver if the Collector rejects part of the data on ingress. At the next hop, the Collector exporter can receive errors or partial success from the backend.

Each hop has its own responses and handling policies. A success response from the Collector back to the SDK does not prove the final backend persisted all data. Monitor receivers, processors, exporters, and backends alike.

If the Collector accepts data and the backend later rejects a subset, the Collector exporter should record partial success according to its version's capabilities. Data rejected by the backend does not automatically reappear in the queue just because the Collector logged an error. Do not assume the Collector can isolate individual rejected spans or data points to resend selectively.

## 11. Preserving data during shutdown

When a JVM or Collector stops, telemetry may still sit in a batch processor or sending queue.

For Java/Spring Boot:

- Configure shutdown hooks and sufficient stop time for the SDK to flush.
- Invoke `shutdown`/`close` at the right lifecycle point if the application manages the SDK manually.
- Set the container termination grace period to accommodate flush duration.
- Never `kill -9` the process as a normal shutdown method.
- Monitor export errors during the shutdown phase.

For the Collector:

- Use a persistent queue when operational requirements demand preserving data across restarts.
- Grant enough shutdown time for queues and storage to flush per extension capabilities.
- Ensure volumes persist when pods or containers are replaced.
- Test queue recovery across restarts in staging.

Even a successful flush does not prove every piece of data was durably stored in the backend; verify at the final receiving system when storage guarantees matter.

## 12. Monitoring exporters and pipelines

To detect rejected or lost data, observe the telemetry pipeline itself:

- Telemetry volume sent and successfully exported.
- Export failures and retry counts.
- Rejected requests or item counts.
- Queue size and queue utilization ratio.
- Enqueue failure counts.
- Export duration and timeouts.
- CPU, memory, disk I/O, and persistent queue capacity.
- Partial success warning logs from exporters or the Collector.

Internal metric names can vary by SDK, Collector, and exporter version. Use the self-observability telemetry provided by your running deployment and inspect the actual metric list instead of hard-coding dashboards to another version's names.

Do not only check whether the backend receives traces. If new traces are missing, the cause could be sampling, the exporter, the queue, the Collector, or the backend. Monitoring each hop narrows down the fault far more accurately.

## 13. Procedure for handling partial success

When partial success is detected, work through the following order:

1. Identify the affected signal: traces, metrics, or logs.
2. Read `rejected_spans`, `rejected_data_points`, or `rejected_log_records`.
3. Capture `error_message` for diagnostic context, without relying on string parsing for programmatic logic.
4. Do not retry the entire partial success request.
5. Check receiver logs and metrics to identify the rejection reason.
6. Check batch sizes, quotas, cardinality, schemas, and attribute data.
7. Fix the root cause in the SDK, instrumentation, Collector, or backend.
8. Inspect a new batch to confirm the rejection rate drops.
9. Monitor duplicates and dropped telemetry throughout the change.

If the rejected data is critical, determine whether the source system still retains the original record. Telemetry exporters should not be treated as business data stores. Never design an application to depend on replaying every exact rejected span or log.

## 14. Illustrative scenario

A Spring Boot application sends a batch of 200 spans to the Collector. The Collector receives all 200 spans, but some spans violate ingestion limits. The Collector returns a partial success response with `rejected_spans` equal to 4.

Correct behavior:

- The exporter records 4 rejected spans.
- That batch is treated as having completed with a partial success outcome.
- The exporter does not resend all 200 spans.
- Operators inspect the rejection cause and fix the data or configuration.
- Subsequent batches after the fix are monitored to verify results.

Improper behavior is retrying the whole batch of 200 spans. That risks creating extra copies of the 196 accepted spans while still failing to fix the 4 invalid spans.

Another scenario: the Collector sends a batch to the backend and receives HTTP 503. This is a transient error retryable under exporter policy. The queue retains the request, backoff increases, and the exporter retries within the time limit. If the backend already processed the request yet a 503 was produced or returned in an ambiguous situation, the retry may create duplicates. That risk must be accepted and monitored.

## 15. Diagnosing common symptoms

| Symptom | Possible cause | Check |
|---|---|---|
| Export reports success yet some spans are missing | Partial success response | Check `rejected_spans` and receiver logs |
| Metrics have missing data points | Cardinality, quotas, or invalid data points | Check `rejected_data_points` and backend limits |
| Logs are missing despite HTTP 200 | Partial success in response body | Check `rejected_log_records` |
| Duplicate telemetry after network glitch | Retry after timeout when receiver may already have accepted data | Check retries, timeouts, and duplicate handling |
| Data lost after Collector restart | In-memory queue only or non-persistent volume | Check `sending_queue` and storage extension |
| Queue grows continuously | Backend slower than telemetry generation rate | Check throughput, retries, and backend capacity |
| Queue full and data refused | Capacity too low or prolonged outage | Check enqueue failures, capacity, and outage duration |
| Retries fail to fix error | Non-retryable config, payload, or permission error | Fix endpoint, credentials, schema, or policy |
| Collector reports success but backend lacks data | Success only covered SDK-to-Collector hop | Check exporter and backend on the next hop |

## 16. Delivery guarantee principles

When designing an OTLP pipeline, set clear expectations:

- Partial success is a valid outcome and must be handled separately.
- Never retry an entire partial success request.
- Retries apply only to potentially transient errors per exporter policy.
- Use backoff, jitter, timeouts, and retry caps to avoid retry storms.
- Queues absorb bursts but have bounded capacity and lifecycles.
- Persistent queues improve survival across restarts but do not guarantee exactly-once.
- Timeouts can leave outcomes ambiguous and cause duplicates on retry.
- Receiver acceptance does not guarantee durable backend persistence.
- Each hop in the pipeline must be monitored independently.

For business data requiring strict delivery guarantees, use business-system storage and delivery mechanisms. Telemetry serves observability and does not replace event logs, transactional outboxes, or message brokers with dedicated persistence contracts.

## References

- [OpenTelemetry Protocol — OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OTLP Export response and partial success](https://opentelemetry.io/docs/specs/otlp/#otlphttp)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Java — Exporters](https://opentelemetry.io/docs/languages/java/exporters/)

## Conclusion

Partial success indicates that a receiver accepted part of an OTLP request and rejected another part, with distinct rejected counts for spans, metric data points, and log records. It is a valid response rather than a full-request transport error; exporters must not retry the whole batch because doing so risks duplicating already-accepted items. Retries help with transient failures, yet timeouts, bounded queues, shutdowns, and multi-hop exports mean OTLP does not guarantee exactly-once delivery. Monitor rejected counts, retries, queues, and exporter errors at every hop; use persistent queues when greater resilience is needed, and verify data at the final backend whenever operational requirements demand it.
