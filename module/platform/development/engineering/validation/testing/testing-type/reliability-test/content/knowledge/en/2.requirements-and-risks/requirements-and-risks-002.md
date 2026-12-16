# Identifying User Journeys and Critical Functions

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), the first step is identifying what users are trying to accomplish and which parts of the system must work for them to achieve that outcome. A standalone list of servers, APIs, or services does not fully capture the impact of an incident. A service can keep returning HTTP success codes while users fail to complete a transaction; conversely, an auxiliary function can pause temporarily while the main journey still proceeds.

This lesson guides you through mapping journeys, classifying critical functions, identifying dependencies, and turning risks into verifiable requirements. The result provides the basis for designing tests for SLIs/SLOs, long-running load execution, fault injection, failover, and RTO/RPO recovery verification.

After this lesson, you can:

- Describe a user journey from initiation to final outcome, including asynchronous steps.
- Identify critical functions, supporting functions, and acceptable degraded behaviors.
- Trace internal dependencies, external dependencies, and data flows for each journey.
- Identify risks related to dependency failures, overload, inconsistency, failover, and recovery.
- Write reliability requirements linked to SLIs/SLOs, RTO/RPO, and test evidence.

## 1. The User Journey Is the Unit of Reliability Evaluation

A user journey is the sequence of steps a person or client system performs to achieve a meaningful goal. A journey starts with an actor or event, passes through one or more functions, and ends with a verifiable outcome.

For example, an online ordering journey may include viewing products, adding to cart, confirming an address, paying, creating an order, and receiving confirmation. To the user, the goal is placing a valid order. Individual APIs returning success is not enough to prove the goal was achieved: the system must also persist the order, process the payment result, and keep inventory state consistent.

When mapping a journey, document clearly:

1. **Actor and starting point:** human user, mobile app, integrating system, or scheduled event; what triggers the journey?
2. **Final goal:** what outcome makes the user consider it complete? Where is that outcome confirmed?
3. **Steps and states:** what does the user see, which states does the system record, which steps are synchronous, and which are processed in the background?
4. **Failure points:** if a step is slow, fails, or is repeated, what does the user see and what state is the data in?
5. **Alternative paths:** can the user retry, save draft state, resume later, or switch to another channel?

Do not map journeys only for UI interactions. Background jobs such as sending notifications, syncing data, processing queues, reconciling payments, or generating reports can also be part of the user goal. If background work slows to the point where the primary outcome is no longer useful, it must be included in the evaluation scope.

## 2. Classify Critical Functions

A critical function is one whose outage prevents a key journey from completing or causes unacceptable consequences. A supporting function may degrade convenience, yet the journey can still complete within a time window or via an approved alternative.

Do not classify solely by service name or technical complexity. Evaluate each function against these questions:

| Criterion | Question to answer |
|---|---|
| Impact on goal | If this function stops, can users still complete the journey? |
| Blast radius | How many users, transactions, or processes are affected? |
| Data consequences | Is there a risk of losing, duplicating, corrupting, or exposing data? |
| Business consequences | Does it cause revenue loss, SLA/commitment breach, operational delay, or safety impact? |
| Substitutability | Is there an approved fallback mode or manual workaround? |
| Tolerance time | How long can the journey be disrupted before consequences become severe? |

You can start with three categories:

- **Critical:** must remain operational or have a fallback that meets requirements. Examples: transaction authentication, order persistence, saving payment status.
- **Important supporting:** can degrade temporarily if the system communicates clearly, preserves data, and has a recovery deadline. Example: real-time order status updates when users can still look up status manually.
- **Non-critical for the journey under review:** can be disabled or delayed without losing the core outcome. Examples: product recommendations or promotional emails sent after the order is recorded.

Classification depends on the journey and product commitments. The same function may be critical in one journey and only supporting in another. For instance, sending notifications might be secondary during order confirmation, yet critical in an incident alerting system.

## 3. Map Dependencies and Data Flows

Once steps are identified, link each step to the components that execute it. Record both direct and indirect dependencies:

- **Internal dependencies:** APIs, databases, caches, queues, authentication services, configuration services.
- **External dependencies:** payment gateways, identity providers, shipping services, messaging platforms.
- **Shared resources:** CPU, memory, database connections, storage capacity, bandwidth, and connection limits.
- **Data dependencies:** which record is the source of truth, and which data is replicated, synchronized, or processed asynchronously.

The simple flow below illustrates an ordering journey. Arrows indicate processing relationships; payment and order-persistence steps must be tested together to avoid a state where payment succeeds without a valid order.

**Illustrative flow:** User confirms cart → Order API → check inventory and process payment → persist order → post-order processing queue → send notification. From the order-persistence step, the user can also look up order status.

For each dependency, record at least: owner, invocation method, timeout, load limit, retry mechanism, failure detection method, behavior when unavailable, and recovery procedure. Specifically, identify where data is written first, where delayed writes are allowed, and how duplicate submissions of the same request are handled.

A helpful dependency table can be structured as follows:

| Journey step | Component/dependency | Data or outcome | When dependency fails |
|---|---|---|---|
| Confirm cart | Order API | Order-creation request | Report clear error; do not create a partial order |
| Check inventory | Inventory service, database | Sellable quantity | Do not confirm beyond available stock; may request retry |
| Payment | Payment gateway | Transaction ID, payment result | Query status before retrying to avoid double charging |
| Persist order | Order database | Order ID and status | Preserve consistency between payment and order |
| Notification | Queue, messaging provider | Notification event | May delay and backfill without losing the order |

The diagram should reflect the real architecture in sufficient detail for testing. If it is unknown whether a dependency exists, verify with the system owner before turning it into an assumption in a scenario.

## 4. Translate Journeys into Reliability Requirements

Reliability requirements must describe the outcome users need, measurement conditions, and acceptable limits. Phrases like “the system must be stable” or “the service is always available” cannot be used directly as test criteria.

### 4.1 Choose Appropriate SLIs

An SLI (Service Level Indicator) measures service quality. Choose metrics at the journey level, and at the component level when root-cause diagnosis is needed.

| Aspect | Candidate SLI | Needs clarification |
|---|---|---|
| Availability | Proportion of journeys completing successfully | Define what counts as a valid attempt and a success |
| Latency | Time from start to outcome | Use suitable percentiles such as p95 or p99; do not rely solely on averages |
| Error rate | Proportion of failed requests or transactions | Distinguish user input errors from system errors |
| Data integrity | Number of missing, duplicate, or inconsistent-state transactions | Cross-system reconciliation and synchronization completion window |
| Data freshness | Delay from event generation until data becomes usable | Define acceptable staleness threshold per journey |

API-level SLIs can look healthy while the journey SLI is poor. For example, the payment API responds quickly, yet the order-recording queue is backed up so users never see confirmation. Therefore, measure the end-to-end outcome that users care about.

### 4.2 Write Verifiable SLOs

An SLO (Service Level Objective) is the target for an SLI over a defined time window. An SLO should specify:

- the journey or user group being measured;
- the formula and data source of the SLI;
- the target and measurement window;
- exclusion conditions, if any;
- actions to take when the target is not met.

Illustrative example: “In every 30-day window, at least 99.9% of valid order requests must produce a queryable order ID; 95% of journeys complete in no more than 3 seconds.” These are hypothetical numbers solely to illustrate phrasing. Actual targets must be grounded in business needs, system capability, and product commitments.

For each critical function, define requirements for both normal operation and degraded operation. For example, if the payment gateway temporarily stops responding, the system must preserve a reconcilable transaction state, avoid sending duplicate payments, and allow lookup or continuation after the service recovers.

### 4.3 Tie Recovery Time to Business Consequences

RTO (Recovery Time Objective) is the maximum acceptable outage duration before the service must be restored. RPO (Recovery Point Objective) is the maximum acceptable data loss, usually expressed as the time window of data that may be lost.

RTO/RPO should be defined by journey and data type. A secondary lookup function can tolerate a longer RTO than transaction intake. Confirmed transaction data may require an RPO near zero, whereas analytics data may allow regeneration from another source. Do not apply a single RTO/RPO pair to every component without examining consequences.

## 5. Identify Risks from the Journey

Once you have journeys, critical functions, and a dependency map, examine what happens if each step behaves erroneously, runs slowly, drops connections, or recovers incompletely. Common risk categories include:

| Risk category | Analysis question | Testing direction |
|---|---|---|
| Dependency failure | If an external service times out, refuses connections, or returns invalid responses, what happens to the journey? | Fault injection: timeouts, connection errors, error responses, slow responses |
| Overload | When traffic spikes, do queues or connection pools exhaust? | Step-load ramp, peak load, and sustained load; monitor latency and backlog |
| Data failure | Do retries or concurrent processing create duplicate records or conflicting states? | Replay requests, reorder events, interrupt between two writes, and reconcile data |
| Failover | When the primary node or region is lost, does switching to standby preserve core functions? | Proactively trigger failover and test end-to-end journeys |
| Recovery | After services return, are pending data and queued jobs processed correctly? | Recovery drills, RTO/RPO measurement, reconciliation and backlog drain checks |
| Long-term degradation | Does continuous execution cause memory leaks, growing connections, or accumulating jobs? | Soak tests and tracking trends for resources, errors, and latency |

For each risk, document the cause, affected step, user impact, detectability, mitigation, and required evidence. You can prioritize by impact and likelihood. Scoring scales only help order work; they do not replace specific consequence analysis.

## 6. Example: Analyzing an Ordering Journey

Suppose a product must support an online ordering journey. The table below illustrates moving from user goals to requirements and test scenarios.

| Journey component | Classification | Reliability requirement | Risks to verify |
|---|---|---|---|
| Cart confirmation | Critical | Valid requests must be accepted or clearly rejected; never create partial orders | Slow API, duplicate submissions, overload |
| Inventory check and reservation | Critical | Never confirm quantities exceeding available supply; reservations must be reconcilable | Concurrent update contention, timeouts, inconsistent inventory records |
| Payment processing | Critical | Payment result must bind to a unique transaction ID; unknown states must be queried before retrying | Payment gateway unresponsive, late responses, or duplicates |
| Order persistence | Critical | Confirmed orders must have a lookup ID and status consistent with payment | Database failure after payment succeeds, failover mid-write |
| Notification delivery | Important supporting | Notifications may be delayed; messaging failures must not lose the order | Messaging provider error, prolonged queue growth |
| Product recommendations | Non-critical for order completion | Can be disabled or return fallback content when the recommendation service fails | Recommendation overload affecting resources of the order flow |

From this table, the test team can build concrete scenarios:

1. **Payment dependency failure:** make the payment gateway respond slowly or drop connections. Verify users receive an understandable status, the system does not double-charge, and indeterminate transactions are reconciled afterward.
2. **Overload:** gradually increase order requests and hold load steady for a prolonged period. Track journey completion rate, p95/p99, connection count, queue depth, and controlled rejection rate.
3. **Consistency:** submit the same request multiple times, interrupt processing between payment and order persistence, then restart the worker. Reconcile amounts, transaction IDs, order IDs, inventory, and queued events.
4. **Failover:** fail over the database or processing component to a standby while transactions are active. Verify new requests succeed, in-flight requests reach a deterministic state, and data is not duplicated.
5. **Recovery:** restore from backup or designed redundancy mechanisms. Measure time from incident start until the journey works again; identify the latest recovered data point and compare against RPO.
6. **Long-running execution:** sustain representative load long enough to observe trends. Check whether memory, CPU, connections, disk usage, backlog, latency, and error rate drift upward over time.

A scenario only passes when business outcomes are verified. For example, “the database service restarted” does not prove orders recovered. You must verify order IDs are queryable, payment statuses match, inventory reconciles, and outstanding background tasks are processed per policy.

## 7. Document Requirements and Risks in a Testable Profile

Each critical journey should have a concise profile that can be updated when the product or architecture changes. The template below connects user needs to technical evidence:

| Field | Content to record |
|---|---|
| Journey name | Name of the user goal to complete |
| Actor and trigger | Who or which event initiates the journey |
| Completion criteria | Business evidence showing the goal was achieved |
| Critical functions | Indispensable functions and rationale |
| Dependencies | Involved services, resources, providers, and data |
| SLI/SLO | Metrics, formulas, measurement sources, targets, and windows |
| RTO/RPO | Acceptable recovery and data-loss limits |
| Risks | Causes, impacts, detectability, and priority |
| Test scenarios | Fault/load conditions, execution steps, and expected outcomes |
| Evidence | Dashboards, logs, traces, transaction IDs, and reconciliation results |

Requirements should use verifiable phrasing. For example:

> When the notification service is unavailable, the ordering journey must still create and look up valid orders. Notification events must be persisted for reprocessing after the service recovers; no additional orders may be created and payment outcomes must not be altered.

From this requirement, you can construct a scenario that makes the messaging provider stop responding, maintains order load, then restores the provider and verifies the queue drains completely within the agreed limit. Evidence includes order completion rate, queued event count, successfully delivered event count, order IDs, and reprocessing logs.

## 8. Collect Evidence and Define Completion Criteria

A reliability test must allow others to reconstruct what happened. For every run, save:

- application version, configuration, environment, and start/end timestamps;
- journey, test data, background load, and injected fault conditions;
- SLIs before, during, and after the incident; comparison against SLOs;
- logs, metrics, and traces with correlation IDs linking steps of the same transaction;
- pre- and post-test data states, reconciliation results, and discrepant records;
- timestamps for detection, recovery start, journey restoration, and recovered data point to compute RTO/RPO;
- remaining defects, test limitations, and remediation actions.

Before closing analysis of a journey, self-check:

- [ ] User goal and completion criteria are clearly described.
- [ ] Critical functions and degradable functions are classified with rationale.
- [ ] Synchronous, asynchronous, external dependencies, and shared resources are documented.
- [ ] SLIs/SLOs measure end-to-end outcomes with formulas and measurement windows.
- [ ] Risks of dependency failure, overload, consistency, failover, and recovery have verifiable scenarios.
- [ ] RTO/RPO are tied to business consequences and measurable with real data.
- [ ] Evidence is sufficient to confirm both the journey and data recovered properly.

## 9. Common Mistakes

- **Measuring only server or API status:** the system can look “green” while users still fail to complete the journey. Measure end-to-end outcomes too.
- **Treating all functions as equally important:** this leads the test team to miss core flows or spend too much effort on low-impact features. Tie criticality to concrete consequences.
- **Ignoring background processing:** requests may be accepted yet never finish. Track queue age, backlog count, and time to final outcome.
- **Unbounded retries:** aggressive retries can overload a degraded dependency further. Check retry limits, backoff, timeouts, and circuit-breaker mechanisms if used by the architecture.
- **Confirming only that the service is back up:** processes can run while data remains missing or inconsistent. Check business state, data reconciliation, and pending tasks.
- **Setting SLOs or RTO/RPO by guesswork:** targets that fail to reflect real needs produce wrong test criteria. Align with product and data owners on acceptable consequences.

## Conclusion

User journeys tell you which outcomes the system must protect; critical-function classification tells you which parts must keep running or have a fallback; dependency maps show where failures can propagate. When these three elements are linked to SLIs/SLOs, risks, and RTO/RPO, the team can design realistic reliability tests and verify recovery with both business and technical evidence.
