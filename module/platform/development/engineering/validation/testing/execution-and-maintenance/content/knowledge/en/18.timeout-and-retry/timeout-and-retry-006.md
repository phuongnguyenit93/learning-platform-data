# Limiting Retry Counts, Wait Intervals, and Backoff

Retrying means re-executing an operation or test after a prior run failed. Retries can help weather transient errors such as brief connection drops, overloaded dependencies, or not-yet-ready resources. However, if retries are unbounded, many workers may resend requests simultaneously, overloading an already slow system even further. If the wrong kind of failure is retried, the team merely delays defect discovery. Therefore, a retry policy must define which errors may be retried, how many times at most, how long to wait between attempts, and when to stop.

In test operations, retries must serve resilience and diagnostics. Every attempt needs its own result, a time limit, and containment within the overall test or job deadline. When a test turns green only after retrying, the initial failure remains a signal to track; never erase traces to turn an unstable test into a clean green pass.

## 1. Distinguishing Attempts, Retries, and Test Retries

An *attempt* is one execution of an operation. The first execution is the initial attempt; subsequent executions triggered by a retry policy are retries. When configured as `maxAttempts = 3`, this usually means at most three executions in total: one initial attempt and two retries. Some tools configure `retries = 2`, meaning two retries after the initial attempt. Document the counting convention explicitly to avoid mismatches between runner configs and operational docs.

Not every retry has the same scope:

| Scope | Examples | Risk when retrying |
|---|---|---|
| Single request or operation | Sending a read request, awaiting resource load | Adds load on the service or repeats side-effecting operations |
| Single step inside a test | Waiting on a UI condition or re-fetching state | Can mask synchronization bugs or continue the test in an unknown state |
| Entire test case | Re-running a profile creation and update flow | Can create duplicate data or leave side effects from the prior run |
| Entire job/suite | Re-running a test job after a runner error | Consumes significant time and may repeat all external actions |

Choose the smallest scope capable of safe recovery. If a read request fails transiently, retrying that request is usually cheaper than re-running the whole test. If failure stems from corrupted test state or unreliable fixtures, retrying the single request solves nothing. Full-test retries are appropriate only when the test starts from a clean state or prevents duplicate side effects.

## 2. Classify Errors Before Retrying

Retries help only when an error can disappear upon re-execution. Before writing a policy, classify errors by cause and recoverability.

| Error type | Common decision | Rationale |
|---|---|---|
| Connection reset, temporary DNS error, unexpected socket close | Bounded retry allowed | Failure may come from brief disruption; verify operation safety |
| Timeout calling downstream dependency | Retryable if deadline remains and operation is safe | Dependency may recover, though the first request might have processed |
| HTTP 429 or 503 | Retryable per `Retry-After` and budget | Server is rate-limiting or temporarily unavailable |
| Certain HTTP 5xx errors | Retryable depending on service contract | Server errors may be transient; not every 5xx self-recovers |
| HTTP 400, 401, 403, 404, or validation errors | Usually do not retry | Resending the same request rarely changes inputs or permissions |
| Wrong assertions or UI defects | Do not retry to mask failures | Wrong results are bugs to fix, not transient disruptions |
| Missing selector, misconfiguration, missing fixture | Do not retry | Test or environment bugs must be fixed directly |
| Explicit cancellation | Do not retry by default | Caller requested stop; retrying may violate deadlines or cancel intent |

This is general guidance, not a rigid lookup table. For example, 404 can be a transient outcome under eventual consistency if API docs specify newly created resources appear after a delay. Conversely, certain 5xx responses are deterministic logic bugs and should not be retried. Policies must follow the service contract, operation type, and observed evidence.

For UI tests, distinguish product bugs from test-environment errors. An element not yet visible because a request is loading may need a condition wait. A button missing due to a UI regression should not be retried repeatedly until it happens to pass by chance. Retries do not substitute for clear assertions and proper wait conditions.

## 3. Choosing Maximum Retry Attempts

The attempt cap should be high enough to bridge brief outages without inflating load or delaying bug detection. No single number fits all test types and services.

When selecting `maxAttempts` or `retries`, weigh:

- **Frequency and duration of transient faults:** how long disruptions typically last and within what window they recover.
- **Cost per attempt:** how much time and resources each request, browser launch, fixture setup, or workflow rerun consumes.
- **Safety:** whether the operation is idempotent or risks duplicate records/notifications.
- **Remaining deadline:** whether attempts and wait intervals fit before the test or job times out.
- **Load impact:** how many workers might retry together and impact dependencies.
- **Failure criticality:** release-critical tests may need to record and halt on the very first failure instead of retrying.

For example, a read request might allow up to three attempts. A UI test creating transactions might run only once to prevent duplicate transactions unless fixtures and actions are designed for safe replay. A long-running task may need status polling rather than re-sending the creation command.

Document explicitly whether the count includes the initial attempt or only retries. Example:

```text
maxAttempts = 3  -> at most 3 executions total
retries = 2      -> 1 initial attempt + at most 2 retries
```

Bound both attempt count and total time. An operation limited to three attempts where each attempt can run forever can still hang indefinitely. Every attempt needs its own timeout; the entire retry sequence needs `maxElapsedTime` or an enclosing deadline.

## 4. Choosing Wait Intervals Between Attempts

The wait interval is the duration between one attempt failing and the next attempt starting. Do not resend immediately, because multiple workers reacting to the same outage can trigger a fresh load spike.

Three primary strategies exist:

| Strategy | Calculation | When appropriate | Drawbacks |
|---|---|---|---|
| Fixed delay | Always wait the same interval, e.g., 500 ms | Lightweight tasks, low contention | Multiple workers synchronize retries at once |
| Linear backoff | Increase by a constant increment, e.g., 500, 1,000, 1,500 ms | When spacing out waits gradually | Slows load ramp-up less than exponential, can still synchronize |
| Exponential backoff | Multiply wait by a factor, commonly 2 | Overloaded services or errors needing recovery time | Grows very rapidly without a cap |

Example exponential backoff with `baseDelay = 500 ms` and multiplier 2:

| Retry | Wait interval before attempt |
|---|---:|
| Retry 1 | 500 ms |
| Retry 2 | 1,000 ms |
| Retry 3 | 2,000 ms |
| Retry 4 | 4,000 ms |

Set `maxDelay` to cap the longest wait interval. Without a ceiling, exponential growth can produce excessively long pauses, tying up workers with no chance of finishing before the deadline.

## 5. Adding Jitter to Prevent Simultaneous Worker Retries

Pure exponential backoff can still cause many workers that failed together to wait 500 ms, 1 second, and 2 seconds in lockstep. When all retries align, service traffic still surges in waves. *Jitter* adds randomness to wait intervals to spread out attempts.

Common variants:

- **Full jitter:** pick uniformly at random between 0 and the current backoff ceiling. Simple to implement and spreads load strongly.
- **Equal jitter:** wait at least half the ceiling, choosing the rest randomly. Avoids overly short intervals.
- **Decorrelated jitter:** next wait depends on the previous wait and is bounded by a cap. Reduces synchronization over extended retries.

Full jitter example:

```ts
type BackoffPolicy = {
  baseDelayMs: number;
  maxDelayMs: number;
};

function fullJitterDelay(
  retryNumber: number,
  policy: BackoffPolicy,
  random: () => number = Math.random,
): number {
  if (!Number.isInteger(retryNumber) || retryNumber < 1) {
    throw new Error('retryNumber must start at 1');
  }

  const ceiling = Math.min(
    policy.maxDelayMs,
    policy.baseDelayMs * 2 ** (retryNumber - 1),
  );
  return Math.floor(random() * (ceiling + 1));
}

const policy = { baseDelayMs: 500, maxDelayMs: 8_000 };
const delay = fullJitterDelay(3, policy);
console.log(`Wait ${delay} ms before retry 3`);
```

This function only computes delay; it does not perform retries, timeouts, or cancellation. In reproducible tests, pass a seeded `random` function rather than relying on global `Math.random()`. In production, randomness should be well-distributed across workers to prevent synchronization.

Jitter does not mean waiting randomly forever. Delays must still fit inside `maxDelay`, `maxElapsedTime`, and the parent layer's deadline. If the server supplies a wait hint, evaluate `Retry-After` before applying jitter per service policy.

## 6. Respecting `Retry-After` and Service Signals

Some APIs return a `Retry-After` header on responses like 429 Too Many Requests or 503 Service Unavailable. Its value may represent seconds to wait or an HTTP-date timestamp. Clients should parse and obey it per API contract, avoiding resending earlier than the server instructs.

When receiving `Retry-After`:

1. Validate whether the header is present and well-formed.
2. Convert the value into a non-negative duration.
3. Compare against remaining deadline time and policy limits.
4. If the required wait exceeds the deadline, stop and return an appropriate error instead of starting a retry that cannot finish.
5. Log the status code, header value, and client decision for traceability.

Do not arbitrarily shorten server-requested delays just to keep retries inside a tight loop. If the instructed wait exceeds the caller's budget, fail and let the orchestrator reschedule or route the task elsewhere. With HTTP-dates, system clock skew can distort calculations; compute intervals carefully and bound them sensibly per contract.

## 7. Calculating Total Time and Retry Deadlines

Attempts plus wait intervals add up to total retry duration. Suppose there are three attempts, each with a 4-second timeout, and wait intervals of 500 ms and 1 second. The worst case consumes nearly 13.5 seconds before even counting setup, teardown, and reporting overhead.

The budget can be estimated as:

\[
T_{total} \leq \sum_{i=1}^{N} T_{attempt,i} + \sum_{i=1}^{N-1} T_{wait,i} + T_{overhead}
\]

Where:

- \(N\) is the maximum total attempts, including the initial run.
- \(T_{attempt,i}\) is the maximum time allocated to attempt \(i\).
- \(T_{wait,i}\) is the wait interval preceding the next attempt.
- \(T_{overhead}\) covers setup, error handling, cleanup, and result recording.

The enclosing deadline must exceed the expected retry budget and preserve room for teardown. When the deadline is an absolute timestamp, each attempt should consume remaining time rather than restarting a full timeout from scratch. For example, if a test has only 2 seconds left, never start a request with a 5-second timeout.

A retry policy should stop whenever any of these occurs: `maxAttempts` reached, error is non-retryable, remaining time is insufficient for another attempt, caller cancelled, or the service instructs stopping requests. Early termination is proper behavior when safe completion is no longer possible.

## 8. Ensuring Idempotency Before Retrying

Idempotency is the property where executing the same request multiple times yields the same business effect as executing it once. Read operations are usually easier to retry than writes, though caches, quotas, and server-side side effects still merit attention. Operations creating orders, transferring funds, sending emails, or issuing commands generally require duplicate protection.

For instance, a client sends an order creation request. The server creates the order, but the response is lost in transit. The client times out and resends. Without server-side idempotency, two orders may be created. A common safeguard sends a unique `Idempotency-Key` per business intent; the server stores the outcome keyed by that token and returns the stored response on duplicate requests. Follow each API's specific contract, as not all servers support this header.

In test suites, scope generated data by run ID and test ID, use isolated fixtures, clean up in teardown, and verify state after timeouts before re-issuing write actions. Never assume a client-aborted request means the server did not process it.

## 9. Avoiding Retry Storms and Load Amplification

Retries can worsen overload. When a dependency slows down, many tests retrying simultaneously surge request volume. If multiple layers each retry independently, call counts multiply. For example, 3 client retries × 3 intermediary service retries × 3 HTTP library retries can produce up to 27 calls for a single initial action.

To prevent amplification:

- Let only one layer own the retry policy for an operation unless layered retries are explicitly justified.
- Enforce attempt caps and total time limits at every layer that retries.
- Use exponential backoff with jitter for shared dependencies.
- Limit concurrency and in-flight requests per service or endpoint.
- Respect 429, 503, and `Retry-After` per contract.
- Use circuit breakers or load shedding when a dependency fails continuously, if supported.
- Track retry rate, recovery-after-retry rate, and generated request volume.

In CI, if multiple workers test a shared environment, cap worker count and keep jobs from retrying the same service on synchronized fixed intervals. If a service is down for maintenance or offline, mass retries yield no useful test signal; mark the environment unavailable and stop per policy.

## 10. Distinguishing Request Retries from Full Test Retries

Request retries and test retries serve different purposes. Request retries recover a single safely repeatable operation. Test retries re-run an entire scenario and may rebuild state from scratch. Never use test retries to cover up a flaky request without preserving the root failure.

With Playwright Test, you can configure retry counts for a test run:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
});
```

In this example, `retries: 1` means a test may run once more if its initial attempt fails. A test passing on retry must be reported as flaky or the runner's equivalent status, never as having never failed. Read per-attempt reports and investigate unstable tests.

Enable whole-test retries only when data can be cleanly re-prepared, resources are isolated, and side effects are controllable. For tests creating transactions, sending notifications, or mutating shared state, consider keeping retries at 0 and fixing root causes before increasing them.

## 11. Monitoring and Tuning Retry Policies

A solid policy must be evaluated with data. Track at least:

- Total attempts and retries by test, endpoint, environment, and browser.
- First-attempt pass rate vs. pass-after-retry rate.
- Rate of errors still failing after exhausting attempts.
- Distributions of wait intervals, per-attempt durations, and total retry time.
- Extra request volume and load placed on dependencies.
- Number of tests flagged flaky, timeout counts, and defect resolution time.

If pass-after-retry rises, the environment likely suffers frequent transient errors. Never raise retry counts solely to boost green rates. Pinpoint the endpoint, browser, worker, or pipeline stage with high failure rates and fix the cause. If retries rarely succeed, lowering attempt limits exposes bugs faster and reduces load.

Every policy change should record its rationale, owner, scope, and review date. For seeds or jitter in tests, log values to reproduce exact wait schedules. Production jitter can use distributed randomness; deterministic tests should inject seeded random generators for repeatability.

## 12. Sample Policy and Checklist

A sample policy for read requests in a test environment might look like this. Use it as a starting point to tune against real metrics:

```yaml
retryPolicy:
  maxAttempts: 3        # Includes initial attempt
  baseDelayMs: 500
  maxDelayMs: 4000
  backoff: exponential
  jitter: full
  maxElapsedMs: 12000
  retryable:
    - connection-reset
    - temporary-network-error
    - http-429
    - http-503
  respectRetryAfter: true
  retryWrites: false
```

Before adopting, verify whether your library or runner supports these fields; this is an illustrative policy structure, not a universal config snippet to paste verbatim into any tool.

- [ ] Defined which errors are retryable and which must stop immediately.
- [ ] Clarified whether `maxAttempts` includes the first attempt.
- [ ] Configured per-attempt timeouts and total retry duration bounds.
- [ ] Configured wait intervals, backoff, `maxDelay` cap, and jitter appropriately.
- [ ] Handled `Retry-After` if supplied by the API.
- [ ] Verified operations are safe to repeat or protected by idempotency keys.
- [ ] Cancellations, wrong assertions, and config errors are not retried by default.
- [ ] Bounded retries to a single clearly responsible layer.
- [ ] Recorded each attempt's result, wait interval, and retry reason.
- [ ] Tests passing after retry are still tracked as flaky signals.
- [ ] Measured retry rates and impact on pipeline duration and dependency load.

Bounding attempt counts, wait intervals, and backoff enables controlled recovery from transient failures. When policies respect deadlines, distinguish recoverable errors, protect writes, and retain per-attempt results, retries become a reliable part of test operations rather than a mechanism that hides defects.
