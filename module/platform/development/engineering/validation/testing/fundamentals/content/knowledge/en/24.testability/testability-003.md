# Observability of Results, Side Effects, and Errors

## 1. To Test Something, You Must Be Able to See What Needs Checking

A user submits a request to book meeting room `ROOM-A` from 09:00 to 10:00. The API returns `HTTP 202 Accepted`. The UI displays “Processing”. A worker picks up the event, writes the booking to the database, calls the Calendar Provider, and creates a notification. Then the Calendar Provider times out.

If the team looks only at the initial response, the test might conclude the request was accepted without knowing whether the booking was saved, whether calendar synchronization failed, or whether a notification was created. If the team reads only a generic log “processing failed”, they also do not know whether the error happened in booking, calendar, or notification, and may not be able to link the log to the initial request.

A system with good testability must let the team **observe results, side effects, and errors** at meaningful points. Testers must have ways to determine:

- What result did the action produce?
- Which state changed?
- Which side effects occurred or did not occur?
- Which error appeared, at which step, and with what context?
- How far did an asynchronous flow progress?
- Is there sufficient evidence to draw a conclusion, or is further investigation needed?

Observability is not just having logs. It is the ability to collect appropriate signals to verify behavior and diagnose discrepancies. Logs, metrics, traces, responses, database state, and events are different sources of evidence; each source answers a distinct set of questions.

In the **Testability** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson focuses on designing systems and tests so that results, side effects, and errors can be observed reliably, under control, and with traceability.

After this lesson, you will be able to:

1. Explain observability and its role in testability.
2. Distinguish outputs, state changes, side effects, and errors.
3. Choose appropriate observation points for UI, API, databases, queues, and external systems.
4. Design logs, metrics, traces, and correlation IDs to support testing.
5. Verify both expected side effects and forbidden side effects.
6. Observe structured errors and distinguish business errors, technical errors, timeouts, and infrastructure errors.
7. Test asynchronous flows and eventual consistency using bounded waiting conditions.
8. Design instrumentation and test seams without changing product behavior.
9. Protect sensitive data in logs, traces, error messages, and evidence.
10. Assess whether a system provides sufficient evidence for testing and diagnosis.

**Running scenario (hypothetical learning example):** a room-booking application with a Web UI, Booking API, database, message broker, Calendar Provider, and Notification Worker. Component names, IDs, and rules in this lesson are illustrative; real projects must use approved contracts, test bases, and data policies.

## 2. Testability and Observability

### 2.1. What Is Testability?

**Testability** is the degree to which a system or component can be set up, triggered, observed, and evaluated to determine whether it meets requirements.

An easily testable system typically has:

- Identifiable inputs and initial conditions.
- Controllable ways to trigger behavior.
- Observable results and states.
- Identifiable and diagnosable errors.
- Dependencies that can be replaced or isolated when appropriate.
- Reproducible data and environments.
- Evidence that can be linked to a test run.

### 2.2. What Is Observability?

**Observability** is the ability to infer a system's internal state and behavior through the signals it emits or exposes.

In testing, observability helps answer: after triggering a behavior, can we gather enough data to know what happened and why?

For example, an API may provide:

- HTTP status and response body.
- Stable error codes.
- Resource IDs.
- Correlation IDs.
- Processing status or operation IDs.
- Traces and metrics for downstream steps.

These signals help tests and investigators link a request to subsequent states and side effects.

### 2.3. Observability Differs from Monitoring

Monitoring typically tracks system health in operations, such as error rates, latency, and resource utilization. Observability is the ability to use signals to understand states and causes. Testing uses those capabilities to verify behavior against the test basis.

These three activities are related but not identical:

| Activity | Primary Question | Example |
| --- | --- | --- |
| Testing | Does behavior match expectations? | Booking transitions to `Confirmed` per rule |
| Monitoring | Is the system currently healthy? | Error rate rises above threshold |
| Observability | Why did that state occur? | Trace shows Calendar Provider timed out |

### 2.4. Observability Does Not Replace Oracles

A system with abundant logs and traces but no clear expected result still cannot determine pass/fail on its own. Observability provides actuals and evidence; the oracle provides the basis for evaluation.

For example: a trace shows the worker processed an event in 800 ms. To conclude it meets requirements, you must know the approved SLA or threshold and where it is measured.

## 3. Four Categories of Things to Observe

### 3.1. Output

Output is the data returned directly from an operation:

- API responses.
- UI content.
- Function return values.
- Exported files.
- Message responses.
- Query results.

Example: the API returns status `409` and error code `ROOM_TIME_CONFLICT` when a booking overlaps.

### 3.2. State Change

State change shows the state of an entity or system before and after an action:

- Booking transitions from `Pending` to `Confirmed`.
- User is locked after a policy-defined number of failed logins.
- Inventory decreases after an order is confirmed.
- Sync status transitions to `Failed`.
- Permissions are revoked.

Not all state is included in the response. If a claim includes persistence or state transitions, observe from an authoritative state source.

### 3.3. Side Effect

Side effects are impacts arising beyond the primary return value:

- Database writes.
- Published events.
- Sent notifications.
- External API calls.
- Created audit records.
- Updated caches or search indexes.
- Created files or jobs.
- Charges or quota modifications.

Side effects may be part of the requirements or something to prevent. For example, a rejected request must not create a `Confirmed` booking or send a confirmation notification.

### 3.4. Error

An error is a signal indicating an operation or part of processing could not complete along the normal path. Errors can be:

- Business validation errors.
- Authorization errors.
- Conflict errors.
- Timeouts.
- Dependency unavailability.
- Database constraint violations.
- Serialization errors.
- Unexpected internal errors.

Observe sufficient type, code, originating step, and context for classification. A message saying “Something went wrong” is insufficient for contract testing or diagnosis.

### 3.5. Observation Matrix

| Category | Question | Usable Observation Points |
| --- | --- | --- |
| Output | What did the system return? | UI, API, function result |
| State | What is the final data state? | Database, read model, state API |
| Side effect | Which impacts occurred? | Events, queues, providers, audits |
| Error | Why did the operation not complete? | Error response, structured logs, traces |

A single scenario may require multiple observation points. Never assume one response proves everything.

## 4. Determining Observation Points by Test Objective

### 4.1. Start from the Claim

Before choosing logs or queries, write down clearly what the test wants to prove:

- Creating a booking returns a valid ID.
- The booking is saved in `Confirmed` state.
- Notification is created exactly once.
- A failed calendar sync is recorded and can be retried.
- A viewer cannot read another tenant's data.
- A rejected request does not mutate state.

Each claim needs an appropriate observation source. If a test observes only places that do not directly prove the claim, conclusions may be overreaching.

### 4.2. Choose Authoritative Sources

Examples:

- UI is the appropriate source when testing what users see.
- API responses are the appropriate source when testing an endpoint's contract.
- The database is the appropriate source when the claim includes persistence.
- The event broker is the appropriate source when the claim is that an event was published.
- Consumer state or a provider sandbox is the appropriate source when the claim is downstream processing.
- Audit logs are the appropriate source when testing policy-required traceability.

A source may be useful for debugging without being authoritative for assertions.

### 4.3. Avoid Weak Indirect Observations

Examples:

- A spinner disappearing does not prove a job finished.
- `HTTP 202` does not prove a worker processed the task.
- A producer log saying “published” does not prove a consumer received it.
- The UI showing `Confirmed` does not by itself prove database commit.
- Having an audit log does not prove the business side effect succeeded.

Identify the exact milestone promised by the contract.

### 4.4. Before-and-After Observation

To test side effects, you often need a baseline:

1. Collect the initial state.
2. Perform the action.
3. Wait for the processing condition per contract.
4. Collect the post-state.
5. Compare changes against expectations.

For example, if a request is rejected, confirm the count of `Confirmed` bookings before and after is unchanged, or query by a dedicated test key to verify no new record exists.

## 5. Observing the User Interface

### 5.1. Displayed Content and State

UI tests can observe:

- Text, labels, and messages.
- Control states: enabled, disabled, selected.
- Navigation and URLs.
- Dialogs, toasts, and validation messages.
- Loading, empty, and error states.
- Role-based displayed content.
- Accessibility tree or semantic attributes.

### 5.2. Checking What the User Actually Sees

Example:

~~~typescript
await expect(page.getByTestId("booking-status"))
  .toHaveText("Confirmed");

await expect(page.getByRole("alert"))
  .toBeHidden();
~~~

These assertions check UI state. They do not independently verify persistence, notifications, or Calendar sync.

### 5.3. Avoiding Brittle Selectors

Selectors based on DOM positions, auto-generated CSS classes, or internal structure break easily when the UI is refactored. Prefer roles, labels, or intentional stable test identifiers.

Test identifiers should support automation without leaking internal information or creating an ungoverned test API.

### 5.4. Visual Observation

Screenshots and visual comparisons are useful when testing layout, clipping, alignment, or rendered content. Specify:

- Viewport and device profile.
- Fonts and browser version.
- Displayed data.
- Dynamic regions allowed to vary.
- Tolerance and review rubric.

A pixel difference is not automatically a defect if the change is in a dynamic region or within agreed tolerances.

## 6. Observing APIs and Contracts

### 6.1. Responses Need Sufficient Semantics

A good API response for testing should provide fields matching the contract:

- HTTP status.
- Stable error code or result code.
- Resource ID or operation ID.
- Schema/version.
- Business status if immediately determinable.
- Correlation ID.
- Retry guidance or status URL if supported by the contract.

Do not add fields solely for one test if they leak internals or break the contract.

### 6.2. Distinguishing Request Accepted from Operation Completed

`HTTP 202` usually indicates the request was accepted for asynchronous processing. It does not necessarily mean the work is complete.

A contract may return an operation ID so clients can query status:

~~~text
POST /bookings
Response:
  status: 202
  operationId: OP-TEST-1001

GET /operations/OP-TEST-1001
Response:
  status: Completed
  resourceId: BK-TEST-1001
~~~

This is a conceptual example. Tests must determine status transitions and timeouts from the real contract.

### 6.3. Stable Error Contracts

An error should include:

- Appropriate HTTP status.
- Stable error code.
- Displayable message or message key.
- Correlation/request ID.
- Field-level validation details if defined by the contract.
- Retryability or remediation hints if available.

Do not let tests depend on stack traces or internal phrasing that may change across versions.

### 6.4. Checking Responses and State Separately

If an API returns `201`, the test can verify the request succeeded per contract. If the claim is that a record committed, check authoritative state. If the claim is that an event was emitted, observe the broker or consumer at the proper boundary.

## 7. Observing State and Stored Data

### 7.1. State Transitions

Identify pre-state, action, and post-state:

~~~text
Pending --confirm--> Confirmed
Confirmed --cancel--> Cancelled
Pending --expire--> Expired
~~~

Tests need to know which transitions are valid, which conditions block transitions, and which side effects accompany them.

### 7.2. Checking Persistence

If persistence is part of the claim:

- Does the record exist?
- Are important fields accurate?
- Are relationships intact?
- Are there duplicates?
- Did transaction rollback leave partial data behind?
- Are tenant boundaries preserved?

### 7.3. Choosing the Right Read Model

A system may use caches or read replicas with lag. If a test reads immediately from a read model, it might see stale data even though the write committed. Determine consistency contracts and authoritative sources for assertions.

### 7.4. Avoid Coupling Tests to Internal Schemas

Direct database queries are useful in integration tests, but every acceptance test should not depend on table and column names. Choose observation points appropriate to the test level and objective.

### 7.5. Checking What Must Remain Unchanged

An action may be required to leave out-of-scope records untouched. For example, cancelling one occurrence in a recurring series must not alter other occurrences if the contract specifies single-occurrence modification.

## 8. Observing Side Effects

### 8.1. Listing Side Effects

Before writing tests, list potential impacts:

| Action | Expected Side Effects | Forbidden Side Effects |
| --- | --- | --- |
| Create booking | Save booking, publish `BookingCreated` | Create duplicates |
| Cancel booking | Change state, write audit, release slot | Send `Confirmed` notification |
| Rejected request | Log rejection per policy | Create business record |
| Retry event | Idempotent handling | Send duplicate notifications |
| User permissions revoked | Reject subsequent requests | Continue returning tenant data |

This matrix helps tests examine consequences rather than checking only responses.

### 8.2. Synchronous and Asynchronous Side Effects

Synchronous side effects can happen before the response returns, such as database transactions. Asynchronous side effects can occur after the response, such as publishing events and sending notifications.

Tests must distinguish milestones:

- Command received.
- Transaction committed.
- Event published.
- Consumer received event.
- Consumer finished processing.
- External provider confirmed.

Do not substitute one milestone for another.

### 8.3. Verifying Counts and Idempotency

For retries or message redelivery, observe side-effect counts:

- One command creates one booking.
- Retrying with the same idempotency key creates no extra bookings.
- Reprocessing an event does not send duplicate notifications if the contract requires idempotency.
- Audits record counts and actors per policy.

### 8.4. Negative Side Effects

Sometimes the most important assertion is “did not happen”:

- Do not create a booking when authorization fails.
- Do not emit a `Confirmed` event when validation fails.
- Do not deduct quota when a transaction rolls back.
- Do not send notifications when a request is rejected.
- Do not access another tenant.

To prove something did not happen, you need a baseline, an observation window, and an inspectable source. An immediate query might miss delayed side effects.

## 9. Observing Errors and Failures

### 9.1. Distinguishing Error Types

A system can produce:

- **Validation error:** input violates rules.
- **Authorization error:** identity lacks permission.
- **Conflict:** current state disallows the action.
- **Dependency error:** external service unavailable or returning an error.
- **Timeout:** operation does not complete within the time limit.
- **Infrastructure error:** runner, network, or environment encounters an issue.
- **Unexpected error:** unforeseen error requiring investigation.

Classification helps tests select expected results and helps triagers identify owners.

### 9.2. Stable Error Codes

Prefer asserting on error codes or contract-level error types rather than matching full messages:

~~~typescript
expect(response.status).toBe(409);
expect(response.body.code).toBe("ROOM_TIME_CONFLICT");
~~~

Messages can be translated, reworded, or augmented with guidance. Stable codes make tests less brittle.

### 9.3. Errors Need Diagnostic Context

A useful error event may include:

- Error code/type.
- Operation or request ID.
- Originating component.
- Involved dependency.
- Timestamp.
- Retry attempt.
- Result state.
- Correlation ID.
- Build/version.

Record only necessary fields. Do not put tokens, passwords, or personal data into diagnostic information.

### 9.4. Distinguishing Business Errors from Technical Errors

Examples:

- `ROOM_TIME_CONFLICT` is the expected business result in an overlap scenario.
- Database connection timeout is a technical error.
- Runner losing connectivity before sending the request is a test infrastructure error.
- Undefined boundary oracle is an inconclusive/insufficient-basis state.

Do not lump everything into “test failed” without classification.

### 9.5. Do Not Swallow Errors

Code should not catch an exception, merely log “failed”, and continue returning success. If a fallback exists, the contract must describe the actual state and outcome. Tests must verify fallbacks do not mask data loss or partial side effects.

## 10. Logs, Metrics, and Traces Provide Different Evidence

### 10.1. Structured Logs

Logs record events or information at a point in time. Structured logs aid filtering and comparison:

~~~json
{
  "event": "booking.create.rejected",
  "errorCode": "ROOM_TIME_CONFLICT",
  "bookingRequestId": "REQ-TEST-1001",
  "roomId": "ROOM-A",
  "correlationId": "CORR-TEST-1001",
  "component": "BookingService"
}
~~~

Examples use synthetic data. Logs should not contain emails, tokens, or unnecessary sensitive payloads.

### 10.2. Metrics

Metrics measure aggregated values over time:

- Request count.
- Error count/rate.
- Latency histogram.
- Queue depth.
- Retry count.
- Worker processing duration.
- Provider success/failure ratio.

Metrics are useful for performance/reliability but are usually insufficient to investigate an individual request. Avoid attaching user IDs or high-cardinality values to metric labels.

### 10.3. Distributed Traces

Traces link steps within a request or workflow:

- API gateway.
- Booking Service.
- Database.
- Message broker.
- Notification Worker.
- Calendar Provider.

Traces can show which step was slow or failed. However, sampled traces may not exist for every request; tests need to know sampling policies and can use dedicated test traces in controlled environments.

### 10.4. Events and Audit Records

Events describe business happenings or integration messages. Audit records capture actions requiring traceability per policy.

They are not the same:

- Events typically support inter-component communication.
- Audits serve accountability and history.
- Logs serve diagnostics.
- Traces link processing flows.
- Metrics describe trends or aggregated measurements.

A successfully published event does not replace an audit if policy requires separate auditing.

### 10.5. Combining Multiple Signals

Example of a booking failing to sync:

- API returns `202` and an operation ID.
- Trace shows the worker calling the Calendar Provider.
- Log records a dependency timeout.
- Metric increments the retry count.
- Booking state transitions to `SyncPending` or `SyncFailed` per contract.
- Audit records the actor's action if policy requires.

Combining signals yields a fuller understanding of the flow than looking at a single log line.

## 11. Correlation IDs and Cross-System Traceability

### 11.1. Why Are Correlation IDs Needed?

In distributed architectures, one action can traverse multiple services and workers. Correlation IDs link observations belonging to the same workflow.

Example:

~~~text
Request: REQ-TEST-1001
Correlation: CORR-TEST-1001
Booking: BK-TEST-1001
Event: EVT-TEST-1001
Worker run: WRK-TEST-1001
Provider reference: CAL-TEST-1001
~~~

IDs should follow test conventions and contain no personal information or secrets.

### 11.2. Propagating Context Across Boundaries

Correlation context must be propagated through:

- HTTP headers.
- Message metadata.
- Worker context.
- External request metadata if supported by the provider.
- Structured logs and trace attributes.

If one step drops context propagation, linking evidence becomes harder. Verify propagation at critical boundaries.

### 11.3. Do Not Confuse Correlation IDs with Authorization

Correlation IDs aid traceability, not credentials. Do not use them to grant permissions or allow data access. Nor should they contain tenant secrets or tokens.

### 11.4. Avoid IDs That Can Leak Data

Do not use emails, phone numbers, or usernames as correlation IDs. Use random IDs or test identifiers from which sensitive information cannot be inferred.

## 12. Observing Asynchronous Flows and Eventual Consistency

### 12.1. Identifying Workflow Milestones

An asynchronous workflow may include:

1. API receives command.
2. Operation is created.
3. Event is published.
4. Worker receives event.
5. Dependency is called.
6. Result is saved.
7. Operation transitions to final state.

Tests must specify which milestone belongs to the scenario's expected outcome. Do not assume the initial response proves the entire workflow finished.

### 12.2. Bounded Condition-Based Waiting

~~~typescript
await waitUntil(
  async () => {
    const operation = await operations.findById(operationId);
    return operation?.status === "Completed";
  },
  { timeoutMs: 5000, intervalMs: 100 }
);

const finalOperation = await operations.findById(operationId);
expect(finalOperation?.status).toBe("Completed");
~~~

Pseudocode requires timeouts grounded in contracts/SLAs. If the deadline expires, the test must report an appropriate result rather than waiting indefinitely or auto-passing.

### 12.3. Distinguishing Intermediate and Final States

Examples:

- `Pending`: received, not yet processed.
- `Processing`: worker is processing.
- `RetryScheduled`: will retry.
- `Completed`: finished per contract.
- `Failed`: processing unsuccessful.
- `DeadLettered`: cannot continue per policy.

Names and semantics must match the real state model. Tests should not invent new states by guesswork.

### 12.4. Observing Duplicates and Ordering

When messages can be redelivered, check:

- Number of times the consumer processes it.
- Idempotent final outcome.
- No duplicate entities created.
- Event ordering is checked only if guaranteed by the contract.
- Retries preserve correlation context.
- Dead-lettering or exhausted retries are recorded.

### 12.5. Timeouts Must Be Meaningful

A timeout can mean:

- The system violated its SLA.
- A dependency is unresponsive.
- The test environment is unavailable.
- The test waited on the wrong signal.
- Tracing is missing.

Classify based on evidence and contracts. Do not arbitrarily increase timeouts just to make tests green.

## 13. Designing Testable Error Contracts

### 13.1. Structured Errors

An error response may include:

~~~json
{
  "code": "ROOM_TIME_CONFLICT",
  "message": "The selected room is unavailable for this time range.",
  "correlationId": "CORR-TEST-1001",
  "details": {
    "field": "timeRange"
  }
}
~~~

This is an illustrative structure. Real contracts must specify which fields are allowed and which information must not be disclosed.

### 13.2. Do Not Leak Implementation Details

Do not return to clients:

- Stack traces.
- SQL queries.
- Internal hostnames.
- Secrets or tokens.
- Internal file paths.
- Identifying information of other users.
- Unnecessary dependency details.

Richer technical details can be stored in controlled logs, subject to data protection policies.

### 13.3. Retryable vs. Non-Retryable

If the contract classifies retryable errors, state clearly:

- Validation errors are typically non-retryable without changing input.
- Authorization errors require fixing permissions or identity.
- Conflicts require changing state/input.
- Temporary dependency failures can be retried per policy.
- Timeouts require knowing whether the operation may already have completed before retrying.

Tests must verify retries do not create duplicate side effects.

### 13.4. Error Mapping Across Layers

A dependency may return its own error; the service must map it into its own contract. Tests can verify:

- The original error is safely recorded.
- The client receives a stable error code.
- Sensitive details are not exposed externally.
- The final state is correct.
- Retries or compensation follow policy.

## 14. Instrumentation and Test-Supporting Design

### 14.1. What Is Instrumentation?

Instrumentation is adding signal-collection capabilities to a system:

- Structured logging.
- Metrics.
- Tracing.
- Audit events.
- Protected diagnostic endpoints.
- Test hooks or fake clocks in test environments.
- Health/readiness signals.
- Operation status endpoints.

Instrumentation must have a clear purpose and not alter product semantics.

### 14.2. Designing Observable Boundaries

Clear boundaries make it easier to verify:

- API requests/responses.
- Repository writes/reads.
- Event publishing/consumption.
- External provider calls.
- Notification dispatch.
- Error translation.

Ports/interfaces and dependency injection can let tests substitute dependencies or capture interactions at the exact boundary.

### 14.3. Test Seams

A **test seam** is a point in the design allowing tests to control or observe behavior without arbitrarily modifying product logic.

Examples:

- Clock interface for testing time.
- Provider interface for using sandboxes/fakes.
- Event publisher interface for observing publishes.
- Repository abstraction for isolating unit tests.
- Configuration injection for selecting test endpoints.

Test seams must be governed; do not create public debug endpoints or mechanisms to bypass authorization.

### 14.4. Pure Functions and Explicit Results

A pure function is usually easy to test because outputs depend only on inputs with no hidden side effects. For operations that can fail, an explicit result type can make outcomes easy to observe:

~~~typescript
type Result<T> =
  | { ok: true; value: T }
  | { ok: false; code: "ROOM_TIME_CONFLICT" | "INVALID_RANGE" };

function validateRange(start: number, end: number): Result<number> {
  if (end <= start) {
    return { ok: false, code: "INVALID_RANGE" };
  }
  return { ok: true, value: end - start };
}
~~~

This is one design option, not a requirement that every language use a `Result` type. What matters is that outcomes have a clear contract and are not buried in unobservable side effects.

### 14.5. Avoid Adding Instrumentation That Leaks Data

Every log, trace, and diagnostic field should be evaluated by:

- Intended use.
- Who has read permissions.
- Retention period.
- Sensitive data exposure.
- Cost and overhead.
- Ability to disable or adjust per environment.

## 15. Protecting Data in Observations and Evidence

### 15.1. Logs Are Not Where Everything Goes

Do not log in full:

- Passwords.
- Access tokens or refresh tokens.
- API keys/private keys.
- Session cookies.
- Private meeting content.
- Real emails/phone numbers when unnecessary.
- Payloads containing unrelated personal data.

Prefer redaction, masking, or synthetic test data.

### 15.2. Minimizing Evidence

Save fields sufficient for reproduction and traceability:

- Test ID/run ID.
- Build/version.
- Environment.
- Correlation ID.
- Test resource ID.
- Expected and actual values.
- Timestamp.
- Error code.
- Sanitized artifacts.

Do not attach database dumps or full request bodies when a few fields suffice.

### 15.3. Access Control and Retention

Logs, traces, screenshots, and artifacts are also data needing protection:

- Grant permissions strictly on a need-to-know basis.
- Use approved storage.
- Set retention periods.
- Control exports/downloads.
- Revoke access when duties end.
- Delete according to policy.
- Audit access when necessary.

### 15.4. Test Data Still Needs Protection

Synthetic data lowers risk, but that does not mean every artifact is public. Test credentials, topology, hostnames, and internal data can still be sensitive.

## 16. Assessing Whether Observability Is Sufficient for Testing

### 16.1. Claim and Evidence Matrix

| Claim | Needed Observation | Assertion or Evaluation Method |
| --- | --- | --- |
| Booking created | API response and state record | Status/ID/state match |
| Overlapping booking rejected | Error response and before/after state | Error code right, no record created |
| Event published | Broker or outbox | Right event matching contract |
| Worker processed event | Consumer state/trace | Processing completed within SLA |
| Calendar sync failed | Provider result, sync state, error | Error recorded, retry policy followed |
| Viewer cannot read other tenant | API response and access evidence | Rejected, no data returned |
| Notification not duplicated | Notification records/provider sandbox | Count and idempotency correct |

### 16.2. Review Questions

- Is the claim clear?
- Is there a direct observation source?
- Is that source authoritative for the claim?
- Can steps be linked via correlation IDs?
- Are both positive and negative side effects observed?
- Do errors have stable codes and context?
- Do async flows expose intermediate and final states?
- Are timeouts justified?
- Is evidence reproducible?
- Is observed data protected?

### 16.3. Observability Gaps

An observability gap occurs when a test needs to draw a conclusion but the system fails to provide suitable signals.

Examples:

- API returns `202` with no operation ID or status endpoint.
- Worker fails with no correlation context.
- Event publishing has no confirmation or observation mechanism.
- Side effects cannot be queried in the test environment.
- Errors return only “Internal Error” with no lookup ID.
- Successful retries cannot be distinguished from duplicate processing.

Record the gap as a testability issue or design improvement. Do not pretend to draw conclusions based on insufficient signals.

## 17. Anti-Patterns That Reduce Observability

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Plain free-text logs only | Hard to filter and correlate | Structured logs with stable fields |
| Logs without correlation IDs | Cannot connect distributed flows | Propagate request/trace context |
| Checking only that a spinner disappears | Does not prove business outcome | Observe state per contract |
| Looking only at API `202` | Confuses accepted with completed | Track operation lifecycle |
| Checking only producer publish | Does not know if consumer processed it | Observe consumer or downstream state |
| Generic error messages only | Fragile assertions and triage | Stable error codes and diagnostic context |
| Swallowing exceptions and returning success | Hides errors and creates inconsistent state | Transparent error mapping, assertions |
| Logging full payloads | Leaks sensitive data | Redaction and data minimization |
| Using metrics to debug one request | Lacks per-operation detail | Use controlled traces/logs |
| Adding unprotected debug endpoints | Creates dangerous access paths | Authorized test seams/diagnostic endpoints |
| Relying on internal schemas everywhere | Hard to refactor and maintain | Choose observation points by test level |
| No baseline before action | Hard to prove a side effect did not occur | Record before/after state using test IDs |

## 18. Hands-On Exercise: Observing a Booking Flow with Sync Errors

### 18.1. Scenario

An Employee creates a valid booking. The Booking API returns `202` and an operation ID. A worker saves the booking, publishes an event, and calls the Calendar Provider. The provider times out. Then the worker retries; the second attempt succeeds. The Notification Worker also receives the event.

The team needs to verify:

- The booking was created exactly once.
- Sync state reflects the correct final state.
- Retry did not create a duplicate calendar event.
- Notifications were created only per policy.
- The initial error was recorded adequately for diagnosis.
- All evidence correlates to the initial request.

**Tasks:**

1. List outputs, states, side effects, and errors to observe.
2. Choose authoritative sources for each claim.
3. Design correlation ID propagation across API, queue, and worker.
4. Identify which observations are synchronous and which are asynchronous.
5. Write assertions for booking count and sync state.
6. Design how to verify idempotency after retry.
7. Define timeout and waiting conditions per contract.
8. Identify what information must be redacted in logs.
9. Classify the outcome if the trace is missing yet database state is right.
10. Write a bounded report stating remaining observability gaps.

### 18.2. Suggested Matrix

| Claim | Source | Evidence |
| --- | --- | --- |
| Request received | Booking API | Status, operation ID |
| Booking saved | Authoritative database/read model | Booking ID, state, count |
| Event published | Broker/outbox | Event ID, correlation ID |
| Calendar sync finished | Provider sandbox + sync state | External reference, status |
| Retry did not duplicate | Provider record or idempotency key | Count/reference |
| Notification matches policy | Notification store/provider sandbox | Test recipient ID, event reference |
| Timeout error traced | Structured logs/traces | Error code, attempt, correlation |

### 18.3. Self-Assessment Criteria

A good solution:

- Distinguishes accepted, committed, published, and processed.
- Gives each claim an appropriate observation point.
- Establishes a baseline for checking side effects.
- Evaluates retries and duplicates against the contract.
- Provides traceable error codes and context.
- Keeps evidence free of secrets or unnecessary real data.
- Explicitly states limitations when observations are missing.

## 19. Templates for Project Use

### 19.1. Observability Requirement

~~~text
Feature / component:
Testability claim:
Behavior to observe:
Output source:
State source:
Side effects:
Error conditions:
Correlation context:
Expected / oracle:
Retention and access:
Known gaps:
Owner:
~~~

### 19.2. Side Effect Inventory

~~~text
Action / command:
Expected state changes:
Expected emitted events:
Expected external calls:
Expected audit records:
Forbidden side effects:
Baseline observation:
Final observation:
Consistency / timeout:
Test ID:
~~~

### 19.3. Error Observation Record

~~~text
Test ID / run ID:
Operation / correlation ID:
Error code / type:
Component:
Dependency:
Retry attempt:
Expected behavior:
Observed behavior:
Final state:
Sensitive fields redacted:
Evidence:
Classification:
~~~

### 19.4. Observability Review Checklist

- [ ] Outputs can be collected at appropriate points.
- [ ] Authoritative state can be inspected.
- [ ] Positive and negative side effects are defined.
- [ ] Errors have stable codes or clear types.
- [ ] Correlation IDs propagate across needed boundaries.
- [ ] Async states and timeouts have justification.
- [ ] Logs, metrics, and traces serve distinct purposes.
- [ ] Instrumentation does not alter semantics.
- [ ] No secrets or sensitive data are exposed.
- [ ] Evidence includes run/build/time and is traceable.
- [ ] Observability gaps are documented.

## 20. Summary: What Cannot Be Seen Is Hard to Verify Reliably

Observability is a vital part of testability. Tests must see outputs, state changes, side effects, and errors at the right points, at the right times, and from the right sources. Logs, metrics, traces, responses, databases, and events complement one another; no single signal proves every part of a workflow.

Keep six principles in mind:

1. **Start from the claim:** identify which behavior needs observing before picking tools.
2. **Choose authoritative sources:** UI, API, database, broker, or provider depending on the claim.
3. **Observe side effects:** check both what must happen and what must not happen.
4. **Make errors clear:** stable error codes, components, operations, and correlation context support assertions and triage.
5. **Track the full workflow:** distinguish accepted, committed, published, and processed in asynchronous systems.
6. **Protect evidence:** apply data minimization, redaction, access control, and appropriate retention.

A testable system does not need to expose every internal detail. It must provide the right signals so testers can verify behavior, distinguish failures, and explain conclusions with traceable evidence.
