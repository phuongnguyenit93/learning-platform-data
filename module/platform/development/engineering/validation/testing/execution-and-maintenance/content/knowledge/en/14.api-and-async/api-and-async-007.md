# Distinguishing Application Retries from Test Tool Retries

An API request may be resent because the network temporarily drops, a service returns `503`, or a message consumer has not yet processed a message. A test may also be re-executed because a test runner or pipeline enforces a retry-on-failure policy. Both mechanisms involve repetition, yet their purpose, scope, trigger conditions, and meaning of results are completely different.

**Application retry** is part of product behavior: the application or runtime component actively retries an operation to finish work despite transient failures. **Test tool retry** is an execution-orchestration mechanism: the runner reruns a failed test to see whether the failure reproduces or to temporarily reduce the impact of flaky failures. Confusing the two mechanisms can mask defects, generate duplicate side effects, amplify service load, or misreport quality.

## 1. Two kinds of retries solve two different problems

| Criterion | Application Retry | Test Tool Retry |
|---|---|---|
| Actor | HTTP client, service, job worker, message consumer, or product runtime library | JUnit integration, Maven/Gradle plugin, test runner, or CI orchestrator |
| Goal | Complete a business operation despite transient errors | Re-run a failed test execution to observe reproducibility |
| Repeated unit | Request, transaction, job, message processing, or a scoped operation | Test method, parameterized invocation, test class, suite, or configured job |
| Timing | While the application is processing work | After the test or job is recorded as failed |
| Outcome to evaluate | Did the business operation ultimately complete safely and accurately? | Were the first run and subsequent reruns consistent? |
| Primary risk | Duplicate submission, duplicate processing, load amplification, deadline overrun | Masking flaky tests, losing the initial failure trace, repeating test side effects |
| Evidence | Request/attempt ID, idempotency key, retry count, responses, and business state | Test Run ID, execution/attempt, per-attempt status, logs, and artifacts |

Example: an API client sends an order creation command. The server creates the order, yet the response is lost over the network. Unsure of the outcome, the client resends the request. That is an application retry. If the API test fails due to timeout and CI reruns the whole test method, that is a test tool retry. Both can happen in the same test execution, so each layer must be tracked separately.

## 2. Distinguish retry from timeout, polling, and rerun

These terms often appear together yet are not synonymous:

- **Retry:** re-executing an operation after a prior failure or indeterminate outcome.
- **Timeout:** a time limit on waiting for an operation or an entire task. A timeout does not prove the server never executed the operation.
- **Polling:** periodically querying status to await a completion condition, such as checking an async job's status. Polling does not resend the job-creation command.
- **Rerun:** re-executing a test or job at the test-tool level. A rerun may include full setup and teardown.
- **Resume:** continuing work from a saved checkpoint rather than repeating from the start.
- **Redelivery:** a message broker re-delivering an unacknowledged message or one needing reprocessing. This is messaging-layer delivery behavior; consumers must still handle it safely.

Example with an async API: the client sends `POST /exports`, receives `202 Accepted` with `jobId`, and then polls `GET /exports/{jobId}` until the job finishes. If the client resends `POST /exports` after the first response times out, it can create two jobs. Polling status by `jobId` is not the same as retrying the job creation command.

## 3. Application retry: when should it retry?

Retries are appropriate only when errors are likely transient and the operation can repeat safely. Do not retry every exception or every HTTP status. A validation error from a malformed payload will not vanish a few seconds later; resending adds load and clutters logs.

### 3.1. Error classification

| Error or Outcome | Retryable? | Conditions and Notes |
|---|---|---|
| Connection reset before receiving response | Possibly | Server outcome may be indeterminate; needs idempotency or state verification |
| Transient DNS/network error | Possibly | Bound attempts and deadline; watch for persistent misconfiguration |
| HTTP `408` | Possibly | Determine whether the server already processed the request |
| HTTP `429` | Possibly | Honor `Retry-After`, quotas, and retry budgets |
| HTTP `500`, `502`, `503`, `504` | Possibly | Only when likely transient and the operation repeats safely |
| HTTP `400`, `401`, `403`, `404`, `422` | Usually no | Fix payload, auth, permissions, or resource; retrying won't fix root cause |
| Unique constraint or business rule violation | Usually no | Requires fixing data or business rules |
| Database deadlock/serialization conflict | Possibly | Retry the whole transaction if the transaction re-runs safely |
| Business assertion returning wrong result | Do not auto-retry | Usually a defect needing investigation |

This table is a classification guide, not an absolute rule for all APIs. A service's contract decides which statuses/errors are retryable. For example, an endpoint might return `409` for a temporary lock conflict or `503` for dependency overload; clients must follow the API's specific semantics.

### 3.2. Retry only operations that repeat safely

An operation repeats safely if executing it multiple times produces no unintended additional side effects. Reading data is typically easier to retry than creating payments, sending emails, or allocating resources.

Questions to answer before retrying:

1. Could the server have executed the prior attempt even though the client received no response?
2. Is the request idempotent per the API contract?
3. Is there an idempotency key or stable request ID so the server recognizes resends?
4. Can status be queried by operation ID before resending?
5. Might retries exceed quotas, send duplicate notifications, or charge twice?

The HTTP method alone is not sufficient proof of idempotency. A well-designed `PUT` usually replaces resource state with the specified representation, whereas `POST` may create a new resource each time. Still, servers can define custom contracts; read the API contract rather than inferring solely from method names.

### 3.3. Idempotency keys for side-effecting operations

For operations creating orders, payments, or commands that may be resent, clients can send a unique idempotency key per business intent. On retries of the same intent, the client must keep the key unchanged. The server stores the key alongside the outcome and ensures duplicate-key requests do not execute side effects again.

Example request:

```http
POST /payments
Idempotency-Key: pay-order-ORD-1042
Content-Type: application/json

{
  "orderId": "ORD-1042",
  "amount": 250000,
  "currency": "VND"
}
```

If the client times out and resends the exact request with the same key, the server can return the saved result instead of creating a new payment. This mechanism must be implemented server-side using unique-constrained storage or atomic handling; simply adding a client header does not guarantee idempotency.

Do not generate a new key for each retry of the same operation. Doing so makes the server treat each attempt as a new intent and risk repeating side effects.

## 4. Retry policies: attempts, backoff, jitter, and deadlines

A retry policy must explicitly cap attempts, wait intervals, error types, and total duration. An unbounded policy can tie up threads indefinitely or amplify load when a service degrades.

### 4.1. Capping attempts

Distinguish `maxAttempts` from `maxRetries`:

- `maxAttempts` usually counts the initial call too.
- `maxRetries` usually counts only additional calls after the first.

For example, `maxAttempts = 3` equals one initial attempt plus at most two retries. Documentation, logs, and metrics must use one consistent convention to avoid miscounting.

### 4.2. Exponential backoff

Instead of retrying immediately, clients increase wait intervals between attempts. An illustrative formula:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Where:

- `d0` is the initial wait.
- `n` is the retry index.
- `dmax` is the maximum wait cap.

For example, `d0 = 200 ms`, `dmax = 2 s` gives base waits of 200 ms, 400 ms, 800 ms, then 1,600 ms. These are wait durations before each retry, not request processing durations.

### 4.3. Jitter to prevent synchronized retries

When many clients hit errors simultaneously, exponential backoff without jitter can cause them to retry at the exact same instants. Jitter adds randomness to spread load out.

A full-jitter variant:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^{n-1}))
\]

`U(0, x)` is a random value between 0 and `x`. Choose the jitter variant based on your library or operational standards; log configurations so behavior remains reproducible during investigation.

### 4.4. Deadlines and overall timeouts

Each request may have a connect timeout, response/read timeout, and overall deadline. Retries must fit inside the business operation's deadline. If every attempt gets a timeout longer than the remaining deadline, the client can keep working after the caller has given up.

Before each retry, compute remaining time and continue only if enough remains for a reasonable attempt. When the deadline expires, return a clear error with the retry count and retain the operation ID so callers can query status.

### 4.5. Honor `Retry-After`

When the server returns `429` or `503` with `Retry-After`, clients should comply per contract and quota policy. Apply an overall deadline cap and never retry sooner just because internal backoff is shorter. If the requested wait exceeds the deadline, return an appropriate result rather than holding the request indefinitely.

## 5. Application-layer retry example

The Java example below illustrates a client retrying only errors classified as transient, reusing the same idempotency key across attempts, with backoff and an attempt cap. Interfaces `PaymentGateway` and `RetryableGatewayException` represent the project's contract.

```java
import java.time.Duration;

public final class PaymentService {
    private final PaymentGateway gateway;

    public PaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public PaymentResult createPayment(PaymentCommand command) {
        String idempotencyKey = "payment-" + command.orderId();
        int maxAttempts = 3;
        Duration delay = Duration.ofMillis(200);

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return gateway.createPayment(command, idempotencyKey);
            } catch (RetryableGatewayException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }

                sleep(delay);
                delay = delay.multipliedBy(2);
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }

    private static void sleep(Duration delay) {
        try {
            Thread.sleep(delay.toMillis());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Retry interrupted", ex);
        }
    }
}
```

This is a minimal example illustrating the flow. Production systems should use an appropriate retry library or scheduler supporting jitter, deadlines, cancellation, metrics, and exception classification. Do not catch generic `Exception` and retry everything. `PaymentGateway` must ensure the server or provider handles the idempotency key; otherwise this example is not safe for real payments.

## 6. Retries in asynchronous processing and message brokers

In asynchronous systems, retries can occur at multiple layers:

- Producer retries when sending a message without receiving broker confirmation.
- Broker redelivery when a consumer does not ACK or disconnects before ACK is recorded.
- Consumer retries when a handler encounters a transient error.
- Job scheduler retries of a failed job.
- Test tool retries of a test case verifying the entire flow.

These layers can overlap. Document clearly which layer owns retries and cap total processing attempts so a message is not retried excessively.

### 6.1. At-least-once and duplicate handling

Under at-least-once delivery, a message may be redelivered if the broker misses an ACK. That means consumers can process the same message multiple times. Consumers must be idempotent or deduplicate by message ID/business operation ID.

For example, a consumer receives `OrderPaid` and updates order status. If processing succeeds yet ACK is lost, the message may be redelivered. The handler must check whether the operation already applied or use transactions/unique constraints so the second execution does not record payment twice.

### 6.2. Retry queues and dead-letter queues

Not every error should be retried immediately on the same consumer. A design may route transient failures to a delayed retry queue, and after a fixed number of attempts move them to a dead-letter queue (DLQ) for investigation.

| Processing Outcome | Common Action |
|---|---|
| Succeeded | Commit/ACK message |
| Transient error, retry budget left | NACK/requeue or route to retry queue per policy |
| Invalid payload or unrecoverable business error | DLQ or reject per contract |
| Retries exhausted | DLQ, alert, and record cause |
| Dependency overloaded | Backoff, limit concurrency, and pause consumption if needed |

Never let poison messages redeliver endlessly without bounds. Record message ID, delivery count, exception category, timestamp, and correlation ID. DLQs need a workflow to inspect, fix data or code, and replay safely under control.

### 6.3. Distinguish retries from job status polling

With APIs returning `202 Accepted`, clients typically poll status by job ID. Polling requires an interval, deadline, and terminal conditions such as `SUCCEEDED`, `FAILED`, or `CANCELLED`. If polling times out, do not automatically resend the job creation command; first query status using the received ID or idempotency key.

## 7. Test tool retries: what gets rerun?

A test runner may rerun a test method, a parameterized invocation, a test class, or an entire job. Scope depends on the tool and configuration. Each rerun may repeat setup, fixtures, API calls, database writes, and cleanup.

Example of a test sending an order creation request and verifying the response:

1. Attempt 1 creates the order on the server, yet the test times out before receiving the response.
2. The test runner marks the test failed.
3. CI reruns the test method.
4. Attempt 2 sends the order creation request again.

If the test uses fresh IDs or data, it may create an extra order. If the test reuses the same data on a non-idempotent endpoint, it may hit duplicates or unintended side effects. Test tool retries do not automatically make test operations safe.

### 7.1. Valid uses for test retries

Test retries can be useful to:

- Gather additional evidence on seemingly unstable failures.
- Separate consistently reproducible defects from single-attempt failures.
- Temporarily reduce disruption from known infrastructure issues while the team fixes them.
- Generate flaky-frequency metrics to prioritize fixes.

Test retries do not prove a test is stable. A test failing on the first attempt and passing on a rerun still carries an instability signal that must be preserved in reports. Do not publish only the final pass result.

### 7.2. JUnit does not define a single universal retry policy for all tests

JUnit Jupiter provides lifecycles, extensions, and execution primitives; automatic reruns on assertion failures are usually supplied by extensions, build plugins, or CI orchestrators. Know which tool executes retries and its scope.

For instance, Maven Surefire provides `rerunFailingTestsCount` on supported versions/providers. Configure it in the plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>${maven-surefire-plugin.version}</version>
    <configuration>
        <rerunFailingTestsCount>1</rerunFailingTestsCount>
    </configuration>
</plugin>
```

This parameter instructs Surefire to rerun failed tests per the active provider/version's capabilities. Read reports to tell whether the first run failed and the rerun passed. Do not assume all Surefire providers or versions handle parameterized/dynamic tests identically.

With Gradle, retries are typically configured via a retry plugin or CI mechanism depending on the build. Do not assume Gradle's base `Test` task shares Surefire's parameters or semantics. Document the plugin, version, attempt count, and rerun scope explicitly in build configuration.

## 8. Do not confuse test tool retries with retries inside test code

A test itself may write a retry loop to await eventual consistency or retry a request. That is logic inside test code—neither the application's retry policy nor necessarily the runner's retry mechanism.

Example status-polling test:

```java
@Test
void exportJobEventuallyCompletes() {
    String jobId = exportClient.startExport("dataset-qa-17");

    await()
        .atMost(Duration.ofSeconds(30))
        .pollInterval(Duration.ofMillis(250))
        .untilAsserted(() -> {
            ExportStatus status = exportClient.getStatus(jobId);
            assertEquals(ExportState.SUCCEEDED, status.state());
        });
}
```

This example uses Awaitility-style syntax; declare the corresponding library in the project. The polling loop only queries the status of the same `jobId`; it does not call `startExport` again. If a test calls `startExport` inside the retry condition, each poll can spawn a new job.

Set finite timeouts and check terminal states. If a job transitions to `FAILED`, the test should report that cause instead of polling until timeout. Avoid fixed sleeps whenever bounded conditional polling works.

## 9. Amplification effect across multi-layer retries

If the application retries a request three times and the test runner reruns the test three times, a single test can generate up to nine request calls when each attempt exhausts its retry policy. If a message broker adds redeliveries and consumer retries, executions multiply further.

Illustrative example:

```text
Test runner: up to 3 test attempts
  Each test attempt:
    Application client: up to 3 request attempts
      Service/consumer: may receive redeliveries
```

Actual counts depend on failure points and stop conditions, yet independent caps multiply. Therefore:

- Set an overall retry budget per operation or deadline.
- Avoid configuring unbounded retries across multiple layers.
- Use correlation IDs and operation IDs to connect attempts.
- Bound concurrency and backoff to prevent retry storms.
- Ensure test data and side effects are distinguishable per test attempt.
- Track actual request counts, not merely test method execution counts.

## 10. Designing tests so retries are safe

Retryable tests need data preparation and cleanup such that every attempt is traceable without corrupting other attempts.

### 10.1. Tag identifiers by run, execution, and attempt

Each run should carry:

- Test Run ID: identifies the campaign.
- Test Execution ID: identifies the test case within the run.
- Test Attempt: runner execution index for the test.
- Operation ID: identifies the business operation created by the test.
- Idempotency key: stable identifier for the same business intent during application retries.
- Correlation/trace ID: connects logs across services.

Do not reuse one ID for all concepts. Test Attempt changes when the runner reruns; Idempotency key stays constant for the same business operation. If a new attempt is intended to create a fresh operation, issue a new Operation ID and record its link to the previous execution.

### 10.2. Deciding whether to reuse or recreate data

| Situation | Data in New Attempt |
|---|---|
| Test only reads immutable data | Can reuse after verifying data hasn't changed |
| Test mutates record state | Create fresh records or perform controlled resets |
| Request has idempotency key testing the same operation | Keep the same key and query operation outcome before resending |
| Test needs to verify a new operation | Generate a new operation ID/key, marking it as a new attempt |
| Prior attempt timed out with unknown server state | Look up by operation ID/key before recreating |
| Prior attempt cleanup didn't finish | Determine resource owner and state before cleanup/retry |

Cleanup must delete only resources owned by the attempt or execution. Avoid broad prefix deletions when multiple workers or runs may share an environment without verifying ownership.

### 10.3. Preserve evidence from every attempt

Store first-attempt and subsequent-attempt results separately. At minimum, record:

- Start/end timestamps and status of each attempt.
- Exceptions, assertions, or responses causing failure.
- Build, environment, worker, and test data revision.
- Application-layer retry counts inside that attempt.
- Request/operation IDs and correlation IDs.
- Screenshots, logs, traces, or related artifacts.
- Why the runner decided to rerun and the final aggregated outcome.

If the first attempt fails and a later attempt passes, the overall verdict may be flagged flaky or pass-after-retry per convention, while preserving the initial failure. Never erase logs, rewrite old states, or display only the last run.

## 11. Classifying outcomes after retries

| Outcome | Interpretation | Next Action |
|---|---|---|
| Fails on all attempts | Consistently reproducible failure | Investigate defect or setup failure from evidence |
| Fails then passes | Unstable outcome; possibly flaky, race, or infra glitch | Keep first attempt, analyze diffs, create remediation work |
| Passes on all attempts | No failure observed in this run | Do not rely on retries if the test is already stable |
| Blocked on all attempts | Environment/data preconditions unready | Fix blocker; retries don't replace precondition setup |
| Times out yet operation finished on server | Indeterminate client outcome or delayed observation | Look up operation ID and verify side effects |
| Application retries succeed in one test attempt | Application policy recovered from transient fault | Verify retry count, timing, and business outcome |

Fail-then-pass does not automatically mean an infrastructure glitch. It can indicate an application race condition, shared data, mishandled eventual consistency, or order-dependent tests. Classify only after inspecting logs and execution conditions.

## 12. Example: testing application retry and test rerun separately

Suppose a service sends requests to a payment provider. The test must verify the service preserves the same idempotency key when the provider returns a transient error on the first attempt.

**Testing application retry:** configure a mock or sandbox provider to return `503` first and succeed second. The test invokes the service once, then verifies the service called the provider again with the exact same idempotency key and created only one business payment.

```java
@Test
void retriesTemporaryProviderFailureWithSameKey() {
    when(provider.createPayment(any(), anyString()))
        .thenThrow(new RetryableGatewayException("temporary unavailable"))
        .thenReturn(new PaymentResult("PAY-9001", "SUCCEEDED"));

    PaymentResult result = service.createPayment(command);

    assertEquals("SUCCEEDED", result.status());
    verify(provider, times(2)).createPayment(
        eq(command),
        eq("payment-ORD-1042")
    );
}
```

This test verifies the application's retry policy within a single test execution. No runner rerun is needed to verify provider call counts.

**Testing test tool retry:** if that test fails due to a race or unstable environment, CI may rerun the test method. The report must show Attempt 1 and Attempt 2. A runner rerun does not prove application retry works; those are two separate observations.

In integration tests against real/sandbox providers, use dedicated data and idempotency keys per execution, and look up operation state after timeouts before recreating. Never let runner retries accidentally charge or create multiple real payments.

## 13. Observing and measuring retries

Retries should be observed as operational signals. Logging only the final "success" hides whether the system constantly relies on retries to succeed.

Useful metrics:

- Count of retried requests/operations and retry success rate.
- Average attempts, p95 attempts, and operations exhausting retry budgets.
- Error distribution by status code, exception category, and dependency.
- Backoff wait time and total post-retry latency.
- Counts of message redeliveries, consumer retries, and DLQ entries.
- Count of rerun test executions, fail-then-pass rate, and flaky rate.
- Ratio of test retries caused by environment faults versus assertions or race conditions.
- Counts of duplicate side effects or idempotency conflicts.

Logs should include structured fields like `operation_id`, `attempt`, `max_attempts`, `retry_reason`, `backoff_ms`, `correlation_id`, `test_run_id`, and `test_execution_id` where relevant. Never log tokens, secrets, or sensitive payloads.

Do not merge application-retry and test-tool-retry metrics into a single number. Merging hides whether the product is recovering from transient faults or the test suite itself is unstable.

## 14. Retry policies in CI/CD

A test retry policy should be explicitly governed:

1. Apply only to test groups with documented justification or temporarily flagged as flaky.
2. Cap rerun counts and total job duration.
3. Preserve reports and artifacts for every attempt.
4. Never convert a failed test into a clean pass without recording the initial failure.
5. Track fail-then-pass tests and assign owners to fix them.
6. Set an expiration date to review or remove retry workarounds.
7. Never use retries to bypass product defects or quality gates.

For critical tests such as migrations, payments, authorization, or data integrity, think carefully before enabling auto-reruns. One failure can be a release-protecting signal; passing on retry does not erase the risk exposed on the first run.

### 14.1. Controlled retry quarantine

If a flaky test disrupts pipelines, temporarily quarantine it via a workflow with an owner, ticket, rationale, impact scope, and review date. Quarantine does not mean deleting quality checks; keep a separate pipeline or schedule running it to gather evidence.

Never leave tests in quarantine indefinitely. Track test age, failure counts, known causes, and remediation plans. Once fixed, rerun repeatedly and under appropriate concurrency before restoring it to the main quality gate.

## 15. Common mistakes and prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Retrying every exception | Repeats unrecoverable errors and amplifies load | Classify transient vs. permanent errors |
| Retrying resource-creating POSTs without idempotency | Creates duplicate orders, payments, or jobs | Use idempotency keys and query operation status |
| Generating a new key on each retry | Server treats each send as a new operation | Keep keys stable for the same business intent |
| Unbounded attempt counts | Requests drag on and cause retry storms | Enforce max attempts, deadlines, backoff, and jitter |
| Multi-layer retries without a shared budget | Actual call volume grows exponentially | Assign retry ownership and total caps |
| Polling by recreating jobs | Spawns duplicate jobs and side effects | Poll status using the received job ID |
| Non-idempotent consumers | Message redelivery repeats side effects | Deduplicate by message/operation ID |
| Test runner rerunning without resetting data | Later attempts see leftover state from earlier ones | Isolate data or perform controlled resets |
| Keeping only the last attempt's result | Hides flaky tests and erases initial failure traces | Save history of all attempts |
| Test code retrying failing assertions | Delays defect detection | Poll async conditions with deadlines; never retry business assertions arbitrarily |
| Using test retries to turn CI green | Misrepresents pipeline quality | Track fail-then-pass and fix root causes |

## 16. Workflow for investigating a failure involving retries

1. **Identify the retry layer.** Request client, service, message broker, consumer, test code, build plugin, or CI orchestrator?
2. **Gather identifiers.** Test Run ID, Execution ID, Attempt, Operation ID, message ID, and correlation ID.
3. **Reconstruct the timeline.** Request, response, timeout, backoff, redelivery, ACK, and rerun timestamps.
4. **Check side effects.** Did the server create/update resources before client timeout? Are there duplicates?
5. **Assess idempotency.** Did resends use the same key and get atomic server handling?
6. **Check the retry budget.** Are multiple retry layers overlapping or exceeding deadlines?
7. **Compare attempts.** Did build, environment, worker, data revision, or dependency health differ?
8. **Classify root cause.** Product defect, environment fault, race condition, data issue, test defect, or wrong retry policy?
9. **Fix and verify.** Run targeted tests, parallel tests, failure/recovery tests, and monitor retry metrics.

Do not raise retry counts before locating the root cause. If the root cause is a bad payload or broken assertion, retrying more only delays detection and adds noisy logs.

## 17. Checklist for distinguishing and managing both retry types

**At the application layer**

- [ ] Transient errors and non-retryable errors are defined.
- [ ] Side-effecting operations have idempotency keys or status-lookup mechanisms.
- [ ] Same operation retains the same key across retries.
- [ ] Max attempts, backoff, jitter, and overall deadlines are enforced.
- [ ] `Retry-After`, quotas, and retry budgets are honored.
- [ ] Message consumers have deduplication/idempotent handling and proper DLQs.
- [ ] Status polling never accidentally resends job creation commands.
- [ ] Dedicated metrics/logs exist for application retries.

**At the test tool layer**

- [ ] The tool/plugin executing reruns and its scope are known.
- [ ] Rerun counts and job durations are capped.
- [ ] First attempt and every rerun are stored separately.
- [ ] Test data and side effects are safe when tests rerun.
- [ ] Fail-then-pass outcomes are classified and tracked as flakiness signals.
- [ ] Reruns are never used in place of fixing defects or blockers.
- [ ] CI reports show rerun test counts and per-attempt outcomes.
- [ ] Retry workarounds have owners and review dates.

**When both layers operate together**

- [ ] Logs link Test Attempt with Operation ID and application retry attempts.
- [ ] Total invocation counts are capped to prevent load amplification.
- [ ] Timeouts and deadlines are allocated consistently.
- [ ] No duplicate side effects occur after timeouts, redeliveries, or reruns.
- [ ] Reports separate application recovery from test stability.

Application retries help products recover from transient errors while fulfilling business work. Test tool retries help re-observe an execution and expose test instability. By separating actors, scopes, idempotency, retry budgets, and per-attempt histories, teams can leverage retries without masking defects, duplicating side effects, or distorting test outcomes in CI/CD.