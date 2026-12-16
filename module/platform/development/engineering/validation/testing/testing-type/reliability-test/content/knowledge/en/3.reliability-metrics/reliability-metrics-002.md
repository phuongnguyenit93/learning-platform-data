# Measuring Success by Request, Task, or User Journey

## Objectives

A service can return HTTP 200 while the user still has not received the outcome they need. An API can behave steadily while background tasks are stuck in a queue. A multi-service workflow can have every individual component healthy yet the entire journey still fails because a final step does not complete.

Therefore, when measuring reliability, you must pick the right unit of observation. Three levels are commonly used:

- **Request:** a single API call or synchronous request that the system accepts and responds to.
- **Task:** a unit of work with a lifecycle, potentially running in the background or spanning multiple requests, from acceptance until it reaches a terminal state.
- **User journey:** a sequence of actions and processing steps performed by a user to achieve a business outcome.

This lesson belongs to the **Reliability Metrics** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The goal is to build SLIs with clear denominators, measure successful outcomes at each level, and use those measurements to evaluate SLOs. This approach supports load testing, soak testing, dependency failures, fault injection, failover, and incident recovery.

## 1. Choosing the Measurement Unit Based on the Outcome to Protect

No single measurement unit fits every service. Start with the question: which outcome needs protection, and who receives that outcome?

| Measurement Unit | Starts When | Ends When | Reliability Question |
|---|---|---|---|
| Request | The system receives a valid request | Synchronous response is returned or request processing ends | Did the request complete accurately and fast enough? |
| Task | Work is accepted or created successfully | Task reaches a terminal state per business rules | Did the work finish on time without being lost, duplicated, or stuck? |
| Journey | The user initiates a business goal | The user achieves the final outcome or the journey ends per rules | Did the user reliably achieve their goal? |

Example in an ordering system:

1. A `POST /orders` request is received by the API.
2. An order-processing task is queued, checks inventory, and requests payment.
3. The buyer’s journey ends when the order is confirmed with a clear status and the buyer can look up the result.

These three levels are related, but they cannot substitute for one another. An order creation request returning `202 Accepted` may succeed at the request-acceptance level, yet the order-processing task can still fail afterward. Measuring only the HTTP 2xx ratio might make the dashboard look great while orders are actually failing to complete.

Conversely, a journey may involve multiple requests. An auxiliary request failing and succeeding on retry might not fail the journey. Counting every retry attempt as an independent business transaction can inflate the error rate. Thus, you must clearly state whether the measurement counts calls, logical units of work, or outcomes received by users.

### Rules for Choosing a Unit

- Choose **request** when the measured outcome is returned immediately in a synchronous response, such as checking a balance or reading product details.
- Choose **task** when the system accepts work and processes it asynchronously, such as generating reports, sending notifications, importing data, or processing async payments.
- Choose **journey** when business value depends on multiple steps or multiple systems, such as account registration, placing an order, transferring funds, or completing a work session.
- Multiple levels can be measured concurrently if each level answers a different question. In that case, give each SLI a distinct name and scope definition to avoid mixing incompatible denominators.

## 2. Building Success SLIs and Reliable Denominators

An **SLI (Service Level Indicator)** is a metric reflecting how well a service meets a chosen attribute. For success measurement, the common approach is taking good events over total eligible events.

\[
\text{Success ratio} =
\frac{\text{Good events}}{\text{Eligible events}} \times 100\%
\]

Good events must satisfy the outcome definition, not merely a technical status code. Total events must represent the exact set of activities committed to.

For example, a lookup API might define:

- Eligible events: valid requests received by the gateway and routed into the service scope.
- Good events: responses returning structurally valid data, adhering to access permissions, reporting no unexpected business errors, and completing within the time limit.
- Bad events: timeouts, server errors, user-visible dependency errors, wrong data, or responses exceeding the latency threshold.

Eligibility conditions must be defined before calculation. Malformed requests or requests rejected because the caller lacks authorization can be excluded from a business-processing reliability SLI if they are not service failures. However, if authentication or authorization is part of the committed journey, failures at that step may still need their own SLI. Never exclude an error category just because it lowers the success rate.

### Distinguishing Good, Bad, and Ineligible Events

| Event Type | Common Handling | Notes |
|---|---|---|
| Valid request completed properly | Count as good | Must meet both outcome and latency conditions if required by the SLI |
| Valid request timed out | Count as bad | User did not receive the result on time |
| Internal error or dependency error | Count as bad if within service scope | Do not exclude solely because the cause lies in a downstream system |
| Malformed request | May be excluded from business denominator | Track input quality separately if needed |
| Request rejected due to load limits | Determine per commitment | If the service commits to handling load within stated bounds, rejections within those bounds are failures |
| Request cancelled by user | Needs clear rules | Distinguish intentional cancellation from timeouts or errors causing the user to abandon |
| Retried request | Tie to logical request and individual attempts | Do not count attempts as independent business transactions when measuring logical outcomes |

Definitions must align across the gateway, application, telemetry pipeline, and reports. If the gateway logs a timeout as an error while the application never records that request, the numerator and denominator will drift. Pick a measurement point that fully covers the committed event set, or reconcile multiple sources to detect dropped events.

### Separating Success Ratio from Error Ratio

Two expressions can share the same denominator:

\[
\text{Error ratio} =
\frac{\text{Bad events}}{\text{Eligible events}} \times 100\%
\]

If every event is strictly classified as good or bad, the success ratio equals \(1 - error\ ratio\). However, if there are unclassified events or missing telemetry, never assume they are good by default. Track the proportion of unclassified events and telemetry completeness separately.

## 3. Measuring at the Request Level

Request-level SLIs suit APIs and synchronous operations. Commonly measured attributes include accurate completion rate, latency, throughput, and timeout rate.

### Defining Request Boundaries

For measurements to be meaningful, agree on:

- Start point: request arriving at the gateway, entering the application, or starting business logic?
- End point: sending the final response byte, finishing in-app processing, or receiving confirmation from the target system?
- Error scope: application errors only, or also errors from databases, caches, and external services?
- Eligibility criteria: which endpoints, methods, tenants, transaction types, and auth states are counted?
- Timing: use a monotonic clock inside the process to measure duration; avoid computing latency by subtracting timestamps from machines with skewed clocks.

If you measure from when a request enters the application to when the application returns a response, wait time at the gateway or network may be missed. If the goal is user experience, you need measurement at the boundary the user actually crosses or a supplementary synthetic measurement.

### Measuring Latency with Percentiles

Latency usually has a skewed distribution: most requests are fast, while a small fraction are very slow. Averages can hide this tail.

- **p50:** half of observations have latency no greater than this value.
- **p95:** 95% of observations are no greater than this value.
- **p99:** 99% of observations are no greater than this value.

For example: p95 = 400 ms means 95% of requests in the measured set completed in 400 ms or less; the remaining 5% were slower. This does not mean every request completed within 400 ms.

Collect histograms to aggregate percentiles across instances and time windows. Averaging per-instance p95 values usually does not yield an accurate system-wide p95. With histogram metrics, you can merge buckets and then compute quantiles over the combined observation set.

If an SLO requires a percentage of requests to finish under a threshold, you can define an SLI as:

\[
\text{Latency compliance} =
\frac{\text{Requests with latency} \leq T}
{\text{Eligible requests}} \times 100\%
\]

Where \(T\) is the agreed latency limit. This directly answers “what percentage of requests met the threshold,” whereas p95 gives a quantile point on the distribution.

### Counting Logical Requests and Retry Attempts

One logical request can generate multiple attempts toward a dependency. For instance, an application calls a payment service, times out, retries, and gets a result on the second attempt.

Distinguish between:

- **Logical request:** the business request initiated by the caller.
- **Attempt:** an actual transmission sent to an endpoint or dependency.
- **Retry:** an additional attempt caused by the previous one lacking a valid result.

To measure caller experience, measure latency from the start of the logical request until the final result is obtained, and classify the entire logical request as good or bad. Simultaneously measure retry count, attempt failure rate, and per-dependency latency to diagnose root causes.

If one logical request makes three attempts, do not automatically count it as three business transactions. Yet do not hide retry costs: excess attempts increase load, extend latency, and can trigger retry storms. A separate operational SLI can track average attempts per logical request or the proportion of requests requiring retries.

### Request SLI Example

For an order lookup API:

- Eligible: valid requests to the lookup endpoint.
- Good: returns accurate order status, no dependency error, and latency does not exceed 800 ms.
- Bad: timeout, server error, inconsistent status returned, or latency over 800 ms.
- Window: 5-minute window for rapid monitoring; 30-day window for long-term SLO evaluation.

If there are 100,000 eligible requests and 99,850 satisfy all conditions, the success ratio per the definition above is 99.85%. If 100 of the remaining requests returned wrong data, verify whether they were already classified as bad within the 150 non-compliant requests. Never add or subtract overlapping error groups without defining unique-request counting rules.

## 4. Measuring at the Task Level

Tasks are typically accepted at one point in time and completed later. The request that initiates a task can return success before the task even runs. Therefore, measuring request acceptance is insufficient to assess the reliability of workers, queues, or background pipelines.

### Task Lifecycle Model

A lifecycle commonly has states such as:

~~~text
CREATED -> ACCEPTED -> QUEUED -> RUNNING -> SUCCEEDED
                              |       |
                              |       +-> RETRYING -> RUNNING
                              |
                              +-> FAILED
                              +-> CANCELLED
                              +-> EXPIRED
~~~

Exact state names depend on the system. What matters is defining terminal states and valid transitions. A task in `ACCEPTED` or `QUEUED` cannot yet be counted as successfully completed.

### Choosing Start and End Points

Common timestamps to record:

- `created_at`: task was created.
- `accepted_at`: system confirmed acceptance.
- `started_at`: worker began execution.
- `completed_at`: task reached a terminal state.
- `deadline_at`: completion deadline if the business has one.

From these, you can measure:

\[
\text{Queue wait} = started\_at - accepted\_at
\]

\[
\text{Execution time} = completed\_at - started\_at
\]

\[
\text{End-to-end task time} = completed\_at - accepted\_at
\]

For the requester, end-to-end task time usually reflects value better than execution time because it includes queue wait time. If measurement starts from when the task was created, use `created_at` instead of `accepted_at` and state the scope clearly.

### Defining Task Success

A task counts as good only when it reaches a terminal state conforming to business rules. For example:

- Report generation: the report file is generated, accessible, and contains valid data.
- Notification delivery: the provider or delivery system confirms receipt according to definition; do not equate “enqueued” with “sent.”
- Data import: all records in scope are processed, or per-record errors are accurately reported per policy.
- Payment processing: payment status is verified, has a transaction reference, and causes no duplicate side effects.

For tasks with partial outcomes, define when they count as successful. You may have separate SLIs for full task completion rate, record-level processing success rate, and on-time task completion rate. These metrics answer different questions and should not be collapsed into a single ratio.

### Key Task-Level SLIs

| SLI | Formula or Measurement | Meaning |
|---|---|---|
| Completion rate | Validly completed tasks / eligible tasks past completion due time | How much work actually completes |
| On-time completion rate | Tasks succeeding before deadline / eligible tasks | Ability to meet business deadlines |
| Queue wait | Time from accepted to started | Ingestion responsiveness and worker capacity |
| End-to-end task latency | Time from accepted to terminal state | How long the requester waits for results |
| Terminal failure rate | Tasks in `FAILED` or `EXPIRED` / eligible tasks | Share of work that cannot finish |
| Retry rate | Tasks with at least one retry / executed tasks | Instability level and rework cost |
| Backlog age | Age of oldest unprocessed task or age percentiles | Detects stuck queues even when queue depth looks small |
| Duplicate effect rate | Duplicate business side effects / total relevant tasks | Checks idempotency and retry safety |

The denominator must be handled over time. If a task was just created and has not reached its deadline, you cannot conclude it failed simply because it is not finished yet. You can group tasks into cohorts by acceptance time and evaluate a cohort only after sufficient completion time has elapsed, or separately track pending task ratios and ages. Excluding pending tasks must be transparent so it does not artificially inflate success rates.

### Monitoring Stuck Tasks and Queues

A queue can keep receiving messages while workers make no progress. Final completion rates might only drop much later. Therefore, monitor concurrently:

- Counts of waiting and running tasks.
- Age of the oldest task and age percentiles.
- Enqueue rate versus processing rate.
- Retry counts and tasks moved to dead-letter queues.
- Proportion of tasks past deadline.
- Time from dependency recovery until backlog returns to normal levels.

Low backlog count does not always imply health: a single critical stuck task can have major impact. You may need separate SLIs by task type or priority tier.

## 5. Measuring at the User Journey Level

A user journey describes the complete goal a user wants to accomplish. It can span multiple synchronous requests, background tasks, external system interactions, and user wait or confirmation steps.

Order placement journey example:

1. Buyer selects items.
2. System checks inventory.
3. Buyer confirms address and shipping method.
4. System creates the order.
5. System verifies payment.
6. Buyer receives confirmation and can look up the order.

If you only measure the order-creation API, the journey can still fail if payment does not finish or order status is never updated. A journey SLI must measure the final outcome the buyer cares about.

### Defining Journey Boundaries

Before measuring, define:

- **Start point:** user initiates the goal, e.g., clicking “Checkout” or starting registration.
- **Success end point:** verifiable business state, e.g., order confirmed with a tracking code.
- **Failure end point:** unrecoverable error, timeout/deadline exceeded, rejected state, or user abandonment per definition.
- **Time limit:** maximum duration allowed for the journey to reach an outcome.
- **Eligibility criteria:** which sessions or users enter the denominator.
- **Exclusions:** intentional user cancellation, session expiration due to inactivity, invalid actions, or journeys stopped for out-of-scope reasons.

Do not define success merely as landing on a page or clicking a button. Choose a verifiable terminal state from the business system.

### Journey SLIs

Useful indicators include:

- Proportion of journeys achieving the business outcome.
- Proportion of journeys completing within the deadline.
- Completion time from start point to final outcome.
- Proportion of journeys abandoned or ending in an unknown outcome.
- Failure rate of critical steps.
- Proportion of journeys requiring manual operator intervention.

Example:

\[
\text{Journey success ratio} =
\frac{\text{Journeys reaching the defined outcome}}
{\text{Eligible journeys started}} \times 100\%
\]

For long-running journeys, cohort-based denominators are more reliable than dividing journeys completed in the current minute by journeys started in that minute. Wait until a cohort has had enough time to reach an outcome, or classify open journeys by age and state.

### Multi-Step Journeys and Partial Failures

A journey can encounter cases such as:

- An auxiliary step fails but has a fallback, so the journey still succeeds.
- A step retries and finishes, but total latency exceeds the deadline.
- One step wrote data, a later step failed, and compensation is needed.
- The user closes the browser while the backend continues finishing the task.
- The system does not know if the transaction succeeded or failed because the response was lost.

Therefore, distinguish the user-observed outcome from the internal state of each step. If the user receives no confirmation even though the order was created, the journey may be in an “unknown outcome” state rather than simply counted as succeeded or failed. This is a critical signal because the user might resubmit and cause duplicate transactions.

Use a state machine or event log to determine the final outcome. Every journey should have a correlation identifier (`journey ID`) and each step its own identifier. When a user starts multiple similar journeys, rules must separate each instance so events from two orders or two sessions are never merged.

## 6. Linking the Three Levels Without Double Counting

Requests, tasks, and journeys form interconnected layers of observation. A simple relationship can be represented as:

~~~text
User journey
  +-- Request: validate cart
  +-- Request: create order
  |      +-- Task: reserve inventory
  |      +-- Task: confirm payment
  +-- Request: retrieve confirmation
~~~

One journey can spawn many requests and tasks. When reporting, never combine request counts, task counts, and journey counts into a single denominator. Report each SLI in its own unit:

| Level | Counting Unit | Example Metric Name |
|---|---|---|
| Request | Logical request | `api_request_success_ratio` |
| Task | Task ID | `background_task_completion_ratio` |
| Journey | Journey ID | `checkout_journey_success_ratio` |

Maintain end-to-end correlation IDs such as `trace_id`, `request_id`, `task_id`, `journey_id`, and `idempotency_key` where appropriate. These identifiers support tracing, but do not put high-cardinality IDs directly as metric labels. Metrics should use bounded-value labels such as normalized endpoint, task type, region, or outcome. Keep detailed IDs in logs or traces.

### Example: Analyzing an Incident

Suppose during a high-load period:

- 99.95% of order-creation requests return 202.
- 8% of payment-confirmation tasks exceed their deadline.
- 2% of order-placement journeys fail to reach confirmed status.

Looking only at the request success ratio, the service appears nearly flawless. The task SLI reveals degradation in the payment pipeline. The journey SLI confirms the real impact on buyers. Combining all three measurements pinpoints where failures occur and their impact magnitude.

Do not assume that 8% late tasks automatically cause exactly 2% failed journeys; a journey might retry, wait, or use a fallback flow. Trace actual relationships to determine cause and impact.

## 7. From SLIs to SLOs and Error Budgets

An **SLO (Service Level Objective)** is a target set for an SLI within a specific scope and measurement window. An SLO should specify:

1. Unit of measurement: request, task, or journey.
2. Eligible event set.
3. Good-event condition.
4. Target threshold.
5. Measurement window.
6. Handling of open, cancelled, or unclassified events.

Illustrative examples:

- Request: at least 99.9% of valid lookup requests complete accurately within 800 ms over a 30-day window.
- Task: at least 99% of report-generation tasks complete successfully within 10 minutes of acceptance.
- Journey: at least 99.5% of eligible order journeys reach confirmed status within 2 minutes.

These numbers only illustrate formatting. Service owners must validate thresholds based on business needs, impact severity, system capacity, and cost.

### Event-Based Error Budget

If an SLO requires 99.9% good events, the corresponding error budget is 0.1% of eligible events in the measurement window.

With 1,000,000 eligible requests:

\[
1,000,000 \times 0.1\% = 1,000
\]

Up to 1,000 non-good requests can occur in that window while still meeting the objective, provided all classification rules and scope are properly defined.

For tasks or journeys, the calculation is analogous, except the denominator is eligible tasks or journeys—not the requests inside them. Never use request count as the denominator for a journey-level SLO.

### Measurement Windows and Cohorts

Two common approaches:

- **Rolling window:** evaluates events over a sliding interval, such as the trailing 30 days.
- **Calendar window:** evaluates by month or defined calendar period.

For high-frequency requests, a rolling window usually reflects recent changes faster. For tasks and journeys with long completion durations, cohorts based on start time avoid misjudging events that have not yet had time to finish.

For example, a journey started 30 seconds ago with a 2-minute deadline cannot yet be marked failed simply because it is unfinished. You can separately track:

- Success rate of matured cohorts.
- Count of open journeys.
- Age percentiles of open journeys.
- Count of journeys past deadline without a final outcome.

Error budgets help decide acceptable risk for releases and changes. When error budget burn rate accelerates, the team should investigate causes, prioritize bug fixes, or limit risky changes. An SLO is a service target; an individual test run only provides evidence within its executed scope and duration.

## 8. Designing Telemetry for Accurate Measurement

Measurement is trustworthy only when events are emitted completely, tagged with proper context, and never double-counted.

### Recommended Data Fields

Depending on the level, events may need:

| Field | Request | Task | Journey |
|---|---|---|---|
| Logical identifier | `request ID` | `task ID` | `journey ID` |
| Correlation identifier | `trace ID`, `parent span` | `trace ID`, `correlation ID` | `trace ID`, `session/correlation ID` |
| Activity type | route or operation | task type | journey type |
| Start time | request start | accepted/created | journey start |
| End time | response end | terminal state time | outcome time |
| Outcome | success/error/timeout | succeeded/failed/expired | completed/abandoned/unknown |
| Time limit | latency threshold | task deadline | journey deadline |
| Version | service version | worker version | journey definition/version |

Do not write sensitive data or personal identifiers into metric labels. Use random IDs or correlation keys free of personal information in logs/traces in accordance with your system’s data protection policies.

### How Metrics, Logs, and Traces Complement Each Other

- **Metrics** show aggregate trends: success rates, latency, backlog, retry counts, and timeout rates.
- **Logs** record specific events, state transitions, and failure reasons.
- **Traces** link steps across a distributed request or journey, helping pinpoint slow or failing segments.

Metrics should use labels with bounded cardinality. Avoid attaching `request_id`, `task_id`, `user_id`, or `journey_id` as metric labels because time-series counts can explode uncontrollably. Those IDs belong in logs and traces for investigating individual cases.

### Ensuring Terminal Events Are Recorded

A common measurement bug is emitting metrics only on success. If a worker crashes before recording a failure state, the task vanishes from the denominator and the success rate looks better than reality.

Emit events at durable state transition points, and reconcile accepted tasks against open and terminal tasks. Include mechanisms to detect stale records that stopped updating, lost queue messages, or status mismatches across systems.

In distributed systems, do not assume events are delivered exactly once. Duplicate, out-of-order, or late-arriving events can happen. Use event IDs and idempotent aggregation rules to prevent double counting. If a status can be corrected later, keep transition history and define how the final outcome is computed.

## 9. Verifying Measurements with Reliability Testing

An SLI is useful only if you can prove it accurately reflects behavior. Create test scenarios with expected outcomes to validate both the system and the telemetry pipeline.

### Request-Level Testing

- Send valid requests and verify they enter both the numerator and denominator.
- Induce timeouts, application errors, and dependency errors; verify each logical request is classified bad exactly once.
- Send invalid requests; verify inclusion or exclusion from the denominator per definition.
- Induce retries; verify logical requests and attempts are distinguished.
- Induce slow responses; verify histograms and latency compliance accurately reflect the threshold.

### Task-Level Testing

- Create tasks that succeed, fail, retry, and expire.
- Stop a worker after accepting a task; verify the task does not vanish from measurement.
- Increase enqueue rate above processing rate; verify backlog age and on-time completion rate reflect degradation.
- Replay the same message; verify aggregation does not double-count the task and business effects do not repeat.
- Recover the worker; verify waiting tasks get processed and recovery time is recorded.

### Journey-Level Testing

- Execute a fully successful journey.
- Fail a step that has a fallback; verify the journey still reaches its outcome if business rules allow.
- Fail a critical step; verify the journey is classified as failed or unknown per rules.
- Perform an intentional user cancellation; verify cancellations are distinguished from service errors.
- Drop the response after the transaction has persisted; verify unknown state is handled safely and retries do not create duplicate side effects.

### Load and Soak Testing

During load tests, measure success rate, latency, and throughput together. If you only check request response codes, the system might hit high response rates while missing background task deadlines.

During soak tests, monitor SLI changes across time windows. Check for dropped events, growing queue backlogs, workers stopping status updates, and metric drift across multiple cycles. During fault injection and failover, confirm in-flight requests/tasks/journeys finish or resume per rules without disappearing from the denominator.

### Checking Cross-Source Consistency

Select a test set of requests, tasks, and journeys with test identifiers. Reconcile:

- Events generated at the source.
- Events recorded by telemetry.
- Events classified as good, bad, open, or unknown.
- Events aggregated in dashboards.
- Actual business outcomes in data stores.

Discrepancies between sources must be explained. If dashboards record fewer tasks than the queue, or more successful journeys than confirmed orders, fix the measurement pipeline before using results to evaluate SLOs.

## 10. Comprehensive Example: Order Placement Journey

Suppose a team wants to measure the reliability of an ordering feature. They define three SLIs:

| Level | Good Event Definition | Illustrative SLI |
|---|---|---|
| Request | Valid order creation request accepted and responded with proper status within 1 second | Ratio of compliant requests |
| Task | Order processing task finishes in a valid business state within 2 minutes | Ratio of tasks completing on time |
| Journey | Buyer receives order confirmation and can look up the order within 3 minutes | Ratio of journeys completing on time |

In a matured evaluation window:

- There were 50,000 valid order-creation requests, of which 49,970 met the criteria.
- There were 48,000 eligible order-processing tasks, of which 47,760 completed on time.
- There were 45,000 eligible ordering journeys, of which 44,550 reached the outcome within 3 minutes.

Corresponding ratios:

\[
\text{Request success} = \frac{49,970}{50,000} = 99.94\%
\]

\[
\text{Task success} = \frac{47,760}{48,000} = 99.5\%
\]

\[
\text{Journey success} = \frac{44,550}{45,000} = 99\%
\]

Do not compare the three denominators as if they should be equal. One journey may spawn several requests; one request may create a task; some tasks may be recreated by business rules. The goal of the three SLIs is to show how the service performs at each layer.

If request success remains high while task success drops, inspect workers, queues, background dependencies, and retries. If task success is high while journey success is low, check confirmation steps, UI, notifications, or final outcome states. Traces and correlation IDs help link behavior across layers.

Figures in this example are hypothetical data illustrating the methodology. In real usage, the team must align scope, cohorts, eligibility criteria, and thresholds with business owners.

## 11. Common Mistakes

**Equating HTTP 2xx with business success.** A `202` response only means work was accepted. Measure final task or journey states when users need complete outcomes.

**Counting each retry as a new transaction.** This distorts denominators and obscures logical request experience. Separate logical operations from attempts while tracking retry cost independently.

**Marking running tasks as failed too early.** Include tasks in evaluation cohorts only after an appropriate deadline, while monitoring pending tasks and backlog age to catch stuck work.

**Measuring only the first or last step without defining the journey.** One successful operation does not prove the user’s goal was met. Define start points, final outcomes, and deadlines.

**Ignoring unknown states.** A lost response does not prove a transaction failed. Classify unknown outcomes, look up status, and retry safely.

**Excluding dependency failures from the denominator.** Users are still impacted even when the cause is an external service. If the dependency lies within the committed scope, its errors must appear in the SLI.

**Aggregating percentiles improperly.** The average of per-instance p95s is not the system-wide p95. Use histograms or properly aggregatable observation data.

**Using unique IDs as metric labels.** This causes rapid cardinality growth. Keep IDs in logs/traces and use metric labels with bounded value sets.

**Failing to reconcile telemetry with business data.** A clean dashboard does not prove measurement completeness. Periodically reconcile events, task states, and actual business records.

## 12. Checklist for Designing Request, Task, and Journey SLIs

- [ ] Measurement units are chosen based on the outcomes to protect.
- [ ] Start points, end points, and eligible event scope are defined.
- [ ] Conditions for success, failure, cancellation, and unknown state are clearly described.
- [ ] Denominators do not exclude errors that users actually experience.
- [ ] Logical requests are distinguished from attempts and retries.
- [ ] Tasks are measured from acceptance to terminal state; open tasks are handled via cohorts or deadlines.
- [ ] Journeys are measured from goal initiation to verifiable business outcome.
- [ ] Latency uses appropriate distributions and percentiles; percentiles are aggregated correctly.
- [ ] SLOs state unit, denominator, threshold, window, and exception rules.
- [ ] Metrics, logs, and traces correlate without causing unbounded metric cardinality.
- [ ] Tests verify good/bad events, retries, dependency errors, backlogs, and recovery behavior.
- [ ] Telemetry results are reconciled against actual business data.

When measured properly at the request, task, and journey levels, teams gain visibility into both technical response quality and the outcomes users truly receive. SLIs with clear denominators make SLOs meaningful, enable early degradation detection, and provide reliable evidence during reliability testing or incident reviews.
