# Reconciling Results When the Response Succeeds Yet Background Tasks Fail

An API can return a successful response even while the background task initiated by the request fails afterward. This is common in asynchronous processing systems: the request is validated and recorded, a job or message is created, the API responds to the client, and only then does a worker perform work against databases, object storage, message brokers, or external services.

Therefore, distinguish **the API accepted the request**, **the task completed**, and **the business outcome was confirmed**. HTTP 2xx only carries the meaning defined by the endpoint's contract. For asynchronous APIs, a `202 Accepted` response typically indicates the request was accepted for processing; it does not assert that the work has finished. Even when an endpoint returns 200 or 201, the contract may still define the response as confirming job creation rather than final completion.

This guide explains how to track background task lifecycles, reconcile responses with job states and business outcomes, handle retries and redelivered messages, design outboxes, test failure paths, and collect traceable evidence in CI/CD.

## 1. Distinguish acceptance, execution, and completion

An asynchronous flow typically has multiple milestones:

| Milestone | Meaning | Typical Evidence |
|---|---|---|
| Request received | API received the request | Access logs, request ID |
| Request validated | Request passed syntax, permission, and initial checks | Validation result |
| Accepted | System recorded the request and committed to process per contract | HTTP response, operation/job ID |
| Enqueued | Work was written to a queue or outbox | Message ID, outbox record |
| Started | Worker began processing | Job state, worker event |
| Executed | Worker performed processing steps | Step result, downstream response |
| Committed | Business outcome persisted durably | Database transaction, resource version |
| Completed | Task met its defined completion criteria | Terminal job state |
| Notified | Client or caller was informed of the outcome | Webhook delivery or event |

These milestones do not necessarily share a single transaction or occur at the same time. For example, an API may save a job and outbox record in one transaction and return 202. A worker processes the message later. If the payment service declines, the job can transition to `FAILED` even though the initial API response remains 202.

A test checking only a 2xx status code will miss processing failures occurring after acceptance. Tests must identify which milestone is the target and track execution until that milestone.

## 2. What might a 2xx response actually be confirming?

Response semantics must be read from the API contract:

- **200 OK:** request was processed successfully per endpoint semantics. On asynchronous endpoints, an API might use 200 to return the current operation resource; inspect the response body and contract carefully.
- **201 Created:** a resource was created, such as a job or export request. Creating the resource does not mean the background task has completed.
- **202 Accepted:** request was accepted for processing, which may not have started or completed yet.
- **204 No Content:** endpoint confirms the action per contract without returning a body; if the action triggers background work, clients need another mechanism to track it.

Do not infer business outcomes solely from HTTP status codes. Inspect the response body, headers, operation ID, status URL, and endpoint documentation.

Example 202 response:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-8f31
Retry-After: 3
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-8f31",
  "status": "ACCEPTED",
  "statusUrl": "/operations/op-8f31"
}
~~~

This response indicates the operation was created or accepted per contract. The client must query the status URL or wait for a callback to learn the final outcome.

## 3. Lifecycle model of a background job

Define an explicit state machine for jobs rather than relying on a boolean flag like `success`.

A common model:

| State | Meaning | Terminal State? |
|---|---|---|
| ACCEPTED | Request was accepted | No |
| QUEUED | Job is waiting for a worker | No |
| RUNNING | Worker is actively processing | No |
| RETRYING | Waiting for or executing the next attempt | No |
| SUCCEEDED | Task met completion criteria | Yes |
| FAILED | Task failed with no automatic retries left | Yes |
| PARTIAL | Only part of the work finished | Per policy |
| CANCELLED | Task was canceled successfully | Yes |
| EXPIRED | Processing deadline passed without finishing | Yes or requires reconciliation |

Not every system needs every state. What matters is defining valid transitions, terminal states, retry conditions, and how partial results are represented.

Example state transitions:

~~~text
ACCEPTED -> QUEUED -> RUNNING -> SUCCEEDED
                         |
                         +-> RETRYING -> RUNNING
                         |                 |
                         |                 +-> FAILED
                         |
                         +-> PARTIAL
                         |
                         +-> CANCELLED
~~~

The `RETRYING` state may be modeled as a waiting state rather than a standalone state. Align definitions so APIs, workers, dashboards, and reports share one interpretation.

## 4. Distinguish job status from business resource status

A job is a processing request; a business resource is the entity the job creates or modifies. The two states are related yet not necessarily identical.

For example, a report generation job may reach `SUCCEEDED` because the file was generated and stored cleanly, giving the report resource status `AVAILABLE`. Meanwhile, an email notification job may reach `FAILED` while the report remains `AVAILABLE`.

Similarly, a payment job may reach `SUCCEEDED` for the provider call while the business transaction remains `PENDING` awaiting settlement. Never collapse all outcomes into one single `status` field.

Clarify separately:

- Job status: execution lifecycle of the task.
- Business status: business state of the resource or transaction.
- Delivery status: status of sending notifications or events.
- Cleanup status: status of releasing temporary data/resources after processing.

When a task has multiple steps, record per-step outcomes to know which parts succeeded and which failed.

## 5. Example flow: API returns 202 yet worker fails

Suppose a client requests a large report export:

~~~http
POST /reports
Content-Type: application/json
Idempotency-Key: report-run-042
~~~

~~~json
{
  "from": "2026-11-01",
  "to": "2026-11-30",
  "format": "csv"
}
~~~

The API authorizes permissions, creates an operation, and returns 202:

~~~json
{
  "operationId": "op-8f31",
  "status": "ACCEPTED",
  "statusUrl": "/operations/op-8f31"
}
~~~

The worker later reads data and builds the file. If object storage rejects the file write, the operation transitions to `FAILED` with error code `STORAGE_WRITE_FAILED`.

Clients should see two distinct events:

1. The API accepted the request and issued an operation ID.
2. The operation failed during execution.

Do not retroactively rewrite the initial response history into an HTTP error. Record the final outcome on the operation resource and provide query or notification mechanisms.

## 6. Sequence flow from request to outcome

~~~text
Client          API          Database/Outbox       Queue        Worker       Dependency
  |              |                  |                |             |              |
  | POST /jobs   |                  |                |             |              |
  |------------->|                  |                |             |              |
  |              | validate         |                |             |              |
  |              | create job       |                |             |              |
  |              |----------------->|                |             |              |
  |              | commit job+event |                |             |              |
  |              |<-----------------|                |             |              |
  | 202 + job ID |                  |                |             |              |
  |<-------------|                  |                |             |              |
  |              |                  | publish event  |             |              |
  |              |                  |--------------->|             |              |
  |              |                  |                | deliver     |              |
  |              |                  |                |------------>|              |
  |              |                  |                |             | call         |
  |              |                  |                |             |------------->|
  |              |                  |                |             | error        |
  |              |                  |                |             |<-------------|
  |              |                  |                |             | update FAILED|
  |              |                  |                |             |              |
  | GET status   |                  |                |             |              |
  |------------->| read job state   |                |             |              |
  | FAILED       |                  |                |             |              |
  |<-------------|                  |                |             |              |
~~~

The diagram shows the API response and worker outcome occurring at different times. If the system lacks an outbox, writing the job and publishing the event are non-atomic; later sections describe how to reduce this risk.

## 7. Operation resources and status endpoints

An asynchronous API should expose a way to query operations:

~~~http
GET /operations/op-8f31
~~~

While processing:

~~~json
{
  "operationId": "op-8f31",
  "status": "RUNNING",
  "createdAt": "2026-12-11T03:00:00Z",
  "startedAt": "2026-12-11T03:00:02Z",
  "progress": {
    "completed": 420,
    "total": 1000,
    "unit": "records"
  }
}
~~~

When failed:

~~~json
{
  "operationId": "op-8f31",
  "status": "FAILED",
  "createdAt": "2026-12-11T03:00:00Z",
  "startedAt": "2026-12-11T03:00:02Z",
  "finishedAt": "2026-12-11T03:00:18Z",
  "error": {
    "code": "STORAGE_WRITE_FAILED",
    "message": "Unable to persist generated report",
    "retryable": false
  }
}
~~~

Status endpoints should have a stable contract for status, progress, timestamps, displayable errors, and links to result resources if any. Never return stack traces or secrets to clients.

If status is served from a replica or cache, status updates may lag. The API should define consistency expectations and optionally provide `updatedAt` or a version so clients recognize stale status data.

## 8. Polling and Retry-After

Polling is the pattern where a client periodically calls the status endpoint until the job reaches a terminal state.

A polling policy should specify:

- Initial wait interval.
- Backoff when jobs run long.
- Jitter to avoid synchronized bursts from multiple clients.
- Maximum polling deadline.
- Handling `429` or `503` from the status endpoint.
- Stopping on terminal states.
- Handling non-existent or expired operation IDs.

If responses include `Retry-After`, clients should honor that value within contract bounds. Avoid polling continuously every few milliseconds, which loads APIs and databases.

Example strategy:

~~~text
wait = min(initialDelay * 2^attempt + jitter, maxDelay)
stop when status is terminal or deadline is reached
~~~

Polling timeout does not mean the job failed. Clients must distinguish `CLIENT_WAIT_TIMEOUT` from a job's `FAILED` status. When a client stops waiting, the operation may still be running; preserve the operation ID to query again later.

## 9. Webhooks or callbacks for reporting outcomes

Instead of polling, systems may send webhooks when job states change or complete.

A webhook event might look like:

~~~json
{
  "eventId": "evt-91a2",
  "eventType": "operation.failed",
  "operationId": "op-8f31",
  "occurredAt": "2026-12-11T03:00:18Z",
  "status": "FAILED",
  "errorCode": "STORAGE_WRITE_FAILED"
}
~~~

Webhooks require:

- Signatures or authentication mechanisms.
- Timestamps to prevent replay attacks per policy.
- Unique event IDs.
- Retries when the receiving endpoint is unresponsive.
- Duplicate handling rules.
- Retention windows and replay capability.
- Reconciliation between webhook events and status endpoints.

Webhook delivery failure does not necessarily mean the background job failed. For example, the job may have reached `SUCCEEDED` while the client's webhook endpoint failed to respond. Job status remains `SUCCEEDED`, while delivery status is `FAILED` or `RETRYING`.

Separate business execution failures from notification delivery failures.

## 10. Queue delivery and acknowledgements

Queues typically offer delivery semantics such as at-most-once or at-least-once depending on product and configuration. Under at-least-once, the same message may be delivered multiple times.

Workers typically execute:

1. Receive message.
2. Check message and job state.
3. Perform the work.
4. Persist outcomes or state.
5. Acknowledge the message once processing conditions are met.

Acking before durably saving results risks losing work if the worker crashes after ACK. Saving results and crashing before ACK can trigger redelivery. Thus, consumers need idempotency and deduplication mechanisms.

Do not assume brokers guarantee messages are processed exactly once. Design so redelivered messages do not create duplicate side effects.

## 11. Idempotency for requests and workers

There are at least two layers of idempotency:

- **Request idempotency:** client resends of POST due to timeouts or lost responses do not spawn duplicate operations.
- **Execution idempotency:** workers receiving the same message again do not repeat business side effects.

Request idempotency typically uses a client-supplied key. The server saves the key alongside the request fingerprint and operation ID. If the key returns with an equivalent payload, the server returns the existing operation. If the same key arrives with a different payload, the server rejects it per contract.

Execution idempotency can use message ID, operation ID, or business keys to record completed steps.

Deduplication table example:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Write deduplication markers and business changes inside the same transaction when both reside in one database. For side effects outside the database, use provider idempotency keys or workflow reconciliation; a local marker alone cannot enforce exactly-once effects on external systems.

## 12. Transactional outbox and dual-write failures

A common defect happens when an API writes a job to the database and then publishes a message to the broker as two independent actions.

Two failure cases:

- Database commit succeeds yet publish fails: the job exists, but the worker never receives the message.
- Publish succeeds yet database rolls back: the worker receives a message referencing a non-existent or uncommitted job.

This is the dual-write problem. Transactional outbox mitigates the risk by writing business changes and outbox events inside the same database transaction.

~~~sql
BEGIN;

INSERT INTO operations (
    operation_id,
    status,
    created_at
) VALUES (
    :operation_id,
    'ACCEPTED',
    now()
);

INSERT INTO outbox_events (
    event_id,
    aggregate_id,
    event_type,
    payload,
    created_at
) VALUES (
    :event_id,
    :operation_id,
    'operation.requested',
    :payload,
    now()
);

COMMIT;
~~~

A separate publisher reads unsent outbox rows, publishes to the broker, and marks them sent. The publisher can crash after publishing yet before updating the sent flag; events may be republished. Consumers must remain idempotent.

An outbox does not guarantee every downstream step succeeds. It guarantees initial business state and event-emission intent commit atomically in the database.

## 13. Retries, backoff, and attempt limits

Retries suit transient errors such as timeouts, connection resets, or certain 5xx errors. Do not retry every error.

Define:

- Allowlist of retryable errors.
- Maximum attempt count.
- Backoff and jitter.
- Maximum overall job duration.
- `Retry-After` handling from dependencies.
- Operation idempotency.
- State when retries are exhausted.
- How attempt history is stored.

Example policy:

| Error | Typical Handling |
|---|---|
| Validation error | Do not retry; `FAILED` |
| Authentication/authorization | Do not retry blindly; requires valid credentials or permissions |
| Timeout | Retry if operation is idempotent or deduplicated |
| HTTP 429 | Honor `Retry-After` and quotas |
| HTTP 5xx | Bounded retries if error is treated as transient |
| Resource not found | Depends on business rules; may retry if eventual consistency is defined |
| Invalid message/schema | Route to quarantine or DLQ for investigation |
| Database deadlock | Bounded transaction retries |

Never retry indefinitely. Retry storms place heavier load on failing dependencies and prolong recovery.

## 14. Dead-letter queues and poison messages

A message can fail repeatedly due to malformed payloads, incompatible schemas, or unrecoverable business errors. After configured attempts, the broker or consumer may move the message to a dead-letter queue (DLQ).

DLQs should retain:

- Message ID and operation ID.
- Consumer and subscription.
- Attempt count.
- Last error and timestamp.
- Correlation ID and trace ID.
- Schema version.
- Masked payload or safe reference.
- Reason for dead-lettering.

A DLQ is not a place to abandon work. Establish workflows to triage, fix data or code, perform controlled replays, or mark final `FAILED` state per policy.

Before replaying, check whether side effects already happened in an earlier attempt. Replaying without idempotency risks duplicate transactions.

## 15. Partial failures and multi-step workflows

A job may consist of multiple steps:

~~~text
Validate input
      |
      v
Read source data
      |
      v
Transform records
      |
      v
Write output
      |
      v
Publish completion event
~~~

If writing output succeeds yet publishing the completion event fails, the business outcome may exist while the client receives no notice. If step three fails after some records are written, the job may sit in a `PARTIAL` state.

Determine:

- Which steps can roll back.
- Which steps have irreversible side effects.
- Whether execution can resume from checkpoints.
- Whether compensating actions are needed.
- When state becomes `FAILED` versus `PARTIAL`.
- Whether clients may access partial outputs.
- How reconciliation determines final states.

In distributed workflows, the Saga pattern orchestrates steps and compensations. Compensation is a business action to offset an earlier step rather than physically restoring state as if nothing occurred.

## 16. Separate processing failures from notification failures

A flow can have independent outcomes:

| Job Execution | Resource Result | Webhook Delivery | Interpretation |
|---|---|---|---|
| SUCCEEDED | AVAILABLE | DELIVERED | Work and notification completed |
| SUCCEEDED | AVAILABLE | FAILED | Work succeeded, notification failed |
| FAILED | No resource | DELIVERED | Work failed, client was notified |
| FAILED | PARTIAL resource | RETRYING | Work partially failed, notification retrying |
| RUNNING | No result yet | Not sent yet | Work is still in progress |
| SUCCEEDED | AVAILABLE | DUPLICATE | Work succeeded; webhook delivered repeatedly |

Do not mark a job `FAILED` merely because a webhook failed to deliver, unless the contract explicitly defines notification as a mandatory part of completion. If notification is mandatory, represent notification status separately with clear completion rules.

## 17. Reconcile API status, job state, and business data

When investigating a successful request whose background work failed, collect one shared set of identifiers:

- Request ID.
- Operation ID or Job ID.
- Message ID.
- Correlation ID.
- Trace ID.
- Business resource ID.
- Idempotency key reference.
- Run ID / Test Case ID in test environments.

Reconcile across layers:

| Source | Question |
|---|---|
| API access log | Was the request received and what status was returned? |
| API application log | Did validation and operation creation succeed? |
| Database | Did operation and outbox records commit? |
| Publisher log | Was the event published and acknowledged? |
| Broker | Was the message delivered, retried, or moved to DLQ? |
| Worker log | Where did the worker start and stop? |
| Dependency log | What responses or errors did downstream return? |
| Business database | Was the business outcome persisted durably? |
| Notification log | Was the webhook or callback delivered? |

Never rely on proximate timestamps alone as proof two logs belong to the same request. Link via correlation IDs and operation IDs.

## 18. Handling client timeouts after server acceptance

A tricky scenario occurs when the client times out before receiving the response. The server may have created the job and sent the response in transit while the client missed it.

If the client resends POST without an idempotency key, the server may spawn two jobs. Handling flow:

1. Client sends a unique idempotency key for one business intent.
2. Server stores key, request fingerprint, and operation ID.
3. If the client retries with the same key and payload, the server returns the existing operation.
4. If the key matches yet the payload differs, the server rejects per contract.
5. Client uses the operation ID to track status.
6. If unsure whether the first request arrived, the client queries by key or calls an appropriate lookup endpoint.

Do not generate a new idempotency key on retries of the same intent. Also do not reuse keys across distinct business operations.

## 19. Consistency delays and stale reads

After a worker writes results, status endpoints may still display older values due to caches, read replicas, or event propagation. This creates temporary states:

- Worker committed `SUCCEEDED`.
- Read replica still shows `RUNNING`.
- Webhook was sent yet status endpoint has not updated.
- UI receives an older event after a newer event.

Attach versions or sequences to operation states so clients ignore stale updates. Timestamps can assist yet cannot replace sequences when system clocks drift.

Contracts should define:

- Expected status update latency bounds.
- Authoritative data sources.
- Event ordering guarantees.
- How duplicate or out-of-order events are handled.
- Retention duration for operation statuses.
- How to query final results after caches expire.

Clients should not conclude `FAILED` just because status has not changed briefly. Polling deadline expiration should report an indeterminate state or client wait timeout unless the operation resource already reported terminal failure.

## 20. Task cancellation and race conditions

Job cancellation is itself an asynchronous operation. When a client requests cancellation, a worker may already be executing side effects.

An API may return 202 for a cancel request, yet the job moves to `CANCELLED` only when the worker confirms stopping at a safe point. If the task already committed results, cancellation may arrive too late.

Define:

- Which states permit cancellation.
- Whether cancellation is best-effort or guaranteed.
- Where workers check cancellation tokens.
- Whether committed side effects are compensated.
- What state applies when cancellation arrives after completion.
- Whether the API returns the cancel request's state or the job's final state.

Tests should probe the race between cancellation and completion, ensuring `CANCELLED` is never reported after irreversible completion.

## 21. Testing asynchronous APIs: mandatory scenarios

A test suite must go beyond the happy path. Scenarios to include:

| Scenario | Outcome to Verify |
|---|---|
| Valid request | API returns acceptance and operation ID |
| Worker completes | Job becomes `SUCCEEDED` and business result exists |
| Worker fails | Job becomes `FAILED` with the right error code |
| Dependency timeout | Retries per policy, no duplicate side effects |
| Retries exhausted | Terminal failure or defined state |
| Redelivered message | Worker processes idempotently |
| Worker crash before commit | Message is retried without losing the job |
| Worker crash after commit, before ACK | Redelivery does not duplicate outcomes |
| Event publish failure | Outbox retains event for publisher retry |
| Webhook endpoint failure | Job state is not corrupted |
| Polling reads stale state | Client handles eventual consistency |
| Client retries POST | Idempotency prevents duplicate operations |
| Partial step success | Job reports `PARTIAL` or executes compensation properly |
| Cancel races with completion | Final state remains consistent |

Each test must declare whether it uses a mock broker, test broker, container, sandbox, or real dependencies. Mock evidence never replaces real queue or provider integration testing.

## 22. End-to-end testing example for asynchronous jobs

A test workflow may include:

1. Generate a Run ID and isolated source data for the test.
2. Send POST with an idempotency key.
3. Verify acceptance response and operation ID.
4. Wait for the job to reach a terminal state via polling or webhook.
5. If `FAILED`, capture error code, attempt history, and correlation ID.
6. If `SUCCEEDED`, verify the business resource actually exists with right contents.
7. Verify outbox/message processing and zero duplicate side effects.
8. Verify notification status separately.
9. Save requests/responses, job events, worker logs, and business record references.
10. Clean up data by Run ID and foreign key relationships.

Do not simply sleep a fixed duration and assert status. Use polling with deadlines and backoff for stable tests. On timeout, explicitly report the job remained non-terminal rather than assuming `FAILED`.

## 23. Classifying defects by failure point

When the response succeeds yet the background task fails, classifying defects by layer directs triage to the right team:

- **API acceptance defect:** API returns acceptance without saving the operation or ensuring processing per contract.
- **Outbox/publish defect:** operation was persisted yet the event never published.
- **Queue defect:** message was lost, misrouted, or never delivered.
- **Worker defect:** worker failed to start, crashed, or processed incorrectly.
- **Dependency defect:** external service rejected or timed out.
- **Data defect:** input, schema, or data state failed preconditions.
- **Persistence defect:** processing outcome failed to commit.
- **Notification defect:** job succeeded yet callback never delivered.
- **Reconciliation defect:** job state and business state fell out of sync.

Defect reports must state request ID, operation ID, message ID, correlation ID, build, environment, timestamp, before/after state, attempts, and downstream evidence. Avoid vague summaries like "API returned 200 but failed" that omit which layer failed.

## 24. Observability and operational metrics

An asynchronous system needs full lifecycle visibility for jobs. Useful metrics:

- Accepted operations over time.
- Accepted-to-started conversion rate.
- Started-to-succeeded rate.
- Failed and partial rates.
- Queue depth and oldest message age.
- Queue wait duration.
- Worker processing duration.
- Average attempts and retry rates.
- Dead-letter queue message counts.
- Outbox backlog and publish latency.
- Webhook delivery success/failure rates.
- Acceptance-to-terminal-state duration.
- Overdue non-terminal operation counts.

Logs need structured fields and correlation IDs. Traces should connect API, outbox publisher, broker consumer, worker, and downstream call spans where distributed tracing is supported.

Never log tokens, secrets, or sensitive payloads. Apply masking and retain evidence per retention policy.

## 25. Test result reporting rules

A good report clearly separates layers:

~~~yaml
test_execution:
  run_id: RUN-2026-042
  test_case_id: ASYNC-014
  request_id: req-71c2
  operation_id: op-8f31
  correlation_id: corr-5a90

  api:
    http_status: 202
    acceptance: ACCEPTED

  job:
    final_status: FAILED
    attempts: 3
    error_code: STORAGE_WRITE_FAILED

  business_result:
    resource_created: false
    state: NOT_CREATED

  notification:
    delivery_status: DELIVERED

  evidence:
    - api-response.json
    - operation-history.json
    - worker-log-reference
    - dependency-error-reference
~~~

This is an illustrative example. Real reports should reference evidence securely rather than embedding secrets or full sensitive payloads.

Do not count API acceptance alone as a final PASS if the test goal is business completion. Report API acceptance PASS and background processing FAIL separately when appropriate. Overall test case status is evaluated against defined acceptance criteria.

## 26. Pre-close checklist for test runs

~~~markdown
# API and asynchronous job verification checklist

## Contract and acceptance
- [ ] Identified whether response confirms acceptance or completion
- [ ] Reconciled 2xx semantics and response body against contract
- [ ] Defined operation ID, status URL, and retention
- [ ] Verified idempotency key and request fingerprint

## Job lifecycle
- [ ] Clear state machine and terminal states
- [ ] Job status separated from business resource status
- [ ] Retries, backoff, timeouts, and max attempts defined
- [ ] Partial failures, cancellations, and expirations handled
- [ ] Worker crashes and duplicate deliveries tested

## Messaging and persistence
- [ ] Outbox or dual-write protections evaluated
- [ ] Consumer idempotency verified
- [ ] ACK occurs only after durable processing conditions
- [ ] DLQ and replay procedures exist
- [ ] Business state and job state reconciled

## Client notification and observability
- [ ] Polling enforces backoff, jitter, and deadlines
- [ ] Webhooks enforce authentication, retries, and deduplication
- [ ] Notification failures separated from job execution failures
- [ ] Request, operation, message, and trace IDs linked
- [ ] Logs and reports expose no secrets

## Final result
- [ ] Verified business outcome, not HTTP response alone
- [ ] Saved attempt history and final job state
- [ ] Evidence linked accurately to Run ID and build
- [ ] Cleanup finished without affecting out-of-scope data
~~~

Adapt the checklist to the queue technology, delivery guarantees, workflows, and business requirements of the system.

## 27. Maintaining test quality in CI/CD

Pipelines should verify both acceptance and completion:

- Unit tests check state transitions, retry policies, and error mapping.
- Adapter tests verify API contracts, serialization, and status resources.
- Integration tests use compatible brokers/databases to verify outboxes, consumers, and acknowledgements.
- Contract tests validate event and API schemas between producers and consumers.
- End-to-end tests follow operations to terminal states and verify business outcomes.
- Failure injection tests verify worker crashes, dependency timeouts, message duplicates, and DLQs.
- Reconciliation jobs detect stuck operations or mismatched job and business states.

Long tests require explicit deadlines, data cleanup by Run ID, and preserved attempt histories. Never retry failing tests indefinitely to mask flaky behavior. When tests fail, preserve operation IDs and message references so workers can be investigated afterward.

Pipelines may split smoke asynchronous suites from regression suites. Smoke suites verify critical flows within tight bounds; regression suites verify retries, duplicates, partial failures, recovery, and notifications. Every suite must state explicitly whether dependencies are real or mocked.

## 28. Concluding principles

A successful response followed by a failed background task is not necessarily a contradiction. The API may confirm receipt or operation creation only; workers perform the work later and may fail due to dependencies, data, queues, or persistence. What matters is that the contract states clearly what the response confirms and gives clients a way to track the final outcome.

Reports must separate API acceptance, job execution, business outcomes, and notification delivery. Each layer requires its own state, identifiers, and evidence. With at-least-once queues, workers need idempotency; with dual-writes, outboxes preserve emission intent; with multi-step workflows, represent partial failures and compensations explicitly.

Traceability must remain intact across **request → acceptance → operation/job → outbox/message → worker attempts → dependency result → business commit → terminal state → client notification**. When every milestone links via operation IDs and correlation IDs, teams can explain exactly why an initial response succeeded while the background task failed, while validating business outcomes rather than HTTP status alone.