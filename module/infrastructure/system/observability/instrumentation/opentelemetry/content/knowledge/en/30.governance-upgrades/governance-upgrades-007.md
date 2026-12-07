# Canary Rollouts on a Subset of Services and Data Comparison

When introducing OpenTelemetry into a running system, enabling instrumentation across the entire fleet at once can alter latency, CPU, memory, network traffic, telemetry volume, and backend costs at scale. A canary rollout limits the change to a subset of instances or a slice of services before expanding. This group is compared against a control group under identical load conditions to determine whether the change improves observability while staying within SLOs and operational budgets.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, rollouts must consider Java/Spring Boot, the OpenTelemetry SDK or Java Agent, the Collector, and backends together. A successful canary does not merely mean the exporter sent data. Traces must preserve cross-service relationships, metrics must remain comparable, logs must carry context, and overhead must stay within agreed limits.

## 1. Goals of a Canary Rollout

A canary answers three groups of questions:

- **Is the application safe?** Have latency, throughput, error rate, saturation, or SLOs shifted adversely?
- **Is the telemetry accurate and useful?** Are spans created, context propagated, logs trace-correlated, metrics carrying consistent Resources, and Collectors not dropping data?
- **Is the cost acceptable?** How much did CPU, memory, network, queues, ingest volume, and retention grow?

Do not use Collector OTLP receipt alone as the success criterion. Data may arrive at the Collector yet get dropped at a processor, exporter, or backend; or it may export cleanly while lacking enough spans to diagnose cross-service requests.

## 2. Identifying the Exact Change Under Test

Before splitting cohorts, define which change the canary is testing:

| Change | Example | Variables to hold steady |
|---|---|---|
| Enabling instrumentation for the first time | Attaching the OpenTelemetry Java Agent to Spring Boot | Application artifact, JDK, workload |
| Upgrading the Java Agent | New agent version | Application artifact, SDK config, Collector |
| Upgrading the SDK | Updating OpenTelemetry SDK dependencies | Application code and agent if not part of the test |
| Changing sampling | Adjusting head sampler or ratio | Instrumentation and workload |
| Changing export path | Routing OTLP to a Collector gateway | Agent/SDK and sampling |
| Changing the Collector | Upgrading the Collector or processors | Application and telemetry generation |
| Enabling an additional signal | Adding a logs or metrics exporter | Other signals and request mix |

Each wave should test one primary hypothesis. If you upgrade the Java Agent, alter sampling, swap Collectors, and modify application code simultaneously, results cannot tell which factor caused any discrepancy.

If the goal is to measure instrumentation overhead, keep the exact same application artifact and JVM settings in both control and canary. If a new application version must ship concurrently, record it as a separate variable and do not attribute all observed differences to OpenTelemetry.

## 3. Selecting Services and Canary Cohorts

Choose a service with representative traffic, an attentive owner, and fast rollback. Avoid starting with a service that has a huge blast radius, a non-redundant critical path, or heavy reliance on systems lacking dashboards.

Cohorts can be formed in two ways:

- **A subset of instances of the same service:** some replicas run the new instrumentation configuration while the rest keep the current configuration.
- **A dedicated canary deployment:** create a canary workload sharing the same logical service and route a fraction of traffic to it.

The cohort must be large enough to gather meaningful data yet small enough to bound risk. Under low traffic, a single canary replica may not receive enough requests for reliable p95/p99 comparisons; extend the observation window or supplement with load tests.

## 4. Designing Control and Canary

A straightforward design runs two groups side by side:

~~~mermaid
flowchart TD
    U["Incoming requests"] --> R["Traffic router"]
    R --> C["Control cohort"]
    R --> K["Canary cohort"]
    C --> M1["Application metrics + telemetry"]
    K --> M2["Application metrics + telemetry"]
    M1 --> D["Comparison dashboard"]
    M2 --> D
    D --> G["Go / Hold / Rollback"]
~~~

Control continues running the known-stable configuration. Canary receives the new OpenTelemetry configuration. Both groups should share the same application build, node/container resource class, and downstream dependencies if the goal is isolating instrumentation impact.

If traffic is split across replicas, verify the load balancer distributes evenly. Session affinity, routing rules, cache locality, and node differences can cause the two cohorts to receive different workloads.

## 5. Scaling Up Canary Percentages in Stages

Do not expand immediately to the entire service. You can stage steps such as:

| Stage | Illustrative scope | Goal |
|---|---:|---|
| Smoke | 1 instance or internal traffic | Confirm startup, export, and dashboards |
| Small canary | 1–5% traffic | Catch obvious failures with low blast radius |
| Medium canary | 10–25% traffic | Evaluate latency, resources, and telemetry quality |
| Large canary | 50% traffic | Compare both groups with similar sample sizes |
| Full rollout | 100% | Complete deployment once guardrails are met |

These percentages are illustrative, not mandatory rules. Actual sizing depends on replica count, request volume, traffic-splitting capability, and service sensitivity.

Each stage requires an observation window long enough to cover relevant traffic patterns, including peak hours if the change affects throughput or queues. Advance only when all pre-defined criteria pass.

## 6. Labeling Cohorts for Comparison

Telemetry records must indicate whether they came from control or canary. Use a low-cardinality, stable Resource attribute, for example:

~~~text
service.name=orders-service
service.version=2026.12.05
deployment.environment.name=production
service.instance.id=orders-7c8f9d6b7-x2k4m
rollout.cohort=canary
instrumentation.agent.version=2.x
~~~

Where:

- `service.name` stays identical for the same logical service.
- `service.version` describes the application version; do not use it as a substitute for the Java Agent version.
- `service.instance.id` distinguishes individual instances.
- `deployment.environment.name` identifies the environment.
- `rollout.cohort` is a custom Resource attribute distinguishing control vs. canary.
- `instrumentation.agent.version` is a custom attribute if analysis by agent version is needed.

Do not rename `service.name` to `orders-service-canary` if the canary belongs to the same logical service; renaming makes dashboards and service graphs treat them as two separate services. If deploying a genuinely separate logical service, assign a separate `service.name` per architectural design.

Never place request IDs, user IDs, or trace IDs into Resource attributes. Resources attach to large numbers of telemetry records; restrict them to bounded-cardinality workload and cohort identifiers.

## 7. Example Resource Configuration for Canary

With the Java Agent, Resource attributes can be configured via environment variables supported by your version:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=production,rollout.cohort=canary,instrumentation.agent.version=2.x
~~~

On control, keep the same service identity and set the corresponding cohort:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=production,rollout.cohort=control,instrumentation.agent.version=1.x
~~~

Custom attribute names, types, and formatting must be uniform across every replica. Avoid random or per-request values. Verify the actual Resource emitted in spans/metrics/logs before starting comparisons.

If configuring via SDK code rather than the Java Agent, configure the Resource on the SDK/provider using the API for your version. Do not create two diverging Resource schemas between control and canary aside from the attributes needed for cohort grouping.

## 8. Preserving Service Identity While Distinguishing Agent Versions

When testing an agent upgrade, the application artifact may stay unchanged. In that case, `service.version` should keep reflecting the application release, while the agent version is recorded separately for comparison.

Putting the agent version into `service.version` makes dashboards treat them as two different application releases even though business code is identical. That causes confusion when correlating releases, error rates, and ownership.

For custom Resource attributes like `instrumentation.agent.version`, document that this is an internal module convention. If your organization already has a standard attribute schema, follow that schema to avoid synonymous keys.

## 9. Ensuring Trace Propagation Between Control and Canary

A single request can traverse multiple services where some instances belong to canary and others to control. W3C Trace Context must still be injected/extracted across HTTP or messaging boundaries so spans share the same Trace ID and proper parent-child relationships.

Points to verify:

- Outbound instrumentation injects `traceparent`.
- Inbound instrumentation extracts `traceparent`.
- Parent-based sampling does not make decisions contradicting an already-sampled parent.
- Each span's Resource reflects the exact service and cohort that created it.
- Spans from uninstrumented services will not appear, even though the request passes through them.

If only one service in a call chain is instrumented, traces will have gaps. Do not conclude propagation is broken simply because spans are missing from uninstrumented downstream services. Document the scope of instrumented services in the canary report.

## 10. Keeping Sampling Comparable

Control and canary need equivalent sampling policies to compare trace counts and telemetry volume fairly. If control samples at 10% while canary samples at 100%, a spike in canary spans does not necessarily mean instrumentation creates more spans; it may simply reflect sampling differences.

Record:

- Sampler type and ratio.
- Parent-based behavior.
- Sampling decisions at each service.
- Tail sampling policies at the Collector, if any.
- Counts of sampled and unsampled requests, if measurable.
- Trace completeness rate within the cohort.

Head sampling in the SDK reduces exported span volume early. Tail sampling in the Collector must receive spans first to decide which traces to keep; thus it reduces backend ingest without eliminating all network and Collector processing costs.

Do not alter sampling during the same agent-upgrade test if the goal is comparing agents. If sampling itself is under test, run a separate cohort/phase.

## 11. Verifying Trace Completeness and Context Quality

Beyond span counts, verify their relationships:

- Trace ID remains intact across instrumented hops.
- Parent Span ID points to a valid upstream span.
- Span kind matches SERVER, CLIENT, PRODUCER, or CONSUMER roles.
- Span status and exception events reflect real errors.
- Resource attributes match the service/cohort.
- No duplicate spans from two instrumentations targeting the same library.
- No missing spans due to disabled or incompatible instrumentation.

You can select a test set of requests carrying a business correlation ID to cross-check logs, traces, and request outcomes. Never turn that correlation ID into a high-cardinality metric label.

## 12. Comparing Application SLOs

Application SLOs must remain the primary criterion protecting users. Track identical definitions across control and canary:

| Category | Indicators |
|---|---|
| Latency | p50, p95, p99 by route or operation |
| Reliability | Error rate, timeout rate, retry rate |
| Throughput | Requests/second and completed operations |
| Saturation | CPU, memory, thread pools, connection pools |
| JVM | Heap, allocation rate, GC pauses, and CPU time |
| Dependencies | Database latency, downstream HTTP latency |
| Availability | Health checks, restarts, crashes, and OOMs |

Use application or load balancer metrics as the primary SLO source. Trace sampling can skew latency distributions in trace backends away from total traffic; never compute SLOs solely from sampled spans without statistical adjustment.

## 13. Comparing Telemetry Quality

A canary may leave SLOs untouched yet still fail if telemetry is missing or wrong. Track:

- Spans/request for identical request types at the same sampling ratio.
- Proportion of spans with valid trace context.
- Proportion of logs with `trace_id`/`span_id` when emitted inside an active span.
- Proportion of metrics carrying valid `service.name` and environment.
- Collector received, refused, dropped, and exporter failure metrics.
- Queue utilization, retry duration, and batch export latency.
- Duplicate spans or duplicate log records.
- Proportion of traces covering all instrumented services in the test flow.

Comparing spans/request must account for sampling. If counting only exported spans, normalize by the sampled request ratio and cohort request volume. If the sampled request count is unknown, document the comparison limitation.

## 14. Comparing Resources and Costs

Measure cost across the application, Collector, and backend:

| Layer | Metrics |
|---|---|
| JVM | CPU/request, heap, allocation, GC, threads |
| Network | Bytes/request, OTLP bytes/second, batch counts |
| Collector | CPU, memory, queues, retries, dropped data |
| Backend | Ingest GB/day, active metric series, index/storage, retention |
| Operations | Replica count, volume capacity, log volume, alert noise |

Normalize by requests or completed operations to avoid confusing traffic growth with overhead growth. For example, CPU time/request can be computed as process CPU seconds divided by completed requests.

Daily ingest estimate:

~~~text
ingest_per_day = average_ingest_bytes_per_second x 86,400
~~~

This is a rough estimate; real cost also depends on compression, indexing, replication, cardinality, and backend retention policies.

## 15. Concurrent Comparison and Difference-in-Differences

When canary and control run concurrently, you can compare directly within the same time window. If traffic or node conditions differ, record the confounding variables.

When before-and-after metrics exist for both groups, difference-in-differences helps estimate the effect attributable to the canary:

~~~text
estimated_effect =
    (canary_after - canary_before)
    - (control_after - control_before)
~~~

Example with CPU/request:

| Group | Before | After |
|---|---:|---:|
| Control | 2.0 ms | 2.1 ms |
| Canary | 2.0 ms | 2.3 ms |

The estimated effect is (2.3 - 2.0) - (2.1 - 2.0) = 0.2 ms CPU/request. The 0.1 ms increase in control may reflect broader traffic variation; the extra delta in canary estimates the effect linked to the tested change assuming parallel trends hold.

Difference-in-differences does not eliminate every bias automatically. Both groups must share roughly similar pre-test trends with no isolated change affecting only one group.

## 16. Choosing Comparison Time Windows

The measurement window must cover enough requests for statistical relevance while avoiding mixing distinct operational regimes.

Specify:

- Rollout start/end timestamps.
- Warm-up duration after JVM or Pod startup.
- Excluded startup intervals, if justified.
- Steady-state window.
- Peak and off-peak windows.
- Timestamps of deploys, autoscaling, backend maintenance, or incidents.
- Request counts and instance counts in each cohort.

Never compare a canary during peak hours with a control during off-peak hours. If concurrent execution is impossible, alternate cohorts or run multiple trials across comparable time slots.

## 17. Canary Dashboards

Dashboards must allow filtering control/canary and viewing identical sets of metrics.

A dashboard can include panels for:

1. **Rollout status:** replica counts, traffic share, agent/SDK versions, and rollout timestamps.
2. **Application SLOs:** latency percentiles, error rate, throughput, and saturation.
3. **JVM:** CPU/request, heap, allocation, GC, and thread count.
4. **Telemetry quality:** spans/request, trace completeness, log correlation, and Resource consistency.
5. **Collector:** received/refused/dropped, queue utilization, retries, and exporter latency.
6. **Backend cost:** ingest rate, metric cardinality, storage growth, and retention.
7. **Alerts:** guardrail thresholds, breach counts, and remediation status.

Every panel must share the same cohort filters and time range. Label units, aggregations, sampling ratios, and data sources clearly so readers never compare metrics with differing semantics.

## 18. Setting Guardrails Before Rollout

Guardrails define criteria to proceed, hold, or rollback. Set thresholds before inspecting results to avoid moving goalposts to justify a rollout.

Example guardrail categories:

- p95/p99 latency stays within the defined SLO budget.
- Error rate and timeouts do not increase beyond allowed thresholds.
- CPU/request and memory do not push workloads into resource limits.
- GC pauses do not grow enough to impact tail latency.
- Collector queues do not grow continuously or approach capacity.
- Dropped telemetry and exporter failures remain within limits.
- Ingest volume and storage growth stay within budget.
- Trace propagation and Resource attributes meet quality criteria.

No single percentage fits every service. Base thresholds on service SLOs, error budgets, baseline variance, capacity, and organizational budgets. For noisy metrics, combine absolute thresholds, relative increases, and sustained breach durations.

## 19. Go, Hold, or Rollback Decisions

| Decision | Typical conditions | Action |
|---|---|---|
| Go | SLOs stable, telemetry quality met, cost within budget | Advance canary percentage per plan |
| Hold | Insufficient samples, missing data, unexplained metric fluctuation | Hold current ratio and gather more data |
| Rollback | SLO breach, severe errors, rising queues/drops, or broken credentials/exports | Revert to known-stable configuration |

Never expand a rollout merely because no alerts fired. Verify dashboards actually contain complete data and alerts are functioning. If the canary loses telemetry, the absence of dashboard errors is not proof of safety.

## 20. Rolling Back the Java Agent or SDK

Rollback must be prepared before enabling the canary:

- Retain the previous artifact/image or agent JAR version.
- Save known-stable `OTEL_*` configurations.
- Record JVM flags and how the agent is attached.
- Keep a mechanism to redeploy the control configuration.
- Confirm whether the SDK/agent can change independently of the application artifact.
- Maintain a restart or rolling update procedure to drain processes running faulty configs.
- Check pending telemetry queues before deleting Pods if data preservation is required.

If the Java Agent is baked into an image layer or build artifact, rollback may require an image swap. If the agent JAR is mounted via a volume, verify every Pod runs the exact intended version and verified checksum.

Never wipe persistent telemetry queues merely to finish a rollback. Determine what pending data remains and how to drain or handle the queue before swapping the Collector or storage.

## 21. Rolling Back the Collector and Pipelines

If changes occurred in the Collector, version the configuration alongside the binary/image and retain the prior config.

Typical rollback steps:

1. Stop increasing application canary traffic.
2. Restore the known-stable Collector config or image.
3. Confirm receivers and exporters are active.
4. Check queues, retries, and dropped telemetry.
5. Confirm OTLP traffic from applications continues arriving.
6. Verify backend ingest and dashboards.
7. Only after the pipeline stabilizes, resume application rollout decisions.

A new Collector config may alter processor ordering, routing, filtering, or Resource attributes. Rolling back only the binary without reverting the corresponding config may fail to restore prior behavior.

## 22. Considerations When Canary Covers Only Part of the Service Graph

Distributed traces cross multiple services. When instrumenting only part of the graph:

- Spans in a canary service may have parents from an instrumented control service.
- Uninstrumented downstream services will not create spans. Trace context only continues through them if HTTP/messaging forwarding preserves `traceparent` or uses an independent propagation mechanism.
- If downstream services are instrumented, a trace may mix spans from both control and canary.
- The cohort Resource attribute must belong to the service instance emitting each span—never assign one cohort to an entire trace.
- Sampling decisions must remain consistent so traces are not fragmented unexpectedly.

Do not require every span in a trace to share the same `rollout.cohort`. A cross-service trace containing multiple cohorts is valid; inspect each span's Resource to see which service is running canary.

## 23. Avoiding Skew from Metric Cardinality

Cohort attributes should have a small set of values, such as `control` and `canary`. Do not label metrics by Pod UID, request ID, or user ID if the metrics backend treats them as separate time-series dimensions.

`service.instance.id` can be useful in Resources or traces to pinpoint instances, but consider how the metrics backend converts Resource attributes into metric labels. Some systems incur high cardinality if instance IDs become metric dimensions.

For comparison dashboards, prefer grouping by `service.name`, `rollout.cohort`, environment, and bounded route templates. Reserve instance-level diagnostics for targeted debugging.

## 24. Change Management and Rollout Evidence

Each canary wave should have a change record containing:

- Goal and hypothesis.
- Selected service, owner, and cohort.
- Application build, JDK, and agent/SDK versions.
- Collector version and pipeline config.
- Sampling, exporter, endpoint, and Resource attributes.
- Traffic percentages per stage.
- Warm-up duration and measurement windows.
- Baseline/control/canary data.
- Guardrails and Go/Hold/Rollback outcomes.
- Incidents, root causes, and corrective actions.
- Next rollout decision and approver.

Store reproducible configurations alongside dashboard snapshots or query definitions. Never include tokens, private keys, or sensitive data in change records.

## 25. Sample Comparison Report

The table below uses hypothetical numbers to illustrate layout. Actual thresholds must come from your service SLOs and baselines.

| Metric | Control | Canary | Notes |
|---|---:|---:|---|
| Traffic share | 95% | 5% | Small cohort |
| p95 latency | 82 ms | 84 ms | Small delta, check variance |
| Error rate | 0.30% | 0.31% | Roughly equivalent |
| CPU/request | 2.0 ms | 2.2 ms | Canary +10% |
| Heap after GC | 430 MB | 438 MB | Slight increase |
| OTLP bytes/request | 0 | 1.8 KB | Telemetry exported |
| Collector dropped | 0.01% | 0.01% | No increase |
| Valid span context | 99.8% | 99.7% | Investigate small gap |

In this example, SLOs show no obvious degradation, yet CPU/request increased by 10%. If CPU budget permits and sample count is adequate, you might hold the canary at its current level to profile allocations and instrumentation. Do not expand automatically based solely on this table; confirm traffic mix, sampling, and variance.

## 26. Recommended Rollout Workflow

1. Define one primary change and a measurable hypothesis.
2. Select a service with a clear owner, dashboards, and rollback path.
3. Capture baseline and SLOs prior to rollout.
4. Build control/canary cohorts with equivalent application artifacts and workloads.
5. Attach a stable, low-cardinality cohort Resource attribute without altering service identity.
6. Align sampling, export protocol, and telemetry schemas.
7. Verify trace propagation, log correlation, and Resource attributes.
8. Start with a smoke test, then ramp traffic in stages.
9. Monitor application SLOs, telemetry quality, and cost guardrails.
10. Use comparable time windows and statistics.
11. Decide Go, Hold, or Rollback per pre-defined criteria.
12. Archive evidence and update the change record.
13. Expand to the entire service only after the final cohort passes guardrails.

## 27. Checklist Before Expanding to 100% of the Service

- [ ] Experiment goal and changed variable are clearly defined.
- [ ] Control and canary serve comparable workloads.
- [ ] Application build and JVM settings stay fixed if isolating instrumentation impact.
- [ ] Cohorts are identified by a low-cardinality Resource attribute.
- [ ] `service.name` and `service.version` accurately reflect the logical service and app release.
- [ ] Agent/SDK versions are recorded separately when needed.
- [ ] Sampling policy and trace propagation are verified.
- [ ] Trace completeness is evaluated within the scope of instrumented services.
- [ ] Application SLOs are measured from appropriate data sources.
- [ ] JVM, Collector, and backend costs are tracked.
- [ ] Go/Hold/Rollback guardrails are set in advance.
- [ ] Dashboards use identical cohort filters and time windows.
- [ ] Agent/SDK/Collector config rollback has been rehearsed.
- [ ] Change record captures complete configs and evidence.
- [ ] No credentials or sensitive data appear in reports.

## 28. Conclusion

Canary rollouts limit risk when introducing or upgrading OpenTelemetry instrumentation. Split control and canary into identifiable cohorts, hold workloads and other variables steady, and compare application SLOs, telemetry quality, and costs over matching time windows. Cohort Resource attributes must remain stable and low-cardinality; `service.name` continues identifying the logical service while agent versions are tracked separately.

Expand only when trace propagation, logs/metrics/traces data, Collector pipelines, and backend ingestion all pass requirements. Set guardrails upfront, ramp gradually, and prepare rollbacks for both the Java Agent/SDK and Collector. Rollout evidence must document what changed, what data was compared, what discrepancies remain, and why the Go/Hold/Rollback decision is justified.
