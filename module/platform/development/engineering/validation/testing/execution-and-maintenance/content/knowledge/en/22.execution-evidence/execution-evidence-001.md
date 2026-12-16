# Defining Required Evidence for Each Test Type

A pass/fail result tells you whether a test met or failed a condition, but it is often not enough to explain why. When a test fails, the team needs to know which source version ran, which data and environment were used, what actions occurred, what the actual outcome was, and what evidence supports the conclusion. Storing too little makes defects hard to reproduce. Storing everything increases storage costs, makes reports hard to read, and risks leaking sensitive data.

**Defining required evidence for each test type** means selecting the minimum set of artifacts sufficient to prove the outcome, analyze deviations, and reproduce the run. The test type determines which evidence takes priority: unit tests need assertions and stack traces; API tests need sanitized requests/responses; UI tests need screenshots or traces; async tests need correlation IDs and message lifecycles; performance tests need workloads, percentiles, and resource metrics.

This lesson guides how to design evidence by test type, determine capture timing, organize manifests, collect evidence in CI/CD, protect data, and link evidence to defects. The goal is to produce contextual, readable, traceable evidence retained for an appropriate period.

After this lesson, learners will be able to:

- Distinguish between test results, logs, artifacts, metadata, and verification evidence.
- Select required evidence for unit, component, integration, API, UI, database, async, performance, security, and manual tests.
- Determine minimum required evidence, supplementary evidence, and failure-only evidence.
- Attach run ID, test ID, attempt, commit, environment, and correlation ID.
- Collect evidence at the right point in the test lifecycle.
- Create consistent manifests and directory structures.
- Upload reports/logs/artifacts in CI even when tests fail.
- Verify the completeness, integrity, and readability of artifacts.
- Redact secrets and personal data before storing or sharing.
- Link evidence to defects so others can investigate and reproduce them.

## 1. What Is Execution Evidence?

Execution evidence is data generated or recorded during a test run to prove what was tested, what happened, and whether the outcome met the expected result.

A good evidence set answers five questions:

1. **What:** Which test case, requirement, or behavior was verified?
2. **Which build:** Which source, commit, package, and configuration ran?
3. **Where:** Which environment, runner, browser, database, or service was used?
4. **How:** What actions and conditions did the test execute?
5. **Result:** Where did expected and actual diverge, and what evidence supports the conclusion?

### 1.1. Distinguishing Result, Log, and Artifact

| Component | Role | Example |
|---|---|---|
| Test result | Conclusion of the test | Passed, failed, skipped, duration |
| Assertion detail | Condition compared | Expected 201, actual 500 |
| Execution log | Execution progression | Step, timestamp, exception |
| Artifact | File generated during the run | Screenshot, trace, XML report |
| Environment metadata | Run context | Commit, OS, browser, runner |
| Diagnostic evidence | Data used for investigation | Request/response, DB state, stack trace |
| Provenance | Origin and integrity | Artifact digest, build ID, signer |

A log file is not automatically complete evidence. If a log lacks a test ID, timestamp, or build version, investigators may not be able to tell which run it belongs to.

### 1.2. Evidence Must Be Tied to a Specific Run

The same test can run many times across different commits, browsers, datasets, or configurations. Therefore, evidence must be linked to a specific execution.

An execution identifier should include:

- Run ID: CI or local run.
- Test ID: stable identifier of the test case.
- Attempt: initial try, retry, or rerun.
- Commit/build ID: source or artifact version.
- Environment: environment and configuration.
- Timestamp: start/end time with timezone.

Do not use the test name alone as the unique key for artifacts.

### 1.3. Evidence Does Not Mean Storing All Data

The goal is to store enough to prove and investigate. For example, API tests usually need status, key headers, redacted bodies, and correlation IDs; they do not necessarily need all cookies or payloads containing personal data.

Select evidence based on the investigation questions and data risk level.

## 2. Principles for Selecting Evidence

Six principles can be used to decide which artifacts to store.

### 2.1. Sufficient to Prove Expected and Actual

Evidence must show both the expected condition and the observed outcome. Recording only “assertion failed” without expected/actual increases investigation time.

Example:

- Expected: HTTP 201.
- Actual: HTTP 409.
- Context: POST /orders, test ID, request ID, and timestamp.
- Evidence: sanitized response status/body and server logs sharing the correlation ID.

### 2.2. Select by Test Type

Unit tests do not need HAR files. Performance tests cannot rely solely on screenshots. Async tests need event/job identities. Use a unified policy for metadata, but select specialized artifacts by test type.

### 2.3. Capture Close to the Event Time

Some states exist only briefly: auto-closing modals, consumed queue messages, rolled-back transactions, stopped containers, or browser page navigations. Capturing after teardown may lose evidence.

Determine capture points before writing test hooks.

### 2.4. Prioritize Reproducible Evidence

Record seeds, fixture references, configuration, browser versions, workloads, and worker counts when they affect results. You do not need to copy all data if you can store a stable reference to a versioned fixture.

### 2.5. Readable and Traceable

Artifacts need clear names, common formats, metadata, and links in the test report/defect. A file that opens cleanly but cannot be traced to a specific attempt is still weak evidence.

### 2.6. Controlled Collection

Do not enable maximum recording for all tests. Use tiers:

- **Always:** result, basic metadata, and primary report.
- **On failure:** screenshot, detailed stack trace, failing request, selective DB snapshot.
- **On retry or investigation:** trace, video, HAR, performance profile.
- **On demand:** large dumps or deep diagnostics with short retention and restricted access.

## 3. Process for Selecting Evidence for a Test

Before deciding which files to store, identify the verification goal and how failures can occur.

### 3.1. Start from Assertions and Side Effects

Read the test case and list:

- Input or fixture.
- Action performed.
- Expected result.
- Side effects to verify.
- External dependencies.
- Possible failure modes.

Example order-creation test:

- Input: product, quantity, customer fixture.
- Action: call order-creation API.
- Expected: HTTP 201, valid order ID.
- Side effect: one order is saved and one event is published.
- Failure modes: API returns 500, duplicate order, missing event, or event published twice.

From there, select response evidence, database assertions, outbox/event evidence, and correlation IDs.

### 3.2. Distinguish Required Evidence from Diagnostic Evidence

Required evidence proves the test ran and its outcome. Diagnostic evidence is collected to explain failures or investigate deeper.

| Tier | Purpose | Example |
|---|---|---|
| Required | Prove execution and outcome | Test ID, status, duration, report |
| Diagnostic | Find root cause on failure | Stack trace, screenshot, failing request |
| Deep diagnostic | Investigate hard-to-reproduce timing or races | Full trace, thread dump, HAR, performance profile |
| Audit/provenance | Identify artifact origin | Commit, image digest, checksum, signer |

### 3.3. Select Evidence by Risk

A string-formatting test may only need results and assertion details. Payment, authorization, or migration tests require deeper evidence because the impact of defects is high.

Do not use test-name importance as an excuse to store unnecessary sensitive data. High risk requires controlled evidence, not unrestricted dumps.

## 4. Evidence Matrix by Test Type

The table below is a starting point. Each project must tailor it to its framework, architecture, and data policy.

| Test Type | Required Evidence | Evidence on Failure or Investigation | Key Metadata |
|---|---|---|---|
| Unit | Test result, assertion, stack trace | Sanitized input, seed, state diff | Test ID, commit, runtime |
| Component | Result, fixture/config, service log | Dependency stub, request log, container log | Component version, fixture |
| Integration | Result, service log, dependency health | Selective DB state, trace, container logs | Service versions, topology |
| API | Method/path, status, key headers, redacted body | Request/response details, network timing, server trace | Correlation ID, API version |
| UI/E2E | Result, browser/version, screenshot on failure | Video, trace, console, network | Browser, viewport, test data ref |
| Database | Query/assertion result, SQLState | Transaction/lock evidence, row state, migration log | DB engine/version, isolation |
| Async/message | Job/event ID, state, result, correlation ID | Filtered payload, retry/DLQ, consumer log | Topic/queue, partition/offset |
| Performance/load | Workload, duration, percentiles, error rate | Raw samples, resource metrics, profiler | Runner size, target version |
| Security | Scanner/version, finding ID, severity, rule | Sanitized reproduction, affected component | Commit, ruleset, artifact digest |
| Manual/exploratory | Steps, expected/actual, environment | Screenshot/video, console/network | Tester, timestamp, build |
| Regression/visual | Baseline/actual/diff | Trace and viewport metadata | Baseline version, browser |
| CI orchestration | Stage result, exit code, dependency state | Job log, runner diagnostic, artifact upload result | Pipeline/run ID, attempt |

### 4.1. Matrix by Collection Condition

| Artifact | Always Store? | Only on Failure? | On Deep Investigation? |
|---|---|---|---|
| Test result and duration | Yes | - | - |
| Commit/build/environment metadata | Yes | - | - |
| Stack trace | When test fails | Yes | Yes |
| Screenshot | For UI per policy | Usually yes | Yes |
| Video | Not necessarily | Per flaky/UI policy | Yes |
| Browser trace/HAR | Not necessarily | Per test suite | Yes |
| Filtered API request/response | Per API policy | Yes | Yes |
| DB dump | No | Not by default | Selected data subset only |
| Thread dump/profiler | No | Per timeout policy | Yes |
| Raw performance samples | Per load test policy | - | Yes |
| Security report | Yes for mandatory scans | - | Access-restricted details |
| Cleanup result | When creating resources | When cleanup fails | Yes |

## 5. Evidence for Unit Tests

Unit tests typically run fast and have narrow scope. Evidence should focus on assertions, exceptions, and inputs sufficient to reproduce.

### 5.1. Minimum Evidence Set

- Test class and test method.
- Pass/fail/skipped status.
- Expected and actual on assertion failure.
- Exception type, message, and stack trace.
- Duration.
- Commit/build ID and runtime version.
- Sanitized parameters or fixture references.

### 5.2. XML Test Reports

JUnit XML is a common format for CI to aggregate test results. With Maven Surefire, reports are typically in `target/surefire-reports/`; integration tests run via Failsafe typically have reports in `target/failsafe-reports/`. With Gradle, XML test results are typically under `build/test-results/`.

Do not assume every framework generates identical XML. Verify the schema and how the CI parser interprets skipped, failure, and error states.

### 5.3. Assertion Details

An assertion should clearly provide expected and actual values:

~~~java
assertEquals(
    "APPROVED",
    payment.status(),
    "Payment status should reflect the accepted authorization"
);
~~~

If a test uses parameterized inputs, the report should identify the invocation or argument set. Avoid logging entire objects that might contain tokens or personal data; log only the fields relevant to the assertion.

### 5.4. Randomized/Property-Based Tests

If a test generates random inputs, record the seed and generator details:

- Seed.
- Number of iterations/property trials.
- Shrunk/minimized counterexample if supported by the framework.
- Generator/framework version.
- Sanitized input causing the failure.

Do not save only the seed if the generator depends on version or execution order. Also record the version so it can be re-run under identical conditions.

### 5.5. Coverage as Supplementary Evidence

Coverage shows which code executed, not whether assertions properly verified behavior. Store coverage reports by commit and test suite, but do not use coverage percentages to replace test results or assertion quality.

## 6. Evidence for Component and Integration Tests

Component/integration tests verify multiple collaborating parts, so evidence must show dependency state and service boundaries.

### 6.1. Minimum Evidence Set

- Test result and assertion details.
- Component/service versions.
- Dependency versions or container images.
- Test configuration and fixture references.
- Service logs around the test timestamp.
- Health/readiness state of dependencies.
- Correlation ID or request ID.
- Resource cleanup results.

### 6.2. Contextual Service Logs

Logs need timestamp, severity, service name, version, and correlation ID. If multiple services participate, save logs per service or link to a log backend.

Do not collect all logs from a shared environment without filtering by time window or request ID; doing so bloats reports and can pull other users' data into artifacts.

### 6.3. Container and Dependency Evidence

When using containerized test environments, you can store:

- Image name and digest.
- Container start/health status.
- Startup logs.
- Exit code and termination reason.
- Required port mappings.
- Service configuration with secrets stripped.

You do not need to save the entire container filesystem if logs and image digests suffice for reproduction.

### 6.4. Integration Contracts

When tests verify service-to-service interactions, evidence should show:

- What the consumer sent at the contract level.
- What the provider returned.
- Which schema/version was used.
- Status and timing.
- Correlation ID.
- Contract validation result.

Payloads should be redacted and restricted to relevant fields.

## 7. Evidence for API Tests

API tests must prove requests conform to contracts and responses/side effects match expectations. Evidence must be detailed enough to distinguish client, gateway, service, and dependency failures.

### 7.1. Minimum Evidence Set

- HTTP method and path with sensitive secrets/queries stripped.
- API version or content type.
- Status code.
- Key headers such as Location, ETag, Retry-After, or correlation ID.
- Redacted response body or relevant assertion fields.
- Duration/timing.
- Request ID or trace ID.
- Test ID and attempt.

### 7.2. Selective Request/Response Capture

Example API manifest:

~~~json
{
  "method": "POST",
  "path": "/api/v2/orders",
  "status": 201,
  "content_type": "application/json",
  "correlation_id": "corr-test-1842",
  "duration_ms": 146,
  "assertions": {
    "order_id_present": true,
    "status": "CREATED"
  },
  "body_capture": "redacted-summary"
}
~~~

This is an illustrative example, not an actual payload. Store fields needed for verification rather than storing every request/response body by default.

### 7.3. Sensitive Headers

Do not store intact:

- Authorization.
- Cookie/Set-Cookie.
- Access/refresh tokens.
- API keys.
- Signed URLs.
- Session identifiers.

You may store the header name and a redacted status to prove the header was present without exposing its value.

### 7.4. HTTP Errors and Network Failures

Distinguish 4xx/5xx responses from errors where no response was received. Request timeouts, DNS failures, connection resets, and HTTP 500 are different event types. Evidence should record the failure type, timing, and status if available.

### 7.5. API Side Effects

For APIs that create or update data, a successful response does not prove side effects are correct. Save assertions on the created resource, related record counts, or emitted events. Retrieve only selective data via test APIs/repositories—do not dump entire tables.

## 8. Evidence for UI and End-to-End Tests

UI tests need to record what the user sees and the interaction sequence leading to the outcome.

### 8.1. Minimum Evidence Set

- Test ID, failing step/action.
- Browser name/version.
- OS, viewport, device scale factor.
- Screenshot at the point of failure.
- Console/page error summary.
- Relevant failing requests/responses.
- Trace or video per policy.
- Sanitized test data reference and account alias.

### 8.2. Screenshots

Screenshots are suited for layout, content, modals, toasts, validation messages, and element states. Clearly record whether the screenshot is viewport, full-page, or element-level. For visual regression, keep baseline, actual, and diff alongside browser/viewport metadata.

### 8.3. Videos and Traces

Videos show the sequence of interactions; traces show actions, timings, DOM snapshots, and network events. Save them when analyzing animations, race conditions, locator timeouts, or transient glitches.

Close the browser context properly so recorders flush completely. Each retry needs a separate artifact path.

### 8.4. Browser Console and Network

Collect JavaScript exceptions, console errors, request failures, and error HTTP responses. Do not treat every console warning as a defect; preserve severity and source URL so investigators can triage.

### 8.5. Screenshots Do Not Replace State

A screenshot only shows the UI at a single point in time. To know which request caused that state, link the screenshot to trace/network evidence using the same test ID, timestamp, and correlation ID.

## 9. Evidence for Asynchronous and Message-Driven Tests

Async tests often have a gap between the initiating request and the final outcome. Storing only the initial response may not prove the job completed.

### 9.1. Minimum Evidence Set

- Operation/job ID.
- Correlation ID.
- Message ID or event ID.
- Queue/topic/subscription.
- Job state timeline.
- Consumer result and retry count.
- Expected/actual event or state.
- Enqueue, consume, and complete timestamps.
- Cleanup or message disposition result.

### 9.2. Message Lifecycle

For message brokers, evidence may include:

- Producer publish result.
- Topic/queue and routing key.
- Partition/offset if provided by the platform.
- Consumer group/subscription.
- Delivery attempt.
- Ack/nack or disposition.
- Dead-letter routing if applicable.
- Consumer logs linked by correlation ID.

Do not store full payloads if only message ID, schema version, and a few assertion fields are needed. Redact personal data and secrets.

### 9.3. Eventual Consistency

If a test waits for an eventual state, record:

- Initial state.
- Polling checkpoints or received events.
- Deadline/timeout.
- Final state.
- Total completion time.
- Number of retries or redeliveries.

This helps distinguish jobs that genuinely failed to finish from tests that timed out too early.

### 9.4. Duplicates and Idempotency

When testing duplicate events or retries, store the event ID, sanitized idempotency key, delivery count, and count of recorded side effects. Do not store secret keys or tokens used for authentication.

### 9.5. Dead-Letter Queues

If a message enters a DLQ, record the DLQ reference, reason, delivery count, consumer version, and correlation ID. Payloads must be protected under the same data policy as the original queue.

## 10. Evidence for Database and Transaction Tests

Database tests must prove data states before/after and transaction outcomes.

### 10.1. Minimum Evidence Set

- DB engine and version.
- Schema/migration version.
- Test ID and fixture reference.
- SQLState/error code on failure.
- Isolation level.
- Transaction outcome: commit/rollback.
- Assertions on row counts or relevant fields.
- Lock/deadlock evidence if testing concurrency.
- Cleanup result.

### 10.2. Selective State Capture

Store record keys, asserted states, and timestamps. Avoid dumping the entire database. For sensitive data, store hashes or references if actual values are not needed for investigation.

Example:

~~~json
{
  "entity": "orders",
  "test_reference": "order-test-1842",
  "before": {
    "matching_rows": 0
  },
  "after": {
    "matching_rows": 1,
    "status": "CREATED"
  },
  "transaction": "COMMITTED"
}
~~~

### 10.3. Transaction Rollback

If a test verifies rollback, evidence must show:

- The transaction started.
- The operation causing the failure.
- SQLState or exception.
- The transaction rolled back.
- The record does not exist or state did not change after rollback.

Recording only “rollback expected” without asserting post-rollback state is insufficient.

### 10.4. Concurrency and Locks

For deadlock/locking tests, record:

- Transaction/test ID.
- Order of operations.
- Isolation level.
- Lock wait duration.
- Deadlock victim or SQLState.
- Database log/diagnostic reference.
- Worker count and timestamp.

Do not save large snapshots or queries containing sensitive data unless necessary.

### 10.5. Migration Tests

Evidence should record schema versions before/after, migration identifiers, execution logs, checksums, and validation results. If a migration fails, retain the error log and schema state to show whether rollback/repair completed.

## 11. Evidence for Performance and Load Tests

Performance tests require quantitative evidence and workload descriptions. A single average figure is insufficient for evaluation.

### 11.1. Minimum Evidence Set

- Test plan/workload profile.
- Warm-up duration and measurement window.
- Number of virtual users or request rate.
- Ramp-up, duration, and think time.
- Throughput.
- p50, p90, p95, p99 latency.
- Error rate and timeout count.
- CPU, memory, network, and database metrics.
- Target system version/configuration.
- Runner size and load generator version.

### 11.2. Results Must Be Tied to Workload

For example, a p95 latency of 400 ms is only meaningful when you know the endpoint, concurrency, request mix, measurement duration, and environment. Two runs with different workloads cannot be compared directly.

### 11.3. Raw Samples and Summaries

Store summaries for quick review and raw samples in a location with appropriate access permissions for deep analysis. Raw data can be large; use separate retention and store references rather than embedding into the test report.

### 11.4. Resource Metrics

Collect metrics for both client and server:

- Load generator CPU and memory.
- Service CPU, heap, GC, and thread pool.
- Database connections, query latency, and lock wait.
- Network throughput and packet/error metrics.
- Queue lag if the workload includes async processing.

If the load generator saturates, results do not accurately reflect the target's capacity.

### 11.5. Baselines and Regressions

Store baseline version, commit, environment, workload, and tool version. When comparing, record absolute and percentage deltas. Do not flag failures based solely on a single percentile if sample size is too small or environmental variance is high.

## 12. Evidence for Security and Compliance Tests

Security evidence must suffice to verify findings while avoiding leaking secrets or providing unnecessary exploit details.

### 12.1. Minimum Evidence Set

- Scanner/tool and version.
- Ruleset/signature database version.
- Scanned commit or artifact digest.
- Finding ID, severity, and confidence.
- Affected component/file/endpoint.
- Rule/CWE/CVE reference where applicable.
- Timestamp and scan profile.
- Policy gate result.

### 12.2. Traceable Findings

Each finding should have a stable identifier, triage status, owner, and disposition. If a finding is waived, record the justification, approver, and expiration date.

### 12.3. Sanitized Reproduction

Store reproduction descriptions at a safe level, sanitized inputs, and necessary evidence. Do not store credentials, private keys, tokens, or real data in reports. Do not include detailed exploit payloads beyond what is needed to verify the finding.

### 12.4. An Unexecuted Scan Differs from a Passing Scan

If a scanner times out, lacks credentials, or fails to download its ruleset, the status is scan incomplete/error. Never treat having zero findings from an incomplete scan as a pass.

### 12.5. Provenance

For artifacts requiring origin control, store image/package digests, build IDs, signature verification results, and artifact build sources. This identifies the exact artifact that was tested and scanned.

## 13. Evidence for Manual and Exploratory Tests

Manual tests must clearly record who executed them, the environment, and steps so others can repeat them.

### 13.1. Minimum Evidence Set

- Test case or charter.
- Tester/owner or alias.
- Build/version.
- Environment/browser/device.
- Preconditions and test data reference.
- Executed steps.
- Expected and actual.
- Result and timestamp.
- Defect ID if failed.

### 13.2. Steps Must Be Specific

Each step should describe a repeatable action. Avoid vague entries like “perform checkout” without input data and preconditions.

### 13.3. Screenshots and Videos

Use screenshots to capture key states and videos when interaction sequences need observation. Tag each image/video with the step number or timestamp so readers do not have to guess which step it illustrates.

### 13.4. Exploratory Charters

For exploratory testing, record:

- Goal/charter.
- Scope and boundaries.
- Session duration.
- Areas explored.
- Scenarios or heuristics used.
- Observations and open questions.
- Related defects and evidence.

Do not force exploratory testing into a rigid step list, but still document the journey sufficiently to share findings.

## 14. Evidence for Regression and Flaky Tests

Regression tests must prove previously working behavior remains intact. Flaky tests must preserve attempt history to distinguish genuine defects from test or environment instability.

### 14.1. Regression Evidence

- Test ID and requirement reference.
- Verified baseline/version.
- Current commit/build.
- Expected/actual.
- Test result and duration.
- Artifact diff if visual regression.
- Relevant dependency/config changes.

### 14.2. Per-Attempt Flaky Evidence

Each attempt needs its own directory and should store:

- Attempt number.
- Start/end timestamps.
- Worker/shard.
- Random seed.
- Browser/runner metadata.
- Failure reason.
- Screenshot/trace/log.
- Retry decision and final outcome.

Do not overwrite the initial failure with artifacts from a passing retry.

### 14.3. Distinguishing Flaky from Recovered

If the first attempt fails and a retry passes, policy may mark the final status as recovered. However, the test still shows signs of flakiness. Store the initial failure, retry count, and recurrence rate for tracking.

### 14.4. Test Order and Parallelism

When failures occur only in parallel suites, record worker count, shard ID, test order if available, namespace, and resource contention. This data helps investigate shared state and race conditions.

## 15. Evidence Capture Timing in the Test Lifecycle

Capturing at the wrong time can lose critical state or produce incomplete artifacts.

### 15.1. Before, During, and After the Test

| Timing | Evidence | Purpose |
|---|---|---|
| Before test | Build/environment/fixture reference | Know input conditions |
| At start | Test ID, attempt, timestamp | Identify execution |
| During test | Actions, requests, events, metrics | Record necessary progression |
| On assertion failure | Expected/actual, screenshot, stack trace | Preserve failure state |
| Before teardown | Selective DB state, console, trace | Capture evidence before state disappears |
| After teardown | Cleanup result, final status | Confirm resource reclamation |
| End of job | Test report, manifest, artifact upload result | Aggregation and traceability |

### 15.2. Preserve Evidence Before Cleanup

If teardown deletes records, purges queues, or closes browsers, capture must happen before those actions. You can save a filtered snapshot first and then run cleanup.

Do not delay capture until the end of the suite if state can be modified by other tests.

### 15.3. Do Not Let Capture Errors Mask Test Failures

If screenshot or log collection fails, preserve the original exception and record the capture error separately. The report should have two fields:

- Test outcome.
- Evidence collection outcome.

For example, a failed test whose screenshot capture also failed must still be reported as a test failure, accompanied by an evidence-incomplete notice.

### 15.4. Verify Artifacts Have Flushed

Some artifacts only finalize after closing a context/process or stopping a recorder. Verify files exist, have reasonable sizes, and can be opened before uploading.

## 16. Manifests and Evidence Storage Structure

A manifest is an inventory of artifacts for a run. It helps CI, defect trackers, and investigators locate the right evidence.

### 16.1. Directory Structure

Example:

~~~text
artifacts/
  run-CI-1842/
    api/
      orders.create/
        attempt-1/
          result.json
          request-summary.json
          response-summary.json
          service-log.txt
          manifest.json
    ui/
      checkout.submit/
        attempt-1/
          result.json
          screenshot-failure.png
          trace.zip
          browser-console.json
          manifest.json
    performance/
      checkout-load/
        attempt-1/
          summary.json
          raw-samples.csv
          resource-metrics.csv
          manifest.json
~~~

The structure above is an example. Directory names must be safely normalized and free of emails, tokens, or personal data.

### 16.2. Common Metadata

Each manifest should contain:

| Field | Purpose |
|---|---|
| run_id | Overall run |
| test_id | Stable test case |
| test_type | Unit/API/UI/async/performance... |
| attempt | Attempt number |
| commit/build_id | Source or artifact version |
| environment | Environment |
| runner | OS, image, CPU/RAM |
| started_at/finished_at | Timestamps with timezone |
| result | Pass/fail/skipped/canceled |
| failure_category | Assertion, timeout, infrastructure... |
| data_reference | Sanitized fixture/namespace |
| correlation_id | Link services/events |
| artifacts | List of files and evidence types |

### 16.3. Sample Manifest JSON

~~~json
{
  "run_id": "CI-1842",
  "test_id": "orders.create",
  "test_type": "api-integration",
  "attempt": 1,
  "commit": "7f3a2c1",
  "environment": "staging-test",
  "started_at": "2026-12-11T04:30:00Z",
  "finished_at": "2026-12-11T04:30:01Z",
  "result": "FAILED",
  "failure_category": "unexpected-http-status",
  "correlation_id": "corr-test-1842",
  "data_reference": "fixture-orders-v4",
  "artifacts": [
    {
      "type": "test-report",
      "path": "result.json"
    },
    {
      "type": "api-response-summary",
      "path": "response-summary.json"
    },
    {
      "type": "service-log",
      "path": "service-log.txt"
    }
  ]
}
~~~

Do not place raw credentials, cookies, or full production payloads into the manifest. Timestamps, commits, and artifact paths must come from actual executions.

### 16.4. Checksums and Integrity

For important or long-retained artifacts, compute checksums such as SHA-256 and record them in the manifest. Checksums help detect files altered or corrupted in transit. They do not prove content correctness; preserve artifact provenance and access controls.

### 16.5. Do Not Embed Large Artifacts into Reports

Reports should contain references to videos, traces, HAR files, or raw performance data. Avoid embedding large files into HTML/XML reports, which slows parsers and makes reports hard to load.

## 17. Collecting Evidence in CI/CD

CI must ensure artifacts are saved even when the test command fails.

### 17.1. Separate Test Outcome from Upload Outcome

The pipeline should report separately:

- Test command result.
- Report generation result.
- Artifact validation result.
- Artifact upload result.
- Cleanup result.
- Pipeline gate result.

A successful upload does not make a failing test pass. A failed upload must also not mask the original test failure.

### 17.2. Upload When a Job Fails

GitHub Actions example:

~~~yaml
- name: Run tests
  run: ./mvnw -B verify

- name: Upload test evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-evidence
    path: |
      target/surefire-reports/
      target/failsafe-reports/
      artifacts/
    if-no-files-found: ignore
    retention-days: 7
~~~

This is an illustrative example. Set retention per organizational policy and restrict access to artifacts containing logs or payloads.

### 17.3. Artifact Paths Must Be Explicit

Each job should upload its exact output directories. Do not use overly broad wildcards that could accidentally pick up secret files or workspace caches.

If a directory does not exist because tests failed early, explicitly record the artifact as missing rather than concluding the test generated no errors.

### 17.4. Aggregation Jobs

An aggregation job can:

- Download reports from shards.
- Validate manifests.
- Generate summaries.
- Identify missing artifacts.
- Link run IDs and defects.
- Calculate completeness metrics.

The aggregation job must preserve the original test/gate status. Never turn a failed run into a pass simply because the aggregation step succeeded.

### 17.5. Retention by Evidence Type

Result metadata can be kept longer than videos/HAR files. Raw performance samples, browser traces, and network captures may have shorter retention due to storage size or sensitive data.

## 18. Evaluating Evidence Quality

Evidence must not merely exist. It must be accurate, sufficient, readable, and linkable to the test.

### 18.1. Evidence Completeness

Define the mandatory artifact set by test type. Example:

- Unit failure: result + stack trace + test ID.
- API failure: result + status + response summary + correlation ID.
- UI failure: result + screenshot + browser metadata.
- Async failure: result + job/event ID + timeline.
- Performance run: workload + percentiles + error rate + resource metrics.

Calculate completeness against policy rather than counting file totals.

### 18.2. Evidence Validity

Verify:

- Files exist and have reasonable sizes.
- Formats open cleanly.
- No metadata is missing.
- Timestamps are valid.
- Artifacts match the right attempt.
- Contents are not truncated.
- Correlation IDs match between test and logs.
- Checksums match if present.

### 18.3. Evidence Relevance

Artifacts must support the investigation questions. A multi-hour system-wide log may contain data but little relevance. Prioritize exact time windows and identifiers.

### 18.4. Evidence Integrity

Preserve provenance, timestamps, and checksums when needed. Avoid modifying original artifacts; if redaction is required, create a separate sanitized copy and record its relationship to the original per policy.

### 18.5. Evidence Collection Failures

Record capture failures as a distinct status. Example:

- Test failed, screenshot missing.
- Test passed, report upload failed.
- Test timed out, runner lost so logs are incomplete.
- Security scan incomplete due to ruleset download error.

This helps the team distinguish product/test defects from evidence pipeline defects.

## 19. Data Protection and Retention Management

Execution evidence can contain more sensitive data than expected. Apply data minimization before writing, not only after uploading.

### 19.1. Data Requiring Protection

- Passwords, tokens, API keys, cookies, and sessions.
- Emails, phone numbers, addresses, and personal identifiers.
- Payment data and customer records.
- Request/response bodies.
- Database rows and query results.
- Screenshots/videos of admin pages.
- URL query parameters containing secrets.
- Internal hostnames, paths, or source fragments.

### 19.2. Redaction

You can apply:

- Replacing values with placeholders.
- Keeping only fields needed for assertions.
- Masking sensitive UI regions.
- Stripping Authorization/Cookie headers.
- Omitting request/response bodies unless needed.
- Hashing identifiers when raw values are unnecessary.
- Using mock test data.

Redaction must be verified via tests or sample artifact reviews. A simple regex can miss secrets in nested JSON, URL encodings, or log messages.

### 19.3. Access Permissions

Assign permissions by role:

- Developer/tester: access project evidence.
- Security/compliance: access sensitive evidence as required by duties.
- External contributor: receive only sanitized copies.
- Public issue: never attach logs/traces containing internal data.

Do not use public artifact links for convenience if contents include internal data.

### 19.4. Retention and Deletion

Retention should be based on:

- Defect resolution timelines.
- Audit/compliance requirements.
- Storage volume.
- Sensitivity level.
- Reproducibility of evidence.
- Organizational storage policy.

Upon expiration, delete via corresponding artifact and backup management mechanisms. Do not retain traces/HAR files indefinitely if they contain sessions or payloads.

## 20. Linking Evidence to Defects and Reproduction

Evidence is useful when the defect assignee can find and understand it without asking the creator.

### 20.1. Defect Content

A defect report should include:

- Brief summary.
- Build/commit and environment.
- Test ID, run ID, and attempt.
- Preconditions and data reference.
- Steps or actions causing the failure.
- Expected/actual.
- Failure category.
- Evidence links.
- Correlation ID/log reference.
- Frequency and reproduction conditions.

### 20.2. Priority Evidence by Defect Type

| Defect | Priority Evidence |
|---|---|
| Assertion/unit logic | Stack trace, inputs, expected/actual |
| API contract | Request/response summary, schema, correlation ID |
| UI visual | Baseline, actual, diff, viewport |
| UI interaction | Screenshot, video, trace, console |
| Database consistency | Row state, transaction outcome, SQLState |
| Async processing | Event ID, queue timeline, consumer log |
| Performance regression | Workload, percentiles, resource metrics |
| Security finding | Finding ID, rule, affected artifact digest |

### 20.3. Reproduction Is More Than Re-Running the Test

To reproduce, preserve:

- Commit/artifact identity.
- Test data fixture version.
- Environment configuration.
- Tool/runtime/browser version.
- Random seed.
- Worker count/concurrency.
- External dependency mode.
- Feature flags.
- Timezone/locale if relevant.

If the original environment cannot be recreated, document the differences and their degree of impact.

### 20.4. Original Artifacts and Shared Copies

You can keep original artifacts in a restricted-access store and create sanitized copies for the defect tracker. Record the reference between the two copies, checksums, and redaction rationale per policy.

Do not directly edit original artifacts in a way that destroys source verifiability.

## 21. Checklist for Selecting and Storing Evidence

### Selecting by Test Type

- [ ] Test type is identified.
- [ ] Expected/actual and assertion details are saved.
- [ ] Unit tests have stack traces and necessary inputs/seeds.
- [ ] Integration tests have service/dependency versions and logs.
- [ ] API tests have redacted status/header/body summaries.
- [ ] UI tests have browser metadata and screenshots when needed.
- [ ] Async tests have job/event IDs, correlation, and timelines.
- [ ] DB tests have transaction outcomes and state assertions.
- [ ] Performance tests have workloads, percentiles, and resource metrics.
- [ ] Security tests have scanner/ruleset/finding identities.
- [ ] Manual tests have steps, environment, and expected/actual.

### Traceability and Quality

- [ ] Run ID, test ID, attempt, and commit are stored.
- [ ] Timestamps include timezones.
- [ ] Artifact paths are separated by test and attempt.
- [ ] Manifests list artifact types and paths.
- [ ] Files exist, open cleanly, and match the right attempt.
- [ ] Correlation IDs connect logs across components.
- [ ] Checksums are stored if integrity is required.
- [ ] Missing evidence is explicitly recorded.

### Safety and Lifecycle

- [ ] Secrets and personal data are redacted.
- [ ] Mock test data is prioritized.
- [ ] Access permissions are role-based.
- [ ] Retention matches evidence type.
- [ ] Upload runs even when tests fail.
- [ ] Cleanup does not delete evidence before upload.
- [ ] Capture failures do not mask test failures.
- [ ] Expired artifacts are deleted per policy.

## 22. Operational Metrics for Evidence Quality

| Metric | Meaning | How It Is Used |
|---|---|---|
| Evidence completeness | Percentage of executions having full required artifacts per policy | Detect missing reports or capture hooks |
| Artifact validity rate | Percentage of files that open cleanly and match format | Check flushing, upload, and corruption |
| Traceability coverage | Percentage of artifacts having run/test/attempt IDs | Evaluate traceability |
| Correlation coverage | Percentage of integration tests having correlation IDs | Link logs across services |
| Capture failure rate | Percentage of evidence collection attempts that failed | Improve lifecycles and recorders |
| Time to evidence | Time from test failure until artifacts are ready | Evaluate post-test pipeline |
| Time to reproduce | Time from defect filing to successful reproduction | Evaluate metadata quality |
| Artifact storage per run | Average evidence volume | Tune capture and retention |
| Sensitive data findings | Number of artifacts containing out-of-policy data | Improve redaction |
| Artifact expiry before triage | Percentage of evidence expiring before defect triage | Tune retention |
| Evidence reuse rate | Percentage of defects resolved using stored evidence | Measure practical usefulness |

Do not optimize completeness by storing everything. A small, well-typed, contextual evidence set is usually far more useful than a large unstructured file dump.

## 23. Operational Principles to Remember

- Start from assertions, side effects, and failure modes to choose evidence.
- Each test type needs its own priority artifact set.
- Always store result, test ID, attempt, commit, and environment metadata.
- Capture state before teardown or cleanup destroys it.
- API, UI, async, database, and performance tests need specialized evidence.
- Preserve the original failure if capture or upload encounters an error.
- Use manifests to link artifacts to a specific execution.
- Verify artifacts exist, open cleanly, and belong to the right attempt.
- Redact secrets and personal data before sharing.
- Set access controls and retention based on sensitivity and volume.
- Link evidence to defects and preserve enough information to reproduce.
- Track completeness, validity, traceability, and time-to-evidence.

Good evidence enables someone else to understand the conditions under which a test ran, what was observed, and why the result was concluded as pass or fail. When the team selects artifacts by test type, attaches consistent metadata, and manages lifecycles with control, evidence becomes a reliable part of test execution and suite maintenance.
