# Choosing Controlled Fault Injection Points to Verify Each Hypothesis

Fault injection is the practice of actively inducing a failure condition at a defined location to observe how the system responds. Rather than waiting for random errors to occur, testers select a failure point, define the fault condition, predict the required behavior, and then induce the fault in a controllable environment. This approach helps verify concrete hypotheses about retries, timeouts, rollbacks, fallbacks, recovery, and data integrity.

A good experiment does more than make a component fail. It must answer the question: when a failure occurs at this exact point, with this timing and scope, does the system preserve its contracts and invariants? If you merely shut down a dependency and watch the application report an error, you have only proven the ability to generate an error—not the ability to handle it.

In **VALIDATION_TESTING_TEST_DESIGN**, the objective is converting requirements and business rules into test cases with inputs, expected results, and traceability. This article explains how to choose fault injection points to verify individual hypotheses, design controlled experiments, define oracles and stop criteria, and preserve evidence so results are reproducible.

## 1. Fault injection and testable hypotheses

Fault injection is the deliberate introduction of a fault or abnormal condition into a processing flow. Examples:

- Making a dependency return a timeout.
- Dropping a connection after a request has been sent.
- Making a database reject a commit.
- Stopping a worker after processing a message but before acknowledgement.
- Slowing a service down to verify deadlines.
- Returning a schema-violating payload from a simulated dependency.
- Exhausting quotas or resource limits in a test environment.

Each fault injection must attach to a testable hypothesis. The hypothesis should state conditions, expected effects, and evidence.

Expression template:

~~~text
Given [initial state and conditions],
when [fault is injected at a defined point],
then [expected system behavior must occur],
and [invariants / side effects] must be preserved,
within [defined time bound or scope].
~~~

Example:

> When the payment provider processes a transaction successfully but the response is lost before the application receives it, retrying with the same idempotency key must query or replay the previous result; the system must not create a second charge.

This hypothesis can be tested by observing provider references, order state, transaction count, and the retry response. It is more concrete than "the system must handle timeouts properly."

### 1.1. Hypotheses must be falsifiable

A useful hypothesis must have observable outcomes allowing a pass or fail conclusion. Avoid unmeasurable statements like:

- The system is stable when dependencies fail.
- The application recovers well.
- No serious issues occur.
- Retries work correctly.

Replace them with concrete conditions:

- Provider calls do not exceed one payment intent.
- Accepted jobs persist after worker restarts.
- Transaction rollbacks leave zero child records.
- Messages are republished after broker recovery within the defined deadline.
- Circuit breakers transition states at configured thresholds.
- Rejected requests produce zero side effects.

### 1.2. Distinguishing fault, error, and failure

| Concept | Meaning | Example |
|---|---|---|
| Fault | A condition or defect introduced into or existing in the system | Dropped connection, unwritable disk |
| Error | Incorrect or abnormal processing state caused by a fault | Worker catches exception, transaction aborts |
| Failure | External behavior failing to meet requirements | Order created twice, data lost |
| Fault injection | Deliberate action creating a fault | Proxy cuts connection after forwarding request |
| Expected recovery | Behavior the system must exhibit after a fault | Safe retry, rollback, or clear state transition |

Not every fault must cause a failure. The goal of an experiment is often proving the fault is detected and handled before causing a business violation.

## 2. Starting from failure points and boundaries to verify

Before choosing how to induce a fault, identify the flow and locations to observe. A request may cross an API gateway, application service, database, broker, and provider. Each boundary can have a different acceptance state.

For each step, document:

- Responsible component.
- Inputs and outputs.
- Data read or written.
- Side effects that may have occurred.
- Commit or acknowledgement points.
- Existing timeouts and retries.
- How final outcome is determined.
- Invariants requiring preservation.

For instance, when calling a payment provider, there are at least three distinct points in time:

1. Request has not yet left the application.
2. Provider received and may have processed it, but the application has not received the response.
3. Application received the response and updated internal state.

Dropping the connection at these three points creates three distinct hypotheses. Without specifying the injection location, test results cannot distinguish "provider did not process" from "provider processed but response was lost".

### 2.1. Choosing injection points by the question to answer

| Question | Appropriate injection point |
|---|---|
| Does the app handle an unavailable dependency before sending a request? | Before connection establishment |
| Does the app handle timeouts when it is unknown if the provider received the request? | After request is forwarded, before response returns |
| Do retries create duplicate side effects? | After dependency commit, before acknowledgement to caller |
| Does the transaction roll back completely? | After a write operation, before commit |
| Does the outbox retain events when the broker fails? | After database commit, at publish step |
| Does the worker recover when the process stops midway? | After receiving job/message, at a defined checkpoint |
| Does the circuit breaker open when errors exceed threshold? | At dependency boundary with a controlled failure sequence |

Select the location closest to your hypothesis. Do not inject faults at multiple boundaries simultaneously without reason, because when results fail it becomes hard to isolate the cause.

## 3. Changing one fault variable at a time

An easily analyzed experiment typically changes one primary condition while holding others steady. If you simultaneously slow down the database, disconnect the broker, and stop a worker, outcomes may reflect interactions among three faults rather than the original hypothesis.

Variables to control:

- **Fault type:** timeout, connection reset, HTTP 503, malformed response, disk failure...
- **Location:** before request, after request, before commit, after commit, before acknowledgement...
- **Timing:** right at start, mid-operation, after side effects, or during retry.
- **Duration:** once, for a window, or continuously.
- **Intensity:** latency, failure rate, number of affected requests or workers.
- **Scope:** one request, one job, one instance, one partition, or entire test environment.
- **Recovery method:** automatic retry, opening circuit, restart, rollback, or manual action.

Record these values in the test case. "Slow down dependency" is too vague; specify how slow, on which endpoint, for what percentage of requests, and for how long.

### 3.1. Controlled experiments

Have at least two runs:

- **Baseline:** no fault injected; confirm the flow succeeds and the environment works normally.
- **Injection run:** keep identical data and configuration, adding only the selected fault.

If needed, add a **recovery run** to verify the system resumes normal operation after removing the fault. Compare responses, final states, side effects, and recovery duration across runs.

## 4. Choosing fault types matching the hypothesis

No single fault injection technique fits every failure point. Select fault types based on the cause to test and the realism required.

### 4.1. Application-layer faults

You can use test hooks, dependency injection, or fake implementations to:

- Throw an exception at a specific call.
- Return null or invalid data.
- Deliberately fail a processing step.
- Return rare business statuses.
- Halt processing before or after a checkpoint.

Advantages are high reproducibility and detailed testing of recovery logic. Limitations are not proving the real network stack, database engine, or broker behaves properly.

### 4.2. HTTP and network-layer faults

You can use stub servers, proxies, or network fault tools in test environments to produce:

- Connection refused.
- Connection reset.
- DNS resolution failure.
- TLS handshake failure.
- Latency or jitter.
- Request timeout.
- Response timeout.
- Truncated response.
- HTTP 429, 500, 502, 503, or 504.
- Schema-violating payload or missing headers.

Distinguish errors before the request is sent from errors after the provider received the request. For operations with side effects, this position determines whether retries are safe.

### 4.3. Database faults

Cases to verify:

- Query timeout.
- Connection pool exhaustion.
- Unique/check/foreign key constraint violations.
- Deadlocks.
- Serialization failures.
- Transaction rollbacks.
- Connection loss around commit time.
- Slow or unavailable read replicas.
- Incompatible schema migrations.

To prove transaction or lock semantics, use a database type and configuration matching deployment. Mock repositories only test simulated-outcome handling logic.

### 4.4. Message broker faults

You can test:

- Unacknowledged publishes.
- Consumer stops after processing but before ack.
- Message redeliveries.
- Delayed or out-of-order messages.
- Unparseable poison messages.
- Unavailable retry queues or dead-letter queues.
- Broker restarts or connection drops.

Expected results must state whether messages are retained, retried, dead-lettered, or rejected, and whether consumers avoid duplicate side effects.

### 4.5. File and object storage faults

Examples:

- Mid-transfer upload interruption.
- Object write succeeds, metadata save fails.
- Metadata commits, object does not exist.
- Object rejected due to permissions.
- Checksum mismatch.
- Storage returns quota exceeded.
- Temporary files not cleaned up after error.

Check objects, metadata, permissions, and task states—not merely that the API returned an error.

### 4.6. Process and resource faults

In isolated test environments, you can simulate:

- Worker stopped at a checkpoint.
- Process restart while a job is running.
- Thread pool or connection pool exhaustion.
- Queue backlog exceeding threshold.
- Nearly full disk or write failure.
- CPU/memory pressure within set limits.
- Expired leases or visibility timeouts.

These experiments require bounded scope and clear recovery paths. Avoid actions that cause uncontrolled impact on shared machines or environments.

## 5. Choosing fault timing

Timing often matters more than the fault type itself. The same connection reset before commit vs. after commit may demand completely different expected results.

| Time point | Example | Question to verify |
|---|---|---|
| Before receiving request | Gateway drops request | Did the system create resources or side effects? |
| After validation | Dependency fails before processing | Is request saved pending or rejected? |
| After reading data | State modified by another actor | Are version checks or concurrency controls present? |
| After write, before commit | Transaction aborts | Does everything roll back? |
| After commit, before response | Client unsure if operation succeeded | Do retries create duplicates? |
| After publish, before ack | Producer unsure if broker received | Are events duplicated and are consumers idempotent? |
| After message processing, before ack | Consumer crashes | Does redelivery repeat side effects? |
| During retry wait | Worker restarts or deadline hits | Are attempt counts and retry schedule accurate? |
| Upon recovery | Remove fault and restore dependency | Does backlog drain and state converge? |

### 5.1. Faults before and after commit

This is a critical distinction in many systems:

- **Before commit:** if the transaction has not committed, data inside the transaction must usually roll back per guarantees.
- **After commit:** data is durable; a lost response does not mean the operation failed.
- **After commit, before side effect:** an outbox or recovery mechanism is needed so side effects are not lost.
- **After side effect, before recording:** idempotency or reconciliation is needed to avoid re-executing.

Tests must know the exact commit point and have a way to observe it. Otherwise, false conclusions about rollbacks or retries may be drawn.

## 6. Defining intensity and duration

A fault may be injected once or sustained. Intensity affects which behaviors get tested.

Latency examples:
- 100 ms: may remain within SLA.
- 1 second: near timeout threshold.
- Exceeding timeout: forces client or server timeout handling.
- Variable latency: tests deadlines and retries under jitter.

Error rate examples:
- One failing request in a small batch.
- Fixed percentage of failing requests.
- All requests to a dependency failing.
- Fault scoped to a single tenant or single job.

Start with a small scope and level sufficient to test the hypothesis. Increase intensity only when testing thresholds or behavior under load. Record actual intensity, duration, and scope rather than just naming the tool.

## 7. Defining oracles before injecting faults

An oracle is the criterion deciding whether the system reacted correctly or incorrectly. Write the oracle before running injection to avoid interpreting results subjectively after seeing logs.

An oracle should verify multiple layers:

1. **Response:** status, error code, body, and headers.
2. **State:** state of resources, jobs, transactions, or records.
3. **Integrity:** invariants, uniqueness, atomicity, and versions.
4. **Side effects:** payments, messages, emails, files, or external operations.
5. **Recovery:** retries, fallbacks, compensations, or terminal states.
6. **Observability:** logs, metrics, traces, and correlation IDs.
7. **Time bounds:** detection, recovery, and convergence durations.

Example hypothesis "broker fails after database commit" oracle:
- Order committed exactly once.
- Outbox event remains pending.
- Downstream is not reported processed without acknowledgement.
- When broker recovers, event is republished.
- Consumer processes idempotently.
- Eventual state converges within the defined deadline.

### 7.1. The oracle is more than "an exception occurred"

A test may observe an exception yet still must check:
- Was the exception mapped to the right response?
- Did the transaction roll back?
- Were resources left locked or held halfway?
- Were retries scheduled accurately?
- Were side effects duplicated?
- Are logs sufficient to pinpoint the failure point?

If the application throws an exception yet leaves corrupted data, the test must fail.

## 8. Designing controlled and reproducible experiments

An experiment should include these components:

| Component | Content |
|---|---|
| Hypothesis | Behavior to support or falsify |
| Target | Component, endpoint, job, or dependency |
| Injection point | Exact boundary and step placing fault |
| Fault type | Error type |
| Trigger | Activation condition |
| Timing | Point in the flow |
| Duration / intensity | Length and magnitude |
| Scope | Request, job, instance, partition, or environment |
| Preconditions | Initial data and state |
| Control run | Baseline result without fault |
| Oracle | Expected response, state, invariants, and side effects |
| Recovery | How to remove fault and verify recovery |
| Evidence | Logs, traces, metrics, state snapshots, and IDs |
| Cleanup | Returning environment to clean state |

### 8.1. Keeping other variables steady

To isolate which fault caused the outcome:
- Use identical baseline fixtures and data.
- Keep the same application, dependency, and configuration versions.
- Do not change unrelated parameters simultaneously.
- Use a fixed clock if time affects results.
- Control concurrency with barriers or hooks if needed.
- Record any unexpected variations.

If tests must examine interactions between two faults, design a separate experiment with a hypothesis explicitly stating that combination. Do not bundle them into a single ad-hoc check without purpose.

### 8.2. Repeating and confirming stability

Re-run the same experiment to verify results are reproducible. If outcomes vary:
- Inspect race conditions and execution ordering.
- Inspect leftover data or environment state.
- Inspect retry/backoff and clocks.
- Verify the fault injector acted at the exact intended moment.
- Verify the test oracle does not depend on unstable details.

One passing run does not prove a rare failure is fully controlled. Record run counts and repetition conditions.

## 9. Example 1: Verifying timeout after provider processed

**Hypothesis:** if the provider processed payment but the response is lost, retrying with the same idempotency key must not charge a second time.

**Initial state:**
- Order is `PENDING`.
- No internal payment reference yet.
- Provider sandbox ready.
- Idempotency key unused.

**Injection point:** after the provider received and processed the request, before response returns to application.

**Steps:**
1. Send payment request with key `K-500`.
2. Let provider process successfully.
3. Proxy drops response or closes connection to application.
4. Verify application does not yet have a confirmed outcome.
5. Client retries with the same key and payload.
6. Application queries or replays provider outcome.
7. Read order and payment record states.

**Oracle:**
- Only one provider transaction exists.
- Only one business payment reference exists.
- Order transitions to match provider result.
- Two `PaymentSucceeded` events are not emitted.
- Retry returns outcome per idempotency contract.
- Logs correlate initial request and retry.

| Test ID | Controlled variable | Expected result |
|---|---|---|
| PAY-FI-01 | Response lost after provider commit | No second transaction created |
| PAY-FI-02 | Connection error before provider receives request | Retry allowed per policy, no prior payment |
| PAY-FI-03 | Provider responds normally | Baseline creates exactly one transaction |

These three cases separate timeouts before provider execution from timeouts after provider commit.

## 10. Example 2: Verifying rollback when database commit fails

**Hypothesis:** if a write step within a transaction fails before commit, all changes belonging to the transaction must roll back.

**Initial state:**
- Order is `DRAFT`.
- No order details yet.
- No confirmed reservation yet.
- Test database has matching schema and constraints.

**Injection point:** after writing order header and details, before transaction commit.

**Steps:**
1. Send valid order creation request.
2. Let service execute initial writes.
3. Trigger error on final write or force transaction abort.
4. Wait for request completion.
5. Read back order, details, and reservation from database.
6. Inspect logs and error response.

**Oracle:**
- No partial order if contract requires atomicity.
- No orphaned details.
- No confirmed reservation if transaction did not commit.
- Response reflects persistence error per contract.
- Connections and transactions released.

If a side effect occurred outside the transaction—such as a provider holding funds—database rollback does not undo it automatically. Separate compensation or reconciliation tests are required then.

## 11. Example 3: Verifying outbox when broker is unavailable

**Hypothesis:** if database commit succeeds yet the broker rejects or misses the event, the outbox retains the event for the publisher to resend after broker recovery.

**Injection point:** after business and outbox record commit, at the publish step.

**Steps:**
1. Send order creation request.
2. Let database commit order and outbox record.
3. Make broker return errors or become unreachable.
4. Verify order committed and outbox remains pending.
5. Restore broker.
6. Run publisher via actual mechanism.
7. Verify event received and outbox marked per policy.
8. Re-run publisher to test duplicate handling.

**Oracle:**
- Order is not rolled back simply due to transient broker failure if design uses outbox.
- Event is not lost.
- Event creates no duplicate business side effects at consumer.
- Outbox drains within deadline.
- Logs/metrics exist for retries and backlog.

## 12. Example 4: Verifying worker restart mid-job

**Hypothesis:** an accepted and durably stored job can resume or recover after a worker stops at a checkpoint.

**Injection point:** after worker claims job and persists progress, before marking completion state.

**Steps:**
1. Create a multi-step or batch job.
2. Wait for worker to reach a defined checkpoint.
3. Stop worker in test environment.
4. Restart worker or scheduler.
5. Observe job resuming, retrying, or completing per policy.
6. Verify side-effect execution counts and output data.

**Oracle:**
- Job is not lost.
- Status does not hang indefinitely in `RUNNING`.
- Committed steps do not repeat unintended effects.
- Uncommitted steps re-execute safely.
- Job reaches terminal state within deadline.
- Attempt count and transition history are accurate.

## 13. Matrix for choosing injection points by hypothesis

| Hypothesis | Injection point | Fault | Core oracle |
|---|---|---|---|
| Rejected request creates no side effects | Before validation or authorization | Bad input / policy unavailable | Zero unauthorized data or side effects |
| Retry creates no duplicate transactions | After provider commit, before response | Response loss | Single transaction and business outcome |
| Transaction preserves atomicity | After partial write, before commit | Constraint/commit failure | No partially written state |
| Outbox loses no events | After DB commit, before publish | Broker unavailable | Event stays pending and gets republished |
| Consumer handles duplicates safely | After processing, before ack | Consumer crash | Single business side effect |
| Job recovers after restart | At checkpoint mid-job | Process termination | Job resumes or ends per policy |
| Circuit breaker protects dependency | When errors exceed threshold | Sequence of 5xx/timeouts | Breaker opens, requests blocked/fallback |
| Retries stop at exact limit | Inside retry loop | Continuous transient errors | Attempt count and deadline within policy |
| Cache does not serve expired stale data | After authoritative source update | Cache invalidation failure | Behavior conforms to consistency contract |
| Storage leaves no orphaned objects | Between upload and metadata commit | Storage/DB failure | Cleanup or recoverable pending state |

## 14. Deterministic fault tests vs. chaos experiments

The two approaches are related yet serve different objectives.

**Deterministic fault tests** inject a fault at a known location, time, and scope. They fit verifying a specific hypothesis, such as pre-commit rollback or post-response-loss retry. Results must be reproducible and easily tied to a test ID.

**Chaos experiments** introduce disturbances into an operating or representative environment to observe system behavior under complex conditions—typically with multiple requests and components. Goals include verifying system-level fault tolerance, detection, and recovery.

| Criterion | Deterministic fault test | Chaos experiment |
|---|---|---|
| Scope | One test or specific flow | A service, cluster, or system |
| Fault location | Pinpointed exactly | Bounded by selector, broader impact |
| Timing | Synchronized via hooks/barriers | Scheduled or experimental conditions |
| Reproducibility | High in controlled environments | May vary with load and state |
| Oracle | Detailed expected results | SLOs, invariants, blast radius, and recovery |
| Goal | Verify one mechanism or hypothesis | Test overall resilience |

You do not need a chaos experiment to prove a simple retry branch if a deterministic fault test suffices. Conversely, unit tests with mocks do not prove a distributed system meets SLOs when a node or zone drops connectivity.

## 15. Safety boundaries and abort conditions

Fault injection can generate corrupt data, dropped connections, or side effects. Thus, experiments need scope, limits, and stop criteria before execution.

### 15.1. Safety preflight

- Use authorized test, staging, or sandbox environments.
- Clearly define targets and affected resources.
- Use synthetic data and least-privilege credentials.
- Confirm ability to reset or restore state.
- Set maximum duration and intensity.
- Record baseline and environment state pre-experiment.
- Assign responsibility for stopping the experiment on unintended impact.
- Ensure fault injectors have a kill switch or auto-expiration.

### 15.2. Abort conditions

Halt the experiment if any predefined trigger fires, such as:

- Impact spreads beyond test targets or test tenant.
- Error rate breaches safe thresholds.
- Critical data outside test fixtures is altered.
- Side effects risk touching real accounts or real transactions.
- System fails to recover after deadline.
- Fault injector cannot be disabled.
- Observations show blast radius exceeding allowed limits.

Never keep cranking up intensity merely to force a clear result once safety conditions have been breached.

### 15.3. Cleanup and restoration

Post-experiment:
- Disable or remove fault injectors.
- Restore dependencies and configurations.
- Clean temporary data, queues, files, and resources.
- Inspect dangling jobs or transactions.
- Verify metrics and error rates return to baseline.
- Archive artifacts and logs before resetting the environment.
- Record any failed cleanup actions.

## 16. Evaluating outcomes and avoiding false conclusions

An experiment can yield inconclusive results if the fault missed its target, the oracle was too weak, or the baseline was already broken.

Distinguish these outcomes:

- **Hypothesis supported:** observed results match expected behavior under tested conditions.
- **Hypothesis falsified:** observations violate expected behavior or invariants.
- **Inconclusive:** fault did not trigger properly, evidence is missing, or environment was unstable.
- **Invalid experiment:** baseline invalid, wrong scope, or control variables changed unexpectedly.

Do not treat "no errors observed" as proof the system is safe if the fault never actually activated. Check injector logs, traces, or boundary signals.

### 16.1. Catching failed fault injection

For instance, a test intends to take down the broker, yet the publisher routes through a different broker endpoint. The test passes without proving outbox recovery; the fault was never properly created.

Require evidence:
- Injector applied to the exact target.
- Request or message reached the target boundary.
- Fault occurred within the defined time window.
- System observed the fault or experienced its impact.
- Oracle checked final state.

### 16.2. Do not mistake retry for recovery

A request may retry and succeed while still producing duplicate side effects. Recovery must be evaluated via invariants, not merely receiving an eventual 200 response.

Similarly, a worker may restart cleanly while losing jobs or unsafely re-running from step one. Inspect post-recovery states and side effects.

## 17. Fault injection test case template

The following template makes each experiment reviewable and reproducible:

| Field | Content |
|---|---|
| Test ID | Test identifier |
| Requirement / invariant | Requirement or condition to preserve |
| Hypothesis | Testable prediction |
| Target | Component, endpoint, job, or dependency |
| Injection point | Exact boundary and step |
| Fault type | Timeout, reset, 503, commit failure... |
| Trigger / timing | Condition and timing |
| Duration / intensity | Duration, latency, rate, or count |
| Scope | Request, job, tenant, instance, or environment |
| Preconditions | Initial data and state |
| Baseline | Outcome without fault |
| Execution steps | Sequence of actions |
| Oracle | Response, state, invariants, side effects, and deadline |
| Recovery | How to remove fault and verify recovery |
| Evidence | Traces, logs, metrics, state snapshots, and injector records |
| Abort condition | Safe stopping conditions |
| Cleanup | Data and configuration reset |
| Result | Supported, falsified, inconclusive, or invalid |

### 17.1. Complete test case example

| Field | Illustrative value |
|---|---|
| Test ID | OUTBOX-FI-01 |
| Requirement | Events recorded in outbox are not lost when broker is temporarily unavailable |
| Hypothesis | After DB commit, if broker fails, event remains pending and is republished upon broker recovery |
| Target | Order service and outbox publisher |
| Injection point | Publish call after transaction committed |
| Fault type | Broker connection unavailable |
| Trigger / timing | Immediately after committing order and outbox record |
| Duration / intensity | 10 seconds, test broker only |
| Scope | One test tenant and one order fixture |
| Preconditions | Broker healthy, outbox empty, valid order fixture |
| Baseline | Order commits and event publishes normally |
| Execution steps | Create order; enable fault; verify outbox pending; remove fault; await publisher |
| Oracle | Single order; zero lost events; consumer creates zero duplicate side effects |
| Recovery | Publisher resumes after broker recovers |
| Evidence | Order ID, outbox ID, event ID, trace ID, and publish attempts |
| Abort condition | Fault affects brokers outside test namespace |
| Cleanup | Remove test order, outbox fixture, and test messages |
| Result | Record supported/falsified/inconclusive after run |

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Injecting faults without a hypothesis | Unclear what outcome to prove | Write hypothesis and oracle upfront |
| Injecting multiple faults simultaneously | Hard to attribute root cause | Vary one primary variable per experiment |
| Not distinguishing before/after commit | Wrong conclusions about retry or rollback | Clearly note commit and acknowledgement points |
| Checking only exceptions | Misses corrupted data and side effects | Verify response, state, and invariants |
| Using mocks to conclude about real dependencies | Insufficient proof of engine/protocol semantics | Add appropriate integration tests |
| Not verifying fault activated | Test may pass without injector acting | Save injector logs and observe boundary |
| Using fixed sleeps | Unstable outcomes | Use barriers, hooks, or condition polling |
| Missing baseline | Unknown whether bug pre-existed injection | Run control run first |
| Missing abort conditions | Blast radius can escape control | Define blast radius and stop criteria |
| Not checking recovery | Only know system failed, not whether it healed | Run recovery phase |
| Treating retry as pass | Can mask duplicate side effects | Verify invariants and external references |
| Not saving config and timing | Impossible to reproduce | Record fault profile and traces |

## 19. Process for choosing injection points to test hypotheses

1. **Lock flow and failure points:** identify involved steps, boundaries, data, and side effects.
2. **Write hypothesis:** specify conditions, expected behavior, invariants, and deadlines.
3. **Choose injection point:** specify fault before/after read, write, commit, publish, or acknowledgement.
4. **Choose fault type:** pick fault closely modeling the target scenario.
5. **Set profile:** timing, duration, intensity, scope, and trigger.
6. **Establish baseline:** run the same flow without faults.
7. **Prepare oracle:** response, final state, side effects, observability, and recovery.
8. **Set safety limits:** preflight, blast radius, abort conditions, and cleanup.
9. **Execute injection:** confirm fault activated at the right boundary.
10. **Observe and evaluate:** conclude supported, falsified, inconclusive, or invalid.
11. **Run recovery:** remove fault, verify system returns to healthy operation with no leftover partial data.
12. **Archive and trace:** save test ID, requirement, configuration, logs, traces, metrics, and outcome.

### 19.1. Pre-execution review checklist

- Is the hypothesis concrete and falsifiable?
- Are the failure point and boundary precisely defined?
- Is it known whether the operation may have committed at the dependency?
- Is only one primary variable varied in the experiment?
- Are timing, duration, intensity, and scope clearly valued?
- Does the baseline pass?
- Does the oracle inspect response, state, invariants, and side effects?
- Is there evidence the injector actually activated the fault?
- Are deadlines, abort conditions, and injector shutdown controls in place?
- Are environments and data isolated?
- Can recovery and cleanup execute?
- Are logs, traces, metrics, and IDs sufficient for reproduction?

## 20. Conclusion

Choosing controlled fault injection points turns a resilience hypothesis into an evidence-backed experiment. Pinpoint the failure point, whether timing is before or after commit, fault type, intensity, duration, and scope. Hold other variables steady, run a baseline, write the oracle upfront, and verify the fault actually activated.

An experiment has value only when verifying both immediate reactions and final states, invariants, side effects, and recovery capability. Deterministic fault tests fit verifying individual mechanisms; chaos experiments evaluate broader resilience under safety bounds. When hypotheses, injection profiles, oracles, stop criteria, and evidence are clearly documented, results are reproducible, reviewable, and traceable to business requirements.
