# Root Cause Analysis and Incident Amplification Factors

## Learning Objectives

After this lesson, learners can:

- Distinguish initiating causes, contributing conditions, amplification mechanisms, and consequences of a reliability incident.
- Construct timelines and dependency diagrams from logs, metrics, traces, operational events, and data evidence.
- Apply 5 Whys, fault trees, fishbone diagrams, and propagation-path analysis within appropriate bounds, avoiding oversimplified conclusions.
- Identify retry storms, queue buildup, resource exhaustion, shared dependencies, and failover interactions that expand blast radius.
- Validate causal hypotheses using evidence, controls, and controlled experiments.
- Translate RCA findings into verifiable prevention, detection, containment, and recovery measures.
- Design reliability tests to verify that amplification factors have been mitigated.

## 1. Purpose of Root Cause Analysis

When a service suffers an incident, restoring service is the first priority. Once impact is contained, the engineering team needs to understand why the incident happened, why the system reacted the way it did, and what factors caused the impact to spread further than expected.

**Root Cause Analysis (RCA)** is the process of gathering evidence and constructing a verifiable explanation for an incident. RCA is not about finding a single line of code or human action to blame. In distributed systems, incidents typically emerge from multiple coexisting conditions: a slow dependency, poorly tuned timeouts, synchronous retries, unbounded queues, and missing load shedding. Each factor might not cause an outage alone, yet together they create an amplification chain.

A good analysis should answer:

1. What event initiated the incident chain?
2. What technical mechanisms turned that event into user errors or data defects?
3. Why did the system fail to isolate the impact to a small scope?
4. What signals appeared before impact reached its peak?
5. What measures can prevent the incident, detect it earlier, shrink the blast radius, or speed up recovery?
6. What evidence will prove those measures are genuinely effective?

RCA is valuable when it yields a causal model specific enough to test and measurable improvement actions. Conclusions such as "caused by overload" or "human error" are usually insufficient because they fail to explain the mechanism creating the overload or the conditions allowing a single action to cause wide impact.

## 2. Distinguishing Initiating Causes, Contributing Conditions, and Amplifiers

Do not collapse every event in an incident into a single "root cause." They can be separated into layers:

- **Trigger / initiating event:** the event that starts the chain, such as a node losing connectivity, a new release being deployed, or a certificate expiring.
- **Latent condition:** a pre-existing condition that had not yet caused an incident, such as an improperly bounded connection pool or insufficient capacity headroom.
- **Propagation mechanism:** the mechanism that carries failures to other components, such as timeouts holding threads and connections longer.
- **Amplifier:** a factor that increases error counts, recovery duration, or impact scope, such as retries without jitter or unbounded queues.
- **Detection/response gap:** missing alerts, runbooks, or permissions that lengthen detection and mitigation time.
- **Impact:** observed consequences such as failed requests, data drift, backlogs, SLO violations, or unavailability.

For example: a slow database replica may be the trigger. Services holding connections waiting too long is a contributing condition. Clients retrying simultaneously is an amplifier. Unbounded queues cause backlog accumulation. Alerts watching only CPU cause late detection. As a result, APIs time out across many endpoints even though the initial event occurred on only one replica.

Layering helps avoid the false conclusion that fixing only the trigger suffices. If the database replica fails again, but retries, bulkheads, and load shedding have been improved, the impact can be substantially bounded.

## 3. Incident Chain Model and Blast Radius

An incident can be modeled as a causal chain:

```text
Trigger
  |
  v
First component degrades
  |
  v
Timeouts / errors / latency increase
  |
  v
Retries and pending work accumulate
  |
  v
Threads, connections, memory, or queues exhaust
  |
  v
Other dependencies are affected
  |
  v
Multiple business flows violate SLOs
  |
  v
Slow recovery due to backlog and inconsistent state
```

This is an illustrative model, not a mandatory sequence. Components may degrade concurrently or form feedback loops. Always build the actual timeline rather than forcing a pre-made template onto every incident.

**Blast radius** is the scope of affected components, data, requests, users, or capabilities. When analyzing, measure blast radius across multiple dimensions:

- Number of affected services, regions, zones, nodes, or tenants.
- Number of failed, timed-out, retried, or rejected requests and transactions.
- Number of missing, duplicate, or invalid-state records/events.
- Outage duration and time for backlogs to return to normal.
- Number of critical business flows violating SLOs.
- Scope of affected access permissions or data.

Do not use HTTP 5xx counts alone as a proxy for total impact. An API may return `200` while producing incorrect side effects; a queue may report no errors while oldest-message age grows until the data is no longer useful to the business.

## 4. Gathering Evidence Before Forming Conclusions

### 4.1 Preserving the Timeline

Record key milestones in UTC, including:

- When the first anomalous signal appeared.
- When users or synthetic monitors began seeing errors.
- Deployments, config changes, autoscaling, failovers, or maintenance near that window.
- When alerts fired, were acknowledged, and when the incident was declared.
- Mitigation actions, rollbacks, restarts, failovers, or load shedding.
- When SLIs began recovering and when business operations fully stabilized.

Clocks across nodes can drift. Do not infer causal ordering from log timestamps alone. Combine correlation IDs, trace parent-child relationships, transaction IDs, sequence numbers, broker offsets, and commit positions. Within one process, monotonic clocks can measure duration; never compare monotonic values directly across different machines.

### 4.2 Evidence Sources

| Source | Useful Data | Supporting Questions |
| --- | --- | --- |
| Metrics | Request rate, error rate, p95/p99, queue depth, CPU, memory, pool wait | What changed before and during the incident? |
| Logs | Exceptions, retries, timeouts, state transitions, config/release IDs | Which components reported errors and in what order? |
| Distributed traces | Span duration, dependency calls, retries, correlation IDs | Where was time spent on the request path? |
| Runtime profiles | CPU profile, heap, thread dumps, GC, file descriptors | Which resources or code paths became bottlenecks? |
| Platform events | Pod restarts, node pressure, DNS, load balancers, autoscaling | How did the infrastructure change? |
| Database/broker | Commits, lock waits, replication lag, LSN, offsets, consumer lag | How far did data and work progress? |
| Change records | Deployments, feature flags, config, certificates, maintenance | Which changes correlate in time and scope? |
| Business ledger | Transaction IDs, idempotency keys, payment/order states | What was the actual business impact? |

Preserve relevant evidence before log rotation or metric retention deletes it. Respect access controls and scrub secrets, tokens, and sensitive payloads from reports.

### 4.3 Distinguishing Observations from Inferences

In reports, clearly label:

- **Observed:** directly visible in metrics, logs, traces, or data.
- **Inferred:** reasonably deduced from multiple pieces of evidence without direct observation.
- **Hypothesis:** a conjecture requiring further testing.
- **Unknown:** insufficient data to conclude.

For example: "CPU throttling increased starting at 10:04" is an observation if metrics prove it. "Throttling caused requests to time out" is an inference needing trace/timing support. "A retry loop overloaded the database" is a hypothesis until evidence of retry volume, database QPS, and temporal relationship is gathered.

## 5. Building Timelines and Dependency Diagrams

### 5.1 Event Timeline

A timeline can include these columns:

| Time | Component | Observed Event | Impact | Evidence Source |
| --- | --- | --- | --- | --- |
| 10:00:00 | Database | Replication lag begins increasing | Some reads slow down | DB metric |
| 10:00:20 | API service | Dependency timeouts increase | p99 rises | Trace/metric |
| 10:00:35 | Client | Retry rate rises | Effective arrival rate rises | Gateway log |
| 10:01:00 | Worker pool | Active workers hit limit | Queue age increases | Runtime metric |
| 10:02:00 | API service | Connection pool wait rises | Multiple endpoints time out | Pool metric |
| 10:04:00 | SLO monitor | Error budget burn exceeds threshold | Incident declared | Alert event |

The timestamps above merely illustrate formatting. Real timelines must reconcile clock offsets, trace IDs, and event sequences.

### 5.2 Dependency Diagram

Map the request path and shared components. For example:

```text
Mobile / Web clients
        |
        v
    API Gateway
        |
        v
    Order Service ------> Cache
        |                   |
        v                   v
    Order DB             Catalog DB
        |
        +------> Message Broker ------> Worker
                                  |
                                  v
                           Payment Provider
```

The diagram should reflect timeouts, retries, queues, pools, circuit breakers, ownership, and failure domains where relevant. A dependency shared by many services can act as an amplifier; a small fault there can affect multiple business flows.

## 6. Common Incident Amplification Factors

### 6.1 Retry Storms and Misaligned Timeouts

When a dependency slows down, clients or calling services may time out and retry. If multiple layers retry concurrently, one logical request can generate many physical calls. Synchronous retries without jitter cause requests to retry in lockstep, creating fresh bursts right as the dependency recovers.

Signs:

- Retry attempts grow faster than initial logical requests.
- The same transaction/correlation ID appears in multiple repeated calls.
- Dependency QPS rises even though user traffic has not risen proportionally.
- Timeouts and latency increase across multiple layers.
- Recovery drags out because retries persist after the root error subsides.

Mitigations:

- End-to-end deadlines and per-dependency timeouts.
- Bounded retries with exponential backoff and jitter.
- Classification of retryable vs. non-retryable errors.
- Idempotency keys for operations with side effects.
- Circuit breakers and retry budgets.
- Canceling in-flight work when deadlines expire where possible.

### 6.2 Unbounded Queues and Backlogs

If arrival rate exceeds completion rate long enough, queues grow. Queues hold requests/messages longer, consume memory, and can let data expire before processing. An unbounded queue turns transient overload into a prolonged incident.

Monitor both depth and age. Low queue depth does not rule out a stuck message; high queue depth that drains quickly may just be a controlled burst. Measure arrival rate, completion rate, oldest age, retries, and dead-letters.

Mitigations:

- Bounded queue capacity and admission control.
- Backpressure or load shedding.
- Per-dependency concurrency limits.
- Prioritizing critical work and deferring non-essential work.
- Structured dead-letter and poison-message handling.
- Capacity sized for recovery backlogs, not just steady state.

### 6.3 Resource Exhaustion

A slow request can hold threads, connections, memory, or file descriptors longer. As in-flight requests accumulate, resources exhaust and unrelated requests are also affected.

Resources to inspect:

- CPU quotas, run queues, and throttling.
- Heap, RSS, allocation rate, and GC pauses.
- Thread pools, event loops, and lock contention.
- Database/cache connection pools and pending borrowers.
- Sockets, file descriptors, and ephemeral ports.
- Queue memory, buffers, and disk space.

Increasing pool size is not always the right fix. If the database is already saturated, adding connections can worsen contention. Identify which resource is constrained and why demand increased.

### 6.4 Shared Dependencies and Common-Cause Failures

Multiple services may share a DNS resolver, identity provider, database cluster, KMS, network path, or message broker. When a shared dependency fails, multiple services degrade together. This is a common-cause failure; having multiple replicas per service does not help if all replicas share a failure domain.

Verify:

- Are dependencies in the same region/zone or sharing a control plane?
- Are replicas genuinely independent across network, storage, and credentials?
- Could a single DNS/KMS/IAM outage block failover itself?
- Are there concurrency limits or bulkheads isolating tenants/services?
- Are there safe fallbacks or caches for critical data?

### 6.5 Failover and Recovery Creating Secondary Load

Failover may route traffic to fewer replicas, placing higher load per instance. New replicas have cold caches, un-warmed connection pools, or lagging replication. After restoration, backlog replay can trigger a secondary burst.

Amplifiers:

- Automatic retries occurring during topology transitions.
- DNS/client caching keeping traffic pointed at old endpoints.
- Cold caches and simultaneous warm-up stampedes.
- Overly broad consumer replay or missing idempotency.
- Slow autoscaling or scaling on the wrong metric.
- Recovery sites having lower capacity than production.

Failover tests must include post-switchover load, not merely prove that a new leader is elected or a new endpoint responds.

### 6.6 Lack of Observability and Slow Decision-Making

If alerts rely only on CPU or HTTP 5xx, an incident can go undetected even as queue age or business failures climb. Without traces or correlation IDs, responders struggle to locate the slow dependency. If runbooks lack KMS permissions or writer details, restoration takes longer.

These factors amplify impact and RTO even when they are not the initial trigger. RCA must examine both technical design and detection/operational readiness.

## 7. RCA Methods and When to Use Them

### 7.1 5 Whys

5 Whys is the technique of asking "why?" repeatedly to move from symptoms to deeper mechanisms. Exactly five questions are not mandatory; stop once you reach a verifiable cause with concrete actions.

Example:

1. Why did checkout time out? Because the order service could not acquire a database connection within the deadline.
2. Why did the pool run out of connections? Because slow requests held connections longer and retries increased in-flight requests.
3. Why were requests slow? Because database queries experienced lock waits following a batch update.
4. Why did the batch update affect online requests? Because batch and online workloads shared the same pool/DB capacity without contention limits.
5. Why wasn't this caught beforehand? Because maintenance tests did not run batch jobs alongside peak traffic, and alerts did not monitor pool wait time.

This chain generates hypotheses about lock contention, shared capacity, and missing tests/alerts. Each step needs evidence. If logs do not prove the batch caused locks, do not treat the Q&A chain as fact.

Limitations of 5 Whys: it can steer toward a single linear causal path when incidents branch; answers depend on participants' knowledge; and it can easily stop at "human error." Pair it with timelines, dependency graphs, or fault trees.

### 7.2 Fishbone / Ishikawa

Fishbone diagrams group potential causes by dimension to avoid blind spots:

- **People/Process:** operations, permissions, runbooks, approvals, maintenance schedules.
- **Application:** code paths, concurrency, timeouts, retries, memory, and threads.
- **Infrastructure:** CPU, disk, network, nodes, zones, orchestrator.
- **Dependency/Data:** databases, caches, brokers, schemas, replication, consistency.
- **Configuration:** pool sizes, quotas, TTLs, circuit breakers, autoscaling.
- **Observability:** metrics, logs, traces, alerts, and retention.

A fishbone generates a list of hypotheses rather than proving causes. After listing them, prioritize by evidence, explanatory power for the timeline, and impact if true.

### 7.3 Fault Tree Analysis

A fault tree starts from a top event, such as "checkout cannot complete," and decomposes the conditions required for it to occur. Use AND/OR gates to represent logical relationships.

Simple example:

```text
Top event: Checkout fails to complete
          OR
   +------+------+
   |             |
API timeout   Business state invalid
   OR             OR
  +---+         +---+
DB slow       Payment unknown
  OR          Inventory mismatch
Retry storm
```

Fault trees are useful for finding combinations of conditions causing failure and identifying defense layers. Avoid oversimplifying; real relationships may depend on timing, load, and state.

### 7.4 Causal Graphs and Counterfactuals

A causal graph captures which variables influence others, including branches and feedback loops. Counterfactual analysis asks: if one factor had not occurred, would the impact still have happened? For example, if retries had jitter and caps, would the database still have overloaded when the replica slowed down?

Counterfactuals are a way to test hypotheses, not evidence on their own. Data replay, test environments, feature flags, or controlled experiments can vary a single factor and compare outcomes.

## 8. Distinguishing Correlation from Causation

Two metrics rising together do not prove one causes the other. CPU and latency may rise together due to a traffic burst; CPU is not necessarily the root cause. Retry rate and database QPS may rise together, so determine whether retries actually generated extra QPS or whether a slow database drove both up.

To evaluate causation:

1. Establish temporal ordering and a plausible mechanism.
2. Inspect request-level or transaction-level traces, logs, and metrics.
3. Compare affected cohorts with unaffected cohorts.
4. Control for confounding variables such as releases, payloads, regions, and traffic mix.
5. Vary one factor in a test environment to see if the outcome shifts as predicted.
6. Repeat or use independent data to confirm.

For instance, if latency spikes in only one zone while other zones with the same release and workload remain normal, a hypothesis pointing to that zone's network path or node pool is stronger than one blaming a shared code bug. Still, verify traffic routing and dependency placement before concluding.

## 9. Example Incident Amplification Analysis: Slow Dependency Triggering a Retry Storm

Suppose an ordering API calls an inventory service and a payment service. A latency spike hits the inventory service during peak hours.

**Observed symptoms:**

- Ordering API p99 jumps from 300 ms to 8 seconds.
- Timeouts increase in the order service.
- Retry counts multiply relative to logical requests.
- Thread and connection pools hit capacity limits.
- Queue age grows and some payment requests end up in an `unknown` state.
- Endpoints that do not call inventory directly also begin timing out due to shared pools.

**Causal hypotheses:**

1. Slow inventory service is the trigger.
2. Caller timeouts exceed user deadlines, keeping threads and connections occupied.
3. Multi-layer retries lack jitter and retry budgets, amplifying QPS.
4. Order service shares thread/connection pools across distinct endpoints.
5. Unbounded queues allow backlogs to keep growing.
6. CPU-only alerts detect the issue only after pools and queues are already saturated.

**Evidence to inspect:**

- Traces showing wait time on inventory accounts for most of the latency.
- Gateway/service logs showing multiple attempts under the same correlation/transaction ID.
- Pool metrics showing pending borrowers and wait times rising before other endpoints fail.
- Queue metrics showing arrival rate exceeding completion rate.
- Inventory service logs/metrics identifying the initial latency cause.
- Payment ledger classifying transactions into confirmed vs. unknown.

**Mitigations:**

- Deadline propagation and timeouts shorter than the request budget.
- Retries restricted to retryable errors, with exponential backoff, jitter, and a retry budget.
- Circuit breaker and isolated bulkhead for inventory.
- Bounded queues, admission control, and load shedding.
- Idempotency keys and reconciliation for `unknown` payments.
- Alerts on dependency latency, pool wait, queue age, and business failures.

**Verification:**

Re-run the same workload with inventory latency increased under control. Compare physical calls per logical request, p99, pool wait, queue age, duplicate payments, and recovery duration. After mitigations, the same fault may still slow inventory, but the order service's blast radius must be smaller and the system must recover within defined bounds.

## 10. Analyzing Data and Side Effects in RCA

Incidents are not purely availability failures. A system can keep returning responses while corrupting data, dropping events, or duplicating business operations.

Use an independent transaction ledger or audit source to reconcile:

- Transaction IDs and idempotency keys.
- Acknowledgment states: confirmed, accepted, rejected, or unknown.
- Database commit positions/LSNs and broker offsets.
- Outbox events, consumer checkpoints, and dead-letters.
- Payment references, order states, inventory reservations, and object versions.
- Missing, duplicate, mismatched-state, and out-of-order operations.

Distinguish durably confirmed transactions from requests merely sent or with indeterminate results. If a response is lost after commit, blind retries can cause duplicates. If a message is acked before durable output, work can be lost when a worker stops.

When an RCA concludes "no data loss," state the evidence source, reconciliation scope, and limitations. Row counts or a green dashboard alone cannot prove no transactions were lost.

## 11. From RCA to Improvement Measures

An RCA should produce different layers of action. Do not fix only the trigger; examine how the system prevents, detects, contains, and recovers.

| Control Layer | Objective | Example Actions |
| --- | --- | --- |
| Prevent | Reduce probability of trigger occurring | Bug fixes, capacity planning, config validation, schema compatibility. |
| Detect | Detect early before impact spreads | Alerts on dependency latency, queue age, pool wait, error budget burn. |
| Contain | Limit blast radius | Bulkheads, circuit breakers, bounded queues, tenant isolation, load shedding. |
| Recover | Return service and data to valid state | Failover, idempotent replay, reconciliation, restore drills, runbooks. |
| Learn | Reduce recurrence and improve response | Game days, chaos tests, alert/runbook reviews, and action tracking. |

Every action item needs:

- The specific issue it addresses.
- An owner and due date.
- Priority based on probability/impact.
- How completion is verified.
- Metrics or tests proving effectiveness.
- New risks or trade-offs introduced by the change.

For example, "increase timeout" is not specific enough without stating which timeout, why, the end-to-end budget, and the verification test. Raising timeouts can cause requests to hold resources longer and amplify incidents. A better action would be propagating end-to-end deadlines, bounding retries, and testing pools/queues under a slow-dependency scenario.

## 12. Designing Reliability Tests from RCA Hypotheses

Once a causal model exists, turn each key hypothesis into a falsifiable test.

### 12.1 Define Hypotheses and Predictions

Example:

> When the inventory dependency increases in latency, unbounded retries multiply dependency QPS and exhaust the order service's pools. Adding retry caps, jitter, and a bulkhead will prevent the same fault from degrading independent endpoints.

Measurable predictions:

- Physical attempts / logical request decreases.
- Pool wait and queue age stay within guardrails.
- Error rates on endpoints independent of inventory do not rise significantly.
- Business transactions are not duplicated.
- After dependency recovery, backlogs drain within the target time.

### 12.2 Experiment Matrix

| Fault | Amplification Factor to Test | Expected Evidence |
| --- | --- | --- |
| Increased dependency latency | Retry storm, long timeouts, pool exhaustion | Attempt ratio, p99, pool wait, queue age. |
| Dependency returning 5xx | Retry policy and circuit breaker | Retry budget, breaker transitions, downstream QPS. |
| One replica stops | Traffic redistribution and capacity headroom | Load on remaining replicas, error rate, failover time. |
| Database lock/slow queries | Shared pool, queue buildup | Lock wait, connection wait, per-endpoint latency. |
| Cache unavailable | Fallback stampede | Source QPS, fallback concurrency, cache recovery. |
| Worker restart | Redelivery and duplicate side effects | Message IDs, ack/commit order, idempotency results. |
| Region/zone failure | Common dependencies and recovery capacity | Traffic paths, dependency placement, RTO/RPO. |

### 12.3 Guardrails and Stop Conditions

Before running, define:

- Scope of services, regions, tenants, and allowed targets.
- Fault intensity and duration.
- Error rate, p99, queue age, resource pressure, and data correctness thresholds.
- Conditions for automatically removing the fault or halting the experiment.
- Who has stop authority and the recovery procedure.

If data invariants break, blast radius exceeds scope, or data stores hit safety thresholds, halt the experiment and recover. Do not continue simply to watch a larger failure unfold.

## 13. Measuring Amplification and Containment Effectiveness

Compare the same trigger before and after improvements using these metrics:

- **Attempt amplification:** physical calls divided by logical operations.
- **Queue growth:** arrival rate minus completion rate, and oldest age.
- **Blast radius:** number of affected services, tenants, regions, or business flows.
- **Resource pressure:** pool wait, CPU throttling, memory pressure, and in-flight work.
- **Recovery time:** time from trigger to business recovery, including backlog drain.
- **Data impact:** missing, duplicate, unknown, and state mismatches.
- **SLO impact:** error budget consumed and violation duration.

Do not rely on a single composite metric if it hides corrupted data or impact on a small but critical user group. Reports should include absolute counts, rates, measurement windows, and affected cohorts.

## 14. Writing a Verifiable RCA Report

A concise yet useful report can follow this structure:

```text
Incident:
  Service / environment:
  Start / end time:
  User and business impact:

Observed facts:
  Timeline:
  Metrics and traces:
  Data reconciliation:

Causal explanation:
  Trigger:
  Latent conditions:
  Propagation path:
  Amplifiers:
  Detection / response gaps:

What limited impact:
  Existing safeguards:

Unknowns and limitations:
  Missing evidence:
  Alternative hypotheses:

Corrective actions:
  Prevent / detect / contain / recover:
  Owner / due date:
  Verification test and success metric:
```

State certainty levels clearly. If multiple hypotheses remain open, document them instead of forcing a single conclusion. Exclude secrets, tokens, private keys, and unnecessary personal data from reports.

## 15. Common RCA Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Finding only a single trigger | Misses conditions that spread or prolonged the incident. | Separate triggers, latent conditions, propagation, and amplifiers. |
| Blaming an individual | Fails to explain why the system allowed a mistake to cause large impact. | Analyze guardrails, permissions, processes, and feedback loops. |
| Treating correlation as causation | Fixes the wrong component or yields ineffective controls. | Build timelines, mechanisms, and test hypotheses experimentally. |
| Relying purely on log timestamps | Misorders events due to clock skew or log delay. | Use traces, sequences, transaction IDs, and clock offsets. |
| Looking only at HTTP errors | Misses bad data, duplicates, or backlogs. | Reconcile business ledgers and side effects. |
| Using only 5 Whys | Misses branching causes or multi-component interactions. | Combine with dependency graphs, fishbone diagrams, and fault trees. |
| "Increase capacity" actions | Fails to fix retries, queues, or resource leaks driving amplification. | Define mechanisms and verification metrics for every action. |
| Closing RCA when outage ends | Overlooks backlogs, unknown data, and long-term action items. | Close only with recovery proof and owners for residual risks. |

## 16. Pre-Acceptance RCA Checklist

- [ ] Timeline includes incident, detection, response, and recovery milestones.
- [ ] Triggers are separated from contributing conditions and amplifiers.
- [ ] Dependency graph and propagation paths are documented.
- [ ] Key conclusions are backed by logs, metrics, traces, or data.
- [ ] Correlations and unproven hypotheses are clearly labeled.
- [ ] Retries, timeouts, queues, pools, and shared dependencies are evaluated where relevant.
- [ ] Blast radius covers availability, data, and business impact.
- [ ] Confirmed/unknown and missing/duplicate transactions are reconciled.
- [ ] Detection gaps and response times are analyzed.
- [ ] Action items cover prevent, detect, contain, or recover.
- [ ] Each action has an owner, deadline, and verification metric/test.
- [ ] Reliability tests include guardrails and can reproduce hypotheses within safe bounds.

## Conclusion

Root cause analysis must explain both the initiating event and the conditions that caused the incident to spread. Build timelines and dependency graphs from evidence, separate triggers from latent conditions and amplifiers, test causation rather than relying on correlation, and cross-check both SLIs and business data. RCA drives lasting improvement only when every action has an owner and is verified by reliability tests demonstrating reduced blast radius, resource pressure, data impact, or recovery time under defined conditions.
