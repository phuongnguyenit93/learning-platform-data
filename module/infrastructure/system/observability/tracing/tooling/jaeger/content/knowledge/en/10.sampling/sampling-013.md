# Verifying Sampling Policies with Test Data Instead of Only Counting Traces

A sampling policy can reduce trace counts in Jaeger as expected while still keeping the wrong trace types, dropping error traces, or breaking relationships among spans. Conversely, a rising trace count does not necessarily mean sampling is working better: a service may be sending duplicate spans, a pipeline may be retrying data, or a processor may not be applying the policy as intended. Therefore, sampling cannot be evaluated solely by looking at total trace counts appearing in Jaeger.

With Jaeger v2, applications typically generate spans via the OpenTelemetry SDK, send OTLP to a Collector pipeline, and then data is processed and exported to storage. To verify a policy, prepare a test trace suite with known characteristics, define expected outcomes for each case, run it through the exact intended pipeline, and compare data at input, output, and Jaeger UI/Query. This reveals whether the policy keeps the right traces, drops unnecessary data accurately, and preserves trace integrity.

## 1. Why Trace Counts Alone Are Not Enough to Evaluate Sampling

Total trace counts reflect only part of the outcome. They cannot answer:

- Are error traces being kept or dropped by sampling?
- Are slow traces being selected per the desired latency threshold?
- Do spans of the same trace all arrive and keep proper parent-child relationships?
- Which service consumes most of the sampling budget?
- Was a trace dropped by policy or lost due to exporter, queue, receiver, or storage errors?
- Does sampling bias data across services, routes, versions, or request types?

For example, two test runs both store 1,000 traces. The first run keeps error traces and slow traces per policy; the second accidentally drops most error traces while keeping lots of health checks. Total counts match, yet sample quality is completely different.

Consequently, verification must compare **input traces against kept traces**, using known labels and traits of the test dataset. Counts are a metric to track, not a substitute for inspecting contents and outcomes across each trace group.

## 2. Defining Policies and Acceptance Criteria Before Testing

Before running tests, write down the exact policy being verified. A policy often combines multiple rules, such as:

- Sample 10% of normal traces at the head sampler.
- Keep traces with span status `ERROR` at the tail sampler.
- Keep traces with total duration exceeding 1 second.
- Drop identified noisy operations, e.g., health checks.
- Keep traces of a critical service group within a dedicated budget.
- Cap total traces or spans exported per second.

Each rule needs concrete verification criteria. Example:

| Rule | Test Data Needed | Expected Outcome |
|---|---|---|
| Ratio head sampling | Many normal traces with stable trace IDs | Kept ratio falls within defined statistical bounds |
| Keep error traces | Traces with at least one span status `ERROR` | Trace is kept if delivered completely to tail sampler |
| Keep slow traces | Traces with duration above threshold | Trace is kept; below-threshold traces follow normal policy |
| Drop health checks | Traces with health check operation/route | Only specified group is dropped |
| Parent-based sampling | Single trace traversing multiple services | Services inherit the same sampling decision |
| Traffic rate limit | Dataset with known input rate | Output rate stays within budget while honoring priorities |

Acceptance criteria should state both conditions that must hold and conditions that must not occur. For instance: "keep all error traces in fixtures that sent full spans" and "do not mis-drop normal traces simply for lacking an optional attribute." This catches both false negatives and false positives.

## 3. Building a Test Dataset with Expected Labels

A good fixture describes each trace with a test case ID, trait group, expected span count, and desired sampling decision. Do not use production data containing personal information or secrets as test fixtures.

Illustrative test manifest example:

```yaml
test_cases:
  - case_id: normal-fast-001
    service: checkout-api
    status: OK
    duration_ms: 120
    route: /orders/{id}
    expected: probabilistic

  - case_id: error-payment-001
    service: checkout-api
    status: ERROR
    duration_ms: 240
    route: /orders/{id}
    expected: keep

  - case_id: slow-inventory-001
    service: checkout-api
    status: OK
    duration_ms: 1800
    route: /orders/{id}
    expected: keep

  - case_id: health-check-001
    service: checkout-api
    status: OK
    duration_ms: 8
    route: /health
    expected: drop
```

This is a test-team-defined fixture format, not a Jaeger v2 or OpenTelemetry Collector configuration schema. The field `expected: probabilistic` means the outcome depends on sampling probability; do not require an individual trace to always appear or always vanish when the policy is probabilistic.

For each fixture, store the following details:

- Test case ID to locate the trace in results.
- Fixed or reproducible trace ID, and expected list of span IDs.
- `service.name`, operation, span kind, status, and duration.
- Parent span ID and expected span counts per service.
- Attributes used by policies, such as route, environment, or business type.
- Expected sampling decision: keep, drop, or probabilistic.
- Conditions confirming the full trace reached the Collector prior to tail sampling evaluation.

Fixed trace IDs make re-running the same fixture and comparing results easy. However, if a sampler uses trace ID for probabilistic decisions, a fixed trace ID may always land on the same side of the threshold. To evaluate statistical ratios, use a diverse and sufficiently large set of trace IDs.

## 4. Designing Data Covering Critical Scenarios

Do not just generate many identical traces. The dataset must cover cases that can cause policies to decide differently:

| Fixture Group | Characteristics | What to Detect |
|---|---|---|
| Normal | No errors, low duration | Whether head/probabilistic ratio is accurate |
| Error | Server or dependency span has status `ERROR` | Whether policy keeps error traces |
| Slow | Total duration or span duration exceeds threshold | Whether latency threshold applies accurately |
| Multi-service | Trace crosses gateway, API, database, and downstream | Whether spans are complete and preserve parent-child links |
| Missing attributes | Lacks route, environment, or optional tags | Whether policy handles missing fields safely |
| Boundary values | Duration equal to, below, and above threshold | Whether comparisons use right operators and units |
| High span count | Trace has fan-out or many child spans | Whether tail sampler receives full trace |
| Late arriving | Downstream span arrives after root span | Whether `decision_wait` suffices for test data |
| Health checks | Operations configured to drop | Filter does not accidentally drop similar business requests |
| Multiple service names/versions | Same policy across differing resources | Whether budget allocation and grouping are right |

For latency policies, create at least three cases: below threshold, exactly equal to threshold, and above threshold. For status policies, test `OK`, `UNSET`, and `ERROR` as emitted by real instrumentation. For attribute policies, test valid values, unexpected values, and missing fields.

## 5. Verifying Head Sampling with a Sufficiently Large Trace Set

Head sampling decides when the root span is created. For ratio-based samplers, do not judge from a few requests. A 10% rate does not mean exactly one out of every 10 traces is kept; small-sample outcomes can deviate significantly.

Test workflow:

1. Generate a normal trace set with diverse trace IDs and sufficient volume.
2. Send that set through the intended SDK/Java agent and sampler.
3. Count traces marked sampled and traces actually arriving in Jaeger.
4. Compare the observed ratio against the configured ratio, accounting for statistical variance.
5. Repeat across multiple seeds/trace IDs or batches to avoid concluding from a single random sample.
6. Check whether downstream services inherit the parent decision or sample independently.

Given a target ratio \(p\) and \(N\) independent traces, the expected kept count is \(Np\). The approximate standard deviation of kept traces is:

\[
\sigma = \sqrt{Np(1-p)}
\]

For instance, testing 10,000 traces at a 10% rate yields an expected 1,000 kept traces; standard deviation is roughly 30. Do not flag a policy as failing simply because results are 980 or 1,025. Set acceptance intervals based on sample size and practical requirements.

More importantly, a right overall ratio does not prove the policy is unbiased. Break results down by service, route, status, version, and business group to verify critical groups are not unusually under-sampled.

## 6. Verifying Tail Sampling with Deterministic Outcomes

Tail sampling typically lends itself to fixture-based verification because you can craft traces with clear traits such as status `ERROR` or threshold-exceeding latency. When policies are configured deterministically, each case can have a concrete expected outcome.

Example test suite:

| Case | Error Span | Total Duration | Policy | Expected Result |
|---|---|---:|---|---|
| `normal-fast-001` | No | 120 ms | Keep errors/slow only | Drop |
| `error-payment-001` | Yes | 240 ms | Keep errors | Keep |
| `slow-inventory-001` | No | 1,800 ms | 1,000 ms threshold | Keep |
| `slow-boundary-001` | No | 1,000 ms | 1,000 ms threshold | Matches chosen threshold semantics |
| `health-check-001` | No | 8 ms | Drop health route | Drop |

For results to be meaningful, ensure the Collector receives all spans of each trace before the tail sampler decides. If fixtures send spans across multiple batches, check trace ID routing and wait times. A trace missing spans due to transport errors cannot be used to conclude a tail sampling policy is wrong.

With multiple Collector replicas, route spans of the same trace to the same sampler. If spans split across replicas, the error fixture may lack the `ERROR` span on the replica receiving the remaining spans; the policy can then drop the trace even when the error-keeping rule is configured properly.

## 7. Checking Trace Integrity, Not Just Keep/Drop Decisions

After a trace is kept, inspect its structure:

- Trace ID of all spans belonging to the same request must match.
- Span IDs must be unique within the trace.
- Parent span ID must reference the right parent span when parent-child links are used.
- Actual span count must match the fixture, minus any spans explicitly allowed to be dropped by policy.
- Span kinds (`SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER`) must reflect actual roles.
- Resource attributes like `service.name`, `service.version`, and environment must be consistent.
- Timestamps and durations must fall within reasonable bounds; late spans must not be dropped before the tail sampler decides.

A trace appearing in Jaeger with only its root span can still represent a failed sampling outcome if the fixture expected multiple services. Checking completeness reveals context propagation bugs, exporter drops, inconsistent routing, or overly aggressive filters dropping spans by mistake.

## 8. Cross-Checking Data at Every Stage of Jaeger v2

An end-to-end test should capture counts at multiple points:

```mermaid
flowchart LR
    A[Test fixture and expected manifest] --> B[SDK sampler]
    B --> C[OTLP exporter]
    C --> D[Jaeger v2 receiver]
    D --> E[Processors and sampling]
    E --> F[Storage exporter]
    F --> G[(Trace storage)]
    G --> H[Jaeger Query/UI]
    A --> I[Compare expected vs actual]
    H --> I
```

Data to collect:

1. **Generated:** trace/span counts produced by the fixture.
2. **Sampled at source:** traces the SDK marked sampled or chose to export.
3. **Exported:** requests/batches and spans sent by the exporter, plus retries/failures.
4. **Received:** spans accepted or refused by the Collector receiver.
5. **Processed:** spans kept or dropped by filter and sampling processors.
6. **Exported to storage:** spans/batches written successfully and failed by the storage exporter.
7. **Queryable:** trace IDs and spans searchable in Jaeger Query/UI.

Exact metric names depend on the Collector version, components, and telemetry setup. Use the actual metrics of your running build rather than assuming identical metric names across all distributions.

If generated and exported counts diverge, head sampling may be responsible. If the receiver accepts enough spans yet processors drop more than expected, inspect filter/sampling policies. If the exporter reports success yet Query finds no traces, inspect storage, retention, query backend, and time range. Stage-by-stage analysis separates intentional sampling from accidental data loss.

## 9. Example Per-Run Test Plan

A test run can follow these steps:

| Step | Action | Evidence to Save |
|---|---|---|
| 1 | Record versions of Jaeger v2, Collector, SDK/agent, and policy | Versions, config hash, run timestamp |
| 2 | Create fixtures with trace IDs and expected decisions | Manifest, input trace/span counts |
| 3 | Send fixtures over OTLP to test endpoint | Exporter results, request errors/retries |
| 4 | Collect receiver and processor metrics/logs | Accepted/refused/dropped counts, sampling decisions if available |
| 5 | Wait for tail sampler to finish decision window | Wait duration and processing state |
| 6 | Query Jaeger by trace ID | Trace presence, span counts, parent-child links |
| 7 | Compare expected vs actual | Right keep/drop, completeness, and discrepancies |
| 8 | Repeat under different loads or new policies | Results per service/group and trends |

Do not change multiple parameters simultaneously. Changing sampling ratio, tail policies, batch size, and routing all at once makes it hard to isolate causes when outcomes shift. Retain configs, versions, and manifests from each run for reproducibility.

## 10. Sample Quality Evaluation Metrics

Beyond keep rates, evaluate these metrics:

| Metric | Interpretation | Significance |
|---|---|---|
| Keep precision | Among kept traces, fraction belonging to target groups | Measures accuracy of hitting intended targets |
| Keep recall | Among traces needing retention, fraction actually kept | Detects critical traces being dropped |
| False drop rate | Fraction of traces that needed keeping yet were dropped | Measures risk of losing investigation data |
| False keep rate | Fraction of unneeded traces still kept | Measures budget-saving efficiency |
| Trace completeness | Fraction of kept traces holding all expected spans | Measures cross-service journey quality |
| Service coverage | Representation of services/routes/versions in sample | Detects under-represented groups |
| Output budget | Post-sampling traces/s, spans/s, or bytes/s | Confirms costs stay within budget |

Precision/recall metrics require expected labels from fixtures. In production, "worth keeping" labels may not be known upfront; test fixtures supply ground truth to evaluate policies prior to rollout.

## 11. Common Mistakes When Looking Only at Trace Counts

| Observation | Common Wrong Conclusion | Proper Check |
|---|---|---|
| Total traces drop by exact ratio | Sampling works flawlessly | Check error traces, slow traces, service coverage, and completeness |
| Total traces increase | Sampling improved | Check duplicate exports, retries, and whether policy was disabled |
| Error traces appear in Jaeger | All error traces are kept | Compare input error fixtures against output error traces to compute recall |
| Traces do not appear | Sampling dropped them | Check exporter, receiver, processor, storage, and query |
| A trace is kept | All spans of the trace are complete | Compare span IDs, parent IDs, and span counts against manifest |
| Overall ratio hits target | All services are sampled fairly | Break results down by service, route, version, and environment |
| Tail sampler drops trace | Policy is wrong | Verify sampler received all spans and trace was not split across replicas |

## 12. Load Testing and Regression Testing

Once policies pass with small fixtures, test behavior at near-production loads. Ramp traffic in steps while monitoring both sampling and pipeline health:

- Gradually raise traces/s to find where sampling rates shift or queues start growing.
- Increase spans per trace to stress spans/s budgets and tail sampling memory.
- Inject short bursts to test batches, retries, memory limiters, and queues.
- Throttle storage in a test environment to separate sampling drops from exporter backlogs.
- Test Collector restarts and check queues/persistent queues if configured.
- Re-run fixtures after every policy change or Jaeger/Collector/SDK upgrade.

Regression testing should compare results by case ID and policy version. A minor tweak to a filter expression, attribute name, or latency threshold can alter outcomes even if total trace volume looks similar.

## 13. Best Practices

- Write keep/drop criteria before running tests and define clear policy goals as the testing scope.
- Use synthetic fixtures containing trace IDs, span IDs, attributes, and expected decisions; never use sensitive production data.
- Cover normal, error, slow, health check, missing-field, boundary-value, and multi-service traces.
- For probabilistic head sampling, use a sufficiently large set of trace IDs and statistical intervals; never judge from a few requests.
- For tail sampling, verify the Collector receives all spans, waits the full decision window, and routes by trace ID.
- Cross-check trace IDs, span IDs, parents, kinds, attributes, and span counts to confirm completeness.
- Measure generated, sampled, exported, received, dropped, storage-written, and queryable counts; separate sampling from data loss.
- Evaluate precision, recall, false drops, completeness, and coverage across service/route groups.
- Archive manifests, policy versions, configs, and results to reproduce tests.
- Change one parameter group at a time under control, running regressions before broad rollout.

## 14. Summary

Verifying sampling requires test data with expected labels and explicit keep/drop criteria. Total trace counts only reveal output scale; they do not prove error traces are kept, unwanted traces are dropped accurately, or request spans remain complete. Build fixtures covering normal, error, slow, multi-service, missing-attribute, and boundary traces; then compare expected against actual.

For head sampling, use enough trace IDs to evaluate ratios statistically and check parent-based propagation. For tail sampling, confirm the Collector receives full spans, waits the full decision window, and routes traces to the same sampler. Finally, reconcile counts from SDK through receiver, processor, storage exporter, and Jaeger Query. Data-driven verification ensures policies meet budgets while preserving traces with real investigative value.
