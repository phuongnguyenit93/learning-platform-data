# Analyzing Logs and Traces to Find Errors Exclusive to a New Version

After a release, only a subset of requests may start failing: an API returns 500 on a rare payload shape, a single tenant hits timeouts, new workers fail to process older messages, or a code branch runs only when a feature flag turns on. Overall dashboards sometimes stay green because the old version continues serving most of the traffic. To pinpoint the root cause, you must connect observability data to **application version, release, instance, request, and dependencies within the same trace**.

Logs capture what happened and the context at that moment. Traces show a request's path across services and the time spent at each step. Metrics reveal trends and system-wide blast radius. Combining all three lets you compare Stable against the new version, pinpoint where errors originate, distinguish application bugs from dependency issues, and verify rollback effectiveness.

In this deployment module, this skill supports Recreate, Rolling Update, Blue-Green, and Canary: each strategy introduces phases where versions or environments may coexist. If telemetry lacks clear version metadata, logs and traces may show an error without answering which release produced it.

## Learning Objectives

After this lesson, learners can:

1. Attach logs, traces, metrics, and deployment metadata to the exact running version.
2. Use trace ID/span ID to correlate logs with traces and follow requests across services.
3. Compare errors, latency, and dependency behavior between Stable and the new version.
4. Analyze traces to identify the first anomalous span and likely root cause.
5. Separate bugs in new code from traffic mix, client version, tenant, dependency, or infrastructure factors.
6. Use OpenTelemetry and Kubernetes metadata to produce queryable telemetry.
7. Choose sampling, cardinality, and retention appropriately without losing evidence or overloading the observability stack.
8. Establish a workflow for investigation, containment, rollback, and post-rollback verification.

## 1. Three Complementary Signals

### 1.1. Logs: Events and Context

Logs record point-in-time events: rejected requests, database query timeouts, retries attempted, feature flags evaluated, or worker checkpoint failures. Structured logs allow filtering by service, version, trace ID, route, and error code.

A good log answers:

- What event occurred?
- Which service, instance, and version did it occur in?
- Which request/task was involved?
- Which component was being called?
- What were the outcome, error type, and processing duration?
- Which release, flag, or change ID was involved?

Logs do not automatically describe full ordering and causality across services. Plain text messages like `request failed` make it very hard to tell whether a bug lives in the new version or a shared dependency.

### 1.2. Traces: Request Execution Path

A distributed trace models an operation spanning multiple services using spans linked in parent/child relationships. A single trace can cover gateway, API, cache, database, queue producer, and worker consumer. Each span holds start/end timestamps, status, attributes, and events.

Traces answer:

- Which services did the request traverse and in what order?
- Which span accounted for most of the latency?
- Did the error originate in the new service or a downstream dependency?
- Were there abnormal retries, timeouts, or fan-outs?
- Do failing requests share a common path or input condition?

Traces only cover instrumented components with proper context propagation. Broken traces can stem from uninstrumented services, dropped context propagation, sampling, or queue boundaries lacking trace context.

### 1.3. Metrics: Scope and Trends

Metrics aggregate counts and distributions over time: request rate, error rate, p50/p95/p99 latency, saturation, queue lag, restart counts, and Pod counts by version. Metrics pinpoint when a regression started and quantify its impact.

A metric alone does not explain root cause. For example, rising p99 latency on the new version may stem from new code, or from the new version receiving heavier requests. Traces and logs provide the detail to test hypotheses.

### 1.4. Combining All Three Signals

| Signal | Primary role | Release example |
| --- | --- | --- |
| Metrics | Detect trends, scope, and severity | v2 error rate rises after Canary hits 10% |
| Traces | Locate execution path and faulty/slow span | v2's `inventory.reserve` span times out |
| Logs | Confirm event, error code, and context | Logs show v2 sent a new enum value unsupported downstream |

An effective investigation workflow usually starts from a metric or alert, narrows down version/route, opens a representative trace, and uses trace ID to pull correlated logs. Once a hypothesis forms, inspect successful traces and Stable traces to avoid generalizing from a single sample.

```mermaid
flowchart TD
    A[Alert: error rate or latency rises] --> B[Scope service, route, and timeframe]
    B --> C[Segment by version and release ID]
    C --> D[Compare Stable vs. Candidate]
    D --> E[Select failing and control traces]
    E --> F[Locate anomalous span / dependency]
    F --> G[Query logs via trace ID and span ID]
    G --> H[Check config, flags, clients, and traffic mix]
    H --> I[Contain or rollback if needed]
    I --> J[Re-measure metrics and verify recovery]
```

## 2. Attaching Accurate Version and Release Metadata

### 2.1. Essential Attributes

Every telemetry record needs enough metadata to distinguish service, version, and instance. With OpenTelemetry, common resource attributes include:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `service.name` | Logical service name | `orders-api` |
| `service.version` | Application version | `2.8.1` or release version |
| `service.instance.id` | Instance identifier | Pod UID or instance ID |
| `deployment.environment.name` | Deployment environment | `production`, `staging` |
| `k8s.namespace.name` | Kubernetes namespace | `production` |
| `k8s.pod.name` | Pod name | `orders-api-7d9...-abcde` |
| `k8s.deployment.name` | Kubernetes Deployment | `orders-api` |
| `container.image.name` | Image repository/name | `registry.example.com/orders-api` |
| `container.image.tag` | Image tag if present | `2.8.1` |

OpenTelemetry semantic conventions can evolve across SDK/spec versions; check your active schema. Beyond standard attributes, organizations can add `deployment.id`, `release.id`, `git.commit.sha`, `rollout.revision`, or `feature.flag.key` as custom attributes. Keep naming consistent across logs, traces, metrics, and deployment events.

### 2.2. Distinguishing Application Version, Image Tag, and Rollout Revision

These three values are not interchangeable:

- **Application version** describes the released code/build.
- **Image digest** uniquely identifies the exact container artifact running; tags can be overwritten if the registry allows mutable tags.
- **Rollout revision** is the workload controller revision, such as Kubernetes Deployment revision.

An image can be redeployed repeatedly under the same tag with different configs. A Deployment revision can change due to env/config/probe edits even when application version is unchanged. For accurate investigation, record application version, image digest, and release/deployment ID where available.

### 2.3. Do Not Attach Version Only to Logs

Version should be resource-level metadata attached by the exporter/collector across all logs, spans, and metrics. Adding `version` only to select log messages prevents consistent filtering across traces and metrics. When the collector enriches Kubernetes metadata, ensure accurate Pod UID/container identity mapping so old logs are not misattributed to a new Pod if Pod names are reused.

### 2.4. Example OpenTelemetry Resource Configuration

Example environment variables for SDK/auto-instrumentation:

```yaml
env:
  - name: OTEL_SERVICE_NAME
    value: "orders-api"
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "service.version=2.8.1,deployment.environment.name=production,service.namespace=commerce"
```

This example assumes the SDK supports the corresponding OpenTelemetry environment variables. Inject version and release ID from the build/deployment pipeline rather than hardcoding in manifests to avoid drift between running artifacts and telemetry. Never place secrets, tokens, or personal data in resource attributes.

### 2.5. Attaching Deployment Events to the Timeline

Record milestones:

- Rollout start and new version/image digest.
- Canary percentage or traffic weight changes.
- Feature flag toggles.
- Migration start/completion.
- Rollback or failback.
- Config, HPA, or routing policy updates.

When dashboards display deployment annotations, investigators can line up when error rates rose against when the new version began receiving traffic. Temporal correlation is a clue, not proof of causation; continue checking traffic mix and dependencies.

## 3. Structured Logging and Trace Correlation

### 3.1. Structured Logs

Instead of free-form text:

```text
Failed to reserve inventory for order
```

Emit JSON with stable fields:

```json
{
  "timestamp": "2026-11-30T10:15:22.451Z",
  "severity": "ERROR",
  "service.name": "orders-api",
  "service.version": "2.8.1",
  "deployment.environment.name": "production",
  "event.name": "inventory.reserve.failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "route": "/v1/orders",
  "error.type": "DependencyTimeout",
  "dependency.name": "inventory-service",
  "duration_ms": 1200,
  "release.id": "rel-2026-11-30-04"
}
```

This is an illustrative schema. Field names must align with your logging platform and OpenTelemetry collector. Never log raw request bodies, authorization headers, cookies, payment data, or PII merely for debugging convenience. Prefer error codes, data types, sizes, validation states, and protected IDs.

### 3.2. Trace ID and Span ID

- `trace_id` identifies a distributed trace.
- `span_id` identifies a span within that trace.
- `parent_span_id` or parent-child links connect spans within the same trace.

Logs emitted during a request should carry the active `trace_id` and `span_id`. Jumping from a log to a trace reveals the full call tree; jumping from a trace to logs exposes detailed exceptions or business events.

### 3.3. Context Propagation

W3C Trace Context typically propagates trace context via the `traceparent` header; `tracestate` can carry vendor-specific details. OpenTelemetry SDKs/instrumentation normally handle propagation when configured properly. For message queues, context must be injected into message metadata/headers and extracted by consumers.

Example path:

```text
Client
  -> API Gateway
      -> orders-api (trace 4bf9...)
          -> inventory-service
          -> payment-service
          -> publish OrderCreated message
              -> order-worker (consumer span)
```

If context drops at the gateway or queue, traces fragment into disconnected traces. Verify both HTTP propagation and messaging instrumentation. Never generate a fresh trace ID at a service when valid upstream context already exists.

### 3.4. Baggage Is Not an Arbitrary Data Store

Baggage can propagate metadata across services, but should never carry emails, raw user IDs, tokens, payment data, or large payloads. Baggage can be forwarded to many dependencies and logging systems. Propagate only low-sensitivity, compact attributes under an allowlist and strict propagation controls.

### 3.5. Clock Synchronization

Traces rely on timestamps across separate processes. Clock skew can make child spans appear to start before parent spans or distort durations. Synchronize clocks across nodes/container hosts using infrastructure time sync; rely on span relationships and SDK-measured durations where possible. Do not infer causality solely from log timestamps when host clocks are unreliable.

## 4. Instrumentation with OpenTelemetry

### 4.1. Instrument Critical Boundaries

At a minimum, create spans for:

- HTTP server requests and client calls.
- Database queries/transactions at an appropriate operation level.
- Cache gets/sets and hits/misses where useful.
- Queue publish, receive, process, and ack.
- External API calls.
- Long-running business steps or steps that can fail independently.

Avoid creating spans for every small function or loop iteration. Over-instrumentation bloats traces, drives up export costs, and buries important spans. Start with service boundaries, dependencies, and meaningful business operations.

### 4.2. Useful Span Attributes

Attributes allow filtering traces by:

- `service.version`, `deployment.environment.name`.
- HTTP method, route template, status code.
- Database system/operation, omitting raw queries with sensitive data.
- Messaging system, destination/topic, and operation.
- Error type, retry count, feature variant, or release ID as needed.
- Region, availability zone, or cluster within cardinality limits.

Do not attach order ID, email, user ID, session ID, or trace ID as high-cardinality metric labels. Per-request identifiers belong in controlled logs/traces.

### 4.3. Recording Exceptions Properly

When an operation fails:

- Mark span status as error per instrumentation semantics.
- Record exception type and sanitized message.
- Record error code and involved dependency.
- Record retries/timeouts if central to the behavior.
- Preserve trace context to link upstream and downstream.

Do not catch and swallow exceptions only to return a healthy span status. Conversely, do not mark every HTTP 4xx as a system error; some 4xx responses are normal business outcomes. Classify per service contracts and instrumentation policy.

### 4.4. Manual Span Example

Illustrative Python pseudocode:

```python
from opentelemetry import trace

tracer = trace.get_tracer("orders-api")

def reserve_inventory(order):
    with tracer.start_as_current_span("inventory.reserve") as span:
        span.set_attribute("order.item_count", len(order.items))
        try:
            result = inventory_client.reserve(order.items)
            span.set_attribute("inventory.result", "success")
            return result
        except TimeoutError as exc:
            span.set_attribute("error.type", "DependencyTimeout")
            span.record_exception(exc)
            span.set_status(trace.Status(trace.StatusCode.ERROR))
            raise
```

This is illustrative; imports/APIs vary across OpenTelemetry Python versions. Do not put order IDs, customer data, or payloads into span attributes without clear necessity and protective policies. Prefer auto-instrumentation for common HTTP/database layers; use manual spans for business steps invisible to auto-instrumentation.

## 5. Analyzing Errors Exclusive to a New Version

### 5.1. Start from a Measurable Signal

Common signals:

- Higher error rate on the new version compared to Stable.
- p95/p99 latency spike after rollout.
- An exception type appearing solely in the new image.
- Rising queue redeliveries/dead-letters on the new worker version.
- Elevated failure rates on a specific route or tenant.
- More timeouts/retries on dependency calls from the new version.
- Concurrent restarts or readiness failures on new Pods.

Pick a clear symptom, time window, and scope. Avoid searching vaguely across all production logs, which yields noisy, overly broad results.

### 5.2. Verify Which Version Actually Handled the Request

Do not filter solely by expected Deployment name or image tag. Inspect request/span telemetry directly and cross-check Pod UID, image digest, and rollout revision. Potential issues include:

- Old Pods still receiving traffic due to stale endpoints.
- New Pods running old images because tags were reused.
- Some Pods receiving different configs/feature flags.
- Workers consuming messages emitted by a different producer version.
- Sidecars/gateways running versions independent of the application container.

Telemetry versions must be injected from build/artifact metadata or trusted runtime environments. Cross-reference cluster state to avoid blaming the wrong release.

### 5.3. Compare Stable and Candidate Under Equivalent Conditions

Whenever possible, compare identical:

- Route and HTTP method.
- Client version and request type.
- Region/zone and time window.
- Authorized tenant tier or cohort.
- Payload size, item count, and dependency mix.
- Feature flag state and experiment variant.

If v2 handles heavier requests than v1, raw error rates can be higher even without a code regression. Use segmentation and traces to inspect traffic mix. For Canary, log both backend version and feature variant since they are independent dimensions.

### 5.4. Pinpoint When the Regression Began

Overlay deployment events on error rate, latency, restart, and dependency health timelines. Compare:

1. Pre-rollout: Stable baseline.
2. After new Pods are Ready but before receiving traffic.
3. After opening traffic/Canary.
4. After each weight increase or feature flag toggle.
5. After rollback or traffic reduction.

If errors start before the new version receives traffic, check concurrent config, migration, or dependency changes. If errors appear only when a feature flag turns on, suspect the feature code path rather than the binary version alone.

## 6. Step-by-Step Trace Analysis

### 6.1. Reading a Trace Waterfall

Traces typically display spans along a timeline. When investigating:

1. Locate the root span of the failing or slow request.
2. Inspect status, duration, and attributes of each child span.
3. Identify the first span showing an error or abnormal duration.
4. Check the parent span for caller context and child spans for dependencies.
5. Compare against a successful Stable trace for the same route/payload class.
6. Follow trace ID into logs to inspect exceptions, retries, and business events.

The longest span is not always the root cause. For example, an HTTP span to inventory takes 2 seconds because inventory-service is blocked on its database; inspect downstream traces or inventory logs to find the actual slow step.

### 6.2. Parent-Child Relationships and Overlapping Time

Child spans may execute in parallel. Do not sum child span durations to calculate total request latency when they overlap. Inspect the critical path: the chain of dependent spans governing completion time. A short span that fails early can fail the entire request; a long background span off the critical path may not delay the response.

### 6.3. Distinguishing Root Failures from Propagated Failures

Trace example:

```text
POST /orders                         1,450 ms  ERROR
  orders-api.validate                 12 ms    OK
  orders-api.reserve-inventory      1,210 ms  ERROR
    inventory-service POST /reserve 1,180 ms  ERROR
      inventory-db SELECT            1,160 ms  ERROR
  orders-api.publish-event            15 ms    SKIPPED
```

Here, the failure seen in `orders-api` may stem from a database query in `inventory-service`. Inspect database error codes, lock waits, query plans, and `inventory-service` version. Do not simply raise caller timeouts if the root cause is a downstream query regression.

### 6.4. Retries Can Hide or Amplify Failures

A trace may show a request succeeding after three retries. Looking only at the final HTTP status makes error rates look normal while latency and downstream load surge. Record retry counts, attempt spans, and per-attempt outcomes. If the new version retries more frequently, inspect timeouts, retry policies, idempotency, and underlying failures.

### 6.5. Async Boundaries and Queues

Queue-based traces often end at the producer and resume at the consumer. To bridge the two:

- Inject trace context into message headers/metadata.
- Extract context when consumers receive messages.
- Log message/task IDs without making them metric labels.
- Record producer version and consumer version separately.
- Monitor queue age, retries, dead-letters, and processing duration.

A message produced by producer v2 may be consumed by worker v1. When failures appear only in the new worker, identify which version produced the payload; when schema mismatches arise, inspect both sides.

## 7. Querying Logs, Traces, and Metrics

### 7.1. Finding Error Logs for the New Version

The query below is pseudocode; actual syntax depends on Loki, Elasticsearch, OpenSearch, Splunk, Datadog, or other log backends:

```text
service.name = "orders-api"
AND service.version = "2.8.1"
AND severity >= ERROR
AND timestamp BETWEEN rollout_start AND now()
```

Group results by `error.type`, `event.name`, `route`, `dependency.name`, and `release.id`. Inspect representative log entries rather than just counting messages. Also check warning/retry logs immediately preceding final errors.

### 7.2. Finding Logs by Trace ID

```text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
ORDER BY timestamp ASC
```

Match span IDs to identify logs belonging to the failing span. If logs lack trace IDs, check logging instrumentation or context propagation in that service.

### 7.3. Comparing Error Rate by Version

Illustrative PromQL using HTTP server request metrics with `service_version` and `http_route` labels:

```promql
sum by (service_version) (
  rate(http_server_requests_total{service_name="orders-api",status=~"5.."}[5m])
)
/
sum by (service_version) (
  rate(http_server_requests_total{service_name="orders-api"}[5m])
)
```

Actual metric/label names depend on instrumentation and exporters. OpenTelemetry Prometheus exporters may transform metric names. Never copy queries without verifying your metric schema.

### 7.4. Comparing Latency Percentiles

With a Prometheus histogram exposing `http_server_duration_seconds_bucket`, compute p95 by version:

```promql
histogram_quantile(
  0.95,
  sum by (le, service_version) (
    rate(http_server_duration_seconds_bucket{service_name="orders-api"}[5m])
  )
)
```

Ensure histograms have sufficient buckets and version breakdown. p95/p99 from tiny sample counts fluctuate widely; display request counts alongside percentiles to avoid misreading.

### 7.5. Avoiding Cardinality Explosion

Version, service, environment, route template, and region are useful segmentation dimensions. Near-unique per-request values like trace ID, user ID, order ID, raw URLs containing dynamic IDs, or exception messages must not be metric labels. High cardinality inflates memory, storage, and query costs and can destabilize metrics pipelines.

For routes, use templates like `/orders/{order_id}` instead of actual URLs `/orders/123456`. For tenants, use bounded approved tiers/segments rather than arbitrary tenant IDs as labels.

## 8. Sampling and Retaining Failure Evidence

### 8.1. Head Sampling

Head sampling decides whether to trace at the start of a request before the outcome is known. It saves resources and distributes evenly, yet can miss rare error traces at low sampling rates.

### 8.2. Tail Sampling

Tail sampling decides after observing a trace or partial trace, allowing prioritization of:

- Traces with error span statuses.
- Traces exceeding latency thresholds.
- Traces carrying new version attributes or critical routes.
- Traces containing retry/timeout events under investigation.

Tail sampling requires buffering and centralized processing; if collectors lack resources or spans arrive past wait windows, traces can still drop. Plan collector memory, latency, routing, and failure modes.

### 8.3. Version-Specific Sampling During Releases

During high-risk rollouts, you can temporarily raise sampling for the candidate version or new routes while Stable keeps normal rates. Document sampling policies and change timestamps so retained trace counts are not mistaken for true request proportions.

Never use saved trace counts as error rate denominators when sampling differs across versions. Compute error rates from unsampled metrics/request counters; use traces for detailed root-cause analysis.

### 8.4. Data Protection and Cost

Traces/logs can contain URLs, query parameters, exception messages, or sensitive attributes. Enforce redaction, attribute allowlists, access controls, retention, and encryption. Raise sampling only within scoped limits and time windows; never turn on full production payload capture for debugging without proper data controls.

## 9. Correlating Telemetry with Kubernetes Rollouts

### 9.1. Verifying Running Pods and Images

Reference commands:

```bash
kubectl -n production get pods -l app=orders-api \
  -o custom-columns=NAME:.metadata.name,READY:.status.containerStatuses[0].ready,IMAGE:.spec.containers[0].image

kubectl -n production rollout history deployment/orders-api
kubectl -n production rollout status deployment/orders-api
kubectl -n production get rs -l app=orders-api
```

These commands inspect Pods, images, ReplicaSets, and revisions. To verify the exact artifact, check the image digest in `status.containerStatuses[].imageID`; image tags alone are insufficient if registries allow overwriting tags.

### 9.2. Matching Logs with Pod Lifecycle

Check:

- Pod creation and deletion timestamps.
- Container restart counts and last termination reasons.
- Readiness/liveness/startup probe events.
- Image ID, node, namespace, and labels.
- ConfigMap/Secret revisions or checksums injected into Pod metadata if permitted by policy.
- Deployment revisions and rollout events.

Never write secret values into annotations or logs. To identify configs, use versions/checksums without sensitive contents.

### 9.3. Correlating by Rollout Stage

For Canary, record traffic weights and serving versions. For Blue-Green, record `blue`/`green` slots alongside backend versions. For Rolling Update, track request shares hitting each ReplicaSet. For Recreate, mark the gap with zero Ready Pods and when the new version begins receiving traffic.

Deployment events should carry release ID and UTC timestamps. In multi-cluster/multi-region systems, include cluster/region to distinguish a regional candidate from Stable elsewhere.

## 10. Analysis by Deployment Strategy

### 10.1. Rolling Update

During Rolling Update, old and new Pods receive traffic concurrently. Analyze:

- Error rate/latency by `service.version` or image digest.
- Request counts and traffic shares per version.
- Failures appearing only when requests cross between versions or shared schemas change.
- Abnormal readiness failures or restarts on new Pods.
- Downstream errors from unsupported payloads/enums sent by v2.

Never collapse all Pods into one average metric; failures on 1 of 10 new Pods can be masked by 9 old Pods.

### 10.2. Blue-Green

Blue and Green can run in parallel. Tag telemetry with slot and version to compare before and after cutover. Verify Green under live traffic, not just synthetic health checks. If rolling back to Blue, confirm Blue remains compatible with data, events, and configs written by Green.

### 10.3. Canary

Canary requires tracking actual traffic share alongside error rates and latency. A configured 5% weight does not guarantee 5% of actual requests when routing uses connections, session affinity, or cohorts. Slice by route, tenant tier, region, and client version to catch localized regressions.

If Canary receives low request volume, trace samples may be sparse. Pair unsampled metrics and structured logs with temporarily elevated candidate sampling.

### 10.4. Recreate

Recreate introduces a pause when old Pods terminate before new Pods become Ready. Compare telemetry before/after using deployment events, and check startup duration, health probes, migrations, and traffic resumption timing. If errors begin immediately at startup, inspect configs/secrets/schemas before blaming request logic.

## 11. Separating New-Code Regressions from Other Factors

### 11.1. Shifting Traffic Mix

Candidate may receive heavier requests due to routing, tenant selection, or time of day. Comparing raw error rates can mislead. Segment by route, payload size bucket, client version, region, and tenant tier; compare within matching request groups where possible.

### 11.2. Shared Dependency Degradation

If Stable and Candidate fail simultaneously and traces point to the same dependency timeouts, the dependency may be at fault. However, Candidate could be generating heavier queries that overload the dependency only under new-version traffic. Compare call counts, query durations, payloads, and concurrency per version.

### 11.3. Differing Configs or Feature Flags

Releases frequently bundle config/flag changes. Attach flag keys, variants, and config revisions to telemetry as permitted. If the new version fails only when a flag is ON, inspect the feature path, targeting rules, and config values. Do not blame the new binary automatically when multiple changes ship together.

### 11.4. Database Migrations and Schemas

Traces may reveal slow new queries or unknown column/constraint errors. Correlate migration ID, schema revision, query latency, and application version. A migration applied before all old Pods drain can cause failures on only one version or specific requests.

### 11.5. Client Version and Compatibility

New servers may receive payloads from older clients or return new enums/fields to older clients. Record `client.version` or validated client platform/version; do not trust self-reported client headers for security decisions. Analyze parse errors, validation errors, and response handling by client version.

## 12. Post-Release Incident Investigation Workflow

### 12.1. Step-by-Step Workflow

1. **Scope the alert:** service, route, region, timestamp, and error type.
2. **Verify release:** version, image digest, rollout revision, config/flags, and traffic share.
3. **Compare Stable/Candidate:** error rate, latency, request count, and saturation.
4. **Select representative traces:** failing traces, slow traces, and comparable successful traces.
5. **Find anomalous spans:** first span with abnormal error/latency and involved dependencies.
6. **Correlate logs:** query trace ID/span ID, error codes, retries, and business events.
7. **Check confounders:** traffic mix, client version, config, migrations, dependencies, and region.
8. **Formulate hypothesis:** list supporting evidence and falsifying evidence.
9. **Containment:** reduce Canary, disable feature flag, pause rollout, or rollback based on impact.
10. **Verify:** watch post-action metrics/traces and confirm error reduction.
11. **Document:** record timeline, release ID, trace/log links, decision, and action items.

### 12.2. Choosing Representative Traces

Do not inspect only the single slowest trace. Select at least:

- A typical failing trace from Candidate.
- A successful Candidate trace with matching route/conditions.
- A comparable successful Stable trace.
- If present, a failing Stable trace to inspect baseline dependency or background errors.

Compare span trees, attributes, events, and call counts. Extra spans, different queries, or additional retries in Candidate provide key clues.

### 12.3. Writing a Testable Hypothesis

Example:

> Since release `2.8.1` reached 10% traffic, `POST /orders` on Candidate shows rising timeouts. Failing traces show `inventory.reserve` taking 1.2s with downstream DB query lock waits. Stable on the same route lacks this query. Hypothesis: the new code path issues per-item inventory queries, increasing query count and lock contention.

Verify with query counts, DB spans, log query fingerprints, and successful traces. If query counts did not rise or Stable hits identical lock waits simultaneously, revise the hypothesis.

## 13. Real-World Example: Failure Exclusive to v2

### 13.1. Initial Symptoms

After Canary `orders-api:2.8.1` scales from 5% to 15%, alerts report `POST /orders` p95 jumping from 280 ms to 900 ms and Candidate error rate hitting 3%. Stable stays below 0.3%.

### 13.2. Querying Metrics

Operations filters by `service.version`, route, and region. Request counts confirm Candidate has enough traffic for comparison; failures concentrate in one region and among tenants with multi-item carts.

### 13.3. Inspecting Traces

Candidate traces show `inventory.reserve` called once per item; Stable calls a bulk endpoint once. Child span latency scales linearly with item count. Several traces terminate with timeouts from `inventory-service`.

### 13.4. Correlating Logs

Logs by trace ID reveal v2 runs the new code path when `inventory.batch_mode=false`. A config revision shipped alongside the release, and some Candidate Pods received different configs due to an unsynchronized ConfigMap rollout.

### 13.5. Containment and Verification

The release team cuts Canary back to 0%, keeps Stable intact, and investigates config/code. After restoring bulk calls and verifying uniform config checksums, Canary resumes at low weight. Metrics and traces confirm queries/request and p95 return near baseline.

Lesson: version is essential for slicing, yet insufficient alone; tag config revisions, feature flags, and traffic mix to separate code bugs from accompanying config changes.

## 14. Reference Tools and Queries

### 14.1. Log Query

For SQL-like log backends, conceptual query:

```sql
SELECT
  service_version,
  route,
  error_type,
  COUNT(*) AS error_count
FROM application_logs
WHERE service_name = 'orders-api'
  AND severity = 'ERROR'
  AND timestamp >= :rollout_start
GROUP BY service_version, route, error_type
ORDER BY error_count DESC;
```

Table/column names and timestamp syntax depend on the log platform. If logs are sampled or error-only, never use `COUNT(*)` as an error rate; pull request denominators from metrics or full access logs.

### 14.2. Trace Query

In a trace backend, filter:

```text
service.name = "orders-api"
AND service.version = "2.8.1"
AND span.status = ERROR
AND http.route = "/v1/orders"
```

Then group by span name, error type, dependency, and region. Filter slow traces separately, e.g., duration exceeding the SLO threshold. Attribute syntax varies by backend.

### 14.3. Kubernetes Rollout Cross-Checks

```bash
kubectl -n production get deployment orders-api -o wide
kubectl -n production get rs -l app=orders-api
kubectl -n production get pods -l app=orders-api -o wide
kubectl -n production describe deployment orders-api
kubectl -n production rollout history deployment/orders-api
```

Cross-check Pod labels, ReplicaSet owners, images, and events against `service.instance.id` in telemetry. If a Pod hosts multiple containers, verify whether logs/traces come from the application container or a sidecar.

## 15. Common Pitfalls in Telemetry Analysis

### 15.1. Missing or Wrong Version Labels

If every Pod emits `service.version=latest`, releases cannot be distinguished. Inject immutable versions from build metadata and verify on live Pods. If downstream services lack versions, do not attribute the trace to candidate solely from the root span; mark unverified boundaries clearly.

### 15.2. Logs Missing Trace IDs

Causes include loggers not reading active span context, context dropping across async tasks or message queues, or logs emitted prior to trace initialization. Integrate logging with OpenTelemetry context and test propagation across thread/process boundaries.

### 15.3. Sampling Skews Comparisons

If Stable samples 1% while Candidate retains 100% of error traces, saved error trace counts cannot be compared directly. Use unsampled metrics for rates; document per-version sampling policies; apply uniform sampling logic or well-defined tail sampling criteria where needed.

### 15.4. Excessive Cardinality

Putting `trace_id`, `user_id`, `order_id`, or URLs with IDs into metric labels can generate millions of series. Keep these IDs in traces/logs; metrics should use bounded dimensions like service version, route template, region, and error class.

### 15.5. Log Timestamps and Trace Timelines Disagree

Clock skew, buffering, or log shipper delays can make log storage order differ from actual event order. Rely on trace span relationships, event timestamps, and separate ingest timestamps if available; never depend solely on log search display order.

### 15.6. Logging Excessive Sensitive Data

Raw requests/responses, authorization headers, cookies, tokens, and PII can leak via exceptions or span attributes. Enforce allowlists, SDK/collector redaction, and role-based access controls. Never crank up production payload logging for debugging without protective safeguards.

## 16. Runbook for Investigating New-Version-Only Errors

| Step | Action | Output to retain |
| --- | --- | --- |
| 1. Alert triage | Identify service, route, region, time, and impacted SLO | Incident ID and scope |
| 2. Release mapping | Verify app version, image digest, rollout revision, config/flags | Release ID and artifact identity |
| 3. Version comparison | Compare request volume, error rate, latency, saturation by version | Dashboard/query snapshots |
| 4. Trace selection | Pick failing, slow, and control traces | Trace IDs and notable spans |
| 5. Log correlation | Query logs by trace/span ID and error code | Log links and event timeline |
| 6. Dependency check | Check downstream, DB, queues, cache, and region | Dependency metrics and child spans |
| 7. Confounder review | Check traffic mix, clients, config, migrations, feature flags | Ruled-out / open factors |
| 8. Containment | Cut traffic, pause rollout, toggle flag, or rollback per policy | Before/after states and actor |
| 9. Verify | Watch post-action metrics, inspect fresh requests | Evidence errors dropped and SLO recovered |
| 10. Learn | Document root cause, instrumentation gaps, and action items | Post-incident record |

### 16.1. When to Rollback

Rollback or reduce candidate traffic when evidence shows a severe regression, breached guardrails, or uncontainable impact. Do not wait until every root-cause detail is solved before containing. However, before rolling back code, verify whether migrations and data remain backward-compatible with the old version; if not, you may need to toggle a feature flag, forward-fix, or cap traffic while resolving.

### 16.2. Post-Rollback Verification

- Candidate receives no traffic outside the decided boundary.
- Error rate/latency by version return to acceptable levels.
- Stable remains healthy and unaffected by new data/configs.
- Queue backlogs, retries, and dead-letters stop climbing.
- No in-flight tasks/transactions are left orphaned.
- Deployment events and audit logs record actor, timestamp, and revision.

## 17. Observability Checklist for Every Release

### Pre-Release

- [ ] Every service emits `service.name`, `service.version`, and environment.
- [ ] Image digest, release/deployment ID, and rollout revision are available for correlation.
- [ ] Logs are structured and include trace ID/span ID within request contexts.
- [ ] HTTP, database, cache, queue, and external calls are instrumented at key boundaries.
- [ ] Context propagation works across gateways, services, and message queues.
- [ ] Dashboards compare versions, routes, regions, and traffic shares.
- [ ] Metric denominators do not depend on trace sampling.
- [ ] Redaction, access control, retention, and cardinality policies are in place.

### During Rollout

- [ ] Record deployment events, traffic weights, flag/config changes, and migration timelines.
- [ ] Track error rate, p95/p99, request count, and saturation by version.
- [ ] Retain representative traces/logs for candidate errors and slow requests.
- [ ] Compare identical routes/clients/regions/traffic classes where possible.
- [ ] Inspect downstream spans, retries, timeouts, and queue lag.
- [ ] Halt traffic increases if telemetry goes stale or version mapping is untrustworthy.

### Post-Release or Rollback

- [ ] Confirm errors drop per target version/route.
- [ ] Inspect incomplete tasks, messages, and side effects.
- [ ] Archive trace/log links, queries, release ID, and timeline.
- [ ] Document root cause, confounders, and instrumentation gaps.
- [ ] Assign owned action items to prevent recurrence.

## 18. Practice Exercises

### Exercise 1 — Finding the Faulty Version

After rollout, total error rate of `orders-api` rises from 0.4% to 0.8%. Version-split dashboards show v1 at 0.3% and v2 at 4%, with v2 receiving only 10% of traffic. Explain why aggregate metrics hid the regression and list follow-up checks.

**Hint:** break down separately by version, request count, route, region, and client version; verify image digest/rollout revision; open failing and control traces; never use sampled trace counts as denominators.

### Exercise 2 — Reading a Trace Waterfall

A `POST /orders` trace has a 1,500 ms root span. `orders-api` calls `inventory-service` for 1,250 ms; `inventory-service` queries the database for 1,200 ms and times out. Identify which span to investigate first and additional data to gather.

**Hint:** inspect the database span and logs by trace ID; check query fingerprint, lock wait, connection pool, DB version, and Stable traces on the same route. A long inventory span is a symptom, not necessarily the root cause.

### Exercise 3 — Separating Code from Config

Only half of Candidate Pods fail. All share `service.version=2.8.1`, yet errors cluster on Pods with `config.revision=17`; remaining Pods run revision 16. Formulate a hypothesis and verification plan.

**Hint:** diff approved configs, flag states, trace attributes, and request paths. Check ConfigMap/secret revision rollouts; do not blame the new binary when config deployment is uneven.

### Exercise 4 — Sampling Distorts Comparisons

Stable retains 1% random traces; Candidate retains 100% of error traces and 5% of successful traces. Can you compare saved error trace counts across both versions to compute error rates?

**Hint:** no. Sampling rates differ and depend on outcome. Use unsampled request/error metrics for denominators; document sampling policies and use traces for root-cause analysis.

### Exercise 5 — Containment Decision

A 5% Canary sees payment timeout errors spike 10x; traces show candidate retrying three times to the payment provider while Stable calls once. Root cause is not yet fully known. Propose immediate actions and follow-up checks.

**Hint:** halt expansion or drop Canary to 0 per safety policy, safeguard idempotency, and reconcile payment attempts; save traces/logs, compare retry policies/configs and dependency health. After fixing, test and reopen at low weight while monitoring errors/latency by version.

## Key Takeaways

- Metrics detect trends; traces reveal execution paths and anomalous spans; logs provide events and context.
- Attach version, image digest, release ID, environment, and instance metadata consistently across telemetry.
- Use trace ID/span ID to link logs with traces; propagate context across HTTP and queues.
- Compare Stable/Candidate across matching routes, traffic classes, clients, regions, and feature/config states.
- The longest span is not necessarily the root cause; find the first anomalous span along the critical path.
- Compute error rates from unsampled request metrics; differing sampling renders raw saved trace counts incomparable.
- Avoid high cardinality and never log secrets, tokens, raw payloads, or PII into logs/traces.
- Correlate deployment events with metrics, traces, Pod/image digests, and config revisions.
- Contain before solving full root cause; rollbacks must verify migration, data, and side-effect compatibility.
- After rollback, verify recovery by version and archive evidence to improve instrumentation and release processes.
