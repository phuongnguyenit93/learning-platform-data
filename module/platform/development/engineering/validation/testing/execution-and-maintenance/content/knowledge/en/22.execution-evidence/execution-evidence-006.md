# Distinguishing Observed Data from Cause Speculation

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, execution evidence helps the team determine what happened in a test run, what conditions accompanied the event, and how to reproduce or verify a fix. When a test fails, logs may show a request returning HTTP 500, a query timing out, or an assertion failing. These facts are the basis for investigation; they do not automatically prove the root cause.

A common error in analysis is turning what is seen into a premature conclusion: “The database caused the failure because the log shows a timeout”, “CI is flaky because the test failed once”, or “The fix resolved the defect because the next run passed”. These statements may be true, but they are only reliable when supported by evidence and after alternative explanations have been considered.

This lesson helps distinguish **observed data**, **interpretation**, **hypothesis**, and **verified cause**. The goal is to write accurate test reports, reduce false conclusions, and enable others to verify the reasoning.

## 1. Four Levels of a Conclusion

When reading test results, separate information into four levels:

1. **Observation:** what was recorded directly from the run, such as an assertion expecting `200` but receiving `500`, or a log recording a connection timeout.
2. **Interpretation:** meaning that can be drawn from the observation in context, such as the request not completing within the configured deadline.
3. **Hypothesis:** a testable explanation, such as the database connection pool being exhausted, preventing the request from acquiring a connection.
4. **Verified cause:** a hypothesis supported by independent evidence and controlled testing, where removing or changing that factor alters the outcome as predicted.

These levels do not always progress sequentially. A hypothesis can be refuted; multiple hypotheses can coexist; or available evidence may be insufficient to conclude. When the cause is not yet verified, the report should explicitly state “undetermined” and note the missing data.

| Level | Example Statement | What Can Be Asserted? |
|---|---|---|
| Observation | `GET /orders` returned HTTP 500 at 10:14:32 UTC | That request received a 500 response according to stored logs |
| Interpretation | The order-listing flow did not complete successfully | Observed behavior did not meet expected results |
| Hypothesis | Database connection pool exhaustion prevented the query from executing | There is an investigation direction to verify |
| Verified cause | Trace shows the request waiting on the pool; increasing the limit in a test environment with controlled load eliminates the symptom, while restoring the old limit reproduces the failure | There is evidence supporting causality within the tested scope |

Do not use the term “root cause” just because a hypothesis sounds plausible or matches past experience. If evidence only partially supports it, scope the conclusion to what was tested.

## 2. What Does Observed Data Consist Of?

Observed data consists of traceable artifacts from a specific run. They may be collected automatically or recorded by an operator.

| Evidence Type | Observable Content | What Must Be Retained |
|---|---|---|
| Test result | Pass/fail, assertions, expected/actual, test ID | Test name, test version, original report |
| Application log | Events, log level, request ID, errors, and stack traces | Timestamp, log source, context, and order |
| Metrics | CPU, RAM, latency, connection counts, queue depth | Units, sampling interval, source, and measurement scope |
| Distributed trace | Spans, timings, relationships between services | Trace ID, span ID, parent, timestamp, and status |
| HTTP/network capture | Requests, responses, status, allowed headers, connection timing | Endpoint, request ID, timestamp, and data masking policy |
| Screenshot/video | UI state, error messages, observed behavior | Test ID, timestamp, browser, and executed steps |
| Artifacts and config | Build, image, report, manifest, dependency versions | Checksum or immutable identifier, commit, and relevant config |
| Environment data | OS, runtime, worker, seed, timezone, locale | Source, timestamp, and applicable scope |

Some data are direct measurements; others are aggregated or transformed results. For example, logging an event is a trace of the recorded event, whereas a p95 percentile is a value calculated from a sample set using a specific method. Both are useful, but their source and how they were generated must be stated.

## 3. Distinguishing Events, Correlation, and Causation

Two events occurring close together in time do not mean one caused the other. If CPU spikes simultaneously with test failures, high CPU could be the cause, an effect, or merely a co-occurring factor due to background load.

Example: at 10:14, request count increases, CPU rises, and a group of tests time out. There are at least several possible explanations:

- Request load saturates CPU, causing the application to process slowly.
- An external dependency responds slowly, keeping requests open longer and increasing thread counts.
- Another job running on the same runner causes CPU contention.
- A recent change increases retry counts, simultaneously raising load and processing time.
- A component's clock or timing mechanism has drift.

To evaluate causality, examine at least:

- **Temporal order:** did the suspected causal factor occur before the effect? Are recorded times across systems synchronized?
- **Plausible mechanism:** is there a concrete technical path from that factor to the failure, e.g., requests holding connections until the pool is exhausted?
- **Linking evidence:** do logs, metrics, and traces share a request ID or trace ID to connect the events?
- **Confounding factors:** are background load, config changes, other jobs, or other dependencies affecting it simultaneously?
- **Controlled testing:** when changing only the suspected factor, does the outcome change as predicted?
- **Reproducibility:** can the phenomenon be recreated under the recorded conditions?

Correct temporal order is a necessary condition for many types of causes, but insufficient to prove causality. Changing a parameter and seeing a test pass is also insufficient if environment, data, or background load changed at the same time.

## 4. Example: Does a Timeout Prove the Database Is the Cause?

Suppose test `should_list_orders` fails. The report records:

```text
Test: should_list_orders
Expected status: 200
Actual status:   500
Request ID:      req-7f21
Observed at:     2026-12-11T03:14:32.410Z
Duration:        5002 ms
```

Application logs at the same time contain the line:

```text
WARN request=req-7f21 operation=listOrders
     message="database query deadline exceeded"
```

These data prove that the request received HTTP 500, took about five seconds, and logged a warning about the query deadline. They do not prove the database is the root cause. The query might be slow, the connection pool might be exhausted, the network to the database might be interrupted, the query might be locked, or the timeout might be set lower than necessary.

The investigating team can perform:

1. Look up the trace by `req-7f21` to see which span took the time.
2. Cross-check connection pool metrics, connection acquisition wait times, query latency, and lock counts during that exact window.
3. Inspect database logs and supporting service statuses from the same run.
4. Reproduce on the same commit, data, configuration, and recorded load.
5. Vary only the suspected factor in a test environment, such as pool size or query, and re-measure.
6. If possible, restore the initial conditions to confirm the failure reappears.

If the trace shows the request waiting nearly the entire deadline to acquire a connection, metrics show the pool reached its limit, and generating competing load reproduces the error, the pool exhaustion hypothesis is strongly supported. If there is only a query timeout log without pool data or traces, the report should keep the conclusion at: “request timed out during database operation; specific cause undetermined”.

## 5. Qualities of Good Evidence

Not every log or screenshot has equal value. Useful evidence needs the following characteristics:

### 5.1. Clear Provenance

Specify whether the evidence came from the test runner, application, database, proxy, browser, or tester. Note the tool or system version generating the data if it affects interpretation. Avoid transcribing information across multiple layers without keeping the original.

### 5.2. Timestamps and Linking Identifiers

Use timezone-aware timestamps, preferably stored in UTC for cross-system correlation. Record request ID, trace ID, test ID, run ID, commit SHA, and worker ID. If runner and service clocks can drift, note the offset or authoritative time source.

### 5.3. Sufficient Context

A single error line is rarely enough. You need to know preceding test steps, inputs, configuration, environment, data state, and events immediately before/after the failure. For metrics, include units, sampling interval, and scope (process, container, host, or cluster).

### 5.4. Verifiable Integrity

Preserve original reports, immutable artifacts, or checksums when appropriate. Avoid editing raw logs to make them easier to read; if filtering is needed, keep the original or document how it was filtered. Clearly state whether data has been masked, truncated, or transformed.

### 5.5. Reproducible Within a Defined Scope

Record commit, dependencies, seed, command, worker count, configuration, and service versions sufficiently for others to retry. Not every bug is reproducible, especially load- or timing-dependent ones, but attempted conditions and attempt counts must be recorded.

### 5.6. Explicitly Stated Limitations

A screenshot only shows UI state at capture time and cannot prove with certainty which request caused that state without network logs or request IDs. A one-minute average CPU metric may miss brief spikes lasting a few seconds. Reports should state what the evidence cannot prove.

## 6. Collecting Evidence During Execution

Design collection before running tests, especially for long suites or intermittent failures. Collecting after a failure occurs may miss ephemeral data that has already rotated or been deleted.

Before the run, record:

- Run ID, commit, branch, build ID, and test suite version.
- Runner/worker, OS, runtime, dependencies, configuration, and service images.
- Data seed, migrations, fixtures, timezone, locale, and worker count.
- Execution command, arguments, timeouts, and retry policy.
- Start time and versions of supporting services.

During the run, collect:

- Individual test results and expected/actual values on assertion failures.
- Structured logs with timestamp, severity, component, and correlation ID.
- Required metrics such as CPU, RAM, latency, queue depth, and connection pools.
- Traces or network records for multi-service flows.
- Screenshots/videos for UI tests at key steps or on failure.
- Runner events such as job cancellation, out-of-memory, connection loss, or timeouts.

After the run, save the summary report, raw logs, artifacts, retry results, list of skipped tests, and cleanup status. Ensure the summary report links to detailed evidence rather than storing only a pass/fail status.

## 7. Do Not Let Evidence Collection Alter the Measured Behavior

Instrumentation can affect the system. Excessive logging increases I/O; trace sampling can miss rare requests; screenshots/videos slow down UI tests; debug mode can alter timeouts or execution scheduling.

To minimize impact:

- Choose an appropriate log level and avoid logging large payloads on every request.
- Use deliberate sampling and explicitly state the sampling rate.
- Enable extra debug mode during investigation, but compare with a baseline run to know whether instrumentation had an effect.
- Record collection start/end times and instrumentation configuration.
- Avoid setting breakpoints or adding sleeps in runs used to measure performance.
- If enabling tracing changes load, use the same trace configuration when comparing runs.

When detailed evidence is needed for a rare bug, increase observability in a separate reproduction run. Do not mix those results with performance baselines without flagging the difference.

## 8. Formulating and Testing Hypotheses

A good investigation process starts from multiple competing hypotheses, not just a single initial explanation.

Example where tests only fail on CI:

| Hypothesis | Evidence to Look For | Discriminating Experiment |
|---|---|---|
| Runner lacks memory | Memory peak, OOM event, container exit code | Run with a different RAM limit while keeping other conditions constant |
| Order-dependent tests | Execution schedule, mutated data, shared fixtures | Run the test in isolation and invert order in the same environment |
| Inconsistent dependencies | Lockfile, package manager, actual installed versions | Clean install from lockfile in both environments |
| Timeout due to slow service | Traces, latency, service logs, and background load | Measure against a stable service or under controlled load |
| Timezone/locale mismatch | Environment manifest, timestamps, and formatting | Run the same test with pinned timezone/locale |

Experiments should change one primary factor at a time. Keep commit, test, data, services, and background load constant when testing a hypothesis. If multiple factors must change together, results may show better system behavior, but it is hard to tell which factor made the difference.

Where possible, use a control group or baseline run. For example, run the same test with the current pool limit and another limit, keeping request count and data identical. Repeat enough times to distinguish trends from random variance. For rare bugs, record attempt count and observation rate rather than claiming the bug vanished after a single pass.

## 9. Diagram from Observation to Conclusion

```mermaid
flowchart TD
    A[Test fails] --> B[Collect raw evidence]
    B --> C[Write observations with timestamps and IDs]
    C --> D[Interpret in context]
    D --> E[Propose multiple hypotheses]
    E --> F[Select discriminating evidence]
    F --> G[Controlled experiment]
    G --> H{Do results support hypothesis?}
    H -->|No| I[Refute or adjust hypothesis]
    I --> E
    H -->|Yes, but insufficient| J[Collect more evidence]
    J --> F
    H -->|Yes and reproducible| K[Scope the conclusion]
    K --> L[Record verified cause and conditions]
    L --> M[Verify fix with regression test]
```

The diagram emphasizes that conclusions must follow verification. If data is insufficient to distinguish hypotheses, the accurate outcome is “undetermined”, accompanied by the next steps to take.

## 10. Template for Recording Observations and Hypotheses

When filing a defect or test incident report, separate facts from inferences. You can use the following template:

```markdown
## Run Information
- Run ID:
- Commit SHA:
- Test ID / suite:
- Runner / OS / runtime:
- Dependency / service versions:
- Command and parameters:
- Seed / worker / timezone:

## Observed Results
- Expected:
- Actual:
- Timestamp (UTC):
- Request ID / Trace ID:
- Log, report, screenshot or artifact:

## Interpretation
- Which behavior did not meet requirements?
- What evidence supports this interpretation?

## Cause Hypotheses
- Hypothesis A:
- Hypothesis B:
- Missing evidence:

## Verification
- Changed factor:
- Conditions held constant:
- Attempt count and results:
- Supported / refuted hypothesis:

## Conclusion and Limitations
- Verified cause or undetermined:
- Tested environment scope:
- Remaining risks:
- Next steps / owner:
```

Example of good writing:

> Observation: in 3/20 runs on the Linux runner, test `create_invoice` received HTTP 503 after about 5 seconds. All three had the same service error code and distinct request IDs; traces show the span calling the payment sandbox ended with a timeout. Current hypothesis: the payment sandbox is responding slowly. There is insufficient evidence to conclude this is the sole cause because runner load and sandbox history have not yet been cross-checked. Next step: re-run with the same commit and seed, and cross-check sandbox-side traces.

This example preserves the observation, frequency, scope, and hypothesis, while explicitly stating what remains unknown. It helps the recipient continue investigating without having to dismantle an overclaimed conclusion.

## 11. Avoiding Common Reasoning Errors

| Reasoning Error | Why It Is Unreliable | Better Phrasing or Verification |
|---|---|---|
| Correlation treated as causation | Two events may both be caused by a third factor | Find mechanism, linking traces, and discriminating tests |
| Single pass proves fix | The bug may be intermittent or failure conditions did not occur | Repeat under reproduction conditions and run related regressions |
| Single fail proves test is flaky | Could be a consistently reproducible defect or infrastructure failure | Repeat, pin inputs, and classify based on evidence |
| No error line in logs means no error | Logs may be missing, sampled, filtered, or lost on job exit | Check collection config, reports, traces, and other sources |
| Stack trace pinpoints root cause | Stack trace usually shows only where the error was detected | Trace data flow and dependencies upstream of the failure point |
| Passing locally means CI is wrong | Environment, data, and load may differ | Compare manifests and reproduce on the same commit/config |
| Retry pass means the error is gone | Retry may simply encounter more favorable conditions | Preserve initial failure, retry rate, and per-attempt conditions |
| Increasing timeout fixes defect | May mask deadlocks, overload, or performance degradation | Measure step timings and find the actual wait point |

Avoid absolute language like “definitely”, “always”, or “the sole cause” when evidence only covers a few runs or one environment. Use specific scoping: “in 20 runs on runner X”, “at commit Y”, “with seed Z”, or “during the observed window”.

## 12. Protecting Data and Evidence Integrity

Test evidence can contain tokens, cookies, emails, customer data, SQL queries, or internal information. Collect enough to investigate, but comply with security policies and retention periods.

- Mask or strip secrets, authorization headers, session cookies, and personal information before sharing reports.
- Use synthetic or appropriately processed data in test environments.
- Restrict artifact and log access by role; do not place sensitive reports in public locations.
- Retain originals per policy when needed for investigation; log any filtering or data transformation steps.
- Use checksums or artifact identifiers when proving files have not been modified.
- Establish retention limits and deletion workflows aligned with testing purposes.

Do not alter timestamps, log contents, or test results to make evidence look more consistent. If sensitive data must be removed, create a masked copy and clearly label it as processed.

## 13. Incorporating Evidence into Defect Management and Regression Testing

A good defect needs enough information for others to confirm the faulty behavior. The description should specify conditions, reproduction steps, expected results, actual results, and evidence. The cause section should be updated according to verification level, avoiding recording hypotheses as facts.

When fixing a defect:

1. Create a regression test reproducing the incorrect behavior before fixing if possible.
2. Save initial failure evidence and reproduction conditions.
3. Implement the fix and re-run the exact failing test.
4. Run related tests to check for side effects.
5. Run on the target CI environment and keep the report linked to the fix commit.
6. Update the verified cause, limitations, and confirmation evidence in the defect.

If the original bug cannot be reproduced, document attempted conditions and why verification could not be completed. Do not close a defect solely because the current test passes in an environment different from the one where the bug was detected.

## 14. Checklist for Evaluating a Test Conclusion

- [ ] Distinguished observed data, interpretation, hypothesis, and verified cause.
- [ ] Every key observation has a source, timestamp, and linking identifier.
- [ ] Sufficient context is present: commit, test, environment, configuration, data, and resources.
- [ ] Metrics include units, sampling interval, and measurement scope.
- [ ] Raw evidence is preserved or notes exist regarding filtering/masking.
- [ ] At least one plausible alternative explanation has been considered.
- [ ] Verification experiments intentionally vary one factor while keeping others stable.
- [ ] Attempt counts, retries, and initial failure results are preserved.
- [ ] Conclusion scope matches the tested environment and run count.
- [ ] Unclear causes are recorded as undetermined, along with missing data.
- [ ] Evidence is protected and traceable from defect to run/artifact.
- [ ] Fixes are verified by regression tests and appropriate pipelines.

The quality of a test report depends on the reader's ability to distinguish what was observed from what the writer is inferring. When the team stores evidence with provenance, context, and reproducibility, and verifies hypotheses through controlled experiments, conclusions about defects become more accurate and test suite maintenance decisions rest on a solid foundation.
