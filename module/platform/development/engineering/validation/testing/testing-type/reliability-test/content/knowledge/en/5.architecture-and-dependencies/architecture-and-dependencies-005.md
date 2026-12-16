# Serial, Parallel, and Redundant Relationships in Processing Flows

## Objectives

A business journey often passes through many components: gateways, application services, databases, caches, message brokers, workers, and external providers. How components depend on one another determines whether a localized failure disrupts the entire journey.

Three common architectural relationship patterns are:

- **Serial:** the next step requires the output of the previous step. An unavailable critical component can halt the entire flow.
- **Parallel:** multiple branches execute concurrently. The final outcome depends on whether all branches, a subset of branches, or only one branch is required.
- **Redundancy:** multiple components or paths can substitute for one another when one fails. Redundancy effectiveness depends on detection, switchover, data synchronization, and avoiding common-mode failures.

This lesson belongs to the **Architecture and Dependencies** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. Its goal is to read dependency structures in a processing flow, identify components on the critical path, understand how errors propagate, and design tests for serial, parallel, and redundant branches. It also connects architectural topology to SLIs/SLOs, fault injection, failover, and recovery evidence.

## 1. Modeling Processing Flows Before Testing

Before choosing fault injection scenarios, describe the business journey from entry point to final outcome. A component diagram listing only service names is insufficient; it must capture call order, data passed, dependency conditions, and behavior when a step fails to complete.

Example order flow:

~~~text
Buyer
   |
   v
API Gateway
   |
   v
Order Service
   |
   +----> Inventory Service
   |
   +----> Payment Service
   |
   v
Order Database
   |
   v
Confirmation Event -> Message Broker -> Notification Worker
~~~

The diagram above only shows the main components; it does not clarify whether inventory and payment run sequentially or in parallel, whether writing the order happens before or after payment, or whether notification is a precondition for confirming the order. Those details determine what a failure means.

For each step, record:

- **Inputs:** requests, events, records, or results from the preceding step.
- **Outputs:** data or state required by the subsequent step.
- **Invocation style:** synchronous, asynchronous, event-driven, polling, or batch.
- **Completion condition:** successful response, data commit, message ACK, or final business state.
- **Deadline:** maximum time the step is allowed to consume.
- **Error policy:** retry, fallback, rejection, wait, compensation, or failover.
- **Business impact:** what happens if the step fails to complete or its output is untrustworthy.

A good dependency map also captures dependency direction. If Order Service calls Payment Service, Order Service depends on Payment Service's responsiveness. If Payment Service in turn calls an external verification service, incidents can propagate across multiple layers.

### Distinguishing Direct and Indirect Dependencies

- **Direct:** components called or accessed immediately within the current step, such as an API calling a database.
- **Indirect:** components sitting behind another dependency, such as an API calling Order Service, which then calls Payment Service.
- **Shared infrastructure:** DNS, networks, identity providers, secrets services, storage, or container platforms that can affect multiple branches simultaneously.

Do not list only services inside a single repository. Dependencies may lie outside organizational boundaries or outside the team's control, yet still impact the journey's SLIs.

## 2. Serial Relationships: One Critical Step Blocks the Entire Flow

### Characteristics

In a serial relationship, the next step can proceed only after the previous step returns the required result. For example:

~~~text
Request
   |
   v
Authenticate
   |
   v
Validate input
   |
   v
Read account
   |
   v
Authorize transaction
   |
   v
Commit transaction
   |
   v
Return result
~~~

If a mandatory step fails, the entire request may fail. If each step takes processing time, the flow's total latency is typically the sum of step durations plus orchestration overhead:

\[
T_{\text{flow}} = \sum_{i=1}^{n} T_i + T_{\text{overhead}}
\]

Where \(T_i\) is the duration of each serial step. The overall flow deadline must be large enough for required steps while remaining within user-acceptable limits.

### Reliability of a Serial Chain

If all steps are mandatory and failure events are independent, the success probability of the chain can be estimated as the product of each step's success probability:

\[
R_{\text{series}} = \prod_{i=1}^{n} R_i
\]

Illustrative example: a journey has three mandatory dependencies, each with a 99.9% response probability over the same window and under the same definition. Assuming independence, the chain reliability is:

\[
0.999 \times 0.999 \times 0.999 \approx 99.7003\%
\]

This demonstrates that multiple mandatory dependencies can reduce overall reliability below that of any individual component. However, multiplication is only an approximate model under independence assumptions and consistently measured rates. If components share a network, zone, or identity provider, failures are correlated and simple multiplication may be overly optimistic.

### Identifying the Critical Path

The critical path is the sequence of steps determining the earliest time to complete a flow. In a workflow combining serial and parallel steps, the critical path consists of serial steps plus the slowest parallel branch at synchronization points.

A dependency may consume little CPU yet still sit on the critical path if every transaction must wait on it. For example, an external authentication service takes only 100 ms under normal conditions, yet when it slows to 5 seconds, every payment operation stretches out.

To determine the critical path:

1. Record steps and dependency relationships.
2. Measure per-step durations using traces or reliable timestamps.
3. Identify which points must wait for which results.
4. Compute remaining deadline as requests pass through each step.
5. Slow down or stop individual dependencies and observe effects on total latency.
6. Verify whether any step outside the critical path still exhausts resources needed by the critical path.

### Risks of Serial Relationships

- One unavailable mandatory dependency fails the entire flow.
- Per-step timeouts accumulate beyond the overall deadline.
- Retries across multiple layers multiply call volume exponentially.
- One slow dependency holds connections or threads, affecting other steps as well.
- One step commits its result while a subsequent step fails, leaving incomplete business state.
- No mechanism exists to query outcome when a response is lost after commit.

### Design and Testing Measures

- Propagate deadlines or remaining time across layers.
- Set timeouts matching each dependency's characteristics.
- Bound retries and use backoff with jitter.
- Ensure idempotency for operations with side effects.
- Define intermediate states and compensation mechanisms for multi-step workflows.
- Create SLIs for individual dependencies and the full journey.
- Use traces to pinpoint slow steps rather than viewing only aggregate latency.

For example, if a transaction has a 2-second deadline and already spent 1.4 seconds across the gateway, authentication, and account read, the write step only has 600 ms left. Do not allow the write step to wait another 2 seconds when the caller's deadline has already expired; propagate the remaining deadline or an explicit time budget.

## 3. Parallel Relationships: Multiple Branches Contribute to One Outcome

### Characteristics

In parallel flows, multiple branches are triggered concurrently. How the system aggregates results determines completion conditions.

~~~text
                  +--> Check inventory --+
Request -> Order -+                       +--> Aggregate -> Result
                  +--> Calculate shipping+
                  |                       |
                  +--> Validate promotion+
~~~

If the system needs results from all branches, completion time is typically governed by the slowest branch:

\[
T_{\text{parallel-all}} \approx \max(T_1, T_2, \ldots, T_n) + T_{\text{overhead}}
\]

Running in parallel can lower latency compared to serial calls, yet widens the failure surface: every branch can fail or return bad results. If all branches are mandatory and independent, the aggregator's success probability is also the product of the branches' success probabilities.

If only a subset of branches or a minimum result count is needed, completion conditions change. For example, a dashboard may display data from 3 out of 4 sources and flag the missing source; a quorum process may only need enough replicas to confirm.

### Common Aggregation Policies

| Policy | Completion condition | Risks to test |
|---|---|---|
| All-of | All mandatory branches succeed | One failing branch fails the entire flow |
| Any-of | Only one branch needs to succeed | Result may vary depending on the winning branch |
| At-least-k | At least k branches succeed | Missing branches may affect freshness or accuracy |
| Best-effort | Return results from available branches, mark missing ones | Users may mistake partial results for complete ones |
| First-success | Pick first valid result | Slow branches may keep running and consuming resources |
| First-response | Pick first response regardless of quality | May pick error or stale data if content is not validated |

Do not use the word "parallel" as if every branch plays the same role. Explicitly document mandatory branches, optional branches, count thresholds, and how late results are handled.

### Fan-Out and Fan-In

**Fan-out** occurs when one request splits into multiple calls or tasks. **Fan-in** occurs when results are collected to produce a combined outcome.

Fan-out amplifies internal request volume. If an API receives 100 requests/second and each creates 10 calls to dependencies, the system can generate roughly 1,000 downstream calls/second before even counting retries. This load must be factored into capacity planning and overload testing.

Fan-in needs to define:

- Maximum wait time per branch.
- Minimum branches required to return a response.
- How missing or stale data is flagged.
- Whether remaining branches are canceled once enough results arrive.
- Whether canceled branches actually stop work or keep running on the server.
- How to prevent one slow branch from exhausting aggregation resources.

### Example: Customer Profile Page

A page displays profile, balance, transaction history, and product recommendations. Profile and balance may be mandatory; recommendations are optional. If the recommendation service slows down, the page should still render vital financial info within the set deadline while noting that recommendations are unavailable.

In test design, distinguish:

- Mandatory branch fails: journey may need to fail or return a controlled status.
- Optional branch fails: journey can succeed in degraded mode.
- Branch returns stale data: acceptable for recommendations, unacceptable for balance.
- Branch returns late result: are results arriving after the page completes safely ignored?

## 4. Redundant Relationships: Multiple Components Can Substitute for One Another

### Concept

Redundancy provides multiple instances, replicas, network paths, deployment zones, or providers so the system keeps operating when one component fails.

Redundancy can exist at multiple layers:

- Multiple application instances behind a load balancer.
- Database primary and replicas.
- Multiple broker nodes or partition replicas.
- Dual network paths or dual zones.
- Multiple DNS resolvers or endpoints.
- Primary and alternative providers.
- Multiple workers handling the same task type.

Having multiple components does not automatically equal useful redundancy. They must have enough capacity, data, and access rights to replace one another; detection and switchover mechanisms must work; and nodes must not share a common failure capable of taking down the whole group.

### Active-Passive Model

In active-passive, one component serves primary traffic while the other stays idle or synchronized to take over.

~~~text
Traffic -> Load Balancer -> Primary
                            |
                            | replication / state sync
                            v
                         Standby

When primary fails:
Traffic -> Load Balancer -> Standby (promoted)
~~~

Verify:

- Does standby have adequate resources and configuration?
- How up to date is data synchronization?
- Do detection and promotion times stay within RTO?
- Is the old primary prevented from continuing writes after standby is promoted?
- Can clients reconnect and handle in-flight requests safely?
- When primary returns, is data synchronized and failback controlled?

Active-passive is often easier to reason about, yet standby may remain untested under real load. Without periodic rehearsals, configuration or permission bugs may only surface during an actual failover.

### Active-Active Model

In active-active, multiple components serve traffic simultaneously. It can be deployed within one region or across multiple regions.

~~~text
                 +--> Instance A
Traffic -> LB ---+
                 +--> Instance B
                 |
                 +--> Instance C
~~~

Verify:

- Does the load balancer distribute traffic accurately and remove unhealthy nodes?
- Can each node absorb the extra load when another node drops?
- Are sessions, caches, and shared state handled properly?
- Do concurrent writes cause conflicts or lost updates?
- Does one slow node drag down overall requests if another node could be chosen?
- Does removing and re-adding a node to the pool cause flapping?

Active-active improves instance fault tolerance, yet does not automatically solve data failures, shared dependencies, or shared failure zones.

### Estimating Reliability of a Redundant System

If two components have the same availability probability \(R\), independent failures, and only one needs to work, the ideal reliability of a parallel configuration is:

\[
R_{\text{parallel}} = 1 - (1-R_1)(1-R_2)
\]

If \(R_1 = R_2 = 0.99\), the ideal model yields:

\[
1 - (0.01 \times 0.01) = 0.9999
\]

However, this figure holds only under strong assumptions: independent failures, instantaneous and flawless switchover, zero common-mode failures, no capacity shortfalls, and always-usable data state. In practice, account for:

- Common failures from shared zones, power, networks, DNS, or configurations.
- Both replicas receiving corrupt data together.
- Standby lacking sufficient capacity.
- Slow failover or undetected failures.
- Split-brain or write-authority conflicts.
- Data not yet replicated before primary loss.
- Failback procedures causing a second outage.

Therefore, never treat ideal redundancy formulas as proof that a system meets SLOs. Rehearse switchovers and reconcile actual data.

## 5. Data Redundancy, Quorum, and Consistency Limits

Application redundancy and data redundancy are two distinct problems. Many application instances may share a single database; when the database fails, all instances still lose write capability.

### Replicas and Replication Lag

Replicas can be updated synchronously or asynchronously:

- **Synchronous replication:** a transaction is confirmed only after replica confirmation conditions defined by the protocol are met. This can raise write latency yet narrows the window of potential data loss.
- **Asynchronous replication:** the primary can confirm before replicas receive all data. This reduces latency yet risks losing the most recent writes if the primary fails.

Read the exact semantics of the specific system. "Has replicas" does not mean data has been fully copied at the moment a success response returns.

Metrics to observe:

- Replication lag over time.
- Transactions confirmed yet absent on replicas.
- Time for replicas to catch up after load spikes or node recovery.
- Data consistency after promotion.
- Behavior when reading from replicas before data is fresh.

### Quorum

Some distributed systems require a minimum number of nodes to confirm before deciding writes or reads. With \(N\) replicas, a system may require write quorum \(W\) and read quorum \(Q\). In some designs, \(W + Q > N\) ensures read and write node sets overlap, yet actual consistency still depends on protocol, versioning, conflict resolution, and failure models.

Do not deduce that every quorum configuration delivers strong consistency solely from adding counts. Understand the specific semantics of the datastore or consensus protocol.

Test scenarios should include:

- Losing one node while retaining quorum.
- Losing multiple nodes and losing quorum.
- Network partitions preventing node groups from communicating.
- Slow replicas or replicas returning stale data.
- An old node rejoining with stale data and an old epoch.
- Both sides attempting to continue writes under split-brain.

Pass criteria must define how the system chooses to continue, reject, or switch to read-only; how data is preserved; and what behavior is acceptable to users.

## 6. Common-Mode Failures and Independent Failure Domains

Redundancy works only when components cannot be taken down together by a single cause. If two instances sit on the same host, same rack, same zone, or share a bad config, independence is lower than assumed.

### Failure Domains

A failure domain is the scope of resources or infrastructure exposed together to a single incident. Examples:

- Process or container.
- Host or virtual machine.
- Rack or network cluster.
- Availability zone.
- Region.
- Cloud provider or external service.
- Shared control plane or configuration system.

Spreading instances across multiple failure domains reduces common failures, yet adds network, synchronization, and operational complexity. Weigh costs against business requirements.

### Common-Mode Failures

A common failure can stop all copies or cause all copies to return bad data together. Examples:

- A misconfiguration deployed simultaneously across all instances.
- Shared DNS or identity provider becoming unavailable.
- A schema-breaking migration running across all replicas.
- An expired credential locking every region out of a dependency.
- A corrupt event replicating to all nodes.
- A software bug in the same version crashing every instance.

To mitigate common-mode failures, use independent failure domains, staged rollouts, config validation, canaries, isolated backups, independent permissions, and rehearsed recovery procedures. However, these safeguards must be verified against the real architecture.

### Testing Common-Mode Failures

Do not stop only one instance. Test faults at shared layers such as DNS, network policy, secrets, identity, storage, or control plane in a controlled test environment. Define blast-radius bounds and recovery steps beforehand.

If a real failure domain cannot be tested, document what was simulated and the limits of conclusions. Simulating a subnet disconnect does not by itself prove resilience to losing an entire region.

## 7. Fallbacks and Degraded Mode in Dependency Relationships

A fallback is an alternative behavior when a primary dependency fails to respond. Degraded mode is a state where the system continues offering partial functionality with intentionally bounded quality or data.

Examples:

- Recommendation service unavailable; product page still displays main info.
- Cache fails; application reads from database while capping concurrency to avoid overload.
- Notification provider fails; messages are held in a queue for later delivery.
- One zone unavailable; traffic shifts to remaining zones with capacity limits.
- An analytics data source is slow; dashboard shows a timestamp and stale-data status.

Fallbacks must be designed around business logic. Never return default placeholder values for critical data such as balances, payment status, or inventory if that value could mislead users into wrong actions.

### Questions to Answer

1. Which dependencies are mandatory and which are degradable?
2. Where does fallback data come from, and how fresh is it?
3. Does the substitute behavior preserve business invariants?
4. Do users know results are partial or stale?
5. When the primary dependency recovers, how are data and backlogs synchronized?
6. Is flapping between primary and fallback prevented?

### Testing Fallbacks

- Inject faults at the primary dependency and confirm the fallback triggers under the right conditions.
- Verify mandatory branches still meet criteria; optional branches are marked missing.
- Check fallback data scope and freshness.
- Ensure the fallback creates no duplicate side effects.
- Restore the primary dependency and verify return to normal mode.
- Measure recovery time, backlog, and residual data drift.

A fallback does not always keep SLIs passing. If an SLI demands exact and complete data, returning stale data may still count as a bad event even if the API responds fast. Define separate SLIs for degraded mode if the business accepts it.

## 8. Deadlines, Timeouts, and Time Budgets in Multi-Dependency Flows

When a journey passes through multiple steps, each dependency consumes part of the time budget. Without end-to-end deadline management, individual steps can each wait out their own timeouts, pushing total latency far beyond what users tolerate.

For example, a journey with a 3-second deadline:

| Step | Target budget |
|---|---:|
| Gateway and authentication | 200 ms |
| Read cart | 300 ms |
| Check inventory | 500 ms |
| Payment | 1,200 ms |
| Save order and confirm | 500 ms |
| Orchestration headroom | 300 ms |
| Total | 3,000 ms |

This is an illustrative allocation, not a default setting. Use real latency distributions and business priorities to set budgets.

A parallel branch can run concurrently with other branches, yet the aggregation point must still wait per policy. If all branches are mandatory, the deadline must accommodate the slowest branch plus overhead. If only some branches are needed, the system can return early once criteria are met and cancel or ignore the rest.

### Practical Rules

- Propagate remaining deadlines across services.
- Set timeouts less than or equal to the remaining budget.
- Do not start a retry if insufficient time remains for a meaningful attempt.
- Bound concurrency and queue wait times.
- Cancel unneeded work when protocols support cancellation.
- Verify whether cancellation propagates to servers and dependencies.
- Measure both caller wait time and how long the server keeps processing after the caller times out.

A client-side timeout does not automatically stop server-side execution. If the server continues executing a transaction after the caller has retried, two side effects can occur. Therefore, evaluate cancellation and idempotency together.

## 9. Designing a Test Matrix by Topology

A test matrix covers serial, parallel, and redundant relationships instead of testing only individual components in isolation.

| Topology or scenario | Injected fault | Behavior to verify | Evidence |
|---|---|---|---|
| Serial chain with mandatory dependency | Stop one dependency | Flow stops cleanly, timeouts honor deadline | Request results, traces, error ratio |
| Serial chain with slow dependency | Increase latency at one step | Deadlines and retries do not blow the budget | p95/p99, timeouts, retry counts |
| Parallel all-of branches | One branch fails | Aggregator returns accurate status, no false success | Branch results, aggregate status |
| Parallel best-effort branches | Optional branch times out | Returns valid data and indicates missing parts | Response contract, freshness, traces |
| High-load fan-out | Increase branch count or concurrency | Load does not amplify past limits | Downstream QPS, pool saturation |
| Active-passive | Stop primary | Promote standby, preserve data within RPO | Failover timeline, data reconciliation |
| Active-active | Stop or slow down one node | Traffic redistributes and remaining capacity suffices | Load distribution, success ratio |
| Replica lag | Slow down replication | Reads/writes obey consistency policy | Replication lag, versions, read results |
| Common-mode failure | Break a shared dependency | Detect blast radius and degraded behavior | Dependency map, alerts, journey SLIs |
| Fallback | Break primary source | Fallback triggers properly and safely | Fallback events, data source, business invariants |

You do not need to run every fault combination at once. Start with single faults to understand responses; then pick combinations based on risk and likelihood. For example, combining a slow dependency with a retry storm may matter far more than combining two rare unrelated faults.

## 10. Practical Example: Evaluating an Ordering Architecture

Suppose an ordering flow has this structure:

~~~text
                     +--> Inventory (required) --+
Client -> Order API -+                            +--> Commit order
                     +--> Payment (required) ----+
                     |
                     +--> Recommendation (optional)

Commit order -> Event Broker -> Notification Worker
~~~

The team determines:

- Inventory and Payment are mandatory branches to confirm an order.
- Recommendation is an optional branch; its failure must not block ordering.
- Notification is an asynchronous task after the order commits.
- Event broker must guarantee events are stored durably per system commitments.
- A transaction carries an idempotency key to prevent duplicate orders or charges on retry.

### Test Hypotheses

**Hypothesis 1:** When Recommendation times out, the ordering journey still completes and the response indicates recommendations are unavailable.

**Hypothesis 2:** When Payment fails slowly (fail-slow), the overall deadline is preserved; retries are bounded and create no duplicate charges.

**Hypothesis 3:** When an Order API instance stops after commit but before returning a response, the client can query status with the idempotency key and does not create a second order.

**Hypothesis 4:** When a broker node goes down, durably confirmed events are not lost beyond agreed limits; notification tasks can be safely reprocessed.

**Hypothesis 5:** When the Inventory replica lags, the system does not use data staler than policy permits to confirm orders.

### Metrics and Evidence

| Metric | Purpose |
|---|---|
| Order journey success ratio | Measures final buyer outcome |
| p95/p99 order latency | Measures journey completion time |
| Payment timeout and retry rate | Detects slow dependencies and retry amplification |
| Inventory freshness/replication lag | Verifies inventory data is fresh enough |
| Duplicate order/payment count | Verifies idempotency |
| Event publish/consume lag | Evaluates asynchronous path |
| Failover duration | Measures switchover time |
| Backlog age after recovery | Verifies catch-up capability after incidents |

Results must be reconciled against orders, payment references, inventory records, and published events. Looking solely at API responses or running pod counts is insufficient to confirm the entire journey is reliable.

## 11. Connecting to SLIs/SLOs, RTO, and RPO

An **SLI (Service Level Indicator)** measures a service attribute. An **SLO (Service Level Objective)** sets a target for an SLI within a specific scope and measurement window.

Topology shapes how SLIs are defined:

- For serial chains, measure each dependency's success rate and overall journey completion rate.
- For parallel branches, measure per-branch rates, aggregation-criteria satisfaction rate, and partial-result rate.
- For redundancy, measure failure detection time, switchover duration, request success rate during switchover, and post-switchover data consistency.

Never mechanically add or multiply SLIs if denominators, measurement windows, and failure correlations differ. Architectural reliability formulas are analytical models; real conclusions require empirical metrics and tests.

**RTO (Recovery Time Objective)** is the target time to restore a defined feature after an incident. **RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as a data time window.

For redundant architectures:

- RTO covers detection, decision, promotion/rerouting, reconnection, and journey verification.
- RPO depends on replication method, write confirmation timing, and protected data scope.
- Fast failover does not mean RPO is met; standby may run yet lack the latest data.
- Complete replicas do not mean RTO is met; detection or switchover may be too slow.

To verify, record timestamped timelines, pre-incident transaction IDs, role-switch events, post-switchover request outcomes, and reconciled data. The RTO end marker should be when minimal business functionality succeeds, not merely when a new node reports healthy.

## 12. Evidence and Pass/Fail Criteria

Each topology test should save:

- Flow diagram and tested dependency versions.
- List of mandatory, optional, and redundant components.
- Timeout, deadline, retry, circuit breaker, and quorum configurations.
- Load, data, concurrency, and run duration.
- Fault, scope, start time, and end time.
- Metrics before, during, and after the fault.
- Logs/traces keyed by request, task, and journey ID.
- Data reconciliation results, versions, and business side effects.
- Timeline of failover, recovery, and backlog drain.
- Test limitations and unverified risks.

A scenario passes only when:

1. The flow responds according to defined serial, parallel, or redundancy policies.
2. Deadlines and SLIs meet thresholds within the test scope.
3. Optional branches degrade gracefully; mandatory branches produce no false successes.
4. Retries, redeliveries, and switchovers create no duplicate business side effects.
5. Data is preserved according to defined invariants and RPO.
6. The system recovers and drains backlogs within acceptable time.
7. Evidence suffices for others to trace and reproduce the test.

If a branch was unobserved or post-failover data was not reconciled, do not mark the entire test as passed simply because the endpoint responded successfully.

## 13. Common Mistakes

**Listing services without describing dependency relationships.** You must know which step waits on which, which branches are mandatory, and what conditions permit completion.

**Assuming all parallel branches are independent.** They may share DNS, databases, networks, or identity providers. A common failure can fail all branches together.

**Assuming multiple replicas automatically deliver high reliability.** Replicas can fail together, lack capacity, lag, or fail to promote. Rehearse failover and reconcile data.

**Measuring only per-service latency.** Users experience total journey time. Measure the critical path and fan-in time waiting on the slowest branch.

**Not bounding fan-out.** One request generating many internal calls can amplify load and overload the system. Check concurrency, admission control, and downstream capacity.

**Returning unsafe default fallback data.** Fallbacks must uphold business invariants and clearly indicate missing or stale data.

**Skipping failback testing.** Switching to standby cleanly does not prove returning to primary is safe. Have a dedicated test or document the limitation.

**Checking only node health after failover.** Execute business transactions and check write authority, data, queues, and backlogs.

**Treating probability formulas as real-world guarantees.** Series/parallel formulas rely on assumptions of independence and flawless switchover. State assumptions explicitly and verify empirically.

## 14. Dependency Relationship Test Design Checklist

- [ ] Business flows and dependency maps show call order, parallel branches, and redundant paths.
- [ ] Direct, indirect, and shared infrastructure dependencies are identified.
- [ ] Mandatory, optional, and replaceable components are classified.
- [ ] Critical path and overall deadline are defined.
- [ ] Fan-out, fan-in, and result aggregation conditions are documented.
- [ ] Timeouts, retries, idempotency, cancellation, and circuit breakers are addressed.
- [ ] Active-passive or active-active models have switchover and failback criteria.
- [ ] Failure domains and common-mode failures have been evaluated.
- [ ] Replication lag, quorum, consistency policies, and write authority are specified where relevant.
- [ ] Fallbacks and degraded modes do not violate business invariants.
- [ ] Risk-based scenarios exist for both single faults and fault combinations.
- [ ] SLIs/SLOs, RTO/RPO, and pass/fail criteria are tied to journeys.
- [ ] Evidence includes metrics, logs, traces, timelines, and data reconciliation.
- [ ] Limitations and unverified risks are documented.

Understanding serial, parallel, and redundant relationships helps teams identify where errors can propagate, which branches determine outcomes, and which mechanisms actually sustain service. When topology is connected to deadlines, SLIs/SLOs, fault injection, and data reconciliation, reliability testing can evaluate the behavior of the entire business flow rather than merely confirming individual components are running.
