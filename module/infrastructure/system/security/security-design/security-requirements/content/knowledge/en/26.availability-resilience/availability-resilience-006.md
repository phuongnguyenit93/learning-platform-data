# Timeout — Specifying time limits to protect availability

## 1. How is timeout a security requirement?

A **timeout** is a limit on how long an activity may wait or execute before the system transitions to a defined behavior. That activity may be receiving data, acquiring a connection from a pool, calling an identity service, running a query, or waiting for a transaction to finish.

In security requirements design, timeouts bound how long a single request can occupy resources. Without appropriate limits, a hung dependency or slow-request group can tie up all processing threads, connections, memory, and queue slots. Subsequent legitimate users then lose access to the service.

Timeouts do not by themselves guarantee remote work stopped, transactions rolled back, or the system withstands all denial-of-service patterns. A complete requirement must describe the time limit, application scope, expiration behavior, resource handling, and business outcome.

In the module translating information security goals into verifiable requirements, the core question is:

> For which activity, how long may the system wait at most, measured from where, what must it do afterward, which security controls stay intact, and what evidence is provided?

After this lesson, readers can:

- Distinguish per-stage timeouts from journey-wide deadlines.
- Allocate time budgets across multiple dependencies without unexpected wait extensions.
- Specify timeout handling for authentication, authorization, data, and logging.
- Write test criteria for hung tasks, failed cancellations, and transactions with undetermined outcomes.

Numeric values in this lesson are examples for a hypothetical system. They must be tuned to business impact, real latency, processing capacity, and user operating conditions.

## 2. Distinguishing timeout, deadline, and cancellation

| Concept | Meaning | What must not be inferred |
|---|---|---|
| Relative timeout | Maximum wait duration from the start of a single operation. | Setting the same timeout at each layer does not make total journey time equal that timeout. |
| Deadline | Timestamp after which results no longer meet the journey's configured limit. | Passing a time value between machines does not resolve clock skew on its own. |
| Idle timeout | Limit on periods with no progress or no incoming data, per component definition. | Sending tiny bytes right before expiry can extend total duration if an overall limit is missing. |
| Cancellation | Request to stop an activity no longer needed or past its time limit. | The receiver might not yet handle cancellation; remote tasks may keep running. |
| Time budget | Remaining time permitted for a stage or journey. | The entire initial budget cannot be reallocated on every retry. |

For example, service A has a one-second deadline. After A spends 400 ms processing, its call to B has less than 600 ms left because A still needs time to prepare and send its response. If A gives B a fresh one-second timeout, the journey limit can be breached.

Three events must be separated:

1. The caller stops waiting.
2. The task is requested to cancel.
3. The task genuinely stops and resources are reclaimed or returned to a safe state.

These can occur at different times. A requirement binding only the first event can leave substantial background work running, allowing incidents to keep spreading.

## 3. From threats to timeout requirements

Suppose an ordering portal has the path: ingress → order service → authorization check → database. The service also receives results from several external dependencies.

| Risk or fault scenario | Impact to limit | Requirement to form |
|---|---|---|
| Client sends headers or body very slowly | Holds connections and state before the application processes the request. | Limit receive time, size, concurrency, and connection termination behavior. |
| Identity service is unresponsive | Processing threads wait forever or the system skips authorization checks to keep serving. | Limit waits and specify secure rejection when mandatory conditions cannot be verified. |
| Database connection pool is full | New requests queue endlessly and consume extra memory. | Limit pool wait time, queue depth, and rejection behavior. |
| Query is locked or very expensive | Application times out while query continues executing. | Coordinate query timeouts, transaction bounds, and handling of incomplete cancellations. |
| Multiple layers retry concurrently | Traffic surges right when dependencies are slow. | Limit attempt counts, total duration, and retry-eligible conditions. |
| Data write succeeds but response is lost | Client retries, risking duplicate transactions. | Specify unknown states, idempotency, and outcome lookup methods. |
| Logging system hangs | An observability dependency halts all business work. | Bound waits and define separate policies for mandatory audits vs. diagnostic logs. |

A traceability chain for a requirement can be written as:

> Asset: order creation capability → risk: pool exhaustion from slow dependency → requirement: bounded pool wait and shared overall deadline → design: bounded queue, timeouts, and cancellation → test: saturate pool, measure wait times and remaining held resources.

Setting timeouts is part of resource control. It must combine with concurrency limits, request-size limits, per-principal quotas, and load shedding. Very long timeouts still let many tasks occupy slots; very short timeouts can drop many legitimate users.

## 4. Listing the exact clocks to control

A single configuration named "request timeout" is insufficient proof that the entire journey is bounded. Identify which component measures time and which stages that limit covers.

| Stage | Details to specify |
|---|---|
| Receiving headers | Start point, total time for complete headers, size cap, and incomplete behavior. |
| Receiving body | Total time, inactivity interval if any, max size, and slow-sender handling. |
| Processing queue wait | Permitted queue time, queue depth, and inclusion within overall deadline. |
| Connection pool wait | Time waiting for an idle connection; do not confuse with opening a new connection. |
| Name resolution, connect, security handshake | Which steps share one limit; library and environment behavior must be verified. |
| Sending request to dependency | Send limit when receiver reads slowly or stops reading. |
| Waiting for response | Time to first byte, intervals between reads, and total duration if needed. |
| Data query and transaction | Execution time, lock waits, transaction lifetime, and cancellation mechanism. |
| Full journey processing | Overall deadline spanning published stages, including retries. |
| Post-timeout reclamation | Time to request cancellation, clean state, and detect tasks still running. |

A read timeout may only bound inactivity between two reads. It does not necessarily bound total response-receipt time. Exact semantics depend on implementation components, so requirements should state desired behavior while design and tests prove chosen configurations actually achieve it.

For long flows like file transfers or streams, a short whole-payload deadline may not fit. Specify by operation type: setup time, max inactivity gap, resource bounds, and termination mechanics. Do not apply one uniform value to both short transactions and long streams without analysis.

## 5. Allocating a journey deadline

### 5.1. Define boundaries before summing numbers

In the example, the order-creation processing deadline is 1,500 ms, starting once the ingress finishes receiving a size-compliant request and ending when the ingress finishes sending the response. Prior header and body receipt times have separate limits.

This boundary excludes the full path to user devices. If user-observed time is the goal, corresponding end-to-end measurements are needed alongside network transit times.

An illustrative allocation for sequential steps:

| Work item | Illustrative max budget |
|---|---:|
| Intake into processing and input validation | 100 ms |
| Authorization check via dependency | 200 ms |
| Database pool wait | 100 ms |
| Execute data operation | 750 ms |
| Prepare and serialize response | 100 ms |
| Emit response at ingress | 100 ms |
| Coordination reserve and unallocated overhead | 150 ms |
| **Total** | **1,500 ms** |

This is a design budget, not a benchmark result. Allocations must be verified under load and faults. For parallel branches, total duration depends on the critical path determining completion, rather than summing every branch.

### 5.2. Bound each step by remaining time

Before starting an operation, calculate remaining time after reserving what is needed to conclude the journey.

~~~text
remaining_time = local_deadline - current_time

operation_budget
  = min(operation_limit,
        remaining_time - completion_reserve)

if operation_budget is insufficient to start usefully:
  do not launch additional work
  terminate per error contract
~~~

Do not pass negative or zero values into configurations without knowing their semantics. One component treats zero as "no wait," while another treats it as "unlimited." Unit conversion and rounding must also be specified, especially when remaining time is tiny.

Within one process, elapsed-interval measurement should use monotonic clocks to avoid wall-clock adjustments. Across networks, establish conventions for remaining time or deadlines, transit-time handling, and clock skew. Receivers must apply local bounds and never let client-sent values extend service policies.

### 5.3. Retries must share the budget

A retry consumes pre-retry wait time, resource acquisition time, and execution time. Retry only when sufficient budget remains and operation type permits.

For instance, if the first call and wait consumed 600 ms of an 800 ms branch budget, the next attempt must not receive a fresh 800 ms. If the remaining 200 ms is insufficient for a useful attempt and safe termination, stop retrying.

Write tasks with undetermined outcomes must not be retried arbitrarily. Evaluate idempotency and outcome-determination mechanisms as covered in Section 8.

## 6. Mandatory behaviors upon expiration

A complete timeout requirement must stipulate observable behaviors:

1. **Stop waiting per contract:** return the appropriate result or end the agreed flow; never treat a fast error response as a succeeded business transaction.
2. **Start no further futile work:** acquire no additional connections or launch further retries once the journey deadline expires.
3. **Request cancellation of running tasks:** propagate cancel signals to supporting components and record actual state.
4. **Handle resources safely:** clean buffers, queues, and local state; never return connections with undetermined transactions back to the pool for reuse.
5. **Preserve security controls:** never drop authentication, grant default permissions, or use another tenant's data for a fast response.
6. **Record outcome:** distinguish caller timed out, cancel requested, confirmed stopped, and business outcome undetermined.
7. **Give clients next steps:** state clearly when retries are permitted, which identifier to use, and where to look up outcomes if needed.

Client connection closes can also trigger stopping unneeded work, but do not prove a write task rolled back. Work accepted for asynchronous processing may have its own lifecycle requiring a separate contract for completion time, lookup permissions, and cancellation.

If a dependency lacks reliable cancellation, compensate via caps on still-running tasks, server-side lifetime limits if available, resource isolation, and orphan detection. Never declare "canceled" solely because the caller thread stopped waiting.

## 7. Timeouts must not weaken authentication, authorization, or auditing

When a security dependency slows down, proposals may arise to "temporarily allow through to keep availability." Such behavior may be used only under an approved business and security policy for that exact operation type; a timeout never self-grants authorization exceptions.

Specify separately:

| Dependency or data | What to decide on timeout? | Security constraint |
|---|---|---|
| New login authentication | Return temporary error, retryable or not, and for how long? | Never create a session without mandatory authentication evidence. |
| Transaction authorization check | Is any other valid permission source allowed? | Never turn "unable to verify" into "allowed." |
| Existing session | Within what scope may verified evidence remain usable? | Preserve validity limits, permission revocations, and sensitive-action requirements. |
| Cached data | What maximum staleness and permission conditions allow use? | Never leak data across tenants; never use caches to extend permissions beyond policy. |
| Mandatory audit | Is a durable backup sink available; when must the operation be rejected? | Never complete operations if policy demands audit evidence that goes unmet. |
| Diagnostic logs | To what extent may buffers be used or dropped? | Bound buffers, alert on log loss, and never log secrets. |

A timeout sending an audit record neither proves it was saved nor proves it was not saved. If redelivery exists, define event identifiers and duplicate handling. If business operations and auditing have a mandatory link, design mechanisms enforcing that link rather than just raising timeouts.

Error responses must help clients without leaking tokens, passwords, queries holding sensitive data, or internal addresses. Detailed investigation data belongs in access-controlled observability channels.

## 8. Timeouts after writes: outcomes may be undetermined

Consider this sequence:

~~~text
Client                 Service                     Database
  | send create order      |                            |
  |----------------------->| write order                |
  |                        |--------------------------->|
  |                        |           commit succeeded |
  |                        |<---------------------------|
  |       response lost or arrives too late              |
  | wait timed out         |                            |
~~~

The client receives no confirmation, yet the order may already exist. In another situation, the service may time out waiting on the database before knowing whether the commit succeeded.

Thus, saying "if it times out, the transaction failed and can be resent" is unsafe. Specifications must distinguish:

- **Confirmed succeeded:** business evidence that success conditions were met.
- **Confirmed not executed:** evidence the task did not execute or rolled back per contract.
- **Outcome undetermined:** insufficient evidence to conclude either state above.

Undetermined states require resolution paths, such as lookup by transaction identifier, reconciliation, or continuing the same request with a valid idempotency key.

An idempotency requirement paired with timeouts must clarify:

1. Which tenant and operation scopes the key belongs to; who may use and query it.
2. How identical key and identical payload are handled while the first attempt still runs.
3. Same key with different payload must be rejected per contract, never silently treated as the same transaction.
4. Retention period of deduplication records and behavior after expiration.
5. How deduplication records bind to data-write outcomes to avoid duplicate gaps.
6. Handling faults or timeouts while saving the deduplication record itself.
7. Resolution processes for undetermined transactions lingering beyond tracking windows.

For instance, the hypothetical system retains deduplication results for 24 hours. Clients resending the same key and payload within that span must receive the state of a single business transaction without creating a second order. This is a business-effect requirement within a defined scope; do not describe it as a guarantee that the network delivers every message exactly once.

Closing the database connection or requesting cancellation can help halt work, but does not replace determining the commit outcome. User messages must reflect what the system actually knows.

## 9. Sample timeout requirement set

The following requirement set applies to the hypothetical ordering portal. Acceptance load is 200 valid order-creation requests per second for ten minutes, with data and configurations fixed in the test profile. Fault injections must be stated separately; business success and timely wait termination are measured by two distinct metrics.

### SR-TO-001 — Overall processing deadline

Every order-creation request fully received at the ingress is subject to a 1,500 ms processing deadline under the boundary in Section 5. Queuing, acquiring connections, calling dependencies, retries, and generating responses all fall within this limit.

Before each dependent operation, budgets must be capped by remaining time and completion reserves. Once budget expires, the system launches no further operations or retries for that request.

Evidence must include start times, deadlines, and start/end timestamps per stage. Responses past the deadline are reported as violations, even if they return timeout errors. Measurements require published resolution and error bounds suited to the tested thresholds.

### SR-TO-002 — Pool waiting and active-resource handling

Database pool wait time must not exceed 100 ms and always obeys the overall deadline. In the illustrative test configuration, the pool has at most 20 connections and the wait queue at most 100 entries. Requests exceeding wait or queue limits must terminate per error contract; never create a second unbounded wait queue.

If a data operation times out, the system must send a cancellation request where supported and determine transaction state before reusing the connection. Within 250 ms after timeout determination, the connection must either be confirmed fit for reuse or removed from reuse eligibility and tracked for further handling.

Removing from reuse must not make still-open resources vanish from limit counts. Separately observe connections or tasks awaiting termination, ensuring they do not grow unbounded across repeated timeouts.

### SR-TO-003 — Bounded pre-processing data receipt

For the order-creation endpoint with a 16 KiB max body, the ingress must complete header receipt within two seconds from the first request byte and complete body receipt within four seconds after full headers are received. Exceeding time or size limits must terminate intake per communication contract.

Connection idle waits before the first byte, idle keep-alive durations, and total concurrent connections must have separate design limits. Those limits must not be assumed covered by clocks starting at the first byte.

Test the case where a client steadily trickles small amounts of data before idle timeout expiry: total body-receipt duration must remain bounded. When deployed over protocols multiplexing multiple streams per connection, clearly define whether limits and termination apply per stream or per connection.

### SR-TO-004 — Never grant access when authorization times out

Order-creation authorization calls have a 200 ms limit subject to SR-TO-001's remaining budget. If unable to obtain a valid permission decision and no policy-permitted alternative exists, the system must reject the transaction with a specified temporary error.

Never create orders, trigger writes on the user's behalf, or return private data when mandatory authorization controls go unmet. Fast responses here count as timely wait termination, not business success.

Evidence must cover authorized users, unauthorized users, and users with revoked permissions; test both dependency timeouts and late-arriving responses.

### SR-TO-005 — No duplicate orders after undetermined outcomes

Within the example's 24-hour idempotency support window, valid retries with identical tenant, key, and payload must resolve to the same order-creation transaction. When outcomes are undetermined, responses must guide lookup or retries per contract; never claim no order was created without evidence.

Acceptance tests must drop or delay responses after data commits, then resend the same key. Reconciliation results must prove only one business order exists and lookups prevent other tenants from reading the result.

### SR-TO-006 — Timeout observation and traceability

Every timeout must emit an observability event distinguishing stage, observed cause, expiration time, cancellation state, and business outcome. Events must not contain authentication secrets or full sensitive request payloads.

Timeout counters, business success rates, and tasks still running past deadlines must be tracked separately. Telemetry loss must be represented explicitly; never assume data gaps mean zero timeouts.

## 10. Test matrix and acceptance evidence

| Scenario | How to induce conditions | What must be observed |
|---|---|---|
| Dependency returns no data | Hold dependency call in waiting state. | Stage limit and overall deadline enforced; still-running resources tracked. |
| Dependency returns data very slowly | Drip small chunks before each idle timeout expires. | Total limit remains effective, not merely inactivity intervals. |
| Full pool | Hold connections in test config, continue sending requests. | Waits stay within 100 ms, queue stays bounded, no hidden unbounded wait paths. |
| Deadline expires before next call | Make earlier steps consume nearly all budget. | No new work or retries launched without sufficient remaining budget. |
| Cancellation has no immediate effect | Dependency continues running after cancel signal. | Waiting stopped vs. execution stopped distinguished; uncertain connections not reused. |
| Client disconnects | Disconnect before response or during write. | Resources and transaction outcomes handled per contract; no assumed rollback. |
| Authorization check times out | Delay or drop permission decision response. | No transactions or data released outside policy. |
| Commit finishes but response lost | Inject response loss after data write. | Undetermined state handled; retries create no extra orders. |
| Repeated timeouts over long duration | Sustain faults and load for configured test span. | No unbounded accumulation of tasks, timers, connections, or pending logs. |
| Abnormal input deadline | Send oversized, expired, or malformed values via supported interfaces. | Local limits hold; timeouts cannot be disabled via input values. |

Example acceptance case for undetermined outcomes:

~~~gherkin
Feature: Preserve accurate order creation outcomes when responses are lost

  Scenario: Retry after timeout does not create a second order
    Given tenant A has order creation permission and an unused idempotency key
    When the first request commits but its response is dropped
    And the client resends the same key and payload within the supported window
    Then only one business order exists for that request
    And the client receives the outcome or lookup method per contract
    And other tenants cannot query the outcome using the same key
    And evidence distinguishes the timeout from the commit outcome
~~~

Test records must store software versions, timeout configs across layers, load conditions, data, fault-injection details, time resolution, and reconciliation figures. When measuring duration, state measurement points; logs across two machines with clock skew are insufficient to infer exact intervals between two events without appropriate calibration.

Tests verifying timely wait termination do not substitute for business-success SLO tests. A system returning fast errors to every user can meet timeout bounds while still failing functional availability.

## 11. Logging and operational metrics

Maintain at least three perspectives:

- **User experience:** valid-operation success rate, temporary errors, completion duration, and undetermined transactions.
- **Timeout enforcement:** expirations per stage, post-deadline work launches, response times after expiry.
- **Resource health:** tasks still running past deadline, connections awaiting cleanup, queue depth, and buffer usage.

An illustrative event can take this shape:

~~~json
{
  "event": "operation_timeout",
  "operation": "create_order",
  "stage": "database_execute",
  "deadline_budget_ms": 1500,
  "stage_limit_ms": 750,
  "cancel_requested": true,
  "execution_stopped": false,
  "business_outcome": "unknown",
  "correlation_id": "example-correlation"
}
~~~

This is an observability data example, not a specific library interface. The system must define exact semantics for each field. Unknown states must be updated or linked to later resolution events rather than lingering forever unhandled.

Do not use unbounded arbitrary identifiers as labels for all metrics. Correlation IDs may stay in access-controlled logs or traces while counters use bounded label sets. Retention and access policies must protect user data.

Alerts should tie to impact: rising timeouts driving business failures, or rising still-running tasks despite ended responses. Simply raising timeouts on alerts can keep resources held longer; determine root causes and re-evaluate budgets.

## 12. Phrasings to avoid

| Insufficient phrasing | Problem | How to clarify |
|---|---|---|
| "All APIs time out after three seconds." | Lacks boundaries, activity types, and post-timeout behavior. | Specify each journey, stage, deadline, and termination contract. |
| "We have a read timeout so connections cannot be held long." | Timeouts may measure only inactivity intervals. | Add total limits and test slow-drip data transmission. |
| "Each layer gets a one-second wait." | Sequential totals and retries can exceed many seconds. | Propagate and cap remaining budget against overall deadline. |
| "On timeout, resources free automatically." | Caller stops waiting while task may continue. | Specify cancellation requests, stop states, and resource reuse eligibility. |
| "Timeout during order creation means order was not created." | Commit may already have completed. | Include unknown states, deduplication keys, and outcome lookups. |
| "If authentication is slow, allow through to keep service up." | May grant unauthorized access. | State per-operation policies and reject when mandatory conditions cannot be verified. |
| "Increase timeout to stop errors." | Masks slow dependencies and increases resource exhaustion. | Evaluate latency, load, concurrency caps, and business targets. |
| "Server uses whatever deadline the client sends." | Inputs could prolong resource holds or misalign time conventions. | Validate, convert, and clamp by local limits. |

## 13. Application in the development lifecycle

During requirements analysis, identify user-acceptable wait times and impacts of undetermined outcomes. During threat modeling, add slow connection holding, pool exhaustion, retry amplification, and hung security dependencies.

During design, map SR-TO IDs to timeout enforcement points, cancellation mechanisms, and evidence sources. Whenever changing libraries, proxies, data-access layers, or authorization services, re-verify relevant timeout semantics; identical config names do not guarantee identical behavior.

During acceptance, test time limits, data correctness, access permissions, and still-running resources. During operations, use metrics to evaluate whether requirements remain appropriate, keeping threshold-change histories and risk-acceptance rationales.

Practice exercise: for an online exam submission feature, define processing deadlines, data-save limits, behavior when authentication slows down, and how to respond to learners if a timeout occurs right after the exam was saved. Write a measurable requirement for each part, link it to risks, and list sufficient evidence to confirm no exam is lost or submitted twice.
