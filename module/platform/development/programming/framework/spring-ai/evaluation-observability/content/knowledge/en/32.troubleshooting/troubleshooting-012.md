# Telemetry Increasing Latency, Consuming Memory, or Leaking Data

## 1. Identifying the Three Incident Groups Properly

Telemetry provides visibility into requests, model calls, retrieval, tool execution, evaluators, and result stores. However, instrumentation and telemetry pipelines can also become sources of incidents themselves. Three common groups exhibit distinct symptoms and remedies:

- **Latency increases:** requests slow down after enabling tracing/metrics/logging; p95/p99 rises; throughput drops; threads block.
- **Memory increases:** heap or native memory climbs continuously; frequent GC; SDK/Collector queues swell; processes hit OOM.
- **Sensitive data leaks:** prompts, completions, retrieved documents, tool arguments, credentials, or user data appear in unauthorized traces/logs/backends.

The lesson **"Telemetry Increasing Latency, Consuming Memory, or Leaking Data"** belongs to the **Troubleshooting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while tracking metrics, traces, cost, and latency to pinpoint regression causes across prompt, model, and pipeline versions.

The objective is to isolate telemetry overhead across application, SDK, Collector, and backend; reduce overhead while retaining necessary diagnostic signals; and prevent sensitive data from crossing trust boundaries.

## 2. Distinguishing Telemetry Cost from Business Operation Cost

A Spring AI request can spend time in many places:

| Component | Business Cost | Potential Telemetry Cost |
| --- | --- | --- |
| `ChatModel` | Network/provider latency, token generation | Creating model spans, attributes, events, serializing usage |
| `EmbeddingModel` | Provider latency and embedding compute | Spans/metrics for batches and usage |
| `VectorStore` | Query/index latency | Spans, query metadata, document attributes |
| Tool calling | Tool backends and orchestration | Tool spans, argument/result logging |
| Evaluator | Judge latency and scoring | Evaluation spans, score metrics, payload capture |
| Result store | DB transactions/commits | DB spans, SQL attributes, logs |
| HTTP streaming | Token delivery and backpressure | Stream events, per-token spans/logs |
| Export pipeline | Not a business operation | Queuing, batching, serialization, compression, TLS, retries |

When API p95 increases after enabling telemetry, you cannot immediately blame the exporter. The model provider may have slowed down at the same time, traffic may have increased, or payloads may have grown longer. Separate business operation duration from handler/exporter duration and compare against a baseline under identical workload.

## 3. Path of Telemetry Data

A common pipeline:

```mermaid
flowchart LR
    A["Spring AI request"] --> B["Observation / Span / Meter"]
    B --> C["SDK processors and registry"]
    C --> D["Batch queue / exporter worker"]
    D --> E["OTLP network"]
    E --> F["OpenTelemetry Collector"]
    F --> G["Processors and exporter queue"]
    G --> H["Trace / Metrics / Log backend"]
```

Overhead can appear at every boundary:

- On the request thread when creating observations, reading clocks, attaching attributes, or running custom handlers.
- Inside the SDK when storing spans, batches, and contexts.
- In the exporter worker when serializing, compressing, TLS-encrypting, and sending over the network.
- Inside the Collector when running transforms, batching, retries, and queuing.
- Inside the backend when ingesting, indexing, storing, and querying data.

Identify the exact layer adding latency or memory before changing sampling or removing instrumentation.

## 4. Start with Baselines and Change Timestamps

Record before and after enabling instrumentation or upgrading SDK/Collector:

- Application build and instrumentation version;
- Spring Boot, Micrometer, and OpenTelemetry SDK/Collector versions;
- Exporter protocol, endpoint profile, and batch settings;
- Sampling policy;
- Request rate, concurrency, and input/output token volume;
- Spans/request, attributes/span, and payload bytes;
- API p50/p95/p99, throughput, and time-to-first-token;
- Heap, RSS, allocation rate, GC pauses, and thread count;
- SDK/Collector queue utilization, export failures, and dropped spans;
- Metric series count and backend ingestion volume.

Log timestamps of deploys, config changes, and symptom onset. Compare matching operations, model profiles, regions, and request mixes. If newer requests carry longer context or an added evaluator, raw p95 comparisons across two windows can mislead.

## 5. Symptom: API Latency Rises After Enabling Telemetry

Common causes:

1. Custom `ObservationHandler` performs synchronous I/O.
2. Synchronous exporter or processor executes on the request thread.
3. Calling `forceFlush` after every request.
4. Creating excessive spans/events/attributes inside loops.
5. Serializing large payloads such as prompts, completions, or document content.
6. Lock contention inside a custom registry/handler.
7. Context propagation or MDC copying excessive data.
8. Backpressure from full queues or a slow exporter.
9. Synchronous logging writing large payloads to disk/network.
10. Dynamic histogram or meter registration causing contention.

How to isolate:

- Compare a baseline without custom handlers against local recording.
- Compare local recording against async export.
- Inspect span processors and observation handlers.
- Use JFR to examine CPU, allocations, lock contention, and socket waits.
- Temporarily disable individual custom attributes/handlers in staging.
- Measure p95/p99 alongside throughput, not average latency alone.

If latency climbs only when the backend is unavailable, suspect the exporter is blocking, retrying excessively, or propagating queue backpressure onto the request path.

## 6. Avoiding I/O and Heavy Processing on the Request Thread

Observation handlers can run inline within the request lifecycle. Never perform network calls, DB queries, file writes, or large payload serialization directly inside handlers.

Anti-pattern example:

```java
// Anti-pattern: handler executing on the request lifecycle.
public void onStop(Observation.Context context) {
    auditClient.send(buildLargePayload(context));
    telemetryRepository.save(context);
}
```

These operations lengthen requests, tie up threads, and add new failure modes. When enriching data, read only cheap metadata already present in context. Exporting must go through an async pipeline with a bounded queue.

Never call `forceFlush` per request. Continuous flushing defeats batching, multiplies network calls, and can spike CPU. Flush only at lifecycle/shutdown hooks or well-designed batch boundaries.

## 7. Using Batch Exporters While Keeping Queues Bounded

Batching cuts export frequency and amortizes serialization/network overhead. However, queues must never grow unbounded.

In the OpenTelemetry Java SDK, batch span processor settings typically expose parameters such as:

- max queue size;
- max export batch size;
- schedule delay;
- export timeout.

Property/environment variable names and configurability depend on the SDK version. Verify against your dependency before changing settings.

Illustrative environment configuration:

```yaml
environment:
  OTEL_BSP_MAX_QUEUE_SIZE: "2048"
  OTEL_BSP_MAX_EXPORT_BATCH_SIZE: "512"
  OTEL_BSP_SCHEDULE_DELAY: "5000"
  OTEL_BSP_EXPORT_TIMEOUT: "10000"
```

These are example values, not default recommendations. Queues that are too small drop spans during bursts; queues that are too large pin many objects in heap and raise memory pressure. Large batch sizes boost throughput yet create larger payload/export spikes.

Size queues for peak span rate, exporter throughput, tolerable outage windows, and memory budgets. Measure dropped spans after tuning.

## 8. Symptom: Heap or RSS Climbs Continuously

Causes to inspect:

| Cause | Sign | Verification Direction |
| --- | --- | --- |
| Oversized SDK span queue | Heap grows when exporter slows | Queue utilization and heap histogram |
| Collector queue backlog | Collector RSS climbs during backend outages | Queue size, exporter failures |
| Oversized attributes/payloads | Large span size, high allocation rate | JFR allocations, sampled span inspection |
| Cardinality explosion | Registry/backend series climb | Meter count and unique label values |
| Unbounded custom cache | Heap grows with request count | Heap dump, retained objects |
| Log buffering | Buffer/file appenders back up | Async appender queues and blocked threads |
| Retries retaining payloads | Objects live longer than expected | Heap dump and retry state |
| Native/direct buffers | RSS climbs while heap stays flat | Native memory / JVM NMT |

Distinguish heap from RSS. Heap can remain steady while direct buffers, thread stacks, native TLS buffers, or agent/Collector memory grow. Never check a heap dashboard alone and assume process memory is safe.

## 9. Using JFR and Heap Dumps to Find Memory Retainers

Investigation steps:

1. Record baseline heap/RSS and GC before ramping load.
2. Run steady workload and record JFR allocation/GC/CPU/lock events.
3. As memory climbs, capture a heap histogram or heap dump via a safe procedure.
4. Search for objects belonging to spans, attribute maps, event lists, byte buffers, exporter queues, log events, or custom caches.
5. Inspect retaining paths to identify who holds references.
6. Check whether queues are bounded and consumers keep up with producers.
7. Compare object counts/payload sizes per request.
8. Re-measure after trimming attributes or queues.

Heap dumps can contain prompts, completions, tool arguments, document text, or credentials. Store dumps in controlled environments, restrict access, and delete per retention rules; never upload dumps arbitrarily to tickets or external services.

## 10. High Cardinality Wastes Memory and Storage

Metric labels with nearly unique per-request values spawn time series continuously.

Never use the following fields as metric labels:

- request ID;
- trace ID or span ID;
- evaluation run/job ID;
- dataset case ID;
- document ID;
- raw prompts, queries, or dynamic tool names;
- unbounded user IDs or tenant IDs.

Use dimensions with finite value sets such as `operation`, `evaluator_type`, `outcome`, `provider`, or controlled model profiles. Version labels should only be used when version counts are bounded and paired with a retention policy.

Example custom Micrometer `MeterFilter` capping tag values:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsCardinalityConfiguration {

    @Bean
    MeterFilter modelTagLimit() {
        return MeterFilter.maximumAllowableTags(
                "app.ai",
                "model",
                20,
                MeterFilter.deny());
    }
}
```

This example must be adapted to your actual naming conventions and registry. Once the limit is exceeded, new meters are rejected by the filter; set up dashboards/alerts so you know which data went unrecorded. Never use this cap to mask poor label design.

## 11. Symptom: Collector Memory Growth or OOM

Collector memory can grow when:

- The backend is unavailable and exporter queues accumulate;
- Batch processors hold large span volumes;
- Retry policies stretch out;
- Transform processors add attributes/payloads;
- Tail sampling holds traces for long durations;
- Memory limiters are set too high or unconfigured;
- Multiple pipelines/receivers process high telemetry volume concurrently.

Remediation:

1. Check receiver accepted and exporter sent/failed metrics.
2. Check queue size and queue capacity.
3. Check retry durations and persistent queue/disk quotas if used.
4. Check memory limiter and batch settings.
5. Trim telemetry volume cleanly during backend outages.
6. Restore the backend or route exporters to a verified endpoint.
7. Watch queue drain and RSS before ramping traffic back up.

Never simply raise memory limits while producers continue outpacing consumers. That only delays the OOM.

## 12. Cutting Volume via Targeted Sampling

Trace sampling and evaluation sampling solve two separate problems:

- Trace sampling cuts the volume of exported traces.
- Evaluation sampling cuts how many requests/cases are sent to a judge.

Never use trace sampling to drop evaluation jobs when quality gates still require scoring. A request can have no stored trace yet still require an evaluation result.

Ways to reduce trace volume:

- Ratio-based head sampling;
- Parent-based sampling;
- Tail sampling to keep error/slow traces if the Collector has enough memory;
- Removing overly granular or duplicate spans;
- Dropping events/attributes with no diagnostic value.

After changing sampling, measure coverage by outcome/operation and record the sampling policy version. Never cut sampling so low that traces vanish for critical failure modes.

## 13. Symptom: Prompts or Sensitive Data Appear in Traces/Logs

Telemetry can inadvertently capture:

- System/user prompts;
- Model completions;
- Retrieved documents/chunks;
- Tool arguments and tool results;
- Emails, phone numbers, account IDs, access tokens;
- HTTP headers/cookies;
- Database statements or parameters;
- Exception messages embedding request/payload data;
- Baggage or custom attributes sent by upstream callers.

In RAG systems, retrieved context can hold internal data the calling user is unauthorized to inspect. Sending context to a trace backend creates another storage location and a new trust boundary.

Treat all payloads from models, tools, users, and upstream callers as potentially sensitive. Never enable full prompt/completion capture just for convenient debugging.

## 14. Tracing Data Leak Paths

Inspect sources sequentially:

| Source | How Data Enters Telemetry | What to Check |
| --- | --- | --- |
| Auto instrumentation | Model observations record request/response content | Capture flags and convention/version |
| Custom span attributes | Developers attach prompts/documents/tool args | Attribute allowlist |
| Span events | Events store raw errors or tool results | Event payloads |
| Baggage | Upstream propagates user/tenant metadata | Baggage propagation policy |
| HTTP instrumentation | Headers, URL queries, cookies | Header capture allowlist |
| Exceptions | Exception messages carry payloads | Error redaction |
| Structured logging | Logging entire request/response objects | Logging configuration |
| Collector transforms | Data altered or retained improperly | Processor rules |
| Backend exports | Data sent to unapproved vendors/regions | Endpoints, TLS, residency, and access |

Collector transforms add a layer of protection, yet once data leaves the application and reaches the Collector, it has already crossed the first boundary. For sensitive data, prioritize stripping/redacting before exporting from the application; Collector rules are defense in depth.

## 15. Applying Allowlists Instead of Collecting Everything

An evaluation span may only need:

- Evaluator type;
- Rubric version;
- Judge model profile;
- Evaluation status;
- Approved score summary;
- Duration and token usage;
- Controlled correlation reference.

Raw prompts, full completions, or retrieved context are unnecessary for every request.

Example custom observation recording only safe metadata:

```java
Observation observation = Observation
        .createNotStarted("app.ai.evaluation", observationRegistry)
        .lowCardinalityKeyValue("evaluator", safeEvaluatorType)
        .lowCardinalityKeyValue("outcome", safeOutcome)
        .highCardinalityKeyValue("evaluation.run_id", evaluationRunId);

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    return evaluator.evaluate(request);
}
finally {
    observation.stop();
}
```

This example is safe only if `safeEvaluatorType` and `safeOutcome` are normalized into permitted value sets. `evaluation.run_id` is high-cardinality and belongs only in trace/span metadata when genuinely needed; never promote it to a metric tag. Never attach input text to the observation context.

## 16. Redaction Must Happen Before Export

A data protection policy needs multiple layers:

1. **Application allowlist:** create only approved attributes.
2. **Pre-export redaction:** strip or mask headers, prompt fields, tool args, and exception payloads before leaving the process.
3. **Collector defense in depth:** drop/transform disallowed fields if any slip through.
4. **Backend access control:** restrict who can query traces/logs.
5. **Retention:** enforce retention periods based on classification and purpose.
6. **Egress control:** send only to approved endpoints/regions.
7. **Auditing:** log who accesses data and changes policies.

Regex redaction can miss nested JSON structures or encoded data. For structured payloads, use field allowlists and typed redaction. For secrets, keep them out of telemetry from the start.

Hashing does not automatically anonymize data. Stable hashes still link activity across requests or can be reversed over small value domains. Use pseudonymous references only with clear purpose, access policies, and retention limits.

## 17. Checking Headers, Baggage, and Context Propagation

Trace context must generally propagate across services, whereas baggage can carry arbitrary key/value pairs. Never forward unfiltered baggage from public clients or untrusted tenants.

Practices:

- Propagate only `traceparent`/`tracestate` per tracing contract;
- Allowlist essential baggage keys;
- Never put tokens, emails, account numbers, or raw tenant metadata into baggage;
- Never capture `Authorization`, `Cookie`, or `Set-Cookie` headers;
- Never record URL queries containing search text or secrets;
- Cap attribute lengths and event counts;
- Validate request IDs and correlation metadata before logging.

If dashboards need a tenant dimension, use a bounded tier or tenant class; keep tenant-specific details inside access-controlled stores.

## 18. Emergency Response When Sensitive Data Has Already Been Exported

If sensitive prompts/context/credentials are found in the backend:

1. Identify data type, time range, services, and exporters involved.
2. Stop capturing or exporting the leaking field via a verified config/feature flag.
3. If needed, pause affected pipelines/endpoints per incident procedure.
4. Preserve minimal necessary evidence without duplicating raw payloads.
5. Identify every backend, Collector, archive, and downstream sink that received the data.
6. Restrict access immediately and revoke/rotate credentials if secrets leaked.
7. Follow retention/deletion procedures to purge or quarantine exported copies as required by policy.
8. Assess notification and escalation obligations under organizational rules.
9. Verify new canary traces no longer contain sensitive fields.
10. Document the incident, root cause, and preventive actions.

Do not merely delete a dashboard panel or turn off a query. Data may still live in raw storage, indexes, archives, replicas, or downstream exports. Deletion must follow backend and organizational procedures with scope verification.

## 19. Matrix of Symptoms and Remediation Paths

| Symptom | Common Cause | First Action |
| --- | --- | --- |
| API p95 rises with telemetry on | Sync handler/export, heavy serialization | Compare baseline, local recording, async export |
| API slows only when Collector down | Blocking export or retries on request thread | Move export async, bound queues |
| Heap grows when backend slows | Oversized SDK queue, payload retention | Measure queue, trim payloads, cap queues |
| Collector OOM | Oversized queues/retries/tail sampling | Check queue capacity and memory limiter |
| Prometheus series climb fast | Dynamic labels/high cardinality | Find labels with high unique values |
| GC climbs after deploy | Excessive spans/events/attributes | JFR allocations and span counts |
| Traces hold prompts/documents | Auto capture / custom attributes | Disable capture, redact before export |
| Logs hold `Authorization`/`Cookie` | Unfiltered header logging | Mask/drop headers at app boundary |
| Baggage leaks tenant/user data | Uncontrolled baggage propagation | Allowlist or drop baggage |
| Export drops rise | Slow backend, full queues | Check receiver/exporter throughput |
| Metrics endpoint heavy | Too many meters/series in registry | Cardinality cap and meter cleanup |
| RSS rises, heap steady | Direct/native memory or thread stacks | NMT, process/container metrics |

## 20. Using PromQL and Dashboards to Isolate Issues

Exact metric names depend on Spring Boot, Micrometer, JVM, and Collector versions. The queries below are examples; verify actual series before alerting.

**Heap used:**

```promql
sum by (area) (jvm_memory_used_bytes)
```

**Process resident memory:**

```promql
process_resident_memory_bytes
```

**Allocation rate:**

```promql
rate(jvm_gc_memory_allocated_bytes_total[5m])
```

**API p95:**

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

**Exporter failure rate** (series depends on Collector version):

```promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
```

**Application custom span count per request:**

```promql
sum(rate(app_ai_spans_created_total[5m]))
/
clamp_min(sum(rate(http_server_requests_seconds_count[5m])), 1)
```

Dashboards should include:
- API latency/throughput and model/retrieval/evaluator latency;
- Heap, RSS, allocations, GC, and thread counts;
- Spans created/exported/dropped;
- SDK/Collector queue utilization;
- Metric series counts;
- Trace payload sizes;
- Privacy canary violations or redaction/drop rule counts;
- Application/instrumentation/SDK/Collector versions.

Never use trace ID, request ID, prompt hash, or user ID as labels to build detailed dashboards. Use logs/traces/result stores for exact lookups.

## 21. Workflow for Reducing Overhead While Keeping Diagnostic Value

Follow in order:

1. Record baseline and identify the primary symptom.
2. Locate the handler/attribute/span/metric driving cost.
3. Remove duplicate spans and micro-spans.
4. Strip raw payloads and unused attributes.
5. Move I/O off the request thread.
6. Use a batch exporter with bounded queues.
7. Cut cardinality and cap meter/label values.
8. Apply targeted sampling, keeping critical error/slow traces.
9. Bound retries, payload sizes, and queue capacity.
10. Re-run the same workload and compare p95/p99, throughput, CPU, allocations, memory, and drops.
11. Verify trace coverage and ability to debug failure modes.
12. Canary roll out and prepare rollback.

Do not optimize by disabling all tracing/metrics long-term if the system needs them for SLOs or audits. You may temporarily trim volume, while documenting sampling policy/version and watching lost coverage.

## 22. Post-Fix Verification Workflow

A fix is complete only when every layer checks out:

| Layer | Check | Pass Condition |
| --- | --- | --- |
| Serving | p95/p99, error rate, throughput | Back within budget |
| JVM | Heap, RSS, allocations, GC | Stable under steady/peak load |
| SDK | Queues, export latency, drops | No continuous growth, drops within budget |
| Collector | Memory, queues, exporter failures | No OOM, backlogs drain |
| Backend | Ingest freshness and queries | New canary traces/metrics visible |
| Privacy | Prompt/secret canary scan | Zero forbidden fields |
| Correlation | Request/trace/evaluation IDs | Still investigable per policy |
| Quality | Evaluation coverage/verdicts | No errors turned into PASS or lost critical cases |

Exercise both happy paths and failure cases: provider timeouts, empty retrieval, tool errors, judge failures, and stream cancellations. Instrumentation must retain enough error classification without storing sensitive payloads.

## 23. Quick Remediation Runbook

When telemetry overhead or data exposure alerts fire:

1. Assign SEV based on user impact, data integrity, and privacy.
2. Record application/SDK/Collector versions along with change timestamps.
3. Select a redacted representative request/trace/job.
4. Check API latency, heap/RSS, queues, and exporter failures.
5. Check spans/request, attributes/span, metric series, and payload size.
6. For latency: hunt for sync handlers, locks, `forceFlush`, or large serialization.
7. For memory: inspect queues, retained payloads, cardinality, and native memory.
8. For data exposure: locate source attributes, baggage/headers/logs, and receiving sinks.
9. Contain using verified configs/feature flags; do not change multiple layers at once.
10. If secrets leaked, revoke/rotate per credential incident procedures.
11. Verify redaction at the application boundary and Collector defense in depth.
12. Run canaries and check p95/memory/drops/privacy and correlation.
13. Reconcile exported data, retention, and downstream sinks.
14. Document incident timeline, evidence, owner, and follow-up actions.

Until you know every backend a sensitive field reached, keep the incident in investigating status; never mark it resolved merely because the application stopped exporting new copies.

## 24. Practice Exercises

1. **Latency isolation:** API p95 climbed 12% after adding an `ObservationHandler`. Design four measurements to isolate where cost sits.
2. **Synchronous export:** simulate a slow Collector and prove request threads do not block.
3. **Queue sizing:** compute queue capacity from peak span rate and target outage window; state the memory trade-offs.
4. **Heap growth:** heap grows when the backend is unavailable. Identify which objects and retaining paths to look for via JFR/heap dump.
5. **Native memory:** RSS climbs while heap stays flat. List native/direct memory sources to check.
6. **Cardinality:** a metric with a `request_id` label drives series growth with traffic. Redesign the dimensions.
7. **Collector OOM:** queues and tail sampling grow together. Propose a containment sequence.
8. **Prompt leakage:** traces contain full user prompts and retrieved context. Identify the capture source and all receiving sinks.
9. **Header leakage:** `Authorization` appears inside HTTP spans. Design an allowlist and regression test.
10. **Baggage:** public clients send emails in baggage. Define trust boundaries and propagation policies.
11. **Redaction:** compare application-side redaction vs. Collector-only redaction; analyze which boundaries data crossed.
12. **Sampling:** reduce trace sample rate while keeping evaluation coverage intact. Design two separate policies.
13. **Metric filters:** cap `model` tag values. How do you detect denied meters and avoid masking errors?
14. **Privacy incident:** write a remediation checklist when credentials have appeared in the trace backend.
15. **Recovery:** after a fix, pick canaries proving latency, memory, export, and privacy all pass.

## References

- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Observation, tracing, and context propagation.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registries, meter filters, and metrics export.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle, handlers, and conventions.
- [OpenTelemetry Java – Configuration](https://opentelemetry.io/docs/languages/java/configuration/): SDK exporters and `BatchSpanProcessor` configuration.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, and memory limiters.
- [OpenTelemetry Collector – Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor): transforming/dropping attributes and payloads.
- [OpenTelemetry – Data Security](https://opentelemetry.io/docs/security/): securing telemetry data and deployments.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api.html): CPU, allocation, GC, and runtime profiling.
- [Prometheus – Metric and Label Naming](https://prometheus.io/docs/practices/naming/): metric semantics and cardinality.

> **Implementation Note:** Metric names, queue settings, capture flags, and code examples in this lesson depend on Spring Boot, Micrometer, OpenTelemetry SDK/Collector, and backend versions. Verify actual properties before applying; configuration values here are illustrative examples only. For sensitive data, prioritize allowlists and stripping before export, then enforce Collector/backend controls as defense in depth. This article is a troubleshooting guide, not a profiling, load test, or privacy audit result on a live system.
