# Listing Potential Failure Points in a Processing Flow

A processing flow rarely consists of a single simple operation. A request may go through intake, authentication, business rule validation, data reads, external service calls, database writes, message publishing, and returning a response. Each step can fail in different ways; one step may succeed while the next step fails, leaving the system in a partial state or with an unknown outcome.

Good test design begins by **listing the potential failure points** in the flow. A failure point is a step, boundary, or condition at which an operation may fail to continue along the expected success path. Once these points are identified, the team can determine the data to prepare, the faults to simulate, the state to verify, and how the system must respond or recover.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn requirements and business rules into test cases with inputs, expected results, and traceability. This article explains how to decompose a flow, identify failure points by stage, classify causes and consequences, prioritize by risk, and then convert the catalog into reproducible test cases.

## 1. What is a failure point?

A failure point is a location in a flow where an operation may fail to complete, complete incorrectly, or leave state that violates the contract. It may be:

- An internal processing step, such as a condition check or calculation.
- A boundary between two components, such as an HTTP service call or message publish.
- A storage operation, such as a transaction commit or file write.
- A state transition point, such as moving from PENDING to CONFIRMED.
- An operational condition, such as a timeout, resource exhaustion, or a stopped worker.
- A window between two side effects, where one part has committed but the remaining part has not yet executed.

A failure point is not synonymous with an exception. A rejected business rule can be a valid outcome even though the flow does not proceed. Conversely, an operation may throw no exception and still fail at the business level—for example, an API returning success while persisting incorrect data.

### 1.1. Distinguishing failure, error, and exception

Terms may be used differently across projects. It is good practice to standardize terminology in the test plan:

| Term | Meaning in this article | Example |
|---|---|---|
| Failure point | A step or boundary that may not achieve the expected outcome | Database commit, calling a payment provider |
| Error condition | A condition that prevents or prohibits an operation from continuing | Missing permission, limit exceeded |
| Exception | A technical mechanism representing an abnormal situation at runtime | ConnectionException, ParseException |
| Business rejection | The system rejects an operation according to business rules | Insufficient inventory, expired coupon |
| Partial failure | Part of an operation succeeded while another part failed | Order saved but event not yet published |
| Unknown outcome | It is unknown whether the dependency executed the operation | Payment request timed out after being sent |

Not every business rejection is a system error. For example, a customer being ineligible for a promotion is a predictable business outcome. Tests still need to verify the correct status, error code, and that no side effects were created.

## 2. Starting from the actual processing flow

Before listing failure points, determine where the flow under test starts and ends. A flow may be described using a use case, API sequence, activity diagram, state machine, or step list.

Record:

- The trigger that starts the flow: request, event, schedule, or user action.
- The actor and the actor's permissions.
- Inputs, reference data, and initial state.
- Processing steps in order.
- Decisions and conditional branches.
- Components or dependencies invoked.
- Data created, read, updated, or deleted.
- Side effects such as charging payment, sending email, emitting events, or creating files.
- Success outcome and final state.
- Termination, timeout, or cancellation conditions.

Do not describe only the happy path. Record rejection branches, retry branches, recovery branches, and points where the system may stop mid-flow.

### 2.1. Example order creation flow

An order flow may include:

1. Client sends an order creation request.
2. API authenticates identity and checks authorization.
3. System validates schema and input data.
4. Pricing service calculates prices and discounts.
5. Inventory service checks or reserves stock.
6. Payment provider processes payment.
7. Order service persists the order and payment status.
8. System publishes OrderCreated or OrderPaid.
9. Notification service sends a notification.
10. API returns the result or job ID to the client.

Each step has multiple failure points. For example, the request may be rejected at step 2; data may be invalid at step 3; inventory may time out at step 5; the payment provider may time out with an unknown outcome at step 6; database commit may fail at step 7; message publishing may fail at step 8; notification may fail at step 9.

### 2.2. Flow and boundary diagram

~~~mermaid
flowchart TD
    A[Receive request] --> B[Authentication and authorization]
    B --> C[Validate input]
    C --> D[Check business rules]
    D --> E[Call dependency]
    E --> F[Write data / commit]
    F --> G[Emit event / side effect]
    G --> H[Return response]
    B --> X[Reject]
    C --> X
    D --> X
    E --> R[Retry / fallback / fail]
    F --> R
    G --> R
    R --> Z[Error or recovery outcome]
~~~

Every arrow can also be a failure point: data not forwarded, response lost, duplicate event sent, or state not updated.

## 3. Decomposing a flow into failure points

A practical approach is to examine each step from three perspectives:

1. **The operation itself:** logic, data, and conditions that can be wrong or rejected.
2. **Boundaries:** data or control passing across components, processes, networks, or storage.
3. **Post-operation:** whether state was committed, whether side effects occurred, and whether the outcome is observable.

For each step, ask:

- Can inputs be missing, wrong type, out of bounds, or inconsistent?
- Can the actor lack permissions or be in a disallowed state?
- Can reference data be missing, changed, or deleted?
- Can a dependency be slow, unavailable, return an error, or return invalid data?
- Can the operation be called multiple times or executed concurrently?
- Can it fail after part of the data has already been written?
- Can the operation succeed at the dependency while the response is lost?
- Can timeout, cancellation, process restart, or resource exhaustion occur?
- How does the system detect and record the failure?
- After a failure, what state must be preserved or restored?

You do not need to assume every question has a "yes" answer. The goal is to evaluate each point based on architecture, contracts, and requirements.

## 4. Failure point catalog by stage

### 4.1. Request or event intake

Common failure points:

- Request fails to reach the server due to DNS, TLS, connection, or gateway errors.
- Payload is truncated, malformed encoding, or wrong content type.
- Required header is missing.
- Request exceeds size limit.
- Request is sent repeatedly due to client retry.
- Queue fails to accept the message or producer does not receive acknowledgement.
- System accepts the request but fails to persist intake information.
- Client times out even though the server already accepted the request.

Tests must distinguish "not yet accepted" from "accepted but response lost". Without distinguishing them, retries may create duplicate operations.

### 4.2. Authentication and authorization

Failure points:

- Token missing, invalid signature, expired, or wrong audience.
- Service-to-service credential invalid.
- Actor is authenticated but lacks permission on the specific resource.
- Permission is revoked while the flow is running.
- Tenant or owner in the request does not match identity.
- Policy service unavailable.
- Permission cache contains stale data.

Expected results must verify not only 401/403 status, but also that the flow stops at the right time, does not read or modify unauthorized data, and emits no side effects.

### 4.3. Validation and business rules

Failure points:

- Missing required field or wrong data type.
- Value outside valid domain.
- Invalid relationship between fields.
- Current state does not allow the operation.
- Insufficient balance, stock, limit, or quota.
- Reference data expired or no longer effective.
- Time-dependent rule violated.
- Two conditions are individually valid, but their combination is invalid.

Structural/schema validation errors should be distinguished from business rejections. They may use different statuses or error codes and be presented differently to the client.

### 4.4. Data reading and querying

Failure points:

- Record does not exist.
- Record is deleted between check and use.
- Database or read replica unavailable.
- Query timeout or deadlock.
- Stale data returned due to replica lag.
- Schema or index incompatible with application version.
- Query returns missing, duplicate, or unexpectedly ordered data.
- Result exceeds size or memory limits.

Tests need to identify the authoritative data source, consistency guarantees, and how to distinguish not found from dependency unavailable.

### 4.5. Internal computation and processing

Failure points:

- Overflow, division by zero, or precision loss.
- Incorrect currency rounding.
- Null or unexpected values entering a calculation.
- Data with mismatched units or timezones.
- Insufficient memory, CPU, or stack.
- Parse, serialize, or deserialize failure.
- Algorithm fails to terminate within time limits.
- A processing branch lacks a valid default result.

These failures can occur without external dependencies. Unit tests with boundary values, property-based tests, and invariant assertions are typically suitable.

### 4.6. Calling a dependency or external service

Failure points:

- DNS, TLS, connection, or handshake failure.
- Dependency returns 4xx/5xx or contract-violating payload.
- Timeout before the dependency executes.
- Timeout after the dependency executed, with response lost.
- Rate limit or quota exceeded.
- Credential expired or missing scope.
- API version changed.
- Circuit breaker is open.
- Dependency returns inconsistent results or is slower than SLA.

A timeout does not always mean the operation did not occur. For payment, booking, or provisioning, distinguish failure before execution from an unknown outcome after sending the request.

### 4.7. Data writing and commit

Failure points:

- Constraint violation.
- Transaction deadlock or serialization failure.
- Disk/storage unavailable.
- Connection lost before or during commit.
- Commit succeeds, but commit confirmation response is lost.
- Part of the data is written outside the transaction.
- Incompatible migration/schema.
- Data overwritten due to stale version or lost update.
- Unique key conflict on duplicate request.

Tests must verify final state, atomicity, version, ledger, and side effects—not merely that an exception was thrown.

### 4.8. Message publishing or executing side effects

Failure points:

- Publish fails after the database has committed.
- Message is published, but producer does not receive acknowledgement.
- Consumer receives message, then crashes before ack.
- Message is redelivered or delivered out of order.
- Notification/email sending fails.
- File is created, but metadata is not saved.
- Side effect is executed twice on retry.
- External provider succeeds, but internal state update fails.

These scenarios often produce partial failures. Tests must verify outbox, retry, deduplication, or compensation according to the actual design.

### 4.9. Returning response and ending the flow

Failure points:

- Response serialization fails.
- Connection closes after the server committed.
- Gateway times out even though the backend finished.
- Response contains incorrect status or ID.
- Job completed, but status endpoint still shows RUNNING past the deadline.
- Result was generated, but client lacks permission to download.
- Client receives an error response while side effects already succeeded.

This is why tests must check both the response and durable state. An error response alone does not prove the operation rolled back.

## 5. Classifying failures by cause

Classification helps determine how to inject faults and define expected results. A failure point may belong to multiple categories—for example, a network timeout occurring after a payment provider already committed.

| Failure category | Example | Testing question |
|---|---|---|
| Input / data | Missing field, wrong type, corrupt data | Does it reject properly without creating side effects? |
| Business rule | Insufficient stock, invalid state | Does it return the right business error and preserve invariants? |
| Authentication / authorization | Expired token, missing permission | Does it block at the right boundary and prevent data leaks? |
| Dependency / network | Timeout, connection reset, 5xx | Does it distinguish retryable from unknown outcome? |
| Persistence | Constraint, deadlock, commit failure | Does it roll back or recover consistently? |
| Concurrency | Race, lost update, version conflict | Are invariants preserved under interleaving? |
| Resource | Out of memory, disk, quota, threads | Does it bound, reject, or recover in a controlled way? |
| Time / async | Deadline, lease expiry, worker restart | Does state progress or terminate clearly? |
| Serialization / protocol | Malformed payload, schema mismatch | Does it detect contract mismatch and avoid processing bad data? |
| Partial side effect | DB commits, but publish fails | Is there a retry, dedup, or compensation mechanism? |
| Configuration / deployment | Wrong secret, wrong endpoint, missing migration | Is it detected early with diagnosable errors? |
| Observability | Missing or wrong correlation in logs/traces | Can the failing step and impact be identified? |

### 5.1. Transient and permanent failures

- **Transient failure:** may resolve on retry, such as a brief network interruption or short-term dependency overload.
- **Permanent failure:** will not resolve by retrying the same input, such as invalid data, missing permission, or non-existent resource.
- **Conditional failure:** occurs only in a specific state or condition, such as a version conflict or expiration.
- **Unknown outcome:** it is unknown whether the operation committed on the dependency side.

Do not retry every error. Retrying permanent failures increases load and can duplicate side effects. For unknown outcomes, query state or use an idempotency key before re-executing.

## 6. Failure points at component boundaries

Boundaries are where many unchecked assumptions reside: data formats, timeouts, authentication, transactions, and acknowledgements.

### 6.1. Database boundary

Check:
- Connection pool exhaustion.
- Query timeout.
- Constraint violation.
- Deadlock.
- Unknown commit outcome.
- Replica lag.
- Incompatible migration.
- Transaction rollback after a failure at the final step.

### 6.2. HTTP/API boundary

Check:
- Request/response schema mismatch.
- Authentication or signature failure.
- Rate limit.
- Timeout and retry.
- 4xx/5xx mapping.
- Missing or unparseable response body.
- API version change.

### 6.3. Message broker boundary

Check:
- Unconfirmed publish.
- Consumer crash before ack.
- Duplicate delivery.
- Poison message.
- Unexpected ordering.
- Retry queue or dead-letter queue not working.
- Incompatible event schema.

### 6.4. File/object storage boundary

Check:
- Interrupted upload.
- File write succeeds, but metadata fails.
- Metadata saved, but file does not exist.
- File overwritten due to duplicate name.
- Incorrect access permissions.
- Object expired or deleted during processing.
- Checksum mismatch.

For every boundary, determine whether the request was received by the dependency and whether state can be queried. That determines how to retry safely.

## 7. Partial failure and partial state

Partial failure occurs when some steps succeed and subsequent steps fail. These scenarios must be listed separately, because testing only the happy path or total failure is insufficient.

Example order creation flow:

| Step | Result |
|---|---|
| Create order record | Succeeded |
| Reserve inventory | Succeeded |
| Call payment provider | Succeeded |
| Update order to PAID | Failed |
| Publish OrderPaid | Not executed |

After the failure, the system may be holding inventory and have collected payment while the order is not yet marked PAID. Tests must define how reconciliation or compensation is required.

Questions to answer:
- Which steps have committed?
- Are there side effects that cannot be rolled back?
- Can dependency state be queried?
- Is there a transaction/outbox/saga coordinating the flow?
- What compensating actions must run?
- From which checkpoint can retry resume?
- What final state must be exposed to the client?
- Can duplicates occur during recovery?

Do not assume a database rollback will undo an email already sent or money already processed by a provider. Side effects outside the transaction require dedicated mechanisms.

## 8. Failure point catalog template

Each failure point should have a record with enough detail to convert into a test. A table can be used:

| Field | Content |
|---|---|
| Failure ID | Unique identifier |
| Workflow / step | Flow and step where it occurs |
| Boundary | Component or dependency involved |
| Trigger | Condition causing the failure to appear |
| Failure class | Business, transient, permanent, resource, concurrency... |
| Preconditions | State and data before the failure occurs |
| Expected behavior | How the system should respond or transition state |
| Data integrity | Which data must be preserved, rolled back, or compensated |
| Side effects | Which effects occurred or must not occur |
| Detection | Status, error code, log, metric, trace, or event |
| Recovery policy | Retry, reject, fallback, compensate, or manual action |
| Requirement ID | Related requirement or rule |
| Test ID | Test case verifying the failure point |
| Risk | Priority level and rationale |

Condensed example:

| Failure ID | Step | Trigger | Expected behavior | Test ID |
|---|---|---|---|---|
| ORD-FP-01 | Validate input | Missing customerId | Return validation error; do not create order | ORD-NEG-01 |
| ORD-FP-02 | Inventory call | Dependency timeout before result | Mark unknown / retry per policy; do not confirm exceeding stock | ORD-DEP-02 |
| ORD-FP-03 | Payment | Response timeout after provider may have processed | Query or retry with same idempotency key; do not charge twice | ORD-PAY-03 |
| ORD-FP-04 | Persist order | Transaction commit fails | Leave no partial order/payment state outside contract | ORD-DB-04 |
| ORD-FP-05 | Publish event | DB committed but publish fails | Outbox retains event for republication; no lost event | ORD-MQ-05 |

## 9. Complete analysis example: checkout

Suppose checkout consists of validating the cart, reserving inventory, paying, and confirming the order. Business objectives:
- Do not confirm the order unless payment is verified successful.
- Do not deduct inventory twice for the same order.
- One payment intent creates only one transaction.
- Committed orders must emit events for downstream systems to process.
- If payment outcome is unknown, do not assume failure or send a new payment without idempotency.

### 9.1. Failure point catalog

| ID | Step | Failure point | Potential impact | Verification direction |
|---|---|---|---|---|
| CHK-01 | Receive request | Malformed payload or missing field | Cannot identify order | Validation and no data created |
| CHK-02 | Authorization | User does not own cart | Unauthorized access or purchase via someone else's cart | Reject before side effects |
| CHK-03 | Pricing | Expired coupon or invalid rule | Incorrect total calculation | Business rejection and expected amount |
| CHK-04 | Inventory | Concurrent stock change | Oversell | Concurrency and inventory invariant |
| CHK-05 | Payment | Provider declined | Order not marked paid | Error mapping and state preservation |
| CHK-06 | Payment | Timeout with unknown outcome | May charge customer while client thinks it failed | Query/replay by idempotency |
| CHK-07 | Database | Commit failure | Inconsistent order/payment state | Atomicity and reconciliation |
| CHK-08 | Event publish | Publish fails after commit | Downstream misses OrderPaid | Outbox/retry |
| CHK-09 | Notification | Email provider error | Order succeeds without notification | Independent retry, do not roll back order |
| CHK-10 | Response | Connection lost after commit | Client retries and creates duplicate order | Replay with same idempotency key |

### 9.2. Controlled test sequence

For CHK-06, you can create a scenario:
1. Send payment request with key P-100.
2. Provider receives and processes payment.
3. Drop response before the application receives it.
4. Client retries with the same key.
5. Verify the provider has only one payment intent or one transaction per the guarantee.
6. Verify the order has a state consistent with the lookup result.
7. Verify two payment success events are not published.

For CHK-08:
1. Let the database commit succeed.
2. Make the broker unavailable at publish time.
3. Verify the outbox record still exists.
4. Restore the broker and run the publisher.
5. Verify the event is published and processed by the consumer.
6. Re-run the publisher to check duplicate handling.

### 9.3. Test cases should not just state "expect error"

A good test case must specify the final state. For example, "payment timeout returns error" is insufficient because the provider may already have charged the customer. Expected results must specify:
- Response to the client is pending/unknown or the state defined by the contract.
- Payment intent is queried using the same key.
- Order is not falsely marked FAILED if payment already succeeded.
- No second transaction is created.
- A reconciliation mechanism exists if the outcome remains undetermined.

## 10. Prioritizing failure points by risk

Not all failure points carry the same criticality. They can be evaluated by:
- **Impact:** consequences if it occurs, such as financial loss, data loss, data exposure, or service outage.
- **Likelihood:** frequency or probability of triggering.
- **Exposure:** number of users, transactions, or components affected.
- **Detectability:** ability to detect before consequences spread.
- **Recovery cost:** cost and difficulty of recovery.
- **Uncertainty:** degree of uncertainty about state after failure.

A simple scale can use 1–5 for impact, likelihood, and detectability. Reference priority score:

~~~text
Risk score = Impact x Likelihood x Detectability
~~~

Here, a higher detectability score means the failure is harder to detect. Scores only aid ranking and do not replace review. A low-probability failure that causes financial loss or unrecoverable data loss may still receive high priority.

| Level | Example | Handling approach |
|---|---|---|
| High | Unknown payment outcome, oversell, post-commit data loss | Controlled tests at integration boundaries, check invariants and recovery |
| Medium | Notification failure, replica lag over threshold, slow retry queue | Test representative failures and recovery time bounds |
| Low | Display error without data or side-effect impact | Test appropriate mapping and observability |

## 11. Converting failure points into test cases

Each failure point can be turned into a test case with the following structure:

- **Test ID:** identifier.
- **Requirement:** related requirement or invariant.
- **Precondition:** initial state.
- **Input:** request, event, or data.
- **Fault injection:** how the error or failure condition is created.
- **Execution steps:** order of operations.
- **Expected response:** status, error code, and body.
- **Expected state:** data to preserve, roll back, or transition.
- **Expected side effects:** what is allowed or forbidden.
- **Observability:** logs, metrics, traces, or events that must appear.
- **Cleanup:** how to return the environment to a clean state.

Example:

| Field | Illustrative value |
|---|---|
| Test ID | PAY-UNKNOWN-01 |
| Requirement | One payment intent is processed only once |
| Precondition | Order in PENDING state; no payment reference yet |
| Input | Payment request with idempotency key K-900 |
| Fault injection | Provider processes successfully, but response times out |
| Steps | Send request; drop response; retry with same key; query payment |
| Expected response | Status per contract, possibly PENDING/PROCESSING until verified |
| Expected state | One payment reference; order not falsely marked |
| Side effects | No second charge, no duplicate success event emitted |
| Observability | Request ID, provider reference, idempotency key, and trace ID |
| Cleanup | Clean fixtures and sandbox payment per procedure |

### 11.1. Distinguishing fault injection from expected failure

Fault injection is actively creating a failure condition in the test environment—such as dropping a connection, returning 503, slowing a dependency, or causing a constraint violation. Expected failure is the behavior the system must exhibit when that condition occurs.

Do not treat successful fault injection as a passing test. A test only passes when the system reacts properly and preserves the defined invariants.

## 12. Creating failures in a controlled manner

Depending on the failure point type, you can use:
- Stub/mock to return error responses, timeouts, or malformed payloads.
- Fake clock to trigger deadlines, expirations, and retry schedules.
- Proxy or network fault tool to induce latency, connection resets, or packet loss.
- Database fixtures and transaction hooks to cause constraints, deadlocks, or commit failures.
- Broker test environment to simulate redelivery, consumer crashes, and publish failures.
- Test hooks/barriers to control interleaving.
- Resource limits in an isolated environment to test quota, disk, or memory handling.
- Provider sandbox to test contracts and transaction states.

Choose tools suited to the evidence required. Mocks can verify error mapping in code, but do not prove a real database engine or broker handles things properly. Failure points that depend on dependency semantics require corresponding integration tests.

### 12.1. Avoiding dangerous fault injection

- Only inject faults in authorized test or sandbox environments.
- Do not disrupt production to test an unapproved hypothesis.
- Use synthetic data and least-privilege credentials.
- Set explicit timeouts, retry limits, and cleanup.
- Ensure fault injection is disabled after tests.
- Record environment state before and after.

## 13. Verifying failure detection and diagnostics

A properly handled failure point must do more than return an error; the system must provide sufficient information so operations and tests can identify where the failure occurred.

Verify:
- Error codes are stable and conform to the contract.
- Correlation ID or trace ID propagates across components.
- Logs state the step, dependency, and cause at a safe level.
- Metrics reflect timeouts, retries, failure rates, or queue backlogs.
- Operational alerts or events are emitted at the necessary severity.
- Sensitive information, tokens, personal data, and internal stack traces are not returned to clients.
- Failures are classified as transient, permanent, or unknown outcome.

Do not depend on exact full exception message strings in tests if that text may change across versions. Prefer stable error codes, states, and contract fields.

## 14. Common mistakes when listing failure points

| Mistake | Consequence | Fix |
|---|---|---|
| Listing only exceptions in code | Misses business rejections and state errors | Start from workflow and contract |
| Analyzing only the happy path | Misses boundary failures and partial failures | Walk every step, branch, and commit point |
| Treating timeout as operation not executed | Retries can duplicate side effects | Identify unknown outcomes and idempotency |
| Collapsing all errors into 500 | Clients do not know whether to retry or fix input | Classify business, validation, transient, and permanent |
| Checking only the error response | Misses written data or side effects | Verify persisted state and external effects |
| Ignoring post-commit failures | Events or notifications may be lost | Analyze outbox, retry, and compensation |
| Not testing concurrency failures | Can cause overselling or lost updates | Create interleaving and check invariants |
| Retrying every error | Increases load and repeats errors | Selective retry, backoff, and limits |
| Not storing correlation IDs | Hard to reconstruct failure flow | Trace requests across components |
| Writing vague "expect failure" tests | Unclear what state is correct | Specify exact expected response, state, and side effects |

## 15. Failure point listing process

1. **Lock flow scope:** identify trigger, actor, input, output, and end point.
2. **Map happy path:** list every step and dependency.
3. **Mark boundaries:** network, database, broker, file storage, provider, and process.
4. **Find decision points:** validation, authorization, business rules, state transitions, and concurrency checks.
5. **Examine how each step can fail:** input, logic, dependency, persistence, resource, time, and side effects.
6. **Examine partial state:** what has committed before the error appears?
7. **Classify failures:** business rejection, transient, permanent, unknown outcome, partial failure.
8. **Define expected behavior:** reject, retry, fallback, compensate, reconcile, or manual intervention.
9. **Prioritize by risk:** impact, likelihood, detectability, exposure, and recovery cost.
10. **Convert into tests:** fault injection, execution steps, response, final state, side effects, and evidence.
11. **Review completeness:** verify every important branch and boundary has a test or an accepted risk decision.

### 15.1. Review checklist

- Does the flow have a clear trigger, actor, input, and final outcome?
- Have all steps and boundaries been listed?
- Have validation, authorization, and business rejection been checked?
- Are there points depending on database, network, broker, files, or providers?
- Have timeouts before and after dependency execution been considered?
- Are there read-modify-write, concurrency, or duplicate request scenarios?
- Can any step partially commit?
- Which side effects cannot be rolled back?
- Have transient, permanent, and unknown outcomes been distinguished?
- Do recovery, retry, fallback, or compensation have clear policies?
- Are expected state and post-failure invariants defined?
- Are error codes, correlation IDs, logs, and metrics sufficient for diagnosis?
- Can tests create failures safely and reproducibly?
- Does each failure point have a Requirement ID and Test ID?

## 16. Conclusion

Listing failure points turns a processing flow from a description of the success path into a map of conditions that can halt the flow, produce wrong results, or leave partial state. Decompose each step, mark boundaries, and examine inputs, permissions, business rules, data, concurrency, dependencies, persistence, side effects, and responses.

A useful catalog specifies triggers, initial state, impact, detection, expected behavior, and linked tests. Pay special attention to timeouts with unknown outcomes and post-commit partial failures. When failure points are prioritized by risk and turned into tests with safe fault injection, expected responses, final states, and specific side effects, the team can evaluate the processing flow thoroughly and trace failures back to requirements.
