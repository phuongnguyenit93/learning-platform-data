# Documenting Unmeasured Paths and Data Quality Limitations

## Learning Objectives

After this lesson, learners will be able to:

- Build inventories of business flows, services, dependencies, and signals that are measured or unmeasured.
- Distinguish telemetry that is generated, accepted by the Collector, exported, stored by the backend, and queryable.
- Document instrumentation gaps along with their impact on incident investigation and SLIs/SLOs.
- Evaluate telemetry quality across completeness, correctness, consistency, timeliness, validity, and uniqueness.
- Interpret the impact of head sampling, tail sampling, queue overflow, partial success, retries, and retention on observed data.
- Design data contracts for resource attributes, span attributes, metrics, and logs.
- Manage semantic convention, SDK/agent, and Collector changes by version.
- Organize reviews, compatibility testing, canaries, rollbacks, and evidence capture for every upgrade.
- Clearly articulate what can and cannot be concluded from existing data.

## 1. Why Document What Is Unmeasured?

An observability system is not just the dashboards currently visible. It also comprises uninstrumented flows, unexported signals, unreliable fields, and blind spots introduced by sampling or retention.

Describing only what dashboards show leads operators to mistakenly assume the system is fully observed. For example:

- Zero checkout errors on a dashboard could mean zero errors occurred, or that a code branch lacks spans or logs.
- A missing trace for a request could stem from head sampling dropping the trace, a full SDK queue, exporter errors, or the trace backend failing to store data.
- A drop in request rate metrics may reflect real traffic falling, or an instance failing to export metrics.
- Logs missing a trace ID may have been emitted outside request context or lost context across an async boundary.
- p99 latency may not represent total traffic if traces are selected by a biased sampling policy.

Documenting unmeasured areas helps operations teams understand evidence limits before drawing conclusions. It also guides engineering teams to prioritize instrumenting high-risk paths instead of adding more spans or dashboards blindly.

A useful document answers four questions:

1. Which flows are measured and with which signals?
2. Which flows are unmeasured or only partially measured?
3. What limits affect current data quality and where is the evidence?
4. Who owns remediation, what is the deadline, and what are the acceptance criteria?

## 2. Distinguishing Telemetry Lifecycle States

Never lump all states under a single label like "has observability". A record passes through many stages and can fail at any step.

~~~text
Application executes operation
          |
          v
Instrumentation creates telemetry
          |
          v
SDK records and processes
          |
          v
SDK exporter sends OTLP
          |
          v
Collector receiver accepts
          |
          v
Collector processors/connectors
          |
          v
Collector exporter sends onward
          |
          v
Backend ingests and stores
          |
          v
User can query
~~~

Each step must be evaluated separately:

| State | Meaning | Usable evidence |
|---|---|---|
| Instrumented | Code or agent generates signals | Instrumentation inspection, SDK tests, or fixtures |
| Recorded | SDK records spans, metric measurements, or log records | SDK diagnostics and source-side tests |
| Exported by SDK | SDK sent data to Collector/endpoint | Exporter success/failure metrics, Collector receiver counters |
| Accepted by Collector | Receiver accepted requests or records | Receiver accepted/refused metrics, OTLP responses |
| Processed | Data passed through processors/connectors | Test sinks, debug exporter in test environments |
| Exported by Collector | Exporter sent requests to backend | Exporter sent/failed metrics and backend receivers |
| Stored | Backend ingested and persisted data | Backend ingest status, query APIs, or read-after-write |
| Queryable | Operators can retrieve data per permissions and retention | Verification queries by service, time range, and ID |

An HTTP 200 from an OTLP receiver only proves the request-acceptance step. If the response reports partial success, a subset of records may have been rejected. Likewise, an exporter reporting send success does not guarantee data was stored and made queryable in the backend.

In coverage reports, state the highest verified stage and the evidence behind it. Never jump from "instrumented" to "observed end-to-end" based solely on a span appearing in code.

## 3. Building a Business Flow Inventory

An inventory is a structured list of flows requiring observability. Start from business behavior and service boundaries, not from existing dashboards.

For a Java/Spring Boot application, common flow groups to review include:

- HTTP server requests and client calls.
- Database queries and transaction boundaries.
- Messaging producers/consumers, queues, and scheduled jobs.
- Cache operations and external API calls.
- Background executors, `CompletableFuture`, and asynchronous callbacks.
- Batch jobs, startup/shutdown, and health operations.
- Authentication, authorization, and request-rejection branches.
- Error handling, retries, circuit breakers, and fallbacks.

Sample inventory:

| Flow | Service/entry point | Trace | Metric | Log correlation | Status |
|---|---|---|---|---|---|
| Create order | `POST /orders` | Server span and dependency spans | Request count, duration, error | Yes | Verified |
| Read order details | `GET /orders/{id}` | Server span; database span unverified | Request count | Some logs lack trace ID | Partial |
| Payment event consumer | `payment-events` consumer | Consumer span unverified | Consumer lag, processing duration | Event logs exist, context unverified | Unverified |
| Reconciliation job | `ReconciliationJob` | No root trace | Missing job duration and outcome | Separate log file | Unmeasured |
| Payment timeout fallback | `PaymentClient` fallback | Fallback span unclear | Missing fallback counter | Exception logs only | Unmeasured |

Use consistent status labels:

- **Verified:** backed by tests or end-to-end queries for required signals.
- **Partial:** instrumented, but missing branches, signals, or export/query stages.
- **Unverified:** insufficient evidence to confirm status.
- **Unmeasured:** lacks appropriate instrumentation or metrics/logs/traces.
- **Not applicable:** flow does not exist in the current architecture; document rationale.

Do not mark a flow "Verified" merely because a dashboard renders data. Verify the specific flow, instances, time window, and required signals.

## 4. Defining Coverage with an Explicit Denominator

Coverage is only meaningful when the target set is explicit. Saying "90% coverage" means little without knowing 90% of which routes, services, dependencies, or operations.

Route-based coverage example:

\[
Coverage_{route} =
\frac{\text{Number of routes with verified telemetry}}
{\text{Total routes in inventory}}
\times 100\%
\]

Service-based coverage example:

\[
Coverage_{service} =
\frac{\text{Number of services with minimal traces, metrics, and logs}}
{\text{Total services in scope}}
\times 100\%
\]

These two formulas measure different populations. A service may emit metrics without traces; avoid collapsing signals into a single percentage when separate per-signal coverage matters.

Example:

| Group | Total | Verified | Coverage |
|---|---:|---:|---:|
| Critical HTTP routes | 20 | 17 | 85% |
| Background jobs | 8 | 5 | 62.5% |
| Services with request metrics | 6 | 6 | 100% |
| Services with cross-dependency trace context | 6 | 4 | 66.7% |

These numbers illustrate calculation only. Real reports must state the inventory source, audit date, environment scope, dynamic route handling, and criteria for "verified".

Coverage does not measure quality. A route emitting a span with the wrong span name, wrong duration, or missing status still counts as instrumented unless quality checks are enforced alongside coverage. Pair coverage reports with a quality scorecard and exception list.

## 5. Dimensions of Telemetry Quality

Data quality goes beyond "data exists vs. does not exist". Telemetry can be complete yet semantically wrong, delayed, or duplicated.

| Quality dimension | Question | Example defect |
|---|---|---|
| Completeness | Are required records and fields present? | Missing server spans on one request branch |
| Correctness | Do values accurately reflect events and units? | Duration recorded in milliseconds while declared as seconds |
| Consistency | Do services share semantics and resource identity? | `service.name` differs between traces and metrics |
| Timeliness | Does data arrive within the required window? | Metrics delayed by queue backlog |
| Validity | Does data conform to schemas, types, and value domains? | Attribute type changes across releases |
| Uniqueness | Are records duplicated unexpectedly? | Exporter retries cause backend to store the same logical record twice |

Additional dimensions can be added as needed:

- **Availability:** are pipelines and backends ready for ingestion/queries?
- **Traceability:** can logs, spans, and requests be linked via valid context?
- **Freshness:** do timestamps and ingestion times meet expected lags?
- **Interpretability:** are names, units, descriptions, and attributes clear to others?
- **Privacy:** does data follow allowlists and data-protection policies?

You do not need a single composite score. Composite scores mask critical flaws—such as high completeness paired with low correctness. Report each dimension separately with impact assessments.

## 6. Measuring Completeness Without False Inferences

Assessing completeness requires an independent denominator or trusted reference source.

For example, to verify successful checkouts:

- A direct business counter recorded at transaction commit can serve as the reference source.
- Server spans on the endpoint show instrumented requests.
- The Span Metrics connector shows spans reaching that connector.
- Backend queries show persisted records.

These numbers do not necessarily match. They can diverge due to:

- One request producing multiple spans.
- Head sampling dropping traces before the Collector sees them.
- Tail sampling dropping traces inside the Collector.
- Filter processors dropping specific spans.
- Queue overflows or exporter failures losing data.
- Backends deduplicating or rejecting a subset of records.
- Metric aggregation and flush intervals differing from query boundaries.

When computing a completeness ratio, clearly define which events belong in the numerator and denominator. Never divide span count by HTTP request count when a single request generates multiple spans.

Example indicator:

\[
TraceExportCoverage =
\frac{\text{Requests with verified traces in backend}}
{\text{Total requests per business counter}}
\]

Adjust this indicator for sampling policy whenever traces are sampled. At a 10% sample rate, 10% coverage can match design rather than indicating a completeness bug. Report observed vs. expected rates and state the sampler/ratio explicitly.

## 7. Sampling Is an Evidence Limit

Sampling reduces stored or processed traces to control cost. Consequently, the absence of a trace for a request does not prove the request never happened.

Document:

- Sampler type: always-on, trace ID ratio, parent-based, remote, or tail sampling.
- Sampling ratio or selection conditions.
- Whether rules vary by service, route, tenant, or status.
- Whether sampling occurs in the SDK or Collector.
- Whether sampling decisions propagate via W3C trace context/`tracestate`.
- Whether trace metrics or exemplars are adjusted using sampling metadata.
- Effective date and version of the applied policy.

Head sampling decides early in the SDK; dropped traces generally never reach the Collector. Tail sampling decides after the Collector receives spans; metrics generated before vs. after a tail sampler represent different trace populations.

In quality reports, distinguish:

| Situation | Interpretation |
|---|---|
| Trace unsampled per policy | Not an export failure |
| Trace sampled, dropped by SDK queue | Data loss inside the SDK |
| Collector received trace, processor filtered it | Intentional drop if policy matches |
| Collector exporter exhausted retry budget | Export failure or dropped batch |
| Backend failed to store trace | Ingest, quota, retention, or backend failure |
| Trace expired past retention | No longer queryable despite prior storage |

Never use raw trace counts as exact request counts when traces are sampled. For business counts or request-rate SLIs, prefer direct metrics with clear semantics and monitored export paths.

## 8. Recording Queue Overflows, Retries, and Partial Success

Telemetry can be lost or delayed across multiple layers:

- Full SDK span/log processor queues.
- Metric reader/exporter timeouts.
- Collector receiver rejections.
- Memory limiter rejecting or throttling processing.
- Batch processor holding data until flush timeout.
- Full exporter queues.
- Retries exhausting max elapsed time.
- Backend quota errors or partial success responses.

In quality documentation, record at minimum:

| Field to record | Example |
|---|---|
| Pipeline/component | Collector gateway / OTLP exporter |
| Signal | Traces |
| Failure mode | Export timeout |
| Metric evidence | Failed exports rose, queue utilization hit threshold |
| Time window | 10:00–10:08 UTC |
| Scope | 2/5 replicas |
| User impact | Subset of traces missed backend during window |
| Recovery | Queue drained once backend recovered |
| Unknowns | Exact count of lost logical spans undetermined |

Retries can re-send a request the backend already ingested if the response was lost. Thus retries can create duplicates; never equate at-least-once delivery with exactly-once.

OTLP partial success can return an HTTP/gRPC success status alongside a count of rejected records. Checking status codes alone is insufficient; read partial success fields and monitor rejected counts.

## 9. Consistency Across Traces, Metrics, and Logs

A system may collect all three signals yet fail to correlate them.

Verify:

- Is `service.name` identical across traces, metrics, and logs?
- Are `service.namespace` and `deployment.environment.name` standardized?
- Do Resource attributes carry the same meaning across services?
- Are `trace_id`/`span_id` in logs valid and matching spans?
- Do HTTP routes use templates rather than dynamic URLs?
- Do status codes, error types, and outcomes share consistent semantics?
- Are duration and size units declared accurately?
- Does baggage propagate across async and trust boundaries per policy?

For example, a service emitting `service.name=checkout-api` in traces and `service.name=checkout` in metrics splits dashboards into two separate entities. Recording routes as `/orders/123` and `/orders/124` creates unnecessary cardinality and breaks comparisons.

Document mappings:

| Concept | Internal standard name | Example | Signal |
|---|---|---|---|
| Service identity | `service.name` | `checkout-api` | Resource |
| Environment | `deployment.environment.name` | `production` | Resource |
| HTTP route | `http.route` | `/orders/{orderId}` | Span/metric |
| Request outcome | `app.request.outcome` | `success`/`error` | Span/log/metric |
| Correlation | `trace_id`, `span_id` | W3C IDs | Log record |

Cross-check internal field names against active semantic conventions. Never invent aliases resembling standard conventions if they carry different semantics.

## 10. Timeliness and Clock Quality

Delayed telemetry makes dashboards and alerts lag behind reality. Common causes:

- Batch timeouts and export intervals.
- Queue backlogs in the SDK or Collector.
- Retries during backend unavailability.
- Network latency or gateway buffering.
- Backend ingest and indexing delays.
- Clock skew across hosts.

Distinguish:

- Event time: when the event occurred inside the application.
- Observed/record time: when the SDK or collector observed/recorded it.
- Ingest time: when the backend received the data.
- Query visibility time: when data becomes queryable.

A trace with accurate event timestamps can still appear late on dashboards due to ingest delay. If host clocks skew across services, cross-service span ordering and durations become misleading.

Document host time synchronization, backend timestamp handling, expected ingest latency, and how dashboards display late data. Never conclude a service is slow purely from cross-host timestamp differences without assessing clock skew.

## 11. Validity: Schemas, Data Types, and Units

A structurally valid telemetry record can still be semantically wrong. Verify:

- Attribute keys and value types.
- Metric instrument types and aggregation temporality.
- Units and descriptions.
- Span kinds, statuses, and parent relationships.
- Valid timestamps and durations.
- Resource attribute schema conformance.
- Cardinality and payload size limits.

For instance, a metric named `request.duration` might emit `1200`. If the unit is omitted or readers assume seconds instead of milliseconds, dashboards misinterpret the value even though export succeeded.

For metrics, explicitly document:

| Property | Question |
|---|---|
| Name | What quantity does the metric measure? |
| Type | Counter, UpDownCounter, Histogram, or Gauge? |
| Unit | Seconds, bytes, requests, or another standard unit? |
| Temporality | Delta or cumulative? |
| Monotonicity | Does the value only increase? |
| Attributes | Which dimensions are allowed? |
| Cardinality | Maximum expected series combinations? |

For spans, document span names, kinds, parent/child semantics, status mappings, and meaningful attributes. A validly named span is insufficient if it wraps the wrong unit of work or starts too late.

## 12. Uniqueness and Duplicate Records

Duplicates can occur due to:

- Exporter retries after ambiguous timeouts.
- Two instrumentation libraries both creating spans for one operation.
- A log appender configured twice.
- Job replays or consumer redeliveries.
- Pipeline fan-out sending identical data to multiple backends or the same sink twice.

Not every set of records sharing a trace ID is a duplicate. A valid trace holds many spans; a metric series holds many datapoints; logs may repeat identical messages for distinct events.

To evaluate uniqueness, define logical identity by signal:

- Span: trace ID + span ID.
- Log: application-assigned event ID if uniqueness matters; trace ID/span ID provide correlation, not log event identity.
- Metric: resource + scope + metric descriptor + datapoint attributes + timestamp/temporality semantics.

If the backend lacks deduplication, document that retries can introduce duplicates and avoid using raw record counts as business truth. For business jobs or events, rely on idempotency keys in the application and business data stores.

## 13. Cardinality and Dropped Data

High cardinality can trigger backend rejections, throttling, or rising storage/query costs. Common series-explosion culprits:

- `user_id`, `order_id`, `session_id`.
- `trace_id`, `span_id`.
- Full URLs with path parameters.
- Dynamic SQL queries or raw exception messages.
- Unbounded tenant IDs at high scale.

Document:

- Permitted dimensions per metric.
- Prohibited dimensions or required normalization.
- Expected cardinality budgets.
- Processor or backend limits that drop/aggregate data.
- Behavior when limits trip and corresponding alert metrics.

If a backend strips attributes or rejects series for cardinality, dashboards may keep running while losing analytical dimensions. Document which fields can be stripped and the impact on queries.

Never put per-request unique IDs into metric labels to compensate for missing traces. Use exemplars or trace context for sampled links, keeping metric dimensions bounded.

## 14. Data Contracts for Telemetry

A data contract specifies telemetry structure, meaning, and usage rules so multiple services and teams interpret metrics or spans consistently.

A contract should include:

| Field | Content |
|---|---|
| Owner | Responsible team |
| Signal | Traces, metrics, or logs |
| Name | Metric/span/event/attribute name |
| Description | Meaning and measurement scope |
| Type/unit | Data type, unit, temporality |
| Source | Generating instrumentation or component |
| Resource | Service/environment identity |
| Attributes | Allowlist, types, and expected cardinality |
| Privacy | Presence of sensitive data and handling rules |
| Stability | Experimental, development, stable, or internal status |
| Version | Contract/schema version |
| Consumers | Dashboards, alerts, SLOs, or downstream systems |
| Compatibility | Change and deprecation rules |

Example contract for a request duration metric:

~~~yaml
telemetry_contract:
  name: http.server.request.duration
  signal: metrics
  owner: platform-observability
  description: Duration of completed inbound HTTP server requests
  type: histogram
  unit: s
  source:
    instrumentation: opentelemetry-java-agent
    scope: http-server
  resource_attributes:
    required:
      - service.name
      - deployment.environment.name
  datapoint_attributes:
    allowed:
      - http.request.method
      - http.route
      - http.response.status_code
    prohibited:
      - user.id
      - request.id
      - trace_id
  cardinality:
    expected_dimensions: low
  privacy:
    contains_personal_data: false
  stability: stable
  consumers:
    - http-latency-dashboard
    - service-latency-slo
  version: 1
~~~

This is an internal contract example, not a mandatory OpenTelemetry standard schema. Metric names and attributes must be checked against semantic conventions for your active instrumentation version before adoption.

## 15. Documenting Instrumentation Gaps

A gap register turns vague observations into assignable, verifiable work items.

Example:

| ID | Gap | Impact | Evidence | Priority | Owner |
|---|---|---|---|---|---|
| OBS-01 | Consumer span lacks parent context | Cannot follow requests across messaging | Consumer logs lack trace ID | High | Messaging team |
| OBS-02 | Fallback path lacks metrics | Cannot measure fallback rate | Code path records no counter | High | Checkout team |
| OBS-03 | Reconciliation job emits logs only | Hard to measure duration and failure rate | Missing job spans/metrics | Medium | Finance platform |
| OBS-04 | Some logs miss `service.name` | Service-level queries incomplete | Log queries show missing resource | Medium | Runtime team |

Every gap entry needs:

- Description of the flow and reproduction steps.
- Signals present vs. signals missing.
- Impact on operators, SLIs/SLOs, or incident response.
- Observed evidence and audit time window.
- Owner, priority, target release, and status.
- Verifiable acceptance criteria.

Never write "add tracing" as an acceptance criterion. Write specifics such as "when the consumer processes event X, the consumer span must preserve the trace ID from message headers, carry the right `service.name`, and appear in the test backend within Y seconds".

## 16. Rating Confidence Levels for Every Conclusion

A quality report should distinguish verified facts, hypotheses, and unknowns.

Use labels such as:

- **Verified:** confirmed by tests or backend query evidence.
- **Observed:** seen over a window, without covering every case.
- **Inferred:** deduced indirectly from metrics or logs.
- **Unknown:** insufficient data to conclude.
- **Not instrumented:** lacks necessary instrumentation.

Example:

| Conclusion | Confidence | Rationale |
|---|---|---|
| API creates server spans for successful requests | Verified | Integration tests and backend queries |
| 100% of requests have traces | Unknown | 10% head sampling active, no per-request denominator |
| Consumer may lose context at async boundary | Inferred | Several logs lack trace ID, not yet fully reproduced |
| Reconciliation job lacks duration metric | Not instrumented | Inventory and metric catalog omit this instrument |

Never present inferences as verified facts. When evidence is missing, document what evidence is needed to resolve the unknown.

## 17. SLIs/SLOs Must State Telemetry Limitations

SLIs can be computed from metrics, traces, or logs. If the underlying source is incomplete or biased, SLIs may misrepresent user experience.

Examples:

- Availability computed from request counters must clarify which requests are counted vs. excluded.
- Latency percentiles from sampled traces may misrepresent all traffic, particularly if sampling favors errors or slow requests.
- Error rates from logs depend on every error branch logging consistently without dropped log exports.
- Queue lag metrics may omit an uninstrumented consumer that fails to export metrics.

In SLI documentation, record:

1. Event or population measured.
2. Telemetry source and instrumentation point.
3. Sampling policy.
4. Known gaps and data loss behavior.
5. Aggregation window and query semantics.
6. Backend retention and ingest delay.
7. Reconciliation against the business source of truth.

Do not use percentiles from sampled traces as formal SLOs without proving representativeness or applying statistical correction. For request-rate/error-rate SLOs, direct metrics at business boundaries or gateways are usually better references.

## 18. Managing Semantic Conventions and Schema Evolution

Semantic conventions standardize names and meanings of resource attributes, span attributes, metric names, and event fields. When conventions change, telemetry may keep exporting while dashboards, queries, and alert rules read wrong values or miss legacy fields.

Each instrumentation upgrade should record:

- OpenTelemetry Java agent/SDK version.
- Instrumentation library versions.
- Semantic conventions version applied by instrumentation.
- Added, renamed, or deprecated attributes/metrics/spans.
- Fields changing type, unit, or meaning.
- Schema URL/resource schema if emitted.
- Impact on dashboards, alerts, SLIs, and downstream consumers.

Renaming a field is rarely cosmetic. For example, replacing an old attribute with a new one causes queries reading only the old key to return incomplete data.

### 18.1. Compatible Change Process

1. Identify current contracts and consumers.
2. Read migration notes for the agent/SDK/convention version.
3. List breaking changes, deprecated fields, and new defaults.
4. Update fixture/golden tests for both old and new data.
5. Run a canary with the new version.
6. Compare volume, attributes, units, cardinality, and query outputs.
7. Migrate dashboards/alerts on schedule.
8. Remove compatibility mappings after the agreed deprecation window.

If dual-writing old and new keys during transition, evaluate cardinality, cost, and semantic drift between the two fields. Never retain aliases indefinitely.

## 19. Governance for Upgrading Java Agent, SDK, and Collector

An upgrade can alter multiple layers:

| Component | Potential changes | What to check |
|---|---|---|
| Java agent | Instrumentation, defaults, supported libraries | Span names, attributes, context propagation, overhead |
| Java SDK | Samplers, processors, exporters, metric readers | Queues, timeouts, shutdown flush, exemplars |
| Instrumentation libraries | API hooks and semantic conventions | Duplicate spans, missing spans, schema changes |
| Collector | Component schemas, defaults, stability | Config validation, processors, queues, retries |
| Backend/exporter | Ingest limits, mappings, retention | Partial success, cardinality, query compatibility |
| Dashboards/alerts | Query and label assumptions | SLIs/SLOs, missing series, alert noise |

Do not upgrade every component simultaneously if regressions cannot be attributed. Maintain a version matrix and roll out observable waves.

A release record should contain:

- Component and before/after versions.
- Upgrade rationale and relevant security/bug fixes.
- Config and default changes.
- Test results and test environment.
- Canary scope and observation window.
- Dashboards/alerts needing updates.
- Rollback criteria and owner.
- Post-deployment outcome.

## 20. Pre-Upgrade Compatibility Testing

An upgrade test suite should cover:

- Config validation using the exact new Collector binary.
- Fixture traces/metrics/logs for critical paths.
- Golden assertions for resources, spans, attributes, metric types/units, and log context.
- Context propagation across HTTP, messaging, and async boundaries.
- Sampling behavior and export coverage.
- Retries, queue overflow, partial success, and shutdown flush.
- Cardinality and payload sizes.
- Backend ingest/query compatibility.
- Before-and-after performance comparisons.

Compare under identical workloads and sampling policies. Changing samplers or metric aggregations simultaneously prevents attributing differences solely to the agent version.

Sample verification checklist table:

| Check | Current version | New version | Acceptance criteria |
|---|---|---|---|
| Server spans | Pass | Pending | Accurate IDs, kinds, and routes |
| Context across messaging | Partial | Pending | Trace ID continuous across producer/consumer |
| Request duration | Seconds | Pending | Units and histogram semantics unchanged |
| Export failures | Baseline | Pending | No increase above set threshold |
| JVM CPU/heap | Baseline | Pending | Within performance budget |
| Backend queries | Pass | Pending | Dashboards and SLIs remain valid |

Never mark a release green solely because the application starts. Verify post-export data and queries.

## 21. Canary and Rollback

Canaries limit blast radius when upgrading agents or Collectors. Pick a representative service/replica, enable the new version, and compare against baseline.

Track:

- Spans/requests ratio and instrumentation branches.
- Export success/failure, queue utilization, and dropped records.
- Metric cardinality and ingest volume.
- JVM CPU, heap, GC, and request latency.
- Collector CPU, memory, disk, and exporter queues.
- Backend ingest errors, partial success, and query visibility.
- SLIs/SLOs and alert noise.

Pre-define rollback criteria, for example:

- Export failures exceed threshold over a defined interval.
- Queues grow steadily or dropped telemetry spikes.
- Cardinality/ingest cost breaches budget.
- Request latency or CPU overhead exceeds limits.
- Critical dashboards/alerts become unqueryable.
- Trace context breaks on a critical flow.

Rollback must cover agent/SDK configs, Collector configs, and dashboard/query mappings if they changed. Retain previous versions and known-good configs for recovery.

Never delete baseline data or migration mappings until the new release is proven stable and the rollback window ends.

## 22. Managing Ownership and Reviews

Every telemetry contract and gap register needs explicit owners:

| Role | Responsibility |
|---|---|
| Service owner | Verify business flows, instrumentation, and semantics |
| Observability/platform team | Standardize conventions, SDKs/Collectors, and pipelines |
| SRE/operations | Verify dashboards, alerts, SLIs/SLOs, and runbooks |
| Security/privacy | Review sensitive data, retention, and access controls |
| Data/backend owner | Verify ingest, schemas, cardinality, and query behavior |

Reviews should ask:

- Do signals accurately measure the business events?
- Are error, retry, and fallback branches covered?
- Is Resource identity consistent?
- Are attributes bounded in cardinality and privacy-compliant?
- Are sampling and data loss clearly documented?
- Do dashboards and alerts depend on soon-to-be-deprecated fields?
- Is an owner accountable when data goes missing or turns inaccurate?

Do not assign generic "platform" ownership when a fix lives inside a service's business code. Platform teams provide libraries and conventions; service owners remain accountable for operation semantics.

## 23. Periodic Telemetry Quality Reports

A concise report can cover:

| Section | Contents |
|---|---|
| Scope | Services, environments, routes, and timeframe evaluated |
| Coverage | Verified, partial, unmeasured, and not applicable |
| Completeness | Missing records/attributes and evidence |
| Correctness/validity | Units, types, names, status mappings, and schemas |
| Consistency | Resources, trace context, and conventions across services |
| Timeliness | Export/ingest/query delays |
| Uniqueness | Duplicate or replay behavior |
| Known limits | Sampling, retention, cardinality, queues, and partial success |
| Open gaps | Owner, priority, due date, and acceptance criteria |
| Upgrade state | Versions, canaries, compatibility, and rollback status |

Every report must include timestamps, query windows, and version matrices. When comparing two periods, keep scope and calculation methods consistent or note any differences explicitly.

Never treat a single coverage percentage or quality score as the end goal. Prioritize closing gaps with high impact on incidents, security, or SLOs.

## 24. Sample Gap Record

~~~yaml
gap:
  id: OBS-ASYNC-004
  title: Missing trace context in payment event consumer
  service: payment-worker
  environment: production
  signal: traces
  status: partially_measured
  observed:
    - Producer span exists
    - Consumer logs are present
  missing:
    - Consumer span does not consistently link to producer trace
  evidence:
    time_window: 2026-11-01T10:00:00Z/2026-11-01T10:30:00Z
    sample_count: 120
    linked_traces: 83
  impact:
    - Cross-service latency cannot be reconstructed for every event
    - Retry and redelivery paths are difficult to distinguish
  limitations:
    - Trace sampling is enabled at the SDK
    - Sample does not represent all produced events
  owner: payments-platform
  priority: high
  acceptance:
    - Consumer span extracts propagated context from message headers
    - Redelivery is represented with correct span relationship
    - Integration test covers success, retry and redelivery
  target_release: next-observability-release
~~~

This example illustrates governance structure. Timestamps, sample counts, linked traces, owner, and release must come from real evidence when creating records; never copy illustrative figures into production reports.

## 25. Common Mistakes When Reporting Data Quality

| Misinterpretation | Why it is wrong | Correct documentation |
|---|---|---|
| No trace means the request never happened | Could be sampled or dropped | State sampling policy and check business counters |
| HTTP 200 means every record was accepted | Partial success may apply | Check rejected counts |
| Exporter success means queryable | Backend may lag ingest or reject | Verify backend queries/read-after-write |
| Having a span means the flow is fully instrumented | May miss dependency, error, or async spans | Compare against flow inventory |
| Dashboard shows data so metric is accurate | Unit, dimension, or population may be wrong | Check data contract and reconcile sources |
| Sampled traces represent all latency | Sampling may be biased | State policy and verify representativeness |
| Retries guarantee zero loss and zero duplicates | Retries can duplicate or exhaust budgets | Monitor failures, drops, and duplicates |
| New attribute is merely a rename | Semantics/type/cardinality may change | Version contract and migrate consumers |
| Old data missing means pipeline is broken | Retention expired or wrong query window | Check retention and ingest/query delay |

## 26. Long-Term Governance Principles

Observability governance means managing data contracts and evidence boundaries over time. Maintain business flow inventories, track instrument/export/store/query states explicitly, evaluate quality across multiple dimensions, and tie every gap to an owner and acceptance criteria.

Every change to agents, SDKs, instrumentation libraries, Collectors, semantic conventions, or backends requires a version matrix, compatibility tests, canaries, and rollback criteria. Sampling, queue overflow, partial success, cardinality, retention, and clock quality must be documented as explicit constraints. Whenever evidence is insufficient for a conclusion, report `Unknown` or `Not instrumented` instead of guessing from dashboards.

## References

- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry Specification — Schema](https://opentelemetry.io/docs/specs/otel/schemas/)
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/)
- [OpenTelemetry Protocol — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Java — Configuration](https://opentelemetry.io/docs/languages/java/configuration/)

## Conclusion

A trustworthy observability system exposes both what is measured and what remains unmeasured. Use inventories and gap registers to describe coverage; evaluate completeness, correctness, consistency, timeliness, validity, and uniqueness; distinguish instrumentation, export, storage, and queryability; and explicitly document the effects of sampling, drops, retries, cardinality, and retention. Data contracts, semantic convention versioning, compatibility tests, canaries, ownership, and rollbacks ensure telemetry remains meaningful across every upgrade. When evidence is lacking, state limits and confidence levels instead of turning incomplete data into false certainty.
