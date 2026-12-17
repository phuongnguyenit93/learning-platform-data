# Completing an Investigation Record Including Hypotheses, Trace IDs, Evidence, and Verification Results

A tracing investigation is complete only when someone else can read the record, reopen the exact traces, inspect the evidence, and understand why the team accepted or rejected each hypothesis. A conclusion like "payment was slow due to the database" is insufficient without Trace IDs, involved spans, timestamps, corroborating data, and verification checks.

With Jaeger v2, an investigation record must connect three layers of information: **the operational question**, **evidence observed in traces/spans**, and **verification results from independent data or tests**. Trace IDs pinpoint a single execution; Span IDs and Parent Span IDs identify the processing segment; attributes, events, statuses, and timestamps provide facts. Logs, metrics, deployment history, and dependency telemetry add context, provided their sources and timestamps are recorded clearly.

This hands-on exercise walks through building a verifiable record from initial alert to final conclusion: choosing representative traces, forming falsifiable hypotheses, assembling an evidence ledger, analyzing timelines, logging conflicting data, assessing confidence, and handing off results.

## 1. Objectives and Criteria of an Investigation Record

An investigation record is a structured log of an incident or performance inquiry. It captures not only the conclusion, but the path from initial observation to final decision.

A well-formed record answers:

- **What happened?** Describe symptoms, impact scope, and time window.
- **Which cases were examined?** Record Trace IDs, services, operations, environments, and timestamps.
- **Which hypotheses were tested?** Each hypothesis must carry a testable prediction.
- **What evidence supports or refutes them?** Cite specific spans, attributes, events, logs, metrics, or tests.
- **What has been verified?** Separate direct observations from inferences.
- **What remains unknown?** State limits from sampling, missing spans, clock skew, or incomplete data.
- **What comes next?** Record follow-up actions, owners, and closure conditions.

A good record can be reproduced by another engineer without relying on the investigator's memory. Readers should be able to reopen the traces, know where data originated, and tell what is evidence-backed conclusion versus mere hypothesis.

### 1.1. Distinguishing Observation, Hypothesis, and Conclusion

| Type | Meaning | Example |
| --- | --- | --- |
| Observation | Directly observed fact | Span `POST /charge` has a duration of 1.8 seconds in a recorded trace |
| Hypothesis | Explanation under test | Payment API is waiting on the database, lengthening the request |
| Conclusion | Outcome after testing | Database client span accounts for 1.4 seconds and logs at the same timestamp report pool waits; hypothesis supported |

Never write a hypothesis as fact prior to testing. Nor elevate a correlation into causation when a trace merely shows two events occurring close together.

## 2. Defining Investigation Scope

Start with a specific operational question:

- Why did p95 latency of `checkout-api` rise after the latest deployment?
- Why did a fraction of requests to `payment-api` fail with timeouts?
- Why does a trace have a client span without a downstream server span?
- Why did consumer processing time increase even though producer publish rates stayed steady?
- Why does the same operation have widely varying durations across requests?

Define scope clearly to avoid sprawling too early.

### 2.1. Input Metadata

| Field | Details to record |
| --- | --- |
| Incident/question ID | Incident ticket or inquiry ID |
| Environment | Production, staging, development, or specific cluster |
| Service and operation | Component alerted or reported by users |
| Time window | Start/end range, always including timezone or UTC |
| Symptom | Latency, error rate, missing spans, throughput, or incorrect output |
| Impact scope | All requests, one tenant, one region, or a subset of operations |
| Detection source | Alert, dashboard, support ticket, logs, or user report |
| Baseline | Normal values and comparison window |
| Versions | Jaeger image/release, application, SDK, and deployment revision if known |

Use UTC throughout the record when cross-referencing logs and metrics across systems. If dashboards display local time, state the timezone explicitly and convert timestamps when building the timeline. Timezone mismatches can make investigators pair spans with logs from unrelated requests.

### 2.2. Turning Broad Questions into Answerable Ones

"Why is the system slow?" is too broad. Reframe it as:

> Between 10:05–10:20 UTC, p95 for `POST /checkout` requests on `checkout-api` increased. Which component contributed the added time: internal processing, `payment-api`, the database, or queuing?

This identifies the service, operation, window, and candidate cause groups to distinguish. Traces reveal specific execution paths; metrics supply the macro picture to confirm whether cases are representative.

## 3. Selecting Representative Traces and Saving Identifiers

Never pick the first trace found and treat it as representative of an entire incident. A single trace describes one execution; it might be an outlier, miss spans, or reflect sampling bias.

In the Jaeger UI:

1. Select the matching service and operation.
2. Set the time range to match the alert window, accounting for timezone.
3. Filter by error, duration, or tags if appropriate.
4. Open one slow trace and one normal trace in the same window or closest baseline.
5. Whenever possible, inspect multiple traces in the same request group to confirm a recurring pattern.
6. Save full Trace IDs for each trace, not just service names or search URLs.

A record should contain at least one error/slow trace and one control trace when available. For rate-based issues, note how many traces were reviewed and how samples were chosen. Avoid cherry-picking only traces that fit an initial hunch.

### 3.1. Recording Trace ID, Span ID, and Parent Span ID

| Identifier | Purpose | How to record |
| --- | --- | --- |
| Trace ID | Identifies the full trace | Record in full, preserving hex characters |
| Span ID | Identifies one span inside the trace | Record the failing or time-consuming span |
| Parent Span ID | Identifies the parent span | Used to verify relationships and call paths |
| Service name | Identifies the service emitting the span | Cross-check Resource attributes |
| Span name | Instrumented operation | Record span name verbatim |
| Span kind | Internal, client, server, producer, consumer | Clarifies the span's role |
| Start/end time | Determines timing and order | Record timestamps and durations |

Simulated identifier example:

~~~text
Incident: OBS-2026-041
Slow trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Normal trace ID: 8a3c1d9e7b6f4a2c9d0e1f23456789ab
Service: checkout-api
Operation: POST /checkout
Suspect span ID: 00f067aa0ba902b7
Parent span ID: 9c7a1b2d3e4f5061
Environment: production-eu
Window: 2026-12-09 10:05–10:20 UTC
~~~

These IDs are illustrative only. In real records, copy Trace IDs directly from Jaeger without inventing or truncating them. A Trace ID is not proof of user identity; never use it in place of a user ID or order number.

### 3.2. Saving Trace Access Paths

In addition to the Trace ID, record how to reopen the trace:

- Jaeger base URL and environment.
- Full Trace ID.
- Query filters used.
- Time range and timezone.
- Direct link if the UI provides stable URLs.
- Tenant context or access permissions needed for recipients to open the trace.

Do not save only ephemeral query URLs or session-bound links. If URLs depend on login/sessions, also include the Trace ID and search steps.

## 4. Reading a Trace from Overview to Detail

Upon opening a trace, do not jump to conclusions from the longest span alone. Read in order:

1. Check the Trace ID and total duration.
2. Identify the root span and participating services.
3. Inspect the parent-child tree or trace graph.
4. Locate error, timeout, or anomalous-status spans.
5. Identify the critical path and parallel branches.
6. Open span details to inspect attributes, events, links, and status.
7. Compare against a normal trace of the same operation.

### 4.1. Distinguishing Duration and Self Time

A span's duration is the interval from start to end. It can include time spent waiting on child calls. Never sum durations of every span in a trace to compute total request time, because nested or parallel spans overlap in time.

Self time is the portion of a span's duration not accounted for by child spans according to the analysis tool's calculation. When reading Jaeger, check how the UI computes duration, critical path, and time contributions. A long span does not necessarily consume CPU itself; it may be waiting on network, locks, queues, or dependencies.

Example:

~~~text
checkout-api POST /checkout       2,000 ms
├── validate-cart                   80 ms
├── payment-api POST /charge      1,650 ms
│   ├── auth-provider call          120 ms
│   └── database query            1,380 ms
└── publish-order                   90 ms
~~~

This is a simplified diagram. Child spans may overlap; actual figures must be read from timestamps and span relationships. Do not sum span durations unless operations run strictly sequentially.

### 4.2. Inspecting Attributes, Events, and Status

For suspect spans, capture relevant fields:

- `service.name`, `service.namespace`, `deployment.environment`, or corresponding Resource attributes.
- Span name, Span kind, status code, and status description.
- HTTP method, route, response status, or HTTP attributes per active semantic conventions.
- RPC system, service/method, and status if RPC.
- Database system, operation, and non-sensitive attributes.
- Events at retry, exception, timeout, or queue-transition timestamps.
- Links when a span connects to other traces or asynchronous work.

Semantic conventions vary across instrumentation versions. Record the exact attribute names present in the trace; do not rename them and lose original evidence.

## 5. Formulating Testable Hypotheses

A useful hypothesis has three parts:

1. The proposed mechanism causing the symptom.
2. Concrete signals expected if the hypothesis is true.
3. Signals that would refute or weaken the hypothesis.

| ID | Hypothesis | Prediction if true | Refuting evidence |
| --- | --- | --- | --- |
| H1 | Slow database lengthens payment API | Long DB client span; DB logs/metrics rise at the same time | Short DB span, normal backend latency |
| H2 | Payment API retries repeatedly | Multiple attempts/events or repeated spans, increasing total duration | Single attempt and no retry signals |
| H3 | Connection pool exhausted | Spans wait for connections or pool-wait metrics climb | Low pool utilization and zero waits |
| H4 | Network issue between checkout and payment | Client span is long while server span is short or arrives late | Server span and network timings show no delay |
| H5 | Traces missing due to sampling/export | Drop metrics/export errors or inconsistent sampled flags | Complete spans at SDK/collector with no drop signals |

Avoid creating too many overlapping hypotheses. Start with causes distinguishable using available data. If two hypotheses predict the exact same symptom, add a check that separates them.

### 5.1. Writing Falsifiable Hypotheses

Avoid vague statements like "the database has an issue." Write:

> H1: In slow `POST /checkout` requests, the database call span inside `payment-api` accounts for at least half of the added duration compared to the control trace. If the database span is short or unchanged relative to baseline, H1 is not supported.

This states an observable condition and a refutation threshold. The investigation team should agree beforehand on what constitutes "a majority share" to avoid shifting criteria after viewing data.

## 6. Building an Evidence Ledger

Each piece of evidence needs a unique ID so readers can cross-reference hypotheses and conclusions. Evidence entries must state source, timestamp, scope, observed data, and bounded interpretation.

| Evidence ID | Source | Identifier/scope | Observation | Supports or refutes |
| --- | --- | --- | --- | --- |
| E1 | Jaeger trace | Full Trace ID, Span ID | DB client span duration 1.38 s | Supports H1 |
| E2 | Control Jaeger trace | Control Trace ID, same operation | DB span 90 ms | Supports H1 comparison |
| E3 | DB metrics | Dashboard, UTC time window | Connection wait rises in same window | Supports H1/H3 |
| E4 | Payment logs | Query/filter and log timestamp | Retry count equals 1 | Weakens H2 |
| E5 | Deployment history | Revision and rollout time | Payment image changed before alert | Suggests checking change, does not prove cause |

Evidence entries should never merely say "see Jaeger" or "metrics spiked." Include Trace ID, Span ID, query, dashboard panel, log filter, or metric name and time range. If data cannot be shared directly, document storage location, access controls, and how authorized readers can reopen it.

### 6.1. Recording Evidence Provenance

Record at minimum:

- Data source: Jaeger, application logs, database metrics, Kubernetes events, deployment records, or synthetic tests.
- Environment/cluster/namespace.
- Capture timestamp and timezone.
- Query/filter used.
- Relevant identifiers: Trace ID, Span ID, Pod, Deployment revision, or sanitized request ID.
- Person or system that collected it.
- Whether screenshots/exports were redacted for sensitive data.

Never alter raw log/span text when quoting. If excerpts must be trimmed, preserve originals in a controlled location and note what was omitted.

## 7. Correlating Traces with Logs, Metrics, and System Changes

Traces show one request's path; logs explain events inside each component; metrics reveal trends and breadth; deployment history reveals changes near the incident timestamp. Combine all sources to test hypotheses without mistaking temporal coincidence for causation.

### 7.1. Traces and Logs

When applications emit `trace_id` and `span_id` in structured logs, you can locate logs for the exact span. Cross-check:

- Do exceptions or timeouts share the same Trace ID/Span ID?
- Do logs fall inside the span's start/end bounds or outside?
- Are there retry, fallback, or circuit-breaker events?
- Do logs indicate waiting on connections, DNS, TLS, or downstream calls?

If logs lack trace context, use timestamps, service, operation, and request correlation IDs to narrow scope, noting the weaker linkage confidence. Never bind logs to a trace solely because timestamps look close when concurrent requests exist.

### 7.2. Traces and Metrics

Metrics answer "is this widespread?" One long DB span might be an isolated request; DB p95 climbing across the whole service simultaneously provides broader evidence.

Correlate across the same time window:

- Request rate and error rate.
- p50/p95/p99 latency by service/route.
- Database query latency and connection pool utilization.
- Queue depth, consumer lag, and retries.
- CPU, memory, throttling, and network saturation.
- Collector accepted/rejected spans, exporter errors, and queue utilization if tracing data loss is suspected.

Metric aggregation windows may differ from trace timestamps. Record resolution and scrape intervals so brief spikes smoothed out by averaging are not misread as flat.

### 7.3. Traces and Deployments/Configuration

Record deployment revisions, image digests, config checksums, and rollout timestamps. Compare traces before and after the change for the same operation under comparable load. A change preceding an incident is a lead to investigate, not standalone proof it caused the failure.

If sampling, propagators, exporters, or storage changed, include that on the timeline. Those changes can alter trace completeness without changing true application latency.

## 8. Building an Incident Timeline

Timelines help others verify event ordering and distinguish potential causes from downstream consequences.

| UTC Time | Event | Source | Evidence ID |
| --- | --- | --- | --- |
| 10:04:52 | New `payment-api` revision deployment finished | Deployment history | E5 |
| 10:05:10 | `POST /checkout` p95 crossed alert threshold | Metrics dashboard | E3 |
| 10:06:21 | First slow trace selected | Jaeger | E1 |
| 10:07:03 | DB client span in slow trace measured 1.38 s | Jaeger | E1 |
| 10:08:15 | Connection waits climbed | DB metrics | E3 |
| 10:12:00 | Canary rolled back in staging per runbook | Change record | E6 |
| 10:14:30 | Latency returned near baseline | Metrics dashboard | E7 |

Timestamps in this table are examples. In real investigations, never log planned actions as already completed. Distinguish when an event occurred, when a log was emitted, and when an investigator collected evidence.

### 8.1. Clock Skew and Span Timing

Services can experience clock drift. If a child span starts before its parent or ends unreasonably after its parent, check clock synchronization, collector timestamps, and instrumentation. Never edit timestamps in the record to make the span tree look tidy.

When clock skew exists, rely on trace structure, parent relationships, and log correlation alongside other time sources. Document possible skew and lower confidence in conclusions depending on strict cross-host ordering.

## 9. End-to-End Sample Case Analysis

Suppose an alert reports `POST /checkout` p95 rose from 450 ms to 2.1 s in production. The goal is determining whether the extra time originates from the payment service, the database, or the network.

### 9.1. Initial Observations

- E1: One slow trace has a total duration of 2.0 s.
- E2: A control trace for the same operation lasts 470 ms.
- In the slow trace, the client span from `checkout-api` to `payment-api` takes 1.65 s.
- `payment-api`'s server span takes nearly the same duration.
- Inside that server span, a child DB span lasts 1.38 s.
- DB connection wait metrics rose during the same window.

These observations make H1 (slow database) and H3 (connection pool wait) worth testing. Comparable client and server span durations weaken a network-only hypothesis without completely eliminating network delay.

### 9.2. Verification Checks

1. Sample additional slow traces on the same route in the same time window.
2. Compare DB span durations against normal traces.
3. Correlate database client logs by Trace ID/Span ID.
4. Check connection pool wait metrics and pool saturation.
5. Inspect backend query latency to separate connection acquisition wait from query execution time.
6. Check deployment/config changes on the payment service.
7. If feasible, run synthetic requests in staging with matching config and re-measure after adjusting pool limits or test load.

### 9.3. Hypothetical Outcome

Suppose client logs confirm time spent waiting to acquire connections spiked while query execution time barely moved. The proper conclusion is "evidence supports connection pool contention in `payment-api`" rather than "slow database queries."

If adjusting the pool in staging shrinks the DB client span and returns checkout p95 near baseline under identical workload, confidence rises. Still document exactly what changed, what load was applied, and whether results are reproducible.

### 9.4. Bounded Conclusions

A strong conclusion states:

- What was verified.
- Direct evidence.
- Which hypotheses were supported or refuted.
- What remains unverified.
- Next actions and monitoring criteria.

Never declare all of production fixed based solely on a staging test. Write "verified in staging" until post-rollout production observations confirm it.

## 10. Handling Traces with Missing Spans or Incomplete Data

Traces do not always capture every span of a request. Sampling, instrumentation gaps, exporter queues, Collector processors, storage lag, and retention can all cause gaps.

When spans are missing:

1. Check whether remaining spans share the same Trace ID.
2. Check sampled flags and SDK sampling policies.
3. Inspect SDK exporter and OTLP receiver metrics.
4. Check Collector processor drops, exporter errors, and queues.
5. Check storage indexing/visibility delay.
6. Check retention and query time range.
7. Cross-check logs/metrics to confirm whether the request actually reached the missing service.

Mark evidence status as `INCOMPLETE` when data is insufficient. Never fabricate spans or guess durations for missing segments. If a trace splits into multiple Trace IDs, investigate context propagation separately; if spans are absent under one Trace ID, check sampling/export/storage first.

### 10.1. Explicitly Recording Negative Evidence

"Span not found" does not equal "service was not called." The request may never have reached the service, spans may not have been created, spans may have been sampled/dropped, export may have failed, or data may not yet be indexed. Document the exact search scope, time range, query filters, and independent sources checked.

## 11. Evaluating Hypotheses and Confidence Levels

After gathering evidence, update each hypothesis's status:

| Status | Meaning | How to document |
| --- | --- | --- |
| `CONFIRMED` | Direct test or evidence confirms the mechanism within stated scope | Cite evidence and verified scope |
| `SUPPORTED` | Multiple pieces of evidence align, though full causation is not yet proven | Note remaining missing proof |
| `REJECTED` | Data contradicts the hypothesis's prediction | Cite refuting evidence |
| `INCONCLUSIVE` | Data is missing, conflicting, or tests fail to distinguish causes | State limits and next steps |
| `NOT_TESTED` | No verification check executed yet | Exclude from conclusions |

You may assign High/Medium/Low confidence, provided criteria are stated explicitly:

- **High**: reproducible traces, independent log/metric corroboration, and matching reproduction/remediation tests.
- **Medium**: multiple traces support one mechanism without a causal test yet.
- **Low**: single trace, incomplete data, or conclusions resting mainly on correlation.

Confidence does not replace hypothesis status. A hypothesis can be `SUPPORTED` with Medium confidence; avoid marking `CONFIRMED` without sufficiently strong proof.

## 12. Recording Conflicting Data and Limitations

Credible records preserve evidence that challenges the conclusion. For example, if one slow trace shows a long DB span while other slow traces show normal DB latency, record that discrepancy and consider multiple causes or request subgroups.

Common limitations:

- Low sampling rates yielding unrepresentative trace samples.
- Traces missing spans in certain services.
- Attributes redacted or uninstrumented.
- Clock skew distorting timelines.
- Metric scrape intervals too coarse to catch brief spikes.
- Logs missing Trace ID/Span ID for correlation.
- Storage indexing lag delaying trace visibility.
- Query filters omitting services or operations.
- Deployment history missing out-of-band config changes outside GitOps.

Never delete conflicting evidence from a record. Note how it affects confidence and which hypotheses should stay open.

## 13. Protecting Data in Investigation Records

Traces and logs can carry sensitive data such as URLs containing tokens, user IDs, emails, SQL statements, exception messages, or baggage. Records need enough detail for technical reproducibility without over-copying data.

Principles:

- Include only attributes required to evaluate hypotheses.
- Redact tokens, session IDs, emails, and personal data.
- Never paste raw request/response bodies without approval and safeguards.
- Store records in access-controlled systems with proper retention.
- Record Trace IDs/Span IDs instead of dumping entire span payloads.
- If attaching screenshots, mask sensitive details and note capture times.
- Never store credentials in URLs or `curl` commands inside records.
- Do not treat Trace IDs as authentication secrets, yet still manage trace links under telemetry read permissions.

If sharing externally, produce a sanitized version while retaining the full record in a controlled internal system.

## 14. Reusable Investigation Record Template

Use the template below for incidents, performance reviews, or troubleshooting. Replace placeholders with real observations; remove non-applicable details while keeping `NOT_TESTED` or `N/A` so readers see what scope was considered.

~~~markdown
# Investigation Record: <incident-id> — <short description>

## 1. Summary
- Status: OPEN / INVESTIGATING / VERIFIED / MITIGATED / CLOSED
- Environment:
- Service / operation:
- UTC time window:
- Symptom:
- Impact scope:
- Owner:

## 2. Investigation Questions
- Primary question:
- Baseline:
- Verification criteria:

## 3. Selected Traces
| Type | Trace ID | Service / operation | Duration | Selection rationale |
|---|---|---|---:|---|
| Slow/error | <full-trace-id> | | | |
| Control | <full-trace-id> | | | |

## 4. Hypotheses
| ID | Hypothesis | Prediction | Refutation test | Status |
|---|---|---|---|---|
| H1 | | | | NOT_TESTED |

## 5. Evidence Ledger
| Evidence ID | Source | Trace/Span/query/time range | Observation | Related hypothesis |
|---|---|---|---|---|
| E1 | Jaeger | | | |

## 6. UTC Timeline
| Timestamp | Event | Source | Evidence ID |
|---|---|---|---|
| | | | |

## 7. Verification Results
- Supported hypotheses:
- Rejected hypotheses:
- Tests executed:
- Before/after results:
- Confidence level and rationale:

## 8. Missing Data / Limitations
- Sampling:
- Missing spans:
- Clock skew:
- Retention/index delay:
- Unchecked sources:

## 9. Conclusion
- Verified findings:
- Unresolved items:
- Impact:
- Next actions:

## 10. Handoff
- Owner:
- Due date:
- Runbook / change / incident link:
- Closure conditions:
~~~

This template separates hypotheses, evidence, and conclusions. Investigators can add Jaeger, dashboard, and log search links without mixing raw facts and interpretations.

## 15. End-to-End Exercise Workflow: From Alert to Complete Record

Practice this workflow in staging or on an authorized trace dataset:

1. Select an alert or performance question with a clear service and time window.
2. Document baseline and impact scope.
3. Open Jaeger, locate at least one slow/error trace and one control trace if available.
4. Copy full Trace IDs; identify Span IDs and Parent Span IDs of key spans.
5. Inspect root span, span tree, critical path, durations, attributes, events, and statuses.
6. Write two to four hypotheses with predictions and refutation criteria.
7. Build an evidence ledger; every row includes source, query, time range, and Evidence ID.
8. Cross-check logs by Trace ID/Span ID and metrics over the matching UTC window.
9. Record deployment/config changes and related events.
10. Run a verification check capable of distinguishing hypotheses; never alter production without change approval.
11. Update hypothesis statuses, including conflicting evidence and limitations.
12. Write conclusions calibrated to verified evidence without overclaiming.
13. Fill out the template and have a peer reopen the traces and verify Evidence IDs.
14. Close the record once questions are answered or explicitly hand off unresolved items to the next owner.

### 15.1. Exercise Completion Criteria

The exercise passes when:

- Trace IDs reopen in the right environment.
- Suspect spans are pinned down by Span ID and Parent Span ID.
- A control trace is included, or its absence is explained.
- Every hypothesis defines a prediction and a refutation criterion.
- The evidence ledger includes sources and timestamps.
- Conclusions distinguish facts, inferences, and unknowns.
- Sensitive data is sanitized.
- Another engineer can reproduce at least the primary verification steps.

## 16. Common Pitfalls in Investigation Records

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Recording only service name without Trace ID | Others cannot reopen the exact trace | Save full Trace ID and environment |
| Generalizing across the whole system from one trace | Unrepresentative sample | Compare multiple traces and metrics |
| Writing hypotheses as conclusions | Misleads investigation | Track explicit statuses and refutation criteria |
| Saving screenshots only | Lacks inspectable span/attribute data | Record IDs, queries, and provenance |
| Summing durations of nested spans | Miscomputes total latency | Read critical path and overlaps |
| Skipping control traces | Unclear how behavior differs from baseline | Pick an equivalent healthy request |
| Omitting timezones | Mismatches logs and metrics | Standardize on UTC |
| Omitting conflicting evidence | Biased conclusion | Log refuting data and limitations |
| Mistaking missing spans for uncalled services | Misidentifies root cause | Check sampling, exporters, and logs |
| Pasting sensitive raw payloads into tickets | Data exposure | Redact and enforce access controls |
| Omitting verification checks | Mechanism remains unproven | Record inputs, conditions, and before/after results |

## 17. Pre-Handoff Review Checklist

- [ ] Investigation questions and impact scope are clearly stated.
- [ ] Environment, service, operation, and time window include timezones.
- [ ] Baseline or reason for missing baseline is recorded.
- [ ] Full Trace IDs of primary and control traces are saved.
- [ ] Span IDs, Parent Span IDs, and Span kinds of key spans are recorded.
- [ ] Relevant attributes, events, statuses, and timestamps have Evidence IDs.
- [ ] Hypotheses include predictions and refutation conditions.
- [ ] The evidence ledger separates observations from interpretations.
- [ ] Logs, metrics, and deployment changes were correlated where relevant.
- [ ] Timeline uses UTC and does not mask clock skew.
- [ ] Sampling, missing spans, and storage visibility are accounted for.
- [ ] Conflicting evidence and limitations are documented.
- [ ] Conclusions state exact verification level and confidence.
- [ ] Secrets, tokens, and personal data are redacted.
- [ ] Recipients can reopen traces and repeat key checks.
- [ ] Owners, next actions, and closure conditions are explicit.

A complete investigation record need not be longer than necessary; it simply needs enough identifiers, data sources, and reasoning for someone else to verify. When Trace IDs point to exact traces, Evidence IDs map to exact spans/logs/metrics, hypotheses carry refutation checks, and conclusions state clear boundaries, investigation outcomes can be handed off, reviewed, and reused as operational knowledge for future incidents.
