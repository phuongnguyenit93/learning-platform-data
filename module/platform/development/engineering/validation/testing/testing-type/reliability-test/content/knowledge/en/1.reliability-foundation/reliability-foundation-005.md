# Relationship Between Functional Correctness and Behavior During Incidents

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish functional correctness under normal conditions from reliability when the system encounters faults.
- Identify business invariants that must be preserved when dependent services are slow, unavailable, returning stale data, or overloaded.
- Design test scenarios combining fault injection, long-running tests, failover, and recovery.
- Select SLIs/SLOs reflecting actual business outcomes, while verifying RTO, RPO, and data consistency after incidents.

## 1. Functional Correctness Must Still Hold When the System Encounters Incidents

Functional testing typically verifies that valid inputs produce correct outputs per specification. For example, when a customer orders an in-stock item and payment succeeds, the system creates an order with the exact quantity, price, and status.

Reliability testing extends that question: what happens if the database is slow, the payment gateway times out, a deployment zone loses connectivity, queues grow rapidly, or a node stops abruptly? The system may temporarily reduce serving capacity, yet must still protect data and committed business rules.

An HTTP `200 OK` response is insufficient to prove a request succeeded. If an order-creation request returns `200` yet records the order twice, drives inventory negative, or charges the customer twice, the system has handled functionality incorrectly under fault conditions. Similarly, a service may still answer requests yet return data stale enough to cause wrong business decisions.

Therefore, reliability test results must evaluate the following dimensions simultaneously:

| Dimension | Question to Verify | Example Evidence |
| --- | --- | --- |
| Functional correctness | Are results and business states accurate? | An order does not transition to `PAID` without payment confirmation. |
| Continuity | Does the service continue serving permitted functions? | Reading product details still works when the recommendation service fails. |
| Consistency and durability | Is confirmed data free from loss, duplication, or contradiction? | No two charge transactions exist for the same request ID. |
| Recoverability | Once the fault is removed, do the service and data return to a valid state? | Queues drain, records reconcile, and SLOs recover. |

Reliability does not mean every feature must always work regardless of circumstances. The system may reject an unsafe operation, return a retryable error, or transition a request to a pending state. What matters is that such behavior is predefined, clearly bounded, and does not break business invariants.

## 2. Defining Behavioral Contracts Under Faults

Before creating tests, describe how each component responds to common failure modes. Behavior under faults should not be left to chance by networking libraries or default settings.

| Scenario | Behavior to Verify | Functional Risks to Eliminate |
| --- | --- | --- |
| Dependency times out | Stop waiting within bounds, return indeterminate status or retryable error per contract. | Treating an uncertain operation as succeeded; retrying and causing duplicate side effects. |
| Dependency returns `5xx` errors | Apply bounded retries, backoff, and jitter if the operation is safe to retry. | Unbounded retries increasing load or amplifying the incident. |
| Loss of connectivity between services | Use timeouts, circuit breakers, or queues appropriately; clearly signal affected functionality. | Hanging requests, half-completed business state, or losing confirmed requests. |
| Stale data or slow replica sync | Apply consistency policy aligned with business needs; reject decisions when data is insufficiently trustworthy. | Using stale inventory to oversell or overwriting newer updates. |
| Resending the same request | Recognize idempotency keys or transaction IDs for safe handling. | Creating multiple orders, double-charging, or issuing duplicate access grants. |
| Overload | Concurrency limits, backpressure, bounded queuing, or fail-fast rejection. | Unbounded queue growth, resource exhaustion, and crashing dependent services too. |
| Node or zone failure | Shift traffic to healthy components and verify state post-switchover. | Losing confirmed requests, conflicting concurrent writes, or serving from invalid data copies. |

A fault contract should specify at minimum: possible error types, maximum wait time, retry count, return status, how callers proceed, side effects that may have occurred, and how uncertain outcomes are reconciled.

### Graceful Degradation

A system can continue providing core functions when auxiliary functions fail. For example, a product page still displays prices and item details when the recommendation service goes down. This is graceful degradation if displayed data remains accurate and users are informed appropriately.

Not every function can rely on fallback data. If the inventory service does not answer, a sales system may need to refuse order confirmation rather than assuming stock is available. If the payment service times out, the right status might be `PAYMENT_PENDING` or `PAYMENT_UNKNOWN` until reconciliation completes, rather than immediately transitioning to `PAID` or concluding with certainty that payment failed.

## 3. Starting from Business Invariants

A business invariant is a condition that must always remain true whether the system operates normally or is recovering. This is the basis for writing assertions in reliability tests. Invariants must be concrete, observable, and verifiable against final stored data.

For an ordering workflow, invariants might include:

1. One idempotency key creates at most one business order.
2. A payment transaction is marked successful only after confirmation evidence from the payment provider.
3. Total reserved or sold quantity never exceeds inventory policy.
4. An order does not revert from a terminal state back to an earlier state without a defined compensation workflow.
5. Each business event is processed per chosen semantics; if the system permits at-least-once delivery, consumers must tolerate duplicate events.
6. Every confirmed successful operation survives failover within the committed RPO bound.

For example, order states might be modeled as follows:

```text
CREATED
   |
   v
INVENTORY_RESERVED
   |
   v
PAYMENT_PENDING ------> PAYMENT_UNKNOWN
   |                           |
   v                           v
PAID <------------------- RECONCILIATED
   |
   v
FULFILLMENT_PENDING

Failure branches may lead to CANCELLED or COMPENSATION_PENDING,
depending on whether inventory and payment have produced side effects.
```

The actual state diagram must follow the product's contract. The example above emphasizes that a timeout does not automatically mean payment failed: the provider may have processed the transaction while the response never reached our system. Hence, a reconciliation step is needed before retrying an operation that could charge funds.

When writing assertions, verify both synchronous responses and persisted state and side effects. A check that inspects only the response body will miss many distributed faults.

## 4. Using SLIs and SLOs to Measure Business Outcomes Too

An SLI (Service Level Indicator) is a metric measuring an aspect of service quality. An SLO (Service Level Objective) is the target set for that metric over a time period. For reliability testing, SLIs must reflect whether users receive accurate outcomes, rather than merely measuring whether processes stay alive or endpoints reply.

Useful SLIs:

| SLI | Suggested Measurement | Things to Watch For |
| --- | --- | --- |
| Accurate request success rate | Requests with accurate outcomes and durable persistence divided by total valid requests. | Do not count every `2xx` response as success if business state is wrong. |
| Latency | p50, p95, p99 percentiles from request receipt until contract outcome is returned. | Track dependency wait time and internal processing time separately. |
| Error rate by dependency | Timeouts, connection errors, error responses, or invalid results per dependency. | Distinguish application, network, and provider faults. |
| Consistency | Duplicate, missing, out-of-order, or mismatched records across data sources. | Reconcile even after the system has stabilized. |
| Recoverability | Service recovery time and lag to process backlogged work. | Do not stop measuring right when the endpoint replies again; verify data quality. |

Example SLI definition for order creation:

```text
SLI_correct_order =
  valid requests creating exactly one order with valid state and data
  -------------------------------------------------------------------
  total valid order-creation requests
```

Concrete SLOs must come from product or operations commitments. Do not assign one generic percentage to every system. A good SLO clearly defines request scope, measurement window, handling of excluded requests, and conditions for a request to count as successful.

During experiments, measure SLIs under normal state and during each incident type. Compare results against SLOs to see whether the system maintains commitments or needs to enter degraded mode. When using an error budget, relate error counts and degradation time to the remaining budget to decide risk tolerance for changes.

## 5. Designing Reliability Test Scenarios

A good scenario connects fault-triggering conditions, expected behavior, and verification evidence. It can be structured in the following order:

1. **Select business flow and invariants.** Identify user actions, input data, pre- and post-states, and forbidden side effects.
2. **Select dependency and failure mode.** For example: slow database, payment API timeout, broker pausing ingestion, losing a node, or high replica lag.
3. **Set experiment bounds.** Choose environment, traffic scope, duration, fault intensity, and stop conditions. Avoid letting experiments affect users or systems outside permitted boundaries.
4. **Record baseline.** Collect SLIs, load, latency, errors, queue length, and data state before injecting faults.
5. **Inject controlled faults.** Start with a narrow-scope single fault, then escalate intensity or combine faults if needed.
6. **Observe while fault is active.** Verify responses, state transitions, retries, circuit breakers, backpressure, logs, traces, and metrics.
7. **Remove fault and monitor recovery.** Measure recovery time, backlog draining, and stability after the system returns.
8. **Reconcile data and side effects.** Check for missing or duplicate records, uncertain transactions, unprocessed events, and business invariants.
9. **Save evidence.** Record experiment config, timestamps, correlation IDs, metrics, logs, traces, reconciliation queries, and pass/fail outcomes.

The matrix below illustrates how to turn a failure mode into concrete assertions:

| Scenario | Injected Impact | Expected Behavior | Pass Evidence |
| --- | --- | --- | --- |
| Payment timeout | Delay or drop responses from the provider. | Order enters pending/unknown state; no second charge when client retries. | Single transaction ID, reconciled state, no duplicate charges. |
| Slow database | Increase query latency past timeout threshold. | Requests finish within bounds; load does not grow unboundedly from retries. | p95/p99, connection counts, timeout rate, and valid final data. |
| Broker paused | Pause event ingestion or consumption. | Events are persisted or retried per design; backlog stays bounded and drains post-recovery. | No lost confirmed events, no duplicate side effects created. |
| Lagging replica | Introduce data replication lag. | Flows needing fresh data use an appropriate read source or reject unsafe actions. | No decisions based on stale data violating invariants. |
| Node stopped | Terminate one instance receiving traffic. | Traffic shifts to healthy nodes within bounds; in-flight requests resolve per contract. | Failover duration, error rate, no loss of confirmed writes. |
| Overload | Increase traffic or concurrency beyond normal capacity. | Backpressure or fail-fast rejection; service recovers when load drops. | No resource leaks, queues drain, and SLIs return to target. |

### Example: Order-Creation API When Payment Gateway Times Out

Suppose a client sends an order-creation request with a unique `Idempotency-Key`. The order service reserves inventory and then calls the payment gateway. The payment gateway processes the transaction, but the response is lost in transit.

An appropriate test needs to verify:

- The client receives a pending status or indeterminate result per contract; the system does not report paid without confirmation.
- When the client resends the same idempotency key, the system returns the same logical outcome or order ID without creating a new order.
- The service reconciles the transaction using the reference ID or idempotency key with the provider before deciding to retry.
- If payment succeeded, the order is consistently updated to paid status exactly once.
- If payment failed, the system executes the defined inventory-release or compensation workflow.
- Post-transaction events are not lost between the data write and message publish steps. If using a transactional outbox, verify outbox records are safely replayed.

Pseudocode illustrating key assertions:

```python
response = create_order(
    cart_id="cart-123",
    idempotency_key="request-abc",
)

assert response.status in {"PAYMENT_PENDING", "PAYMENT_UNKNOWN"}

retry_response = create_order(
    cart_id="cart-123",
    idempotency_key="request-abc",
)

assert retry_response.order_id == response.order_id
assert count_orders(idempotency_key="request-abc") == 1
assert count_successful_charges(reference="request-abc") <= 1

reconcile_payment(reference="request-abc")
assert order_state_is_consistent(response.order_id)
assert inventory_invariant_holds()
```

This is pseudocode; state names, APIs, and query methods must be replaced with the system's actual contract. What must be preserved is checking final outcomes after reconciliation, not just checking the first response.

## 6. Testing Data Consistency and Failover

Distributed systems often have multiple replicas or multiple state stores: primary database, read replicas, caches, brokers, and dependent services. When a component loses connectivity, replicas may temporarily diverge. Testing must determine which consistency level is required for each flow.

For critical data such as balances, access permissions, inventory, or payment states, define:

- **Authoritative data source:** which component determines the final state.
- **Acceptable lag:** how long users may see stale data and under what circumstances.
- **Concurrent write rules:** how conflicting updates are detected, rejected, or merged.
- **Duplicate and out-of-order event handling:** whether consumers are idempotent; whether older events can overwrite newer states.
- **Reconciliation:** how to find missing records, duplicate records, unfinished transactions, and lingering events.

In failover testing, observe both the switchover moment and post-switchover data. An endpoint responding again does not prove failover succeeded if confirmed writes were lost or the new replica holds inconsistent state.

RTO and RPO are two recovery criteria to distinguish:

- **RTO (Recovery Time Objective):** the target duration to restore the service after an incident. When measuring, define the incident start timestamp and the timestamp when the service meets committed serving conditions again.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically expressed as a time interval of data. When verifying, compare writes confirmed before the incident against data after recovery.

For example, if a service has an internal target RTO of 15 minutes and target RPO of 5 minutes, the test scenario must demonstrate actual recovery time does not exceed those limits and lost data stays within the RPO bound. These are illustrative figures; targets approved by the service owner must be used.

A post-failover verification process may include:

1. Record IDs and timestamps of transactions confirmed before the incident.
2. Execute failover via the intended operational mechanism.
3. Measure time until critical business flows serve again per contract.
4. Read back confirmed transactions and identify any records missing, duplicated, or in invalid states.
5. Reconcile across primary data, replicas, events, and related services.
6. Confirm backlogs drain, no out-of-order overwrites occur, and SLIs return to target.

Do not evaluate RTO solely by process startup time or when the load balancer marks a node healthy. The ending timestamp must reflect the ability to complete business transactions accurately and safely.

## 7. Long-Running Tests to Find Cumulative Faults

Long-running testing (soak or endurance testing) maintains load long enough to expose issues that do not appear in short tests. The goal is to observe whether reliability and functional correctness degrade over time.

Issues to monitor include:

- Memory, file handle, connection, or thread leaks causing gradual service degradation.
- Queues growing continuously because processing speed is lower than ingestion rate.
- Accumulated retries adding load onto an already weakened dependency.
- Expiring caches or slowly updating replicas producing inconsistent results.
- Scheduled jobs running twice, skipping runs, or reprocessing completed data.
- Excessive logs, metrics, or traces exhausting observability resources.
- Circuit breakers flapping open/closed, causing traffic oscillation and unstable user outcomes.

During a long-running test, include periodic checkpoints: accurate success rate, latency, resources, queue length, retry rate, pending transaction count, and data invariants. A brief fault can be injected mid-run to verify the system recovers without leaving cumulative errors behind.

Passing criteria are not merely that the process stays running until test end. The system must keep SLIs within defined thresholds, show no abnormal resource growth, accumulate no unprocessable backlog, and produce no data discrepancies across multiple cycles.

## 8. Evaluating Results and Archiving Evidence

A reliability test result should clearly distinguish three categories:

- **Correct during fault:** returned behavior, states, and side effects follow contract while the fault is active.
- **Correct after recovery:** data is reconciled, backlogs drain, side effects complete or compensate, and SLIs return to target.
- **Within committed bounds:** outage duration, latency, data loss, and degradation do not exceed agreed SLO, RTO, or RPO.

Evidence should include fault injection config and scope, start/end times, test traffic, SLI dashboards, logs and traces with correlation IDs, pre/post states, reconciliation query results, and discovered discrepancies. Record application version, configuration, and test data for reproducibility.

Some common evaluation mistakes:

| Insufficient Evaluation | Why Insufficient | How to Supplement |
| --- | --- | --- |
| Checking only HTTP `200` | Successful responses can accompany wrong data or duplicate side effects. | Verify business state, persisted data, and side effects. |
| Checking only health checks | Health checks can be green while critical business flows fail. | Run synthetic transactions or business-flow tests with assertions. |
| Checking only during fault injection | Data errors or backlogs may only surface after dependencies come back. | Reconcile and measure SLIs after recovery. |
| Enabling multiple faults simultaneously from the start | Hard to isolate root causes and attribute outcomes. | Start with single faults, then increase complexity under control. |
| Unbounded retries | Can amplify incidents and prevent recovery. | Use timeouts, backoff, jitter, retry limits, and circuit breakers appropriately. |
| Observing only logs | Isolated logs do not show trends or service-wide impact. | Combine metrics, traces, data states, and business reconciliation. |

## 9. Checklist Before Concluding a Test

- [ ] Business flows, invariants, and valid states have been defined.
- [ ] Each critical dependency has documented timeouts, retries, and failure behavior.
- [ ] SLIs/SLOs used for evaluation have clear definitions and measurement scope.
- [ ] Fault injection scenarios have scope, intensity, duration, and stop conditions.
- [ ] The system is observed both during the fault and after the fault is removed.
- [ ] Retries and re-sent requests do not cause duplicate side effects.
- [ ] Confirmed data, events, and transactions are reconciled after failover.
- [ ] RTO and RPO are measured against business milestones and actual data.
- [ ] Long-running tests check resources, backlogs, and cumulative discrepancies.
- [ ] Evidence is sufficient to reproduce, explain pass/fail, and track remediation.

## Conclusion

Functional correctness and reliability are tightly coupled: a system is trustworthy only when it still protects business rules while dependencies fail, load spikes, nodes switch over, or data is restored. A good test verifies immediate responses, final states, consistency, and recovery duration. SLIs/SLOs, fault injection, long-running tests, failover, and RTO/RPO evidence turn the requirement "the system must be reliable" into measurable, verifiable conditions.
