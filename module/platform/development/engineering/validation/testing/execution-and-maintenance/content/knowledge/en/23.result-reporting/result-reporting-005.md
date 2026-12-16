# Displaying Root Errors, Stack Traces, and Links to Evidence

A test failure report stating only "expected true but was false" or "request timed out" is rarely sufficient for developers to investigate. Readers need to know which test failed, which build and environment it ran on, which step errored, where the exception originated, what the associated stack trace shows, and what evidence can be opened to verify. If a report contains only a brief message or a file path on a runner machine that has already been wiped, recipients must rerun the test and collect data from scratch.

**Displaying root errors, stack traces, and links to evidence** is the practice of structuring failure reports so summaries are easy to scan, technical details run deep enough, and related artifacts remain accessible. Reports must preserve the exception chain and required raw data while providing standardized interpretation, links to logs/traces/screenshots/reports, and metadata to trace back to the exact run.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, the report serves as the bridge connecting test execution, failure triage, defect management, and suite maintenance. A solid report helps recipients distinguish product defects, test defects, environment errors, and inconclusive outcomes; reproduce the failure on the exact commit/configuration; and retain evidence even after test retries or ephemeral environment cleanup.

## 1. Why Short Error Messages Are Insufficient

An assertion may state that expected and actual differ, yet fail to explain why actual was wrong. A timeout might stem from an unresponsive application, a slow dependency, a malformed request, an overloaded environment, or a test waiting on the wrong condition. A `NullPointerException` indicates code dereferenced null, without proving why that value was null.

Example of an overly brief report:

~~~text
FAILED: shouldCreateOrder
Expected: CONFIRMED
Actual: PENDING
~~~

The investigator still does not know:

- Which build/commit did the test run against?
- Which order data and account were used?
- Did the test fail at submission, waiting for a message, or polling status?
- Did the request reach the server?
- Did the backend commit the record?
- Did the consumer receive the message?
- Was this the first attempt or a retry?
- Are there traces, server logs, screenshots, or correlation IDs?

A more useful report needs three layers:

1. **Summary:** brief details to grasp the test and symptom immediately.
2. **Technical detail:** exception, stack trace, expected/actual, context, and classification.
3. **Evidence:** links to raw artifacts, logs, traces, screenshots, and reproducible data.

Readers should be able to start from the summary and drill down via links without hunting for the run or guessing filenames.

## 2. Distinguishing Symptom, Exception, and Root Cause

These three concepts are related but not synonymous:

- **Symptom:** what the test observed—for example, a page failed to transition to completed state or a response missed its deadline.
- **Exception/error:** the technical signal thrown or logged—for example, `AssertionFailedError`, `TimeoutException`, `SQLException`, or `IOException`.
- **Root cause:** the underlying condition or fault generating the symptom, established from evidence—for example, an unapplied migration caused a query against a non-existent table.

Example:

| Layer | Content |
|---|---|
| Symptom | Test did not observe the order transition to CONFIRMED within 10 seconds |
| Exception | `TimeoutException` at step `awaitConfirmation` |
| Evidence | API returned `PENDING`; message not yet processed by consumer; consumer log shows deserialization error |
| Verified root cause | Producer emitted schema version 3 while consumer is running schema version 2 |

Do not list `TimeoutException` as the root cause if it is merely where the test timed out waiting. Nor should you write "database slow" without query traces or metrics proving it.

When evidence is insufficient, the report should state **root cause: unknown** and note hypotheses alongside data needing verification. A hypothesis with explicit confidence is far better than a definitive conclusion lacking proof.

## 3. Classifying Outcomes Before Presenting Errors

Not all non-passing results represent the same kind of failure:

| Outcome | Meaning | Information to Display |
|---|---|---|
| Assertion failure | Actual did not match expected | Expected, actual, assertion location, and input |
| Unhandled exception | Test or application threw an unhandled exception | Exception class, message, cause chain, and stack trace |
| Timeout | Operation exceeded deadline | Deadline, elapsed time, last state, and wait condition |
| Setup failure | Fixture or environment unavailable | Setup step, resource ID, provisioning log |
| Teardown/cleanup failure | Resources were not released cleanly | Primary failure, cleanup exception, and resource state |
| Infrastructure failure | Runner, network, container, or provider failed | Runner/job, resource, health/metrics, and timestamp |
| Skipped/blocked | Test did not execute or was blocked | Reason, conditions, and dependency |
| Flaky/unstable | Outcomes varied across attempts | Individual attempts, configuration, and retry history |
| Inconclusive | Insufficient evidence to conclude | Missing data, limitations, and next steps |

Keep test outcome and cleanup status separate. For instance, a test may time out while cleanup succeeds; or a test assertion fails while cleanup also fails. Never collapse both events into a single message.

## 4. Structure of a Failure Report

A failure report should contain the following fields:

| Group | Field | Purpose |
|---|---|---|
| Identity | Run ID, job ID, worker ID, test ID, attempt ID | Identify the exact run |
| Source | Repository, branch/ref, commit SHA, build version | Know which code was tested |
| Environment | OS, runtime, browser, service, test environment | Reproduce configuration |
| Test context | Suite/class, test name, fixture, dataset, role | Understand scenario |
| Outcome | Failed/error/timeout/skipped/inconclusive | Classify result |
| Symptom | Expected, actual, failing step | State what was observed |
| Exception | Type, redacted message, cause chain | Technical error details |
| Stack trace | Inline excerpt and full artifact | Locate origin point |
| Root cause | Verified/suspected/unknown | Support triage |
| Evidence | Screenshot, trace, log, HAR, report, manifest | Inspect proof |
| Correlation | Trace ID, span ID, request/message/business ID | Link test to system |
| Timing | Started, failed, duration, deadline, timezone | Correlate with logs |
| Cleanup | Cleanup state and related errors | Know whether resources remain |

Not every report needs every field. Use mandatory fields for all tests and conditional fields by failure type. When a value is absent, represent it explicitly as `unknown`, `not_applicable`, or `omitted` per schema; never fill in speculative values.

## 5. Showing Summary First, Details After

Results pages should immediately show readers:

- Test name and outcome.
- Short, sanitized failure message.
- Test location or source line if identifiable.
- Root cause status: confirmed, suspected, or unknown.
- Build, commit, and environment.
- Attempt number and total attempts.
- Links to full stack trace and evidence.

Following the summary, provide expandable sections:

1. Exception chain and stack trace.
2. Expected/actual or response/request metadata.
3. Operation timeline.
4. Evidence links.
5. Environment/configuration.
6. Retry history and cleanup result.

Do not force readers to scroll through hundreds of log lines before learning which test failed. Conversely, do not show only a summary while stripping stack traces or raw artifacts; deep technical details must remain accessible.

## 6. Recording Expected and Actual Usefully

For assertion failures, present expected and actual in an easily comparable form:

- Scalar values: record expected, actual, and data types if potentially ambiguous.
- Collections: record missing, extra, out-of-order elements, or differing fields.
- Objects: display field-level diffs instead of dumping massive objects whole.
- JSON/XML: store redacted raw responses and highlight differing paths.
- UI: record expected state, observed state, URL, and relevant locator/action.
- API: record method, endpoint stripped of sensitive query params, status, duration, and correlation ID.
- Database: record query identifier, table/record alias, and transaction state; avoid putting personal data in reports.

Example:

~~~text
Assertion: order.status
Expected: CONFIRMED
Actual: PENDING
Difference: status field
Order reference: test-order-run42-worker2
Observed after: 10.0 seconds
~~~

Do not dump an entire response body or object when only one field matters. Store full payloads in access-controlled artifacts while showing only the filtered excerpt in the report.

## 7. Displaying Exception Type and Message

The exception type clarifies which layer failed. The message must retain identifying details while being redacted:

~~~text
Exception: org.springframework.dao.DataAccessResourceFailureException
Message: Failed to acquire database connection within configured timeout
Location: OrderRepository.findByReference(OrderRepository.java:84)
Test: OrderFlowTest.shouldConfirmOrder
~~~

An exception message might contain SQL, URLs, file paths, usernames, internal hosts, tokens, or input data. Before displaying:

- Strip credentials, tokens, cookies, and authorization headers.
- Mask emails, phone numbers, addresses, and unnecessary personal data.
- Strip sensitive query strings from URLs.
- Preserve error codes, operations, resource aliases, and correlation IDs where safe.
- Preserve the exception class and source location wherever possible.

Do not alter the original message inside raw artifacts. Create a separate redacted display copy and govern raw evidence access by policy. If redaction obscures details needed for investigation, indicate which fields were masked and provide a secure access path for authorized personnel.

## 8. What Does a Stack Trace Tell You?

A stack trace is a sequence of frames describing the call path at the moment an exception was constructed or captured. A frame typically indicates class/module, method, file, and line number when symbol/source mappings exist.

Example:

~~~text
java.lang.AssertionError: Expected CONFIRMED but was PENDING
    at com.example.test.OrderFlowTest.shouldConfirmOrder(OrderFlowTest.java:142)
    at java.base/jdk.internal.reflect.DirectMethodHandleAccessor.invoke(...)
    at org.junit.platform.engine.support.hierarchical.NodeTestTask.execute(...)
Caused by: java.util.concurrent.TimeoutException: confirmation not observed
    at com.example.test.OrderAwaiter.await(OrderAwaiter.java:58)
    at com.example.service.OrderClient.waitForStatus(OrderClient.java:91)
~~~

In this example, the top frame points to where the assertion failed. The cause chain reveals a timeout during the status-awaiting step. However, the stack trace does not prove why the status failed to transition; you must cross-check API responses, server logs, message traces, and database state.

Stack traces are useful for:

- Finding the first frame belonging to project code.
- Tracing the call path to the point of failure.
- Identifying framework/runtime frames.
- Following exceptions wrapped across layers.
- Locating errors originating in setup, test body, or teardown.
- Linking source lines to a specific commit/build.

A stack trace is not a complete narrative of events. It may omit other threads, outbound requests, external side effects, or system state at the time of failure.

## 9. Do Not Confuse Deepest Cause with Business Root Cause

In Java, exceptions can wrap other exceptions through a cause chain. For instance, a `CompletionException` may wrap an `IOException`; a `DataAccessException` may wrap an `SQLException`. The deepest frame/cause helps locate the lower-level layer where the error originated, but it is not necessarily the defect's root cause.

Example:

~~~text
CompletionException
  caused by: HttpTimeoutException
    caused by: SocketTimeoutException
~~~

The deepest cause is `SocketTimeoutException`. Yet the business root cause could be an overloaded upstream service, misconfigured DNS, an exhausted connection pool, or a timeout configured below SLA. Distinguish:

- **Innermost exception:** the deepest exception in the cause chain.
- **Origin frame:** the code location where the exception was created or thrown.
- **Failure trigger:** the action causing the error to surface.
- **Root cause:** the verified underlying condition producing the error.

Reports should display the exception chain and root cause status separately. Never automatically copy the deepest cause's message into the root cause field.

## 10. Preserving Cause Chains and Suppressed Exceptions

When an exception is wrapped, the original exception often sits in `cause`. When cleanup also fails, Java can attach cleanup errors as suppressed exceptions. If a report records only the outermost exception or only the deepest cause, part of the evidence can be lost.

Example:

~~~text
TestExecutionException: Test failed
  Caused by: AssertionFailedError: Expected 200 but was 503
  Suppressed: IOException: Could not close mock server
~~~

Here, the assertion failure is the test's primary failure; the `IOException` is an additional cleanup failure. Both must be shown so investigators know the test environment may also be tainted.

Principles:

- Store the original throwable/exception and full stack trace.
- Preserve the cause chain in order.
- Preserve suppressed exceptions.
- Clearly distinguish primary and secondary errors.
- Do not store only exception class/message while discarding the stack.
- If the framework converts exceptions into report objects, keep links to raw logs/artifacts.

Do not replace the original exception with a custom exception solely for a friendlier message. If human-friendly explanation is needed, add a separate summary field.

## 11. Java: Rendering the Full Stack Trace

In Java, `Throwable` can write its complete stack trace—including causes and suppressed exceptions—via `PrintWriter` or `PrintStream`. Example:

~~~java
static String renderStackTrace(Throwable failure) {
    StringWriter buffer = new StringWriter();
    try (PrintWriter writer = new PrintWriter(buffer)) {
        failure.printStackTrace(writer);
    }
    return buffer.toString();
}
~~~

This function preserves the exception chain provided by `Throwable`. Before placing the result into a report, apply redaction according to policy. If you need the raw version, store it in a restricted-access artifact and generate a separate sanitized display copy.

Do not take only `failure.getMessage()` and drop the stack. The message may omit class, frames, causes, or suppressed exceptions. Nor should you call `printStackTrace()` directly to pipeline console output if logs could leak secrets or personal data.

## 12. Java: Inspecting Wrapper Exceptions While Preserving the Original

Some asynchronous APIs wrap errors in `CompletionException` or `ExecutionException`. You can unwrap wrappers for classification or summary generation while still storing the original throwable as evidence.

~~~java
static Throwable unwrapAsyncWrapper(Throwable failure) {
    Throwable current = failure;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

Usage:

~~~java
Throwable originalFailure = caught;
Throwable classifiedFailure = unwrapAsyncWrapper(originalFailure);

String fullTrace = renderStackTrace(originalFailure);
String errorType = classifiedFailure.getClass().getName();
String errorMessage = classifiedFailure.getMessage();
~~~

This example covers only two common wrappers. Never unwrap all exception types blindly; a wrapper may carry vital semantics such as retries exhausted, transaction rollback, or remote invocation. Keep the original exception, store the wrapper chain, and use the unwrapped type for classification only when project rules permit.

## 13. Stack Traces for Assertion Failures

Assertion failures primarily need expected/actual values and the assertion location. For large collections or objects, frameworks can provide better diffs than a bare stack trace.

An assertion report should include:

- Assertion name or field under check.
- Normalized expected and actual values.
- Test source file and line number.
- Input/fixture ID.
- State or response immediately prior to the assertion.
- Link to full payload/diff if large.

Example:

~~~text
Test: CustomerSearchTest.filtersByStatus
Assertion: result.items[0].status
Expected: ACTIVE
Actual: PENDING
Source: CustomerSearchTest.java:118
Fixture: customer-search-dataset-v7
Evidence: result-diff.json
~~~

Do not treat the assertion line as the default root cause. The assertion is only where the test detected the wrong result; the defect may reside in a service, data, cache, or setup.

## 14. Stack Traces for Timeouts

Timeout reports must specify what the code was waiting for and which deadline was breached:

- Operation/wait condition.
- Configured timeout and elapsed duration.
- Start timestamp, deadline, and timeout timestamp.
- Last observed state.
- Poll count/interval if polling was used.
- Related request/trace IDs.
- Thread dump or task state if helpful.
- Cancellation/cleanup result.

Example:

~~~text
Timeout: waiting for order status CONFIRMED
Configured deadline: 10 seconds
Elapsed: 10.02 seconds
Last observed status: PENDING
Poll attempts: 21
Order reference: test-order-run42-worker2
Trace: trace-order-8841
~~~

Do not display merely "Timeout after 10s." The last observed value shows whether the system stalled, progressed slowly, or returned an unexpected state. For async timeouts, capture both the test thread and related task/consumer states when possible.

## 15. Stack Traces in Asynchronous and Multi-Threaded Tests

With `CompletableFuture`, executors, reactive pipelines, or message consumers, an error can occur on a different thread from the test thread. The stack trace at the assertion may show only that the test waited too long.

To improve traceability:

- Attach test ID, attempt ID, and correlation ID to tasks/requests/messages.
- Record thread name, executor/task ID, and timestamp.
- Capture exceptions in callbacks or workers where errors actually arise.
- Link traces/spans across producers, brokers, consumers, and downstream services.
- Record message IDs, partitions/offsets, or delivery tags where applicable.
- Capture future/subscription/consumer states when the test finishes.
- Never assume the test thread's stack trace contains the background worker's stack trace.

When distributed tracing is available, reports should link trace IDs and span IDs. Traces show how services handled the request; stack traces show where the exception occurred inside a process. Both complement each other.

## 16. Stack Traces in JavaScript, Python, and Other Tools

Not every test suite uses Java. Preserve equivalent error details per runtime:

| Runtime/Tool | Key Error Data |
|---|---|
| Java/JUnit | Exception class, cause/suppressed chain, stack frames, test source |
| JavaScript/Node | Error name/message, stack, cause if present, async context, and unhandled rejection |
| Python/pytest | Exception type/message, traceback, chained exceptions, and captured output |
| Playwright | Test title, project/browser, error location, call log, trace, and screenshot |
| Selenium | WebDriver exception, command/session context, browser/driver logs, screenshot |
| Cypress | Assertion/error stack, command log, screenshot/video, and browser console |
| API tests | Redacted request/response metadata, status, duration, correlation ID |

Preserve native framework output in artifacts. Aggregated reports may normalize common fields, but should not strip tool-specific details.

## 17. Choosing Stack Frames to Display

A stack trace can grow very long due to frameworks, reflection, proxies, generated code, or retry wrappers. Summaries can show:

1. Top exception and message.
2. First frame belonging to project code.
3. A few relevant calling frames.
4. Cause chain and suppressed summary.
5. Link to open the full stack trace.

Do not delete application frames or causes just because a trace is long. Do not show only the top frame if it is a framework dispatcher. When filtering framework noise, keep the intact original and document the filtering rule so investigators know they are viewing an excerpt.

For native crashes, browser crashes, or process kills, there may be no Java/application stack trace. Reports should explicitly state no stack trace was produced and link to crash dumps, process logs, or runner diagnostics if collected.

## 18. Requirements for Links to Evidence

A useful evidence link must:

- Point to the artifact for the exact test/run/attempt.
- Have access permissions appropriate for recipients.
- Remain valid throughout the investigation window.
- Have a clear filename and file type.
- Open the right artifact or artifact view directly.
- Not leak secrets or personal data via URLs.
- Be traceable to its source generator and timestamp.

Do not record local paths like `C:\agent\_work\1\s\artifacts\trace.zip`; that directory usually disappears once the runner terminates. Upload artifacts to managed storage and put a URL or artifact reference in the report that authorized readers can open.

If the CI platform provides dedicated run/job/test pages, link directly to the exact job or test attempt rather than just the pipeline homepage. If artifacts reside in object storage, use access-controlled links with an appropriate TTL.

## 19. Commonly Linked Types of Evidence

| Artifact | When Useful | Suggested Contents |
|---|---|---|
| Full stack trace | Exceptions or assertion failures | Cause chain, suppressed exceptions, frames |
| Screenshot | UI layout, focus, error state | Timestamp, test ID, viewport |
| Video | Timing- or interaction-dependent failures | Segment before, during, and after failure |
| Browser trace | UI automation/network/timing | Actions, DOM snapshots, requests, console |
| DOM/accessibility snapshot | Semantics, role/name/state | Snapshot at failure time |
| HAR/network log | Slow APIs, wrong responses, failed requests | Redacted request/response metadata |
| Application log | Backend exceptions or state transitions | Timestamp, service, correlation ID |
| Database diagnostic | Transaction/query/lock issues | Query ID, duration, sanitized plan/status |
| Message trace | Async processing | Message ID, topic, offset, delivery/ack |
| Thread/process dump | Deadlocks, hangs, timeouts | Thread names, stacks, process ID |
| Environment manifest | Configuration differences | OS/runtime/build/resource IDs |
| Test data manifest | Invalid state data | Fixture version, seed ID, record alias |

Collect only artifacts relevant to the failure. For example, a JSON assertion does not necessarily need video; a focus bug needs a screenshot and accessibility snapshot; a message consumer timeout needs a message trace and consumer logs.

## 20. Formatting Evidence Links Readably

In reports, use meaningful labels:

~~~text
Evidence
- Full stack trace: [artifact: stacktrace.txt]
- Browser trace: [artifact: playwright-trace.zip]
- Screenshot at failure: [artifact: failure.png]
- Network log: [artifact: network-redacted.har]
- Application logs: [job: api-service / time window]
- Environment manifest: [artifact: environment.yml]
~~~

Labels should state the evidence type and timing. Avoid generic links like "click here," "file 1," or "log." When multiple screenshots exist, add timestamps or UI states so readers pick the right one.

In reporting systems supporting attachments, use the framework's official attachment API or metadata. If the report format lacks a standard artifact-link convention, create a separate evidence manifest and attach its manifest ID to the report.

## 21. Keeping Artifact Links Stable Across CI Runs

An artifact link can break due to retention expiry, job cleanup, workflow renames, or storage provider changes. To mitigate risk:

- Tag artifacts with run ID, job ID, test ID, and attempt ID.
- Use unique artifact names within the run scope.
- Store immutable artifact IDs or object keys if the platform supports them.
- Record digests/hashes to verify content integrity.
- Set retention based on data type and required triage window.
- Verify upload success before publishing the report.
- Verify links open under intended recipients' identities.
- If an artifact expires, clearly indicate expiration in the report rather than leaving unexplained broken links.

Never construct links by hand-assembling unsupported URLs. Use URLs returned by the CI provider or artifact store. Links may require authentication; never make sensitive artifacts public purely for convenience.

## 22. Artifact Manifest

A manifest lets a report link multiple pieces of evidence without stuffing every URL into a single field:

~~~yaml
run_id: ci-8421
job_id: integration-linux
test_id: OrderFlowTest.shouldConfirmOrder
attempt_id: 2
failure_id: FAIL-8841
created_at: "2026-12-11T04:15:22Z"
artifacts:
  - id: art-stack-01
    kind: stacktrace
    name: stacktrace-redacted.txt
    uri: https://ci.example.invalid/runs/8421/artifacts/stacktrace
    sha256: "example-digest"
    classification: internal
  - id: art-trace-02
    kind: browser_trace
    name: browser-trace.zip
    uri: https://ci.example.invalid/runs/8421/artifacts/browser-trace
    sha256: "example-digest"
    classification: restricted
  - id: art-shot-03
    kind: screenshot
    name: failure-state.png
    uri: https://ci.example.invalid/runs/8421/artifacts/failure-state
    sha256: "example-digest"
    classification: internal
~~~

This is an illustrative schema. Use real URIs issued by your platform; the `.invalid` domain in the example is not a reachable endpoint. Never include credentials in URIs or manifests. If artifacts contain participant data or sensitive info, assign appropriate classification and access policies.

## 23. Integrating with JUnit XML and HTML Reports

JUnit XML is a common interchange format for reporting test cases, durations, and failures/errors. You can use failure message/type and failure body to store error details; some viewers also support attachments or custom properties. However, no single artifact-linking convention is supported across all JUnit XML consumers.

Condensed example structure:

~~~xml
<testcase classname="com.example.OrderFlowTest"
          name="shouldConfirmOrder"
          time="10.02">
  <failure type="java.util.concurrent.TimeoutException"
           message="Order did not reach CONFIRMED before deadline">
    Timeout while awaiting confirmation.
    Last observed status: PENDING.
    See evidence manifest: evidence/FAIL-8841.yml
  </failure>
</testcase>
~~~

If your CI/reporting tool has an attachment mechanism, use its official extension or API. Otherwise, upload manifests and artifacts separately, then add links to summary/HTML reports or job summaries. Do not stuff binary data into XML, and do not assume every viewer automatically turns a URI string inside failure text into a clickable link.

HTML reports should keep summaries concise, link to full artifacts, and indicate clearly when artifacts have expired or the reader lacks permission.

## 24. Attaching Evidence with Playwright

With Playwright, the trace viewer provides action timelines, DOM snapshots, requests, and console logs based on trace settings. Screenshots/videos add visual proof. Configure trace collection per policy—typically keeping traces on failure or retry to avoid oversized artifacts.

Reports should link:

- Test title, project/browser, and retry index.
- Error location and call log.
- Trace archive for the exact attempt.
- Screenshot at failure state.
- Video if the test involves time-dependent behavior.
- Console/network evidence where relevant.

Do not link only the final retry's trace. If the first attempt fails and a later attempt passes, retain the first attempt's artifacts to investigate flaky behavior. Name artifacts by test/attempt to avoid overwriting files with identical names.

## 25. Attaching Evidence with Selenium

With Selenium WebDriver, screenshots are usually the baseline visual evidence. Supplement them with browser console logs, driver/service logs, page URL, capabilities, browser version, and OS/runner metadata.

On error:

- Save screenshot before closing the driver.
- Record current URL and window/frame context.
- Record the last locator/action if the framework keeps a command log.
- Collect relevant browser/driver logs.
- Record session ID and redacted capabilities.
- Close the driver during teardown and keep cleanup failures separate.

A screenshot alone does not explain why a click failed. Include locator, DOM state, overlays, console/network logs, and timing for investigation.

## 26. Attaching Evidence with API and Integration Tests

For API tests, reports should link redacted request/response metadata:

- HTTP method and endpoint stripped of sensitive details.
- Status code, duration, and retry count.
- Correlation/request ID.
- Safe headers needed for investigation.
- Filtered response body or diff.
- Trace ID/span ID.
- Server logs within the same time window.

Never store authorization headers, cookies, API keys, or bodies containing personal data in shared artifacts. If raw payloads are required, store them in restricted-access locations with explicit classification.

For integration tests, link dependent service logs using correlation IDs or trace IDs. Linking an entire log stream without specifying time windows or correlation IDs forces recipients to search manually.

## 27. Linking Screenshots, Videos, and Traces to Exact Timestamps

A single test may produce multiple artifacts before and after failure. Reports must identify which artifact reflects the state at failure time:

- Screenshot immediately after assertion or timeout.
- Trace containing actions leading up to the failure.
- Video spanning a few seconds before and after critical actions.
- Network logs matching the request ID.
- Server logs matching the correlation ID and time window.
- DOM/accessibility snapshot at the exact observed state.

Record timestamps in UTC or with explicit offsets, consistent across runners and services. If a logging system uses a different timezone, note the offset explicitly and never compare local time strings as if they shared a timezone.

For long videos, add time offsets or markers so readers jump straight to the right segment. For large traces, note the relevant action/test step.

## 28. Root Cause Status and Confidence Levels

Do not force every failure to have a confirmed root cause immediately upon pipeline completion. Use statuses such as:

| Status | Meaning | How to Present |
|---|---|---|
| Confirmed | Sufficient evidence confirms the cause | State cause and link evidence |
| Suspected | Reasonable hypothesis, unverified | State hypothesis, confidence, and missing data |
| Unknown | Insufficient data or multiple possibilities | State what is unknown and investigation steps |
| Not applicable | e.g., test skipped before running | State reason no root cause applies |

Example:

~~~text
Root cause status: SUSPECTED
Hypothesis: consumer schema mismatch
Confidence: medium
Evidence:
  - consumer log reports unsupported event version
  - producer trace shows event schema v3
Still needed:
  - verify deployed consumer build and schema registry version
~~~

Do not treat confidence as an arbitrary label. If a project uses high/medium/low, define the meaning and evidence criteria for each level.

## 29. Categorizing Causes by Group

Categorization helps teams aggregate and route failures:

- **Product defect:** bug in product code or configuration.
- **Test defect:** wrong assertion, locator, fixture, or test setup.
- **Environment/infrastructure:** runner, network, database, container, or provider.
- **Test data:** missing, duplicate, expired, or invalid-state data.
- **External dependency:** external API, queue, identity provider, or service.
- **Timing/concurrency:** race condition, eventual consistency, timeout, or resource contention.
- **Configuration/version:** wrong build, feature flag, browser/runtime, or dependency version.
- **Unknown:** insufficient evidence to classify.

Root cause category is a classification, not a cause description. For instance, an `External dependency` category still requires noting which service, which request, which error code, and which evidence.

## 30. Failure Reports for Retries and Flaky Tests

When a test retries, reports must preserve every attempt:

| Attempt | Result | Evidence |
|---|---|---|
| 1 | Timeout | Stack trace, trace, screenshot, request ID |
| 2 | Passed | Execution log and duration |
| Final | Flaky/unstable per policy | Links to both attempts |

Never replace the first attempt's artifacts with the passing attempt's artifacts. Never write merely "passed after retry" without preserving the initial failure.

Each attempt needs its own ID, start/end time, worker, environment, and resource namespace if applicable. If retries reuse test data or accounts, document how state was reset and verified. When a prior attempt has not finished cleaning up, the report must indicate whether the retry was blocked, ran in a separate namespace, or shared resources.

Final test run outcomes may be aggregated per policy, yet individual attempt histories must remain accessible for investigating flaky behavior.

## 31. Linking Reports to Defect Trackers

When filing a defect from a failure report, supply enough information that recipients do not need to recollect evidence:

- Title describing the specific symptom.
- Test name, run ID, attempt ID, and build/commit.
- Expected/actual or exception.
- Root cause status and category.
- Reproduction steps.
- Environment/configuration.
- Links to stack trace and evidence.
- Frequency/retry history if available.
- Known impact scope and unknowns.

Avoid opening a new defect for every run of the same bug if an issue already exists. Link multiple failure reports to the same defect via a normalized fingerprint or signature while keeping individual runs/attempts separate.

Do not auto-merge two errors solely because they share an exception class. Consider test, source frame, message pattern, service, correlation, and evidence.

## 32. Fingerprinting to Group Failures

Fingerprints help group failures likely sharing a cause. A fingerprint can combine:

- Test ID or normalized test name.
- Exception class.
- Leading frames in application code.
- Error code or normalized message.
- Service/component.
- Failure category.

Exclude timestamps, run IDs, or random data from fingerprints when grouping the same failure across runs. Conversely, do not strip so much context that distinct errors collide.

Fingerprints are triage aids, not proof that two failures share a root cause. When stack traces shift across builds or refactors, fingerprint rules may need updating.

## 33. Sample Format for Failure Reports

Example structured report:

~~~yaml
failure:
  id: FAIL-8841
  outcome: TIMED_OUT
  test_id: OrderFlowTest.shouldConfirmOrder
  run_id: ci-8421
  job_id: integration-linux
  worker_id: worker-2
  attempt_id: 1
  source:
    commit: a1b2c3d4
    build: 4.8.2-test.17
    ref: refs/heads/main
  symptom:
    operation: await order status
    expected: CONFIRMED
    actual: PENDING
    timeout_seconds: 10
  exception:
    type: java.util.concurrent.TimeoutException
    message_redacted: confirmation not observed before deadline
    stacktrace_artifact: art-stack-01
  root_cause:
    status: SUSPECTED
    category: EXTERNAL_DEPENDENCY
    summary: consumer did not process the event before deadline
  correlation:
    trace_id: trace-order-8841
    request_id: req-1203
    message_id: msg-901
  evidence_manifest: evidence/FAIL-8841.yml
  cleanup:
    state: RELEASED
~~~

This is an illustrative schema example. Field names and enums must be standardized across the reporting system. Never put secrets, sensitive raw payloads, or personally identifiable information into widely shared YAML.

## 34. Sample Markdown Report for Investigators

~~~markdown
### FAILED — OrderFlowTest.shouldConfirmOrder

**Symptom:** Order remained PENDING after the 10-second confirmation deadline.

**Execution:** run ci-8421 · worker-2 · attempt-1 · commit a1b2c3d4

**Expected / actual:** CONFIRMED / PENDING

**Exception:** java.util.concurrent.TimeoutException

**Failure location:** OrderAwaiter.await (OrderAwaiter.java:58)

**Root cause:** SUSPECTED — consumer did not process the event before the deadline.

**Evidence**
- Full stack trace: stacktrace-redacted.txt
- Distributed trace: trace-order-8841
- Consumer log: consumer-window-04.log
- API response: order-status-redacted.json
- Environment manifest: environment.yml

**Cleanup:** RELEASED

**Next investigation:** verify consumer build and event schema version for message msg-901.
~~~

This report states the symptom, exception, failure location, hypothesis, and next investigation step. Artifact names should be replaced by real links/references issued by storage; never fabricate links or use expired local paths.

## 35. Validating Links and Artifacts Before Publishing Reports

Before marking a report complete:

1. Verify artifacts uploaded successfully.
2. Check files are non-empty and match expected types.
3. Verify the manifest points to valid artifact IDs/URIs.
4. Check links attach to the right run/test/attempt.
5. Verify intended recipients have read access.
6. Check retention/expiry settings.
7. Verify redaction on displayed content and shared artifacts.
8. Explicitly list any artifacts not captured and why.

If an upload fails, the report must not generate links to non-existent files. Record `NOT_CAPTURED`, `UPLOAD_FAILED`, or an equivalent status and preserve upload-step logs for investigation.

Do not let report-publishing failures lose original test results. Reports can be saved locally inside the job and retried within the cleanup budget, with clear limits and a final status.

## 36. Protecting Data in Stack Traces and Evidence

Stack traces and artifacts can contain more sensitive data than expected:

- Absolute paths containing usernames or workspace names.
- Internal URLs, query strings, or hostnames.
- SQL statements and record data.
- Authorization headers, cookies, or tokens.
- Request/response bodies containing personal info.
- Screenshots showing names, emails, addresses, or account data.
- Thread dumps containing sensitive variables or strings.

Apply:

- Redaction tailored to data types and log sources.
- Separation of restricted-access raw artifacts from display excerpts.
- Avoiding credentials in exception messages.
- Using synthetic or sanitized test data.
- Restricting artifact download permissions.
- Enforcing retention and deletion policies.
- Reviewing content before attaching to public defects.

Do not redact so aggressively that essential technical details disappear. Retain host aliases, account aliases, error codes, synthetic record IDs, and correlation IDs to trace issues without exposing real data.

## 37. Synchronizing Timestamps and Correlation IDs

When joining test reports with multi-service logs, timestamps and correlation IDs are critical:

- Use timezone-aware ISO-8601 timestamps, preferring UTC in centralized logs.
- Record timestamps for test start, actions, failure, and cleanup.
- Tag logs with run ID, test ID, attempt ID, and worker ID.
- Propagate correlation IDs via HTTP headers/message metadata per contract.
- Record trace ID/span ID when distributed tracing is active.
- Record message ID, request ID, or business references for reconciliation.
- Record clock source or time skew if the environment has sync issues.

Never rely solely on log line ordering across machines to infer event sequence if clocks are unsynchronized. In distributed systems, traces/spans and sequences/offsets establish causality more reliably than raw timestamps alone.

## 38. Reporting Failures Without Stack Traces

Some failures produce no stack trace:

- Process killed or runner lost connection.
- Browser crashed before the framework captured an exception.
- Assertion recorded by an external system.
- Health check failed before the test process started.
- Network partition dropped responses.
- Test canceled by CI or an operator.

In these cases, do not fabricate a stack trace. The report should record:

- Failure source and terminating event.
- Exit code or signal if available.
- Last known state and timestamp.
- CI run/job link and runner identity.
- Remaining process/container/browser logs.
- Resource manifest and cleanup state.
- Reason no stack trace exists.

A report stating clearly "no stack trace generated because runner was terminated" is far more helpful than an unexplained blank field.

## 39. Handling Overly Long or Repetitive Stack Traces

Some errors produce massive stack traces due to recursion, retry wrappers, generated code, or frameworks. Handling strategy:

- Keep the raw stack trace intact in an artifact.
- Generate a bounded excerpt for the summary.
- Keep exception class, message, cause, and suppressed summary.
- Keep leading frames belonging to application code.
- Explicitly note that the excerpt is truncated.
- Provide a link to the full trace.
- Do not drop frames merely because they sit outside application packages if they are needed to understand the call path.

For repetitive stack traces, detect patterns and display the count of collapsed frames in the UI. Never modify the raw artifact. For recursion or stack overflow errors, capture pre-crash logs and crash dumps if available.

## 40. Failure Report Generation Workflow

A pipeline can execute the following steps:

1. **Capture:** collect test outcome, exception, assertion details, and test context.
2. **Preserve:** save original exception, cause chain, suppressed exceptions, and raw framework output.
3. **Enrich:** attach run/test/attempt/build/environment/correlation metadata.
4. **Collect:** gather relevant screenshots, traces, logs, network, DB/message data, and resource manifests.
5. **Redact:** produce display-safe summaries and artifacts per classification.
6. **Upload:** store artifacts with retention and access policies.
7. **Link:** generate manifests/references linked to the exact run/job/attempt.
8. **Classify:** record outcome, category, and root cause status; keep `unknown` if evidence is insufficient.
9. **Validate:** verify links, permissions, files, and redaction.
10. **Publish:** present summary, stack trace excerpt, evidence links, and cleanup state.

If any step fails, record the failure of the reporting/collection step itself. For instance, if a test failed and screenshot upload also failed, the report must preserve the test failure and mark the artifact status as `upload failed`.

## 41. Troubleshooting Reports Missing Information

| Symptom | Possible Cause | Check and Remediation |
|---|---|---|
| Error message only, no stack | Reporter saved only the message | Store original throwable and invoke framework formatter |
| Missing cause chain | Exception wrapped or serializer dropped cause | Preserve original throwable and serialize cause/suppressed chains |
| Stack trace shows only framework frames | Missing source mapping or bad excerpt filter | Keep full trace, verify build symbols and frame filters |
| Cannot tell which attempt failed | Retries overwrote the report | Attach attempt ID and keep artifacts separate per attempt |
| Evidence link returns 404 | Artifact expired or upload failed | Check artifact ID, retention, and upload outcome |
| Recipient cannot open link | ACL or mismatched identity | Verify permissions; do not make sensitive artifacts public |
| Link opens wrong test/run | Non-unique artifact names | Use run/test/attempt IDs and immutable artifact IDs |
| Cannot join backend logs | Missing correlation ID | Propagate request/message IDs across services |
| Report leaks secrets | Missing redaction or raw log dump | Revoke/rotate secrets, restrict artifacts, and fix capture |
| Wrong root cause conclusion | Confused symptom/deepest cause with root cause | Downgrade to suspected/unknown and gather more evidence |
| Report too long | Entire log embedded in summary | Keep summary brief; move full logs to artifacts |
| Screenshot does not explain failure | Missing trace/network/DOM | Capture additional artifacts tailored to the failure type |

## 42. Anti-Patterns to Avoid

- **Showing only a single assertion line:** lacks context to reproduce.
- **Recording timeout as root cause:** timeout is usually only a symptom.
- **Saving only the deepest cause:** loses wrappers and outer exception semantics.
- **Dropping suppressed exceptions:** loses cleanup or secondary error info.
- **Saving messages without stack traces:** makes source locations hard to find.
- **Truncating stack traces without keeping the full copy:** loses evidence needed for deep investigation.
- **Linking only to the generic pipeline page:** forces readers to hunt for runs/jobs/tests manually.
- **Using runner-local paths:** files often vanish after the job finishes.
- **Merging artifacts across attempts:** obscures which run produced which evidence.
- **Fabricating links or hand-concatenating URLs:** points reports to wrong resources.
- **Making artifacts public for convenience:** risks leaking data or credentials.
- **Embedding raw requests/responses in reports:** can expose tokens or personal data.
- **Omitting correlation IDs:** hinders joining tests with service logs.
- **Auto-assigning root cause from exception class:** classification cannot replace analysis.
- **Letting passing retries erase failed attempts:** loses flaky test history.
- **Omitting artifact collection status:** readers cannot tell why links are missing.

## 43. Failure Report Checklist

**Identity and context**

- [ ] Includes run ID, job ID, worker ID, test ID, and attempt ID.
- [ ] Includes commit/build, ref, and environment.
- [ ] Includes test name, fixture/data ID, and relevant runtime configuration.
- [ ] Includes timestamps, duration, and deadline if timed out.

**Errors and stack traces**

- [ ] Outcome and symptom are clearly stated.
- [ ] Expected/actual or request/response summary is provided where appropriate.
- [ ] Exception type and redacted message are displayed.
- [ ] Original stack trace, cause chain, and suppressed exceptions are preserved.
- [ ] Excerpt highlights application code locations and links to full trace.
- [ ] Root cause is marked confirmed, suspected, unknown, or not applicable.

**Evidence and traceability**

- [ ] Links exist to artifacts suited to the failure type.
- [ ] Artifacts bind to the right run/test/attempt and have clear names.
- [ ] Links are uploaded, permission-checked, and retention-checked.
- [ ] Correlation/request/message/trace IDs are included where needed.
- [ ] Timestamps and timezones align with logs.
- [ ] Retry history is stored per individual attempt.

**Security and operations**

- [ ] Secrets, tokens, cookies, and personal data are redacted.
- [ ] Raw evidence and display-safe reports have appropriate access controls.
- [ ] Cleanup state is reported separately from test outcome.
- [ ] Artifact upload failures are noted explicitly without fabricating links.
- [ ] Reports specify next investigation steps when root cause is unknown.

Displaying root errors, stack traces, and links to evidence transforms failure reports into actionable investigation starting points rather than mere red test alerts. Present symptoms and expected/actual clearly, preserve exception chains and suppressed errors, separate verified root causes from hypotheses, and connect artifacts via run/test/attempt/correlation IDs. When links are uploaded, permission-checked, retention-managed, and redacted prior to publication, teams reproduce failures faster while protecting data and retaining full per-run history.
