# Distinguishing Accepted Tasks from Completed Tasks

In asynchronous systems, a request can be accepted for processing before the actual work finishes. For example, a user submits a report export request; the API checks permissions, enqueues the request, and returns a job ID. Generating the report file may take seconds or minutes afterward. If the client interprets the acceptance response as completion, the UI might display success prematurely, offer a download link for a non-existent file, or ignore errors occurring during processing.

Test design must clearly distinguish **request accepted**, **task in progress**, and **task completed**. Each state must have a meaning, transition conditions, and observable behavior defined in the contract. Tests must verify the initial response, the task-tracking resource, the final state, the business result, and related side effects.

Within **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn requirements and business rules into test cases with explicit inputs, expected results, and traceability. This article guides modeling the asynchronous task lifecycle, designing APIs and tests for accepted/completed states, handling polling or callbacks, testing timeouts/retries/cancellations, and controlling race conditions.

## 1. Accepted Does Not Mean Completed

A synchronous request normally returns a response only after the main operation finishes or fails. With an asynchronous request, the server can acknowledge receipt and process later. These two milestones are different:

- **Accepted:** the system has accepted the request under the guarantees published in the contract. The task may be waiting or not yet executing.
- **Queued:** the task has been placed into a queue or scheduling mechanism.
- **Running:** a worker has begun executing the work.
- **Completed / Succeeded:** the work finished successfully and the result can be accessed per the contract.
- **Failed:** the work ended with an error that cannot auto-recover under current policy.
- **Cancelled:** the work was cancelled and the system confirms it will not continue executing the remaining work per the rules.

An acceptance response does not by itself prove the work has run, much less that the result is ready. The contract must state what `accepted` guarantees: that the request passed validation, that the job was persisted durably, that the job was published, or only that it entered an in-memory scheduler.

If the server returns accepted yet loses the job on restart, that may violate durability if the contract promises durable storage. If the contract only promises transient acceptance, tests must reflect that exact guarantee. Never infer guarantees from state names alone.

## 2. HTTP Responses for Asynchronous Operations

`HTTP 202 Accepted` is commonly used when a request has been accepted for processing but processing is not yet complete. The response may include a job ID, a URL to track status, and polling hints. `202` does not mean the task has certainly succeeded; the final outcome must be retrieved via another mechanism.

Example:

~~~http
POST /reports
Content-Type: application/json

{
  "reportType": "monthly",
  "month": "2026-11"
}
~~~

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/J-8421
Retry-After: 3
Content-Type: application/json

{
  "jobId": "J-8421",
  "status": "ACCEPTED",
  "statusUrl": "/jobs/J-8421"
}
~~~

Client queries status:

~~~http
GET /jobs/J-8421
~~~

While running:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "J-8421",
  "status": "RUNNING",
  "progress": 45
}
~~~

When completed:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "J-8421",
  "status": "SUCCEEDED",
  "resultUrl": "/reports/R-192"
}
~~~

This is only one sample contract. An API may use a different response body or headers; tests must follow the actual documentation.

### 2.1. Distinguishing Response Codes

| Response Code | Common Meaning | What to Verify |
|---|---|---|
| 200 OK | Request was processed and has a success response | Synchronous result is ready per contract |
| 201 Created | A resource was created | What resource was created; whether resource creation means job completion |
| 202 Accepted | Request accepted for further processing | Do not conclude final success yet; must have a way to track or receive results |
| 400 Bad Request | Malformed syntax or invalid parameters | Do not create a job if validation fails before acceptance |
| 401 / 403 | Unauthenticated or unauthorized | Do not accept unauthorized work |
| 409 Conflict | Request conflicts with current state or operation | Duplicate handling, disallowed state, or idempotency per contract |
| 429 Too Many Requests | Rate limit exceeded | Do not create jobs outside policy; may include `Retry-After` |
| 5xx | Server-side error | Distinguish errors before acceptance from errors after the job was recorded |

Do not rely solely on status codes to conclude whether a job was created. For example, a client might receive `500` because a response failed after the job was already saved. Upon retry, the server must have an idempotency policy or query capability to avoid creating duplicate jobs.

### 2.2. What Information Should the Initial Response Carry?

Depending on the contract, an acceptance response may include:

- Unique Job ID.
- Initial status.
- Status URL or `Location` header.
- `Retry-After` or polling hints.
- Acceptance timestamp.
- Request/correlation ID.
- Idempotency or replay details if the request was submitted previously.

Tests must verify these identifiers are consistent. The Job ID in the response must be queryable; the status URL must point to the right job; the correlation ID must link acceptance logs with processing logs.

## 3. Task Lifecycle Model

A simple model:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> QUEUED
    RUNNING --> FAILED
    ACCEPTED --> CANCELLED
    QUEUED --> CANCELLED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
~~~

The diagram illustrates several common states. Real systems may merge `ACCEPTED` and `QUEUED`, or add `SCHEDULED`, `PAUSED`, `EXPIRED`, `PARTIALLY_SUCCEEDED`, or `COMPENSATING`. Derive the state machine from real requirements and designs.

### 3.1. Clear State Definitions

| State | Agreed Meaning | Terminal State? |
|---|---|---|
| ACCEPTED | Request was accepted under published guarantees | No |
| QUEUED | Waiting for a worker or scheduled execution time | No |
| RUNNING | Work is executing | No |
| RETRY_WAIT | Waiting for the next attempt after a retryable error | No |
| CANCEL_REQUESTED | Cancellation request received, stop not yet confirmed | No |
| SUCCEEDED | Work completed successfully | Yes |
| FAILED | Work ended in failure | Yes, unless manual retry exists |
| CANCELLED | Cancellation completed per policy | Yes |
| EXPIRED | Job or result expired per contract | Usually yes |

Some states may carry different names. What matters is identifying which state only describes acceptance, which reflects active execution, and which proves a final outcome.

### 3.2. Valid and Invalid State Transitions

Tests must check both permitted and forbidden transitions. Examples:

- `ACCEPTED` to `QUEUED`: valid when the job is scheduled.
- `QUEUED` to `RUNNING`: valid when a worker picks up the work.
- `RUNNING` to `SUCCEEDED`: valid when results are committed.
- `RUNNING` to `FAILED`: valid when an error terminates the job with no retries left.
- `SUCCEEDED` to `RUNNING`: normally invalid unless a mechanism creates a new run.
- `CANCELLED` to `SUCCEEDED`: invalid once cancellation has been confirmed complete.
- `FAILED` to `RETRY_WAIT`: valid only if the error is retryable and policy permits.

If the system allows retrying a `FAILED` job, define whether it is the same job with a new attempt or a new job linked to the original job. Tests must not assume a terminal state automatically returns to `RUNNING` without an explicit rule.

## 4. Job Tracking and Result Resources

An asynchronous API often separates request, job, and result resources. They may have distinct lifecycles.

Example:

- Report creation request is accepted.
- Report processing job is running.
- Job finishes and produces a report resource.
- Report is downloadable for a fixed retention period.
- Job metadata may be retained longer or shorter than the result file.

Tests must make sure job status and result availability are not conflated.

### 4.1. Verifying Result Readiness

While status is `ACCEPTED`, `QUEUED`, or `RUNNING`, the result URL may not exist yet or may not be accessible. Once status is `SUCCEEDED`, the result must be ready per published guarantees.

| Job Status | Expected Result Endpoint Behavior |
|---|---|
| ACCEPTED | No result yet; respond per contract, do not return a placeholder complete file |
| QUEUED | No result yet |
| RUNNING | No final result yet; may return progress or partial output if supported |
| SUCCEEDED | Result exists and is accessible per authorization rules |
| FAILED | Safe error details; do not return a fake success result |
| CANCELLED | Do not return a complete result if cancelled prior to commit |
| EXPIRED | Return expired status or resource error per contract |

If job status transitions to `SUCCEEDED` before the result file or resource is committed and accessible, clients may see success yet fail to download the result. Tests must verify consistency between terminal status and result availability.

### 4.2. Job IDs and Access Control

A Job ID must not be treated as proof of authentication. Users may only view statuses or results within their authorized scope. Tests must verify:

- User A cannot read User B's job merely by swapping IDs.
- Tenant scoping is enforced on both the status endpoint and the result endpoint.
- Job IDs are unpredictable if the contract requires unguessable identifiers.
- Responses do not leak input data, internal errors, or sensitive information.
- When a user's permissions are revoked while a job is running, result access policy is applied consistently.

## 5. Status Polling

Polling is how a client periodically calls the status endpoint to learn how far a job has progressed. Polling requires rules for frequency, limits, terminal states, and error responses.

### 5.1. Polling Behavior

- Status endpoint returns the current state of the right job.
- Status may stay unchanged between two polls if no progress occurred.
- Clients must not interpret `ACCEPTED` or `RUNNING` as completion.
- Once status reaches a terminal state, clients stop polling per contract.
- `Retry-After` or polling intervals are respected if present.
- Polling too frequently does not cause the system to create extra jobs or mutate business state.
- Polling a non-existent or expired job returns errors matching the contract.

### 5.2. Eventual Consistency

The status store and workers may update in separate components. Therefore, right after a `202` response, the status endpoint might temporarily not see the job if the architecture allows a propagation delay. However, the allowed delay and guarantee must be defined.

If the contract promises the job is immediately queryable after acceptance, tests must verify that. If the system uses eventual consistency with a maximum convergence window, tests should wait within the specified bound rather than demanding the new state appear instantaneously.

Do not use a fixed sleep as an oracle. Use bounded polling, increasing intervals, or an observable synchronization condition. When the deadline expires, tests must fail clearly with the last observed state.

### 5.3. Polling Must Not Mutate the Job

`GET` status should be a read operation. Calling it repeatedly must not trigger new attempts, reset execution timers, or alter progress. Tests can poll repeatedly and verify execution counts, state, and side effects remain unchanged by reads.

## 6. Callbacks, Webhooks, and Completion Notifications

Instead of polling, a system may send a callback when a job finishes. Callbacks eliminate continuous querying but introduce duplicate, retry, and event-ordering scenarios.

Tests must verify:

- Callbacks are sent only for specified events and statuses.
- Callbacks carry accurate job ID, event ID, and correlation ID.
- Signatures or authentication mechanisms are verified.
- Callbacks can be retried when the receiving endpoint fails to respond.
- Consumers handle duplicate callbacks idempotently.
- Late callbacks do not roll back terminal states.
- `SUCCEEDED` callbacks are emitted only after results are committed per contract.
- Callback delivery failure does not turn a succeeded job into `FAILED` if only notification failed.

If both callbacks and polling exist, both channels must reflect the same source of truth. Temporary display lag may occur, but they must not contradict indefinitely or allow stale states to overwrite newer ones.

## 7. Timeouts: Request Timeout and Job Timeout

At least two types of timeouts must be distinguished:

- **Request timeout:** the client or gateway stops waiting for a response to the job-creation request. The job may already have been accepted or even completed.
- **Execution timeout:** the job exceeds its maximum execution duration and is stopped, marked timed out, or transitioned to retry per policy.

A request timeout does not prove the server did not receive the job. If the client retries blindly, duplicate jobs may be created. Tests should simulate the server committing the job while the response is lost, followed by the client resending with the same idempotency key.

### 7.1. Timeout Matrix

| Test ID | Scenario | Expected Result |
|---|---|---|
| TIME-01 | Client times out before response; server has not accepted | Retry per contract creates no ambiguous state |
| TIME-02 | Server saved job but response was lost | Retry with same key returns or references the same job |
| TIME-03 | Job runs past execution deadline | Transitions to timeout/failure or retries per policy |
| TIME-04 | Worker disconnects while running | Job is recovered, retried, or marked failed per guarantee |
| TIME-05 | Status endpoint times out | Client retrying GET causes no side effects |
| TIME-06 | Callback times out on receiver side | Sender retries per policy; receiver handles duplicates safely |

Do not merge request timeouts and execution timeouts into one generic status if the system needs to distinguish them. Clients need to know whether the request was accepted; operators need to know whether the job exceeded its processing deadline.

## 8. Retries and Execution Counts

Retries can happen at the client, API gateway, queue, worker, or external dependency. Without clarifying which layer retries, an operation can execute multiple times unexpectedly.

The contract and design must clarify:

- Which error types are retried.
- Maximum retry count.
- Fixed or exponential backoff.
- Whether jitter is used.
- Maximum total duration from first to last attempt.
- Whether the job keeps the same ID across attempts.
- Whether attempt count is exposed to clients.
- How the final error is stored and returned.
- How side effects committed before an error are protected.

### 8.1. Retrying Is Not Creating a New Job

When a worker retries the same job, status may pass through `RETRY_WAIT` and back to `RUNNING` with an incremented attempt count. When a client resends a job-creation request, the server may replay the existing job ID via an idempotency key. These two behaviors differ and require separate tests.

### 8.2. Verifying Backoff and Limits

If policy specifies at most 3 attempts, tests must verify no fourth attempt runs. If backoff is capped, record attempt timestamps using a controllable clock. Avoid tests relying on long real-time waits; use fake clocks or test schedulers whenever possible.

## 9. Task Cancellation and Race Conditions

Cancelling an asynchronous job is not always instantaneous. A cancellation request may be accepted while a worker is actively running. The contract must distinguish `cancel requested` from `cancelled confirmed`.

For instance, a user submits a cancellation while a job is generating a file. The worker may be partway through writing the file or may have already committed the result. The system must define up to which point cancellation is possible and which side effects need cleanup or compensation.

### 9.1. Cases to Test

- Cancel while the job is `ACCEPTED` or `QUEUED`.
- Cancel while the job is `RUNNING` and before the commit point.
- Cancel right as the job transitions to `SUCCEEDED`.
- Cancel after the job is already `SUCCEEDED`.
- Cancel a job already `FAILED` or `CANCELLED`.
- Two simultaneous cancel requests.
- Cancel during worker retry wait.
- Cancel after an irreversible side effect has occurred.

### 9.2. Cancellation Racing Against Completion

When cancellation and completion happen nearly simultaneously, the system needs a deterministic rule for the final state. Either one may win depending on commit points or transaction ordering. Tests must control synchronization points to reproduce the race, then verify:

- Only one valid terminal state is recorded.
- Result resources appear only if the job is confirmed `SUCCEEDED`.
- If `CANCELLED` wins, uncommitted side effects are prevented or compensated per policy.
- If `SUCCEEDED` wins, the cancel response reflects that the job already completed.
- Callbacks or events do not emit two conflicting terminal states.

Do not write tests asserting cancellation always wins or completion always wins unless the specification defines that rule.

## 10. Progress Data and Terminal State

Some jobs report progress percentage, current step, or processed item counts. Progress is purely observational information; it is not proof of completion unless defined so by the contract.

Tests must clarify:

- Is progress bounded between 0 and 100?
- Can progress decrease, and does a retry reset it?
- Does 100% mean `SUCCEEDED`?
- Can status still be `RUNNING` while progress is 100% awaiting commit?
- Are partial results accessible before the job finishes?
- Are processed, succeeded, and failed item counts consistent?
- Do batch jobs support `PARTIALLY_SUCCEEDED`?

Never infer a job has completed solely because progress equals 100. Terminal status must reflect the business commit and completion criteria.

## 11. Sample Test Cases for Accepted and Completed

Suppose a report-generation API uses a job resource, returning `202` on acceptance; the status endpoint returns `ACCEPTED`, `QUEUED`, `RUNNING`, `SUCCEEDED`, or `FAILED`; the result URL is available only on `SUCCEEDED`. This is an illustrative contract—substitute your actual contract.

| Test ID | Input / Action | Expected Result |
|---|---|---|
| ASYNC-01 | Send valid report creation request | `202`, includes job ID and status URL; initial status is `ACCEPTED` or specified initial state |
| ASYNC-02 | Poll immediately after acceptance | Does not report `SUCCEEDED` if work has not completed |
| ASYNC-03 | Poll while worker is running | Status `RUNNING`; progress if present matches contract |
| ASYNC-04 | Job completes successfully | Status `SUCCEEDED` and result URL is accessible |
| ASYNC-05 | Worker encounters terminal failure | Status `FAILED` with safe error code; no success result returned |
| ASYNC-06 | Job is queued | No complete result available yet |
| ASYNC-07 | Repeatedly GET status | Creates no new attempts or side effects |
| ASYNC-08 | Non-existent job ID | Returns not-found error per contract |
| ASYNC-09 | Different user queries the job | Rejected per authorization policy |
| ASYNC-10 | Duplicate job creation request with same idempotency key | Does not create duplicate business jobs |
| ASYNC-11 | `202` response lost after job saved; client retries with same key | Returns or references the same job |
| ASYNC-12 | Cancel a queued job | Transitions to `CANCELLED` per policy; worker does not run cancelled job |
| ASYNC-13 | Cancel racing against completion | One valid terminal state per commit point |
| ASYNC-14 | Job exceeds execution deadline | Timeout/failure/retry per policy; accurate attempt count |
| ASYNC-15 | Callback redelivered with same event ID | Receiver handles idempotently; no repeated side effects |

### 11.1. Verify Results, Not Just Status

For `ASYNC-04`, do not stop at verifying `SUCCEEDED` status. Verify the result resource exists, content is readable, metadata is accurate, checksum or record counts match if contracted, and access controls are enforced.

For `ASYNC-05`, verify the job is not left stuck in `RUNNING` indefinitely, errors are safely classified, temporary resources are cleaned up, and retries occur only if allowed by policy.

## 12. Testing Durability of Acceptance

A critical question is what happens if the server or worker restarts immediately after returning accepted.

If the contract guarantees the job is durably saved before responding, tests must:
1. Send the job creation request.
2. Receive accepted and the job ID.
3. Stop or restart the worker/server in a controlled test manner.
4. Query the job again by ID.
5. Verify the job still exists and resumes or recovers per policy.
6. Verify no job loss and no duplicate execution beyond guarantees.

If the system uses both a database and a message broker, a gap may exist between committing the job and publishing the message. A transactional outbox or equivalent mechanism can ensure the job is emitted after saving. Tests should inject faults at the commit/publish boundary to verify no work is lost.

Do not assume every `accepted` system offers identical durability. The guarantee level must be stated in the contract and tested strictly against that commitment.

## 13. Consistency Between Status, Events, and Results

State may be updated across databases, caches, queues, and event streams. When components update asynchronously, clients may temporarily observe differing values.

Tests must clarify consistency guarantees:
- Does the status endpoint read from the authoritative store or a cache?
- Is the `SUCCEEDED` event emitted after the result commits?
- Is there a maximum convergence time between status and result?
- Can a late event overwrite a newer status?
- Do consumers check job version or event sequence?

For example, a job is `SUCCEEDED` in the database while a cache still shows `RUNNING` briefly. If the contract permits eventual consistency, tests must verify convergence within the deadline. If the contract requires the status endpoint to reflect committed state immediately, stale cache is a defect.

Use version or sequence numbers to prevent old events from rolling back state. Tests can emit a `RUNNING` event after a `SUCCEEDED` event and verify terminal state is never downgraded.

## 14. Time, Deadlines, and Clocks

Asynchronous jobs often depend on time: schedules, deadlines, leases, visibility timeouts, retry backoff, and result retention limits.

Distinguish:
- When the request was accepted.
- When the job started.
- When the job finished.
- Execution deadline.
- Queue visibility/lease expiry.
- Result retention expiry.
- Callback delivery deadline.

Tests should check before, at, and after time boundaries per published rules. Use controllable clocks or test schedulers to avoid waiting in real time. Document timezone, precision, and clock source whenever they affect results.

A job finishing past its deadline might still produce a result marked late, or be cancelled with no result; these are two distinct policies. Expected results must follow the contract.

## 15. Collecting Evidence and Traceability

In asynchronous flows, a single test case spans multiple requests and components. Preserve evidence to link the entire lifecycle.

| Evidence | Purpose |
|---|---|
| Request ID / idempotency key | Identifies initial intent and retries |
| Job ID | Queries the right job |
| Correlation ID / trace ID | Links API, queue, worker, and callback logs |
| Accepted timestamp | Establishes acceptance time |
| State transition history | Reconstructs the lifecycle |
| Attempt number | Verifies retry policy |
| Worker ID / lease | Investigates execution and recovery |
| Result ID / URL | Verifies final output |
| Error code / failure category | Verifies failure classification |
| Callback event ID | Identifies duplicate callbacks |
| Final state and side effects | Verifies business invariants |

Do not store tokens, secrets, or sensitive data in test artifacts. Store reference identifiers and sanitized summary data instead.

## 16. Test Design Process

1. **Define acceptance contract:** which requests are valid, what triggers job creation, and what `accepted` guarantees.
2. **Model the state machine:** list states, transitions, terminal states, and forbidden transitions.
3. **Define job/result resources:** IDs, status URL, result URL, metadata, and access controls.
4. **Select observation mechanisms:** polling, callbacks, webhooks, or a combination.
5. **Design happy-path tests:** accepted, queued, running, succeeded, and result readiness.
6. **Design failure tests:** validation, worker failures, timeouts, retry exhaustion, and dependency unavailability.
7. **Design duplicate/retry tests:** same idempotency key, lost responses, repeated callbacks/messages.
8. **Design cancel/race tests:** cancelling while queued/running and racing against completion.
9. **Test durability/consistency:** restarts, outbox, stale status, out-of-order events, and deadlines.
10. **Traceability:** link tests to API contracts, state transitions, SLAs, and business invariants.

### 16.1. Review Checklist

- Is `accepted` clearly defined and distinguished from `completed`?
- Does the initial response include a job ID and tracking mechanism?
- Does the status endpoint distinguish intermediate and terminal states?
- Are results available only when completion conditions are met?
- Are both valid and invalid state transitions tested?
- Does polling stop at terminal states without causing side effects?
- Do callbacks include authentication, retries, and deduplication?
- Are request timeouts distinguished from execution timeouts?
- Are retries bounded with clear backoff and attempt counts?
- Does cancellation handle races against completion?
- What durability does `accepted` guarantee, and do restart tests match it?
- Are status, events, and results consistent per guarantees?
- Are jobs/results protected by tenant and authorization controls?
- Are correlation IDs, transition history, and final evidence preserved?

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `202 Accepted` as job success | Client reports completion prematurely | Poll or listen for terminal-state events |
| Missing job ID / status URL | Client has no way to track work | Return identifiers and lookup mechanism per contract |
| Status `SUCCEEDED` before result is ready | Client fails to download result | Synchronize result commit and terminal status |
| Merging request timeout with job timeout | Retries create duplicate jobs or mishandle state | Separate the two deadlines and enforce idempotency |
| Polling too aggressively or forever | Increases load and creates client loops | Use `Retry-After`, backoff, and terminal conditions |
| Non-idempotent callbacks | Redelivered events create duplicate side effects | Deduplicate by event/job ID |
| Assuming cancellation is always instant | Worker keeps running or commits after cancel | Distinguish cancel requested from cancelled confirmed |
| Not testing restart after acceptance | Jobs may be lost after response | Test durability according to guarantees |
| Old events overwriting newer states | Terminal job regresses to `RUNNING` | Use version/sequence and transition guards |
| Checking only 100% progress | Confuses progress with completion | Rely on terminal status and verify results |

## 18. Conclusion

An accepted task and a completed task are two distinct milestones in asynchronous systems. `Accepted` confirms the request was taken in under a specific guarantee; it does not prove the worker has run or that results are ready. Only an appropriate terminal state together with committed results confirms work completed per the contract.

A solid test suite models the job lifecycle and verifies initial responses, status resources, result readiness, polling/callbacks, timeouts, retries, cancellation, durability, and consistency. Inspect both final data and side effects, construct controlled race conditions, and trace every step via job IDs and correlation IDs. When states and guarantees are well defined, clients accurately reflect progress and testers catch defects at both acceptance time and completion time.
