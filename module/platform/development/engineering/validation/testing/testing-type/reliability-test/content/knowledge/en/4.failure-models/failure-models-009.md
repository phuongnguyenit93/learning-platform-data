# Modeling Single Incidents Before Combining Multiple Incidents

Reliability testing must describe how a system reacts when a single component or dependency fails. Before simulating multiple simultaneous faults, the team must understand each individual fault: which condition creates it, which component takes the hit, which signals show the system detected it, what degraded behavior is expected, and which state must remain preserved after recovery.

Incident modeling is the step that turns a broad idea like "the database might fail" into a verifiable scenario. A good model defines input faults, impact scope, relevant protection mechanisms, observed outcomes, and exit conditions. Once each individual fault is understood with evidence, the team has a solid foundation for combining them to uncover complex interactions across mechanisms.

In the reliability testing module, this approach supports building scenarios to measure dependency failures, overload, data consistency, failover, and recovery against RTO/RPO. This lesson focuses on modeling and verifying each incident type first, then using understood models to design controlled combined experiments.

## 1. Faults, errors, and observable impact

In practice, distinguish three concepts:

- **Fault (latent defect or root cause):** an abnormal condition inside the system or environment, such as a reset connection, a replica stopping updates, or exhausted disk space.
- **Error (erroneous state):** an internal state no longer matching design, e.g., a transaction in an indeterminate state, inconsistent data between two replicas, or a retry counter exceeding limits.
- **Failure (externally visible breakdown):** the system fails to deliver committed behavior, such as request timeouts, lost transactions, or users receiving wrong states.

A fault does not always lead to a failure. Timeouts, bounded retries, circuit breakers, replicas, or durable queues can stop errors from reaching users. Conversely, a small fault in a mandatory dependency can break an entire business flow if the system fails to isolate impact.

Modeling should follow the cause-and-effect chain:

~~~mermaid
flowchart LR
    F[Fault created] --> E[Internal error state]
    E --> D{Detection and protection mechanisms}
    D -->|Effective| C[Controlled degradation]
    D -->|Ineffective| X[Failure at user boundary]
    C --> R[Recovery]
    X --> R
    R --> V[Verify functionality and data]
~~~

For example: an unresponsive inventory service is a dependency fault. Checkout can detect the timeout and reject the transaction clearly; then the fault does not create an erroneous order. If checkout proceeds to confirm the order using stale inventory data without an allowed rule, the fault has produced a business-correctness failure.

Do not describe faults solely by technology names like "Kafka down" or "database dead." Describe what the calling component actually observes: connection refused, slow response, lost commit confirmation, stale replica, consumer making no progress, or missing data.

## 2. Starting from business flows and dependency diagrams

A fault makes sense only in the context of the function it can affect. Before choosing faults, map the business flow from start to final outcome, marking mandatory, optional, synchronous, and asynchronous components as well as data boundaries.

For example, an ordering flow may include:

~~~mermaid
flowchart LR
    U[User] --> G[API Gateway]
    G --> C[Checkout]
    C --> I[Inventory service]
    C --> P[Payment gateway]
    C --> DB[(Order database)]
    DB --> O[Transactional outbox]
    O --> Q[Message broker]
    Q --> N[Notification service]
~~~

With this diagram, the team can ask concrete questions:

1. If the inventory service is slow, how long at most does checkout wait?
2. If the payment gateway processed the request yet the response was lost, how is the outcome determined?
3. If the database switches primary, how are in-flight write requests handled?
4. If the broker stops consuming, where are committed events stored?
5. If the notification service goes down, can the core order still complete?

Classify dependencies by role:

| Dependency type | Meaning | Modeling questions |
|---|---|---|
| Mandatory, synchronous | Its result is required before the current flow can proceed | Does a timeout or error fail the business operation? |
| Redundant/failover-capable | Has standby replicas, zones, or alternative providers | What are switchover conditions and is data fresh enough? |
| Asynchronous | Work runs after the primary transaction commits | Are events durable and safely reprocessable? |
| Optional | Can be skipped or functionally degraded | What minimal behavior still meets business needs? |
| Shared | Multiple services depend on the same resource | How wide a blast radius can a fault create? |

Dependency diagrams also help determine blast radius—the scope of users, services, tenants, or data that could be impacted. A fault in a single worker may slow only one task type; a fault in DNS, identity provider, or shared network can impact many flows simultaneously.

## 3. Dimensions needed in a failure model

An incident model can be described along the following dimensions:

| Dimension | Question | Examples |
|---|---|---|
| Component | Where does the fault occur? | API, database, broker, node, zone, or provider |
| Failure mode | How does the component manifest? | Slow, connection refused, wrong data, stopped, lost write authority |
| Scope | How many requests or entities are affected? | One instance, one shard, one zone, one tenant |
| Duration | How long does the fault last? | Brief outage, prolonged disruption, periodic recurrence |
| Frequency | Does the fault occur once or repeat? | Single timeout, random timeouts, failures on every retry |
| Detectability | By what signals does the system recognize it? | Health checks, timeouts, heartbeats, lag, or checksums |
| Protection mechanisms | How does the system react? | Retries, circuit breakers, bulkheads, failover, backpressure |
| Business behavior | What do users and data observe? | Clear rejection, pending processing, indeterminate state |
| Recovery | What conditions permit returning to normal? | Healthy dependency, synced replicas, drained queues |

Each dimension needs specific values in scenarios. "Flaky network" is too vague; "inject 800 ms added latency on connections from checkout to inventory service for 3 minutes" can be measured and reproduced. Thresholds, durations, and scopes must fit the test environment and business targets rather than taking illustrative examples as defaults.

## 4. Classifying single-incident types

### 4.1. Connection and network failures

Manifestations may include connection refused, resets, packet loss, DNS resolution failure, unreachable routes, or mid-stream closed connections.

When modeling, specify connection direction, traffic type, source/target scope, duration, and how the fault is applied. A network fault affecting only write paths can behave differently from one affecting both reads and writes.

Behaviors to observe:

- Does the client receive a clear error or wait until timeout expires?
- Are connections re-established within defined bounds?
- Do retries amplify load onto the failing system?
- Might a mid-flight interrupted request already have been processed by the server?
- After the network recovers, do connection pools and queues stabilize?

### 4.2. Slow-response failures

Slow dependencies can be riskier than clear refusals because requests and threads continue being held. When modeling, distinguish fixed vs. random latency, latency on a subset vs. all requests, and latency occurring before vs. after the dependency executes side effects.

Signals to collect include latency percentiles, waiting request counts, timeouts, retries, thread pools, connection pools, and business completion times. A good test identifies the point where dependency latency starts degrading end-to-end SLIs.

### 4.3. Return-value or protocol failures

Examples include HTTP 5xx, protocol errors, responses missing fields, invalid schemas, or status codes mismatching contracts. Verify whether the client distinguishes retryable errors from errors that should not be retried.

If an invalid response is treated as success by the client, wrong data can propagate downstream. Failure models must state how responses are validated, logged, and fallen back.

### 4.4. Process or node failures

A worker, container, VM, or node can stop abruptly, get killed, lose heartbeats, or stop accepting load. The model must state whether orchestration detects the fault, how running requests are handled, and whether unfinished work is safely reassigned.

For asynchronous workers, check leases, visibility timeouts, acknowledgement mechanisms, and deduplication. If a worker stops after creating a side effect but before ACKing, the message may be redelivered. Consumers must prevent duplicate business effects.

### 4.5. Storage and database failures

Single faults can include lost database connections, replica lag, write errors, exhausted connection pools, read-only mode, disk errors, or primary failover.

Distinguish:

- Transaction not yet started.
- Transaction started but not committed.
- Commit succeeded yet commit response was lost.
- Commit not durable or replica has not yet received data.
- Read returned stale data relative to the committed consistency model.

Each state requires different handling. Specifically, a timeout during commit is insufficient to conclude the transaction failed. Query by transaction ID or idempotency key and reconcile state before retrying side-effecting operations.

### 4.6. Queue and event-processing failures

Brokers or consumers may fail to accept messages, fail to deliver messages, lag, deliver duplicates, or reorder messages. Modeling a broker fault must inspect producer, broker, and consumer:

- Did the producer persist the event durably?
- At what point is the event acknowledged?
- Is there a risk of losing events between business commit and publish?
- Is the consumer idempotent when receiving the same event ID again?
- Does the queue have bounds and backpressure?
- Post-recovery, is processing throughput high enough to drain the backlog within acceptable time?

### 4.7. Resource overload

Overload faults can target CPU, memory, thread pools, connection pools, I/O, disk space, or quotas. Do not just increase request rate; specify the exact resource under test and saturation signals.

Expected outcomes may include fail-fast rejection, rate limiting, load shedding, or backpressure. Verify that one work group cannot exhaust resources for others and that after load drops, the system recovers without leaving uncontrolled backlogs.

### 4.8. Configuration and identity failures

A misconfiguration, expired certificate, invalid secret, expired token, or revoked permission can prevent components from communicating. Modeling must determine how the failure is detected, how credentials are rotated or refreshed, and the impact of configuration caches.

Do not place real secrets in test data or logs. Use revocable test identities and credentials, and verify access errors are reported clearly.

## 5. Writing a hypothesis for a single fault

A test hypothesis should state conditions, expected response, and success criteria. A useful structure is:

> When a **specific fault** occurs in a **defined component and scope**, the system must **detect and respond according to designed mechanisms**, preserve **business invariants**, and return to a steady state within **measurable bounds**.

Example:

"When the inventory service fails to respond for 5 seconds on test checkout requests, Checkout must abort the transaction within configured timeouts, avoid creating orders confirming unchecked inventory, log correlation IDs, and restore success rates once the dependency resumes operating."

This hypothesis is testable because it specifies:

- Fault: inventory dependency unresponsive.
- Scope: test checkout requests.
- Response: timeout and abort transaction.
- Invariant: do not confirm unchecked inventory.
- Evidence: order states, logs, and correlation IDs.
- Recovery: success rate returns after dependency recovers.

A weak hypothesis like "the system remains stable when the database fails" fails to define what stability means, which database fault occurs, where impact hits, or what to measure.

## 6. Designing an isolated single-fault test

Before execution, confirm these conditions:

1. **Environment:** exact test environment, build, configuration, and data in use.
2. **Fault scope:** target a single component or dependency path precisely.
3. **Background load:** representative load small enough to observe impact cleanly.
4. **Baseline:** measure SLIs and system state before creating the fault.
5. **Observability:** required metrics, logs, traces, and business data are available.
6. **Stop conditions:** stop thresholds exist if faults spill out of scope or threaten data.
7. **Recovery:** know how to remove the fault, verify state, and restore the system to normal.

Typical sequence:

~~~mermaid
flowchart TD
    A[Finalize hypothesis and scope] --> B[Verify baseline]
    B --> C[Confirm observability and stop conditions]
    C --> D[Inject one fault]
    D --> E[Measure response and impact]
    E --> F{Criteria met?}
    F -->|Yes| G[Remove fault]
    F -->|No| H[Record discrepancies and stop at threshold]
    H --> G
    G --> I[Verify recovery and data]
    I --> J[Archive evidence and conclude]
~~~

Executing one fault at a time establishes cause-and-effect relationships. If you cut the network, spike load, and stop the database simultaneously, the team cannot tell which mechanism caused failures or which protection failed.

## 7. Examples of modeling single faults

| Single fault | How to induce impact in test env | Expected behavior | Evidence |
|---|---|---|---|
| Slow inventory service | Add bounded latency on checkout → inventory path | Bounded timeout; no false inventory confirmation | Traces, latency, order states |
| Payment gateway refuses connections | Refuse test connections to payment endpoint | Error surfaced clearly; no fake paid state | Transaction IDs, logs, payment status |
| Broker pauses consumption | Pause test consumer | Committed events remain durable and processable later | Outbox, backlog, event age |
| Worker stopped | Stop one test worker mid-processing | Lease expires or work safely reassigned | Event ID, delivery counts, side effects |
| Lagging replica | Throttle sync or use lagged test replica | Read behavior obeys consistency contract | Replication lag, read outcomes, commit point |
| Connection pool exhausted | Cap pool size in test environment | Requests wait or reject per policy; no infinite hang | Pool saturation, timeouts, queue depth |
| Disk nearly full | Enforce storage cap on test volume | Alerts and safe write rejections before data corruption | Disk usage, write errors, integrity |
| Expired token | Use short-lived test token | Refresh or clear rejection; no stale permissions used | Auth logs, error codes, recovery time |

Fault injection methods must fit real tools and architecture. Do not run data-destructive actions or cause production outages without approvals and verified recovery plans. Within tests, use isolated environments or identifiable test traffic.

## 8. Evaluating the results of a single fault

Outcomes go beyond "test pass" or "test fail." Evaluate at least five layers:

### 8.1. Detection

Did the system recognize the fault? How long from fault start until metrics, alerts, or protection mechanisms reacted? Were any signals missing or misreported?

### 8.2. Impact isolation

Did the fault spill into unrelated components? Did bulkheads, circuit breakers, timeouts, rate limits, or redundancy contain the blast radius as expected? If one slow dependency exhausts the whole service's thread pool, isolation is insufficient.

### 8.3. User behavior

Which contractual outcome did users receive: success, clear rejection, pending processing, or indeterminate state? Do messages match real state? A clear error response can be acceptable in fault tests when safe continuation is impossible; a false success response is a serious failure.

### 8.4. Data integrity

Reconcile data before and after the experiment. Check missing/duplicate records, transitional states, unpublished events, indeterminate payments, and business invariants. Do not conclude pass merely because the API starts answering again.

### 8.5. Recovery

After removing the fault, measure time for functionality to hit target SLIs again, backlogs to drain, and data to converge. Distinguish process startup time from business readiness time. Record detection time, switchover time, recovery time, and manual intervention steps.

## 9. When can multiple faults be combined?

Combine multiple faults only after each individual fault has been described, tested, and understood. Minimum preconditions before combining:

- Each fault has clear hypotheses, scope, injection method, and removal method.
- Single-fault results are recorded, covering SLIs, data, and recovery times.
- The team knows which protection mechanisms respond to each fault.
- Stop conditions and recovery plans are verified.
- There is a concrete reason for the combination, such as two faults interacting via a shared resource.

Combining faults aims to test interactions, not to inflate fault counts to make tests look complicated. A combination adds value when testing a new hypothesis that single tests have not answered.

For example, after testing separately:

1. Inventory service slows down, yet checkout times out cleanly.
2. The system handles elevated load while staying within thread pool bounds.

The team can combine elevated load with inventory latency to check whether retries amplify load and exhaust pools. This combination has a clear hypothesis: "When the inventory dependency slows down while checkout is under high load, retry limits and bulkheads must prevent waiting requests from growing uncontrollably, keep other services operating, and drain backlogs within defined limits."

Do not jump straight to combining three or four faults without understanding interactions. When results fail, you must be able to attribute causes and strip down the combination to pinpoint the discrepancy driver.

## 10. Building an ordered combination matrix

Verified single faults can be represented in a matrix:

| ID | Fault | Tested individually | Key mechanisms verified |
|---|---|---:|---|
| F1 | Slow inventory dependency | Yes | Timeouts, retries, circuit breaker |
| F2 | Elevated checkout load | Yes | Rate limits, bulkheads, backpressure |
| F3 | Broker not consuming | Yes | Outbox, backlogs, idempotent consumer |
| F4 | Database failover | Yes | Primary switchover, data sync, RTO/RPO |

After verifying each fault, choose combinations based on dependency relationships:

| Combination | Interaction hypothesis | Questions to answer |
|---|---|---|
| F1 + F2 | Retries during slow dependency may amplify load | Do pools exhaust? Does the circuit breaker open in time? |
| F2 + F3 | High load grows backlog when broker stops consuming | Does backpressure throttle producers? Can backlog drain? |
| F1 + F4 | Slow dependency during primary switchover may prolong transactions | How are in-flight request states resolved? |
| F3 + F4 | Broker backlog exists during database failover | Does outbox stay durable? Do consumers handle duplicates safely? |

The matrix is not a mandate to run everything. Prioritize combinations with high business impact, plausible probability, or unverified interaction risks. Execute each combination separately while keeping baselines and comparable environment conditions.

## 11. Investigation workflow when combinations fail

If a multi-fault test fails, do not hastily conclude the entire system is unreliable. Analyze in this direction:

1. Compare combination outcomes against baseline and individual fault runs.
2. Identify the first signal deviating from expected behavior.
3. Use traces and correlation IDs to trace affected requests or transactions.
4. Inspect shared resources such as connection pools, thread pools, networks, queues, and databases.
5. Determine which fault triggered the initial error and which expanded scope or prolonged recovery.
6. Disable or dial back individual faults sequentially to test interaction hypotheses.
7. Re-run single faults if new behaviors or configuration changes are discovered.

For example, F1 + F2 degrades checkout. If traces show retries rising before thread pools saturate, retry policy may be the amplifier. If thread pools saturate before dependency timeouts appear, concurrency limits may be the main cause. Time-series data separates the two hypotheses.

A combination can uncover a brand-new interaction fault, such as retry queues growing infinitely only when the broker is slow while producers keep emitting load. Then isolate the new scenario, document reproduction steps, and test queue handling separately before expanding the matrix further.

## 12. Safety conditions and blast radius control

Fault modeling must accompany an impact control plan. Before injecting faults, define:

- Permitted environments and resources.
- Selected request, tenant, node, or zone scopes.
- Observers and communication channels during experiments.
- Stop thresholds, e.g., error rate exceeding limits, risk of data loss, or spillover to out-of-scope users.
- How to remove faults and verify configs returned to original states.
- How to recover and reconcile data if scenarios leave indeterminate states.

Several principles:

- Start with the smallest scope capable of proving the hypothesis.
- Use identifiable test traffic, tenants, and test data.
- Bound fault duration and intensity.
- Do not put real secrets or personal data in test logs.
- Do not expand scope when observability signals or stop mechanisms are unreliable.
- After every run, confirm no leftover fault-injection rules, proxies, resource caps, or temporary configs remain.

Stop conditions must be defined beforehand. If an experiment crosses thresholds, prioritize removing faults and restoring the service; detailed investigation can continue once the system is safe.

## 13. Recording evidence per failure model

A fault record needs enough information for others to understand and reproduce:

| Record section | Content to store |
|---|---|
| Fault ID and name | E.g., F1 - inventory service latency |
| Hypothesis | Which behavior needs verification |
| Dependency diagram | Impacted components and flows |
| Baseline conditions | Versions, configs, load, and initial data |
| Injection method | Tools, intensity, scope, and duration |
| Stop conditions | Thresholds and accountable owner |
| Timeline | Start, detection, reaction, fault end, recovery |
| Results | SLIs, errors, latency, resources, and business state |
| Reconciliation | Missing/duplicate records, invariants, and indeterminate states |
| Conclusion | Pass, fail, or insufficient evidence; next actions |

Archive scenario configs and versions alongside metric charts, traces, logs with correlation IDs, and reconciliation outputs. Do not save only dashboard screenshots, because screenshots hide exact queries, time ranges, filters, and SLI definition versions.

If an experiment verifies only part of a hypothesis, state the unmeasured part clearly. For instance, you may confirm checkout times out cleanly yet not confirm final payment data because the simulator lacks reconciliation state. In that case, do not conclude the whole scenario passed.

## 14. Complete example: payment service fault model

**Context:** Checkout calls the payment gateway synchronously. The payment gateway may process the transaction while the response back to the client is delayed or lost. The biggest risk is checkout resending the request and creating a duplicate charge.

**Single-fault model:**

- Component: connection from Checkout to the test payment gateway.
- Fault: response delayed beyond Checkout's timeout.
- Scope: only test transactions with an identifying marker.
- Duration: per approved experiment window.
- Mechanisms to verify: timeouts, idempotency keys, status lookup, and reconciliation.

**Hypothesis:** When payment responses arrive late after timeout, Checkout does not mark the transaction as definitely failed and does not create a new charge. The system keeps a pending-verification state, looks up status via transaction ID or idempotency key, and updates the final state without creating duplicate side effects.

**Data to record:**

1. Logical transaction ID and idempotency key.
2. Timestamps when Checkout sent request, provider received request, processed payment, and returned response.
3. Timestamp when Checkout timed out and when status was verified.
4. Attempt count and side-effect creation count at the provider.
5. Order status, payment status, and reconciliation outcome.

**Evaluation criteria:**

- No duplicate charges for the same logical transaction.
- Indeterminate states are explicitly represented and traceable.
- Checkout does not notify success before having contractually required evidence.
- Once the dependency operates normally, transactions reconcile and new flows complete within target SLIs.

Once this single scenario is verified, it can be combined with another fault like elevated checkout load to check whether retries and status lookups exhaust connection pools. The new hypothesis then focuses on interactions between dependency latency and resource pressure.

## 15. Checklist before expanding to multiple faults

- [ ] Mapped business flows and relevant dependency diagrams.
- [ ] Fault is described via observable behavior, scope, duration, and frequency.
- [ ] Fault, error, and failure are explicitly stated in the scenario.
- [ ] Hypotheses define reactions, data invariants, and recovery criteria.
- [ ] Baseline, metrics, logs, traces, and correlation IDs are ready.
- [ ] Each fault was run individually within controlled scope.
- [ ] Checked detection, impact isolation, user experience, and data integrity.
- [ ] Verified how to remove the fault and return the system to steady state.
- [ ] Separate evidence and conclusions exist for each single fault.
- [ ] Multi-fault combinations have concrete interaction hypotheses and prioritization rationale.
- [ ] Stop thresholds, observers, and recovery plans exist for combinations.

Modeling each single incident helps the team understand relationships between causes, protection mechanisms, and business impact. Once individual scenarios have results and evidence, combining faults can test genuinely meaningful interactions. A stepwise approach isolates root causes, controls blast radius, and builds a reliable foundation for evaluating reliability across the entire business flow.
