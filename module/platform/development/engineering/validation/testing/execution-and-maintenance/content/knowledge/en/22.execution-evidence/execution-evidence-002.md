# Tagging Logs with Test ID, Run ID, Request ID, and Timestamp

When a test fails, the test runner log usually only shows which assertion failed or which operation timed out. The actual root cause may lie in an API, database, queue, background service, or another request running at the same time. If logs in each component do not share consistent identifiers and time references, investigators must guess which log line belongs to which run.

Tagging logs with `test ID`, `run ID`, `request ID`, and timestamp creates a traceable link from the test to the services it calls. The team can filter all events from a single run, trace a request across multiple components, distinguish retries, and reconstruct the sequence in which the failure occurred. This is the foundation for collecting evidence, analyzing failures, and maintaining a traceable test suite.

## 1. Distinguishing Identifiers

Each identifier has its own scope and lifecycle. Do not use a single UUID for every purpose, as it becomes difficult to distinguish a test, a run, a request, and a retry.

| Identifier | Scope | Lifecycle | Used to Answer |
|---|---|---|---|
| `run_id` | A single pipeline or test suite execution | From job start until completion | Which CI run does this event belong to? |
| `test_id` | A logical test case in a suite version | Stable across runs if the runner provides a stable ID | Which test produced the event? |
| `test_execution_id` | A specific execution of a test within a run | One execution, including retry | Which execution of the test generated the log? |
| `attempt` / `retry` | One attempt of a test or operation | Increments with each re-run | Is this the initial attempt or a retry? |
| `request_id` | A request received by a service or a single hop | Unique per request/hop according to system convention | Which specific request failed? |
| `correlation_id` | A business flow or workflow across multiple services | Preserved throughout the entire related flow | Which requests and events belong to the same business operation? |
| `trace_id` / `span_id` | A distributed trace and each unit of work within the trace | The trace spans all related spans | Which services and steps did the request pass through? |

`run_id` should be unique across pipeline runs, such as an ID assigned by CI or a UUID generated at startup. `test_id` should represent the logical test—do not use the test's sequence number in a list because the order can change. `test_execution_id` distinguishes the test's execution within a run; `attempt` indicates the specific try. If the runner provides a stable test ID, use that ID and combine it with the run ID to form the execution key.

`request_id` is typically generated at the request-receiving boundary. When a request traverses multiple services, each service can log its own request ID for its hop while preserving `correlation_id` or `trace_id` to connect the events. The convention must be clear: if the gateway preserves a single request ID throughout the entire chain, record that as the incoming ID; if a service generates a new ID, log both the parent ID or trace context so the link is not broken.

Do not confuse `correlation_id` with `trace_id`. A correlation ID is a linking key defined by the system or application for a business flow. A trace ID follows tracing standards such as W3C Trace Context and usually accompanies a span ID to describe parent-child relationships and step timings. A system may use a trace ID as a correlation ID if the convention is agreed upon, but the two concepts are not automatically synonymous.

## 2. Designing the Minimum Log Field Set

Logs intended for investigation should be structured, filterable, and have consistent field names. Line-delimited JSON logs (JSON Lines) are well suited for collection across multiple processes and centralized systems.

A test log record may contain:

| Field | Meaning |
|---|---|
| `timestamp` | Event time in a standard format, preferably UTC |
| `level` | Severity level: debug, info, warn, error |
| `event` | Short, stable event name, e.g., `test.started` or `http.request.failed` |
| `message` | Human-readable description for operators |
| `run_id` | CI/test suite run |
| `test_id` | Related logical test |
| `test_execution_id` | Specific execution of the test |
| `attempt` | Attempt or retry number |
| `request_id` | Related request, if any |
| `correlation_id` | Related workflow or business operation |
| `trace_id`, `span_id` | Distributed trace, if any |
| `service`, `environment` | Component and environment emitting the log |
| `duration_ms` | Processing duration measured in the log-emitting process |
| `status`, `error_code` | Classifiable outcome and error code |

Not every log line needs every field. Suite initialization logs may not yet have a `test_id`; logs from a test that does not call an API may not have a `request_id`. Ensure meaningful fields are propagated consistently, while non-applicable fields can be omitted or left null according to system convention.

Example of two JSON lines for a failed request:

```json
{"timestamp":"2026-12-11T04:10:02.123Z","level":"info","event":"test.started","run_id":"ci-4821","test_id":"profile-save","test_execution_id":"ci-4821-profile-save-1","attempt":0,"service":"e2e-runner","environment":"staging"}
{"timestamp":"2026-12-11T04:10:04.812Z","level":"error","event":"http.request.failed","run_id":"ci-4821","test_id":"profile-save","test_execution_id":"ci-4821-profile-save-1","attempt":0,"request_id":"req-73a1","correlation_id":"flow-9c20","service":"profile-api","environment":"staging","duration_ms":2680,"status":503,"error_code":"UPSTREAM_UNAVAILABLE"}
```

The ID values in the example are mock data. In a real system, use IDs generated according to a consistent rule and avoid placing personal data, tokens, or secret content into log fields.

## 3. Generating Run ID and Test Execution ID

`run_id` should be generated once at the start of the job and passed to all child processes. If CI already provides a unique ID, prefer using that ID or combining it with the project/job name to avoid collisions across systems. When running locally, you can generate a UUID when starting the test runner.

The test runner needs to emit start and end logs for each test. Each event should record `run_id`, `test_id`, `test_execution_id`, `attempt`, project/browser, and worker. When a test retries, keep `test_id` and `run_id` unchanged, but distinguish the attempt or execution ID. That way, the team knows the first attempt failed while the subsequent attempt succeeded, rather than merging the two outcomes into one.

Illustrative example with Playwright Test:

```ts
import { test } from '@playwright/test';

const runId = process.env.CI_RUN_ID;
if (!runId) throw new Error('CI_RUN_ID must be set by the test launcher');

test('save profile', async ({ page }, testInfo) => {
  const testId = testInfo.testId;
  const testExecutionId = `${runId}:${testId}:retry-${testInfo.retry}`;

  console.log(JSON.stringify({
    timestamp: new Date().toISOString(),
    level: 'info',
    event: 'test.started',
    run_id: runId,
    test_id: testId,
    test_execution_id: testExecutionId,
    attempt: testInfo.retry,
    project: testInfo.project.name,
    worker: testInfo.workerIndex,
  }));

  await page.goto('/profile');
  // Subsequent test steps...
});
```

`testInfo.testId`, `testInfo.retry`, `testInfo.project.name`, and `testInfo.workerIndex` help identify the test, retry attempt, project, and worker in Playwright Test. The sample above illustrates a start event; in a real project, wrap this in a fixture or reporter to emit completion events, status, duration, and errors as well. `CI_RUN_ID` must be generated once by CI or the launcher before starting the runner and passed to all workers. Do not generate a fallback UUID at module scope inside each worker because each process could receive a different run ID.

If you need an execution ID that does not depend on string concatenation, generate a separate UUID for each attempt and store `test_id`, `run_id`, and `attempt` alongside it. What matters is that the key is queryable and the relationship between the logical test and each attempt is not lost.

## 4. Attaching Request ID and Correlation ID to Requests

Test ID indicates which test generated the activity; request ID indicates which specific request passed through a service. Correlation ID links requests originating from the same business flow. When a test calls an API directly, the client can pass a correlation ID and a unique request ID per call if the system contract supports it.

Example with Node.js `fetch`:

```ts
import { randomUUID } from 'node:crypto';

async function callProfileApi(input: {
  baseUrl: string;
  runId: string;
  testId: string;
  testExecutionId: string;
  correlationId: string;
}) {
  const requestId = randomUUID();
  const startedAt = performance.now();

  const response = await fetch(`${input.baseUrl}/api/profile`, {
    headers: {
      'x-run-id': input.runId,
      'x-test-id': input.testId,
      'x-test-execution-id': input.testExecutionId,
      'x-correlation-id': input.correlationId,
      'x-request-id': requestId,
    },
  });

  const durationMs = performance.now() - startedAt;
  console.log(JSON.stringify({
    timestamp: new Date().toISOString(),
    level: response.ok ? 'info' : 'error',
    event: 'http.response.received',
    run_id: input.runId,
    test_id: input.testId,
    test_execution_id: input.testExecutionId,
    correlation_id: input.correlationId,
    request_id: requestId,
    status: response.status,
    duration_ms: Math.round(durationMs),
  }));

  return response;
}
```

The headers `x-run-id`, `x-test-id`, `x-test-execution-id`, `x-correlation-id`, and `x-request-id` are examples of internal conventions; they are not mandatory HTTP header names. Standardize header names across the test runner, gateway, and services. Do not allow clients to arbitrarily override trusted identifier fields if the system has security boundaries; the gateway can validate, normalize, or regenerate the request ID.

In the example, a new request ID is generated for each call. The correlation ID stays constant within the same workflow. If a service receives a request and generates a new internal request ID, log both the incoming ID and the internal ID or record the parent-child relationship so queries can still join the chain.

For UI tests running in a browser, you do not necessarily need to inject a static request ID into every request using a single shared header. Pass the correlation ID at the browser context or session level if the architecture allows, while the gateway/service generates a separate request ID for each request. For third-party requests, do not add arbitrary headers as this may trigger CORS preflight or leak test metadata outside the intended scope.

## 5. Propagating Context Across Services and Asynchronous Tasks

A single request may traverse an API gateway, business services, databases, message brokers, and background workers. If each component only logs local IDs, investigation stops at service boundaries. Propagate context according to a clear contract:

1. The gateway receives or generates `request_id`, determines `correlation_id`, and creates trace context if tracing is enabled.
2. Each service logs the IDs upon receiving the request.
3. When calling another service, propagate the correlation/trace context and record the new hop's request ID.
4. When publishing a message, place the correlation ID and trace context into the message metadata/headers according to broker or application standards.
5. The consumer restores context when processing the message and writes the IDs into logs.
6. When the workflow finishes, log a completion or failure event with the same correlation ID.

Example of message metadata:

```json
{
  "message_id": "msg-18b2",
  "correlation_id": "flow-9c20",
  "causation_id": "req-73a1",
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "run_id": "ci-4821",
  "test_id": "profile-save"
}
```

`message_id` identifies the message; `causation_id` indicates the event or request that produced the message; `correlation_id` links the workflow; `traceparent` carries trace context according to W3C Trace Context. Depending on policy, `run_id` and `test_id` may be kept in test environments to trace back to the test. Do not include internal test headers by default in production messages if they are unnecessary or could disclose pipeline information.

If a message is processed multiple times, log `message_id`, consumer attempt, and processing status. Do not reuse the same `request_id` across multiple independent requests. Keep the correlation ID constant to connect the workflow, while each received request or message handling attempt should have its own identifier.

## 6. Using Distributed Tracing When Tracking Across Multiple Services

Logs show individual events; distributed tracing shows the relationships between steps and their durations. When a test generates multiple requests, a trace helps reveal which service called which, which span was slow, and where the error originated.

W3C Trace Context defines the `traceparent` header to propagate the trace ID, parent span ID, and trace flags. OpenTelemetry-compatible libraries can automatically create and propagate context over HTTP or message brokers when configured with appropriate instrumentation. Prefer this standard instead of inventing a custom trace format.

A trace may have the following structure:

```text
test: profile-save
└── browser action: click Save
    └── HTTP POST /api/profile
        └── profile-service: update profile
            ├── database: UPDATE profile
            └── publish profile.updated
                └── notification-worker: process message
```

Each span should record start time, duration, status, and useful attributes such as service, endpoint, or test ID. Do not record sensitive payloads in span attributes. The trace ID should be stored in logs so investigators can open a trace from a log line or find logs from a trace.

Detailed tracing does not need to be enabled for every test if collection overhead is high. You can enable sampling for nightly pipelines, critical failures, or a small percentage of test runs. For failed runs requiring full evidence, choose a sampling policy that ensures traces are not dropped precisely when investigation is needed.

## 7. Recording Timestamps Properly

Timestamps indicate when an event occurred, but are only useful when formatting and time measurement are consistent. Use UTC timestamps according to RFC 3339/ISO 8601 with a `Z` marker or explicit offset, such as `2026-12-11T04:10:02.123Z`.

Important rules:

- Record event times in UTC to compare across runners, services, and databases.
- Synchronize machine clocks via NTP or an equivalent mechanism; note if the system has significant clock skew.
- Use appropriate precision, typically milliseconds or microseconds when analyzing closely spaced events.
- Record `duration_ms` using a monotonic clock within the same process, rather than subtracting two wall-clock timestamps from different machines.
- Distinguish the time the event occurred (`timestamp`) from the time the logging system collected it (`observed_at`) if logs are forwarded or sent with delay.
- Do not mix local timestamps without timezones within the same logging system.

Wall-clock time can be adjusted by NTP or operators; thus, time may jump forward or backward. A monotonic clock is suitable for measuring duration because it is unaffected by system clock adjustments. When comparing logs across machines, UTC timestamps help establish approximate ordering, though clock skew can still invert the order of two very close events. For critical flows, supplement with trace parent-child relationships, sequence numbers, or timestamps within the same service to understand causal order.

Example of a record containing both event time and processing duration:

```json
{
  "timestamp": "2026-12-11T04:10:02.123Z",
  "observed_at": "2026-12-11T04:10:02.180Z",
  "duration_ms": 2680,
  "event": "http.request.completed"
}
```

## 8. Tagging Logs with Test Runner and CI Metadata

CI provides substantial information that must be stored so a log can be retrieved later: workflow/run ID, job name, job attempt, commit SHA, branch, pull request, runner OS, container image, and start time. Combine CI metadata with `test_id` and `request_id` to enable querying from multiple angles.

A metadata record may include:

```json
{
  "run_id": "ci-4821",
  "job_id": "e2e-chromium-1",
  "commit_sha": "<commit-sha>",
  "branch": "feature/profile-save",
  "runner_os": "linux",
  "browser": "chromium",
  "browser_version": "<version>",
  "environment": "staging",
  "started_at": "2026-12-11T04:09:00Z"
}
```

Record metadata once at the start of the job and include necessary fields in per-test logs. Avoid copying all environment variables into logs; only allowlist non-sensitive values needed for reproduction. Variables such as tokens, passwords, cookies, private keys, or URLs containing authentication queries must be excluded.

If a job is retried at the CI level, keep the original `run_id` if the platform treats it as the same workflow run, while recording `job_attempt` or `workflow_attempt` to distinguish them. If a re-run creates a new workflow run, use a new run ID and store `rerun_of` pointing to the previous run. This convention allows comparing initial runs and re-runs without mixing logs.

## 9. Structuring Logs for Easy Querying

Send logs to a centralized system or store artifacts in a consistent format. Identifier fields should be dedicated fields rather than only embedded inside the `message` string.

Conceptual query example:

```text
run_id = "ci-4821"
AND test_id = "profile-save"
ORDER BY timestamp ASC
```

To trace a request:

```text
request_id = "req-73a1"
OR correlation_id = "flow-9c20"
OR trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
```

Query syntax depends on the logging system. The goal is to filter by `run_id`, narrow down by `test_id`, expand via `correlation_id` or `trace_id`, and then sort by timestamp. If JSON logs are stored as unparsed text, searching becomes inaccurate and hard to aggregate.

Use stable `event` names following conventions such as `test.started`, `test.failed`, `http.request.started`, `http.request.completed`, `db.query.failed`, and `job.cancelled`. Avoid using the message text as the event name because messages often change and are hard to aggregate.

## 10. Security and Log Data Quality

Logs may contain credentials, user data, test data, or request contents. Identifiers help link events, but that does not mean full payloads should be logged.

- Do not log passwords, bearer tokens, session cookies, private keys, or secrets.
- Mask or remove emails, phone numbers, addresses, and personal data unless necessary.
- Do not include full payloads in `message`, span attributes, or query strings.
- Validate and sanitize input data to prevent log injection via newlines or control characters.
- Restrict read permissions for logs and artifacts; set retention according to investigation needs.
- Do not accept `run_id`, `test_id`, or `correlation_id` from external clients without validating or normalizing them at the trust boundary.
- Avoid using IDs containing usernames, emails, or sensitive internal information.

When data must be recorded for reproduction, prefer mock fixtures, reference codes, or sanitized copies. If linking to a record in the system is necessary, use a technical ID with controlled access rather than copying the entire record content into logs.

## 11. Workflow for Investigating a Failed Test

Suppose test `profile-save` fails in CI and reports HTTP 503. You can investigate in the following order:

1. Find the job's `run_id` and verify commit, browser, environment, and job attempt.
2. Filter logs by `test_id` to identify the failed test execution and attempt.
3. Find `request_id` in the runner log or response to identify the failing request.
4. Use `correlation_id` or `trace_id` to locate logs across the gateway, profile service, database, and background workers.
5. Sort by timestamp and check `duration_ms` to identify where latency or interruption occurred.
6. Compare the initial attempt and retries; determine whether the failure is consistent or appeared in only one attempt.
7. Cross-check the trace, screenshot, response code, and sanitized fixture data.
8. Record the identifiers and reproduction conditions in the defect so others can locate the exact logs.

If you only have `run_id` without `test_id`, it is hard to know which test generated the request. If you only have `test_id` without `request_id`, it is hard to trace the request across multiple services. If timestamp or duration is missing, it is hard to determine the sequence and where time was spent. These fields complement one another and should be designed together from the start.

## 12. Implementation Checklist

- [ ] Every pipeline run has a unique `run_id` propagated to workers.
- [ ] Every test has a stable `test_id` and a `test_execution_id` for the execution.
- [ ] Retries have an `attempt` or `retry` field to distinguish tries.
- [ ] Every request has a `request_id` following service conventions.
- [ ] `correlation_id` is propagated across related services and asynchronous tasks.
- [ ] W3C/OpenTelemetry trace context is propagated when the system uses distributed tracing.
- [ ] Logs are structured with consistent field names and event names.
- [ ] Timestamps are recorded in UTC; durations are measured using a monotonic clock.
- [ ] Logs include service, environment, status, error code, and duration where appropriate.
- [ ] Logs can be queried from run ID down to test, request, correlation, and trace.
- [ ] Logs and traces do not contain secrets or unnecessary personal data.
- [ ] Defects store the IDs and conditions needed to retrieve the evidence.

When logs are tagged with test ID, run ID, request ID, and timestamp, every test run becomes a traceable sequence of events. The team can go from a failed test to a specific request, from the request to the relevant services, and from there to traces or background logs. Combining clear identifiers, standardized timestamps, structured logging, and security rules speeds up investigation and preserves reproducible evidence across runs.
