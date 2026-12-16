# Fault, Error, and Failure in the Incident Causation Chain

*Chapter: Failure Models*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, reliability testing evaluates how a service maintains quality under high load, dependency failures, infrastructure disruptions, or data incidents. The team needs to know how to model failure scenarios, proactively create test conditions, observe failover, and verify recovery against RTO/RPO. To design those tests, it is first necessary to distinguish three foundational concepts: **fault**, **error**, and **failure**.

These three concepts describe different points in a causal chain. A fault is a cause capable of making the system deviate; an error is an internal state that is no longer correct; a failure is observed service behavior that has deviated from the specification. Distinguishing them properly helps the team find root causes, determine impact boundaries, and select appropriate evidence when evaluating reliability.

## 1. Distinguishing fault, error, and failure

### 1.1. Fault — the cause of deviation

A **fault** is a defect or abnormal condition capable of causing a component to behave incorrectly. A fault can originate from design, source code, configuration, hardware, environment, dependencies, or operational actions.

Examples:

- A code branch handles an empty data case incorrectly.
- A client's timeout configuration is longer than the request deadline allowed by the gateway.
- A disk begins generating read/write errors.
- A database has a connection limit lower than actual demand.
- Clocks between two nodes drift apart, causing token expiration checks to be inconsistent.
- A routing configuration change sends traffic to an old endpoint.

A fault can exist without yet causing impact. A buggy code branch that is only invoked when data has a specific shape is a latent fault. A replica with an incorrect configuration that has not yet been elected leader may also not produce an observable manifestation yet.

In incident analysis, the fault is usually the target to locate during root cause investigation. However, an incident can have multiple contributing faults: for example, a slow dependency combined with unbounded retries and a small connection pool.

### 1.2. Error — incorrect internal state

An **error** is a state of the system or part of the system that has deviated from the correct state required by the specification. An error can be created when a fault is triggered and affects processing.

Examples:

- An in-memory inventory counter differs from the value stored in the database.
- A replica reads data that is staler than the consistency level required by the application.
- A message has been processed, but the offset has not been committed, allowing the consumer to process it again.
- A request still holds a connection after the deadline has expired.
- A cache stores an order state that is no longer valid.
- A queue backs up, causing message age to exceed the business limit.

An error may exist only inside a component without yet causing the user to receive an incorrect result. For example, a replica lags, but the next request is routed to the primary so the user still receives the latest data. In this case, an error has occurred, but it was masked by redundancy or orchestration mechanisms before becoming a failure at the service boundary.

### 1.3. Failure — the service delivers incorrect behavior

A **failure** is an event in which a service delivers behavior to its consumer that differs from the specified behavior. The evaluation boundary may be an API, message contract, business transaction, or user experience.

Examples:

- An API returns a timeout or server error when the contract requires successful processing.
- The system confirms a payment, but the transaction is not durably persisted.
- An order is created twice even though the client sent only one valid request.
- Search results return stale data exceeding the committed consistency bound.
- A service responds after the deadline, making the result no longer useful.
- The system fails to continue serving when a node fails, despite a failover requirement commitment.

Failure is determined based on the service specification and what users depend on. HTTP 200 does not automatically mean there is no failure. If a response reports success but the business state has not been saved, the service may still have failed.

### 1.4. The fault → error → failure chain

A typical chain can be described as follows:

~~~mermaid
flowchart TD
    A["Fault: pool configured too small"] --> B["Error: requests wait for connections"]
    B --> C{"Detected and controlled?"}
    C -->|Yes| D["Load shedding / rerouting / recovery"]
    D --> E["Failure prevented or scope reduced"]
    C -->|No| F["Queue grows, requests exceed deadline"]
    F --> G["Failure: API timeout"]
    G --> H["User cannot complete transaction"]
~~~

This chain is an explanatory model, not a mandatory rule in every situation:

- A fault may not be triggered and thus not create an error.
- An error may be detected and corrected before reaching the service boundary.
- An error may be masked by a redundancy mechanism, so the user does not see a failure.
- A failure may emerge from a chain of multiple faults and errors acting together.
- An observed failure is not sufficient to immediately conclude where the root fault lies.

Therefore, when testing reliability, it is necessary to separately record the injected condition, the changed internal state, and the external service behavior.

## 2. Why are these three concepts important in incident analysis?

If the team only looks at failure, such as an increase in HTTP 5xx rates, they know users are impacted but do not yet understand the cause. If they only look at fault, such as one node having a different configuration, they do not yet know whether that fault has created an incorrect state or affected the service.

Distinguishing the three layers helps ask the right questions:

| Layer | Question to answer | Evidence examples |
|---|---|---|
| Fault | Which condition or defect can cause deviation? | Configuration change, hardware error, dependency timeout, code commit |
| Error | Which internal state has become incorrect? | Queue lag, replica lag, data mismatch, pool exhaustion |
| Failure | Which service behavior violated the contract? | Failed request, incorrect result, lost/duplicate transaction, overdue response |

### 2.1. Distinguishing failure from incident

**Failure** describes incorrect service behavior. An **incident** is an operational event that must be detected, coordinated, and handled according to the organization's process. The two concepts are related but not synonymous.

- A single failure may be automatically retried and not require opening an incident if it does not exceed the defined impact threshold.
- Many small failures can accumulate into an incident when the SLO or error budget is significantly affected.
- One incident may consist of multiple failures across multiple services, sharing one root fault or a combination of causes.
- A security event or data loss risk may need to be handled as an incident even before a failure is observed by users.

When building a timeline, record the time the fault was created or started, the time the error appeared, the time the first failure was observed, the time the incident was detected, the time impact was mitigated, and the time recovery completed. These milestones help measure detection time, response time, and recovery time consistently.

### 2.2. Failure by specification and from the user's perspective

A system can operate correctly at the component level while still failing at the business level. For example, a message broker receives and persists a message successfully, but the consumer processes it so slowly that the order is not confirmed within the time window acceptable to the user.

Conversely, a component may have an internal error while the service still upholds its contract thanks to replication or fallback. That does not mean the error can be ignored; errors can accumulate and become a failure if redundancy capacity is exhausted or load conditions change.

The specification must clearly state:

- The business outcome considered successful.
- Response deadlines or asynchronous processing completion deadlines.
- The data consistency level committed to the user.
- Behavior when a dependency is unavailable.
- Acceptable service degradation level.
- Recovery conditions and evidence confirming data correctness.

## 3. Classifying faults to build a test model

A failure model is a deliberate set of assumptions about the types of faults that can occur, where they originate, how they are triggered, and how they propagate. Classification helps the team select test scenarios with clear coverage instead of injecting random errors without knowing what is being verified.

### 3.1. By origin

| Fault group | Examples | Testing approach |
|---|---|---|
| Design or logic | Wrong boundary condition, flawed processing algorithm, race condition | Boundary data, concurrency, invariant testing |
| Configuration | Incorrect timeout, quota, pool size, route, or feature flag | Configuration checks and controlled changes |
| Hardware/infrastructure | Node stop, disk error, network packet loss | Simulate node failure, storage or network faults |
| Dependency | Slow database, external API returning errors, broker disconnect | Fault injection at dependency boundaries |
| Resource/overload | CPU, memory, file descriptor, or connection exhaustion | Load/stress testing and saturation checks |
| Data | Missing records, invalid schema, duplicate or corrupted data | Reconciliation, schema checks, and recovery |
| Time/synchronization | Clock skew, lease expiration, delayed scheduler runs | Simulate time drift and periodic tasks |
| Human/process | Wrong deployment, mistaken operational action, incomplete rollback | Runbook drills and change control |

A fault can belong to multiple groups. For example, an incorrect retry configuration is a configuration fault that can trigger resource overload, exhaust the connection pool, and cause API failures.

### 3.2. By persistence over time

- **Permanent fault:** persists continuously until fixed or replaced. For example, a misconfiguration that remains across restarts.
- **Transient fault:** appears for a brief period and then disappears. For example, network packet loss during a short disruption.
- **Intermittent fault:** appears and disappears repeatedly, difficult to reproduce. For example, a node that only times out when temperature or load reaches a certain condition.

This classification affects how tests are run. Transient faults require observing sufficient frequency and timing. Intermittent faults require recording the seed, trigger conditions, node, and timestamps so they can be reproduced. Permanent faults require testing both detection capability and recovery after remediation.

### 3.3. By behavior type

Several fault types commonly used when modeling distributed systems:

- **Omission:** a component fails to send, receive, or process a message as required.
- **Timing:** a response arrives too early, too late, or misses a deadline.
- **Value:** a response has an incorrect value, missing fields, or invalid schema.
- **Commission:** a component performs an unrequested action, such as sending duplicate messages or executing unintended operations.
- **Byzantine/arbitrary:** a component exhibits arbitrary behavior, potentially sending conflicting results to different parties. This is a strong model, typically relevant to systems requiring Byzantine fault tolerance; it should not be assumed by default that every ordinary application must fully test this fault type.

The types above describe behavior observable at communication boundaries. A real-world error may combine multiple types, such as a dependency returning both an incorrect response and responding slowly.

### 3.4. By impact scope

- **Component fault:** only one process, container, node, or component fails.
- **Zone/region fault:** an entire deployment zone or infrastructure group is affected.
- **Shared dependency fault:** multiple services share a dependency on one failing component.
- **Common-cause fault:** a single common cause breaks multiple seemingly independent replicas, such as the same bad configuration deployed simultaneously.
- **Cascading fault:** an initial fault propagates through dependencies and causes multiple components to degrade sequentially.

One should not assume multiple replicas always guarantee high availability. If all replicas share one database, one DNS resolver, or one faulty configuration, a single common fault can negate the benefit of replication.

## 4. Classifying failures by service manifestation

Failures should be classified by observable behavior, because the same fault can produce different manifestations depending on handling mechanisms.

| Failure mode | Manifestation | Examples |
|---|---|---|
| Crash failure | Component stops operating or stops responding | Process exits, node loses connectivity |
| Omission failure | Fails to perform or send required result | Message is not processed by consumer |
| Timing failure | Result arrives too late or deadline is violated | API responds past business deadline |
| Response/value failure | Responds, but value or state is wrong | API reports payment success when transaction was not written |
| State consistency failure | Replicas or components observe inconsistent state | Replica returns stale data beyond allowed bound |
| Partial failure | Part of the system fails while another part still works | Read functionality works but write functionality fails |
| Recovery failure | System does not return to proper serving state after fault is removed | Queue does not drain, replica does not catch up, data remains wrong |

**Crash failure** is usually easy to recognize via health checks or process status. **Timing failure** is harder to detect if only checking response codes, because the request may eventually return 200 but too late. **Response failure** requires verifying content and business outcomes. **Partial failure** requires segmentation by function or dependency so it is not hidden in aggregate metrics.

In distributed systems, failures can be ambiguous. A silent node may have crashed, been network-partitioned, or simply be overloaded. Other systems often must infer state from timeouts and heartbeats. Therefore, test models must account for uncertainty in fault detection, detection time, and the risk of two nodes both believing they are leader.

## 5. How faults propagate into failures

An initial fault often does not directly stop the entire service. A major failure can emerge through an amplification chain:

1. A dependency responds more slowly than normal.
2. Requests hold connections and threads longer.
3. The pool gradually exhausts, and new requests must wait.
4. Client timeouts and retries increase request volume further.
5. Queues and resource usage keep growing, affecting unrelated flows as well.
6. The API returns errors or responds late, creating an observable failure.
7. If write operations are not idempotent, retries can create duplicate data.
8. After the dependency recovers, the backlog can still continue causing overload.

~~~mermaid
flowchart TD
    A["Fault: dependency latency increases"] --> B["Error: requests wait longer, pool occupied"]
    B --> C["Timeouts and retries"]
    C --> D["Traffic and queue increase"]
    D --> E["Saturation on main service"]
    E --> F["Failure: errors or overdue responses"]
    F --> G["Transactions and SLO impacted"]
    D --> H["Backlog remains after dependency recovers"]
    H --> I["Prolonged recovery"]
~~~

This chain shows why both dependencies and the main service must be observed. If looking only at API errors, the team might miss that database latency was the cause. If looking only at the database, the team might miss a client retry storm worsening the incident.

### 5.1. Mechanisms that limit propagation

| Mechanism | Role | What to verify |
|---|---|---|
| Deadlines and timeouts | Limit request wait time | Are timeouts consistent across gateway, service, and dependency? |
| Bounded retry | Limit retry attempts and wait intervals | Do retries excessively increase load or duplicate operations? |
| Idempotency | Allow repeating operations without creating duplicate side effects | Does the same idempotency key produce exactly one result? |
| Circuit breaker | Temporarily stop calling a failing dependency | Does the breaker open under the right conditions and recover cleanly? |
| Bulkhead | Isolate pools or resources across flows | Does one failing dependency exhaust resources of other flows? |
| Queues and backpressure | Regulate ingestion/processing rate | Is the queue bounded, and does it reject or slow down when full? |
| Fallback/degraded mode | Provide alternative functionality or reduced service level | Is fallback data clearly marked and not misleading? |
| Replication/failover | Maintain serving when a replica or zone fails | Does failover avoid split-brain and data loss beyond RPO? |

These mechanisms do not eliminate faults. They limit the likelihood that a fault turns into a widespread error or user-visible failure. Redundancy mechanisms can also introduce new faults if misconfigured, so both the recovery path and post-failover state must be tested.

## 6. Examples of analysis from fault to failure

### Example 1: Slow database causes order creation API timeouts

**Context:** The order creation API writes data to the primary database. When database latency increases, requests hold connections longer. Clients automatically retry when they do not receive timely responses.

| Layer | Progression |
|---|---|
| Fault | Database slows down due to heavy queries or saturated I/O resources |
| Error | Connections are held long, pool approaches exhaustion, requests back up |
| Failure | API times out; some clients do not know whether the transaction committed |
| Secondary risk | Retries may create duplicate orders if the operation lacks idempotency |
| Evidence | DB latency, pool utilization, request traces, timeout rate, order reconciliation |

**How to test:** in a test environment, increase database latency by a defined magnitude and duration. Generate controlled load while monitoring pools, queues, timeouts, retries, and write outcomes. Verify that the circuit breaker or concurrency limit works properly, retried requests do not create duplicate orders, and the backlog drains after the database recovers.

### Example 2: Lagging replica causes stale read results

**Context:** After updating a shipping address, the read API queries a replica. The replica has not yet received the new record.

| Layer | Progression |
|---|---|
| Fault | Replication lags due to network issues or increased write load |
| Error | Replica state is older than the primary |
| Failure | User reads back and still sees the old address, violating the committed consistency level |
| Secondary risk | A subsequent operation may use stale data for processing |
| Evidence | Replication lag, commit timestamp, read-after-write result, primary/replica reconciliation |

**How to test:** generate write load and increase replication lag in an isolated environment. Send a write-then-read sequence for the same business key. Verify that the system routes reads to the primary, waits for the replica to catch up, or returns an unavailable status per the contract. Silently returning stale data is unacceptable if the SLO/contract requires read-after-write consistency.

### Example 3: Node failure and incomplete failover

**Context:** A service runs multiple replicas. When the node holding the leader role fails, the system must elect or select a new leader.

| Layer | Progression |
|---|---|
| Fault | Leader node loses connectivity or stops abruptly |
| Error | Coordination state is uncertain, heartbeats are lost, some requests are in flight |
| Failure | Write requests cannot be served during failover or are written in two places |
| Secondary risk | Split-brain, lost records, or duplicate transactions |
| Evidence | Leader election timeline, health checks, write results, replication position, reconciliation data |

**How to test:** stop a node according to a defined scenario and observe detection and failover times. Verify there is only one valid writer, in-flight requests during failover are handled per contract, data loss does not exceed RPO, and the service returns within RTO. Then restore the old node and verify it synchronizes properly before rejoining service.

## 7. Building a failure model before fault injection

Before injecting faults, the team needs to write a model specific enough for others to repeat and evaluate results.

A failure model should include:

1. **Scope:** affected services, components, dependencies, regions, and business flows.
2. **Assumed fault:** the simulated cause, such as latency, packet loss, process crash, or misconfiguration.
3. **Trigger condition:** load level, timing, request percentage, node, or data type.
4. **Expected error:** which internal states will change, e.g., pool exhaustion, queue growth, or replica lag.
5. **Observable failure:** which behaviors are allowed and which violate the contract.
6. **Protection mechanisms:** timeouts, retries, circuit breakers, failover, fallback, or backpressure.
7. **Scope and timing:** impact limits, injection duration, and stop conditions.
8. **Recovery:** how the fault is removed, wait period, data checks, and criteria for returning to normal.
9. **Evidence:** metrics, logs, traces, orchestration events, and data reconciliation.

### 7.1. Failure model template

~~~yaml
scenario:
  id: "dependency-latency-001"
  service: "<service-name>"
  business_flow: "<business flow>"
  environment: "<isolated environment>"

fault:
  type: "timing"
  component: "<dependency>"
  injection: "add latency"
  magnitude: "<simulated latency>"
  duration: "<duration>"
  trigger_condition: "<load level or start condition>"

expected_error:
  - "<pool utilization increases>"
  - "<request queue grows>"
  - "<dependency calls exceed timeout>"

expected_service_behavior:
  allowed:
    - "<fallback or degraded response per contract>"
  forbidden:
    - "<lost or duplicate transactions>"
    - "<false success response>"
    - "<impact spreading to independent flows>"

protection:
  timeout: "<deadline>"
  retry_limit: "<maximum retry count>"
  circuit_breaker: "<open/close conditions>"
  idempotency: "<duplicate operation protection rule>"

recovery:
  fault_removal: "<how to stop injection>"
  rto_target: "<recovery time target>"
  rpo_target: "<data loss target>"
  backlog_clearance: "<criteria for draining backlog>"

evidence:
  metrics: ["<metric>"]
  logs_traces: ["<log or trace>"]
  data_reconciliation: "<reconciliation rule>"
~~~

This template is a starting point. Replace placeholders with real values and add measurement thresholds, operators, abort conditions, and run identifiers.

## 8. Process for testing the fault → error → failure chain

### Step 1: Identify the failure to prevent

Start from what users or dependent systems need to receive. For example: "A valid payment transaction must be recorded only once and must reach a deterministic state within 3 seconds." From that requirement, define the SLI, SLO, and data correctness conditions.

### Step 2: List faults that could lead to the failure

Use dependency diagrams, incident history, FMEA, or fault tree analysis to find plausible causes. Prioritize faults with high impact, high likelihood, or low detectability. You do not need to inject all faults simultaneously; each test should have a clear hypothesis.

### Step 3: Identify intermediate errors

Predict the erroneous states that may emerge: queue growth, replica lag, pool exhaustion, stale cache data, expired leases, or indeterminate transaction states. Identify the metrics or traces that can observe each state.

### Step 4: Design bounded fault injection

Choose the injection point, intensity, duration, and scope. Run a baseline first, then change only the defined condition. Have a way to stop injection, load limits, and an observer ready. Do not allow a test fault to spread to out-of-scope systems.

### Step 5: Observe failure at the service boundary

Check user outcomes, response codes, latency, data correctness, and behavior of related flows. Compare against the contract to classify pass/fail. Do not use process "healthy" status as the sole evidence.

### Step 6: Verify recovery capability

Remove the fault and observe whether errors are corrected or cleared, queues drain, replicas catch up, pools are released, and functionality resumes properly. Measure RTO/RPO according to agreed definitions and reconcile data after recovery.

### Step 7: Record evidence and conclude

Store configurations, versions, load, fault injection timeline, metrics, logs, traces, business outcomes, and reconciliation data. Conclude separately on whether the fault was created, whether the error appeared, whether the failure occurred or was prevented, and whether recovery mechanisms met targets.

## 9. Metrics and evidence to track

| Objective | Metrics/evidence | Meaning |
|---|---|---|
| Fault detection | Health checks, heartbeats, connection errors, infrastructure events | Know how fast the system detects abnormal conditions |
| Error detection | Pool usage, queue lag, replica lag, invariant violations | Recognize wrong internal state before it spreads |
| Failure measurement | SLIs, error rate, latency percentiles, business outcomes | Quantify impact at the service boundary |
| Propagation measurement | Retry rate, saturation, dependency latency, inter-service errors | Determine amplification level and impact scope |
| Failover measurement | Detection time, role switch, service resumption | Verify whether failover is accurate and timely |
| Recovery measurement | RTO, RPO, backlog clearance, data reconciliation | Prove the system returned to a correct state |
| Budget measurement | Error budget consumed, burn rate | Evaluate failure impact on service objectives |

Data must be time-synchronized across load generators, services, dependencies, and observability systems. Each fault injection event should have an identifier to filter traces and logs over the exact window. If telemetry is lost or the load generator bottlenecks, mark the result as insufficient evidence rather than concluding the system had no failures.

## 10. Common mistakes

- **Equating fault with failure:** seeing a misconfiguration and immediately concluding the service failed. Verify intermediate errors and behavior at the service boundary.
- **Observing only HTTP errors:** missing false-success responses, wrong data, or duplicate transactions. Check business outcomes and reconcile data.
- **Injecting faults without a hypothesis:** not knowing which states need observation. Explicitly document the fault, expected errors, failures to prevent, and pass criteria.
- **Injecting multiple faults simultaneously:** making it hard to identify the cause of results. Start with a single fault, then test interactions between faults.
- **Not checking after fault removal:** seeing the service respond again and ending the test. Check backlogs, replicas, data, and resources after recovery.
- **Assuming replicas are independent:** ignoring common-cause faults such as configuration, DNS, or shared dependencies. Check actual failure domains.
- **Unbounded retries:** turning an initial fault into widespread overload. Bound retries, use backoff, and protect operations with idempotency.
- **Not recording a timeline:** making it impossible to link causes with symptoms. Save timestamps for fault, error, failure, detection, mitigation, and recovery.

## 11. Checklist for reviewing a failure model

Before running a test, confirm:

- [ ] The failure to prevent is described according to the service contract.
- [ ] The assumed fault has a clear origin and trigger condition.
- [ ] Intermediate errors are observable via metrics, logs, or traces.
- [ ] Failures are evaluated at the service boundary and by business outcomes.
- [ ] Timeout, retry, isolation, fallback, or failover mechanisms have verification criteria.
- [ ] Fault injection scope, duration, limits, and stop conditions are defined.
- [ ] A baseline exists to compare before and during the test.
- [ ] Recovery criteria, RTO/RPO, and data reconciliation are defined.
- [ ] Timeline, configuration, and evidence are recorded sufficiently for reproduction.
- [ ] Conclusions clearly distinguish prevented errors, occurred failures, and areas with insufficient evidence.

By separating fault, error, and failure into three layers, the testing team can clearly describe causes, erroneous states, and actual impact. A good failure model connects a fault hypothesis to observable errors, failures to control, and recovery evidence. This is the foundation for designing fault injection, evaluating failover, and improving reliability based on verified behavior.
