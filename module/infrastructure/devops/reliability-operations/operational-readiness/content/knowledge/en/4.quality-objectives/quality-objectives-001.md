# Selecting User Journeys and Functions to Protect

When preparing to bring a service into production, teams often start from a list of APIs, microservices, databases, and workloads. That list is necessary for understanding the architecture, but it does not answer the most important question of an Operational Readiness Review (ORR): **if part of the service stops working or returns incorrect results, what will users be unable to complete?** To set the right quality objectives, the team must start from user journeys and the functions those journeys require.

A service may contain dozens of endpoints, yet only a few journeys produce core business outcomes. Conversely, a single journey may span multiple services and external dependencies. Therefore, selecting journeys must be done from an end-to-end perspective: where users start, what outcome they want to achieve, what steps are required, where failures break the outcome, and what the organization needs to protect.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, critical journeys and functions form the basis for defining quality objectives, SLIs/SLOs, alerts, runbooks, capacity, and incident response scenarios. The goal is to protect the outcomes that users and business operations depend on, while helping operations teams know what to detect and handle first.

## 1. Distinguishing User Journeys, Functions, and Technical Components

These three concepts are related, but they answer different questions:

- **User journey:** the sequence of steps a user or external system performs to achieve a specific outcome. For example: signing in, selecting products, paying, and receiving an order confirmation.
- **Function/capability:** the business capability a service provides at one or more steps of a journey. For example: identity authentication, inventory reservation, fee calculation, order creation, and payment collection.
- **Technical component:** the implementation part that executes or supports a function, such as an API, worker, database, queue, cache, gateway, or payment provider.

A function may be implemented across multiple components; a single component may also support multiple functions. Consequently, a service or an endpoint cannot be assumed to map one-to-one with a journey or a quality objective.

For example, a buyer clicks the "Place Order" button. The request goes through the API gateway, Order API, database, queue, and payment worker. The user cares whether the order is created accurately and the payment reaches the right state. Each endpoint returning HTTP 200 does not prove the journey is complete: the worker may not have processed the event yet, the payment may have been recorded twice, or the confirmation email may arrive late.

Start with the outcome the user expects, and only then trace back to the functions and components that need protection.

## 2. Identifying Users and the Outcomes They Need

A journey is meaningful only when you know who is executing it and what outcome counts as success. Users are not necessarily humans interacting through a UI. They may be:

- Customers using a website or mobile application.
- Operations staff or support agents handling requests.
- Partners calling APIs or sending events to the system.
- An internal system triggering jobs on a schedule or in response to events.
- Administrators performing actions that affect production configuration or data.

For each group, answer:

1. What job are they trying to complete?
2. What condition indicates that the job succeeded?
3. How long can they wait before the experience is considered a failure?
4. If the operation fails, can they retry it safely?
5. What are the consequences of an incorrect result or data loss?
6. Is there an alternative path or manual procedure?

Write objectives in business language. "POST /orders returns 201" is a technical description; "a customer creates a valid order and receives a unique order ID" describes an outcome. The second description helps surface application errors, data issues, asynchronous processing failures, and payment integration bugs.

### Journey Description Template

| Field | Question to Answer | Example |
|---|---|---|
| Journey name | What is the user trying to complete? | Place order and pay |
| User/actor | Who initiates it and who receives the outcome? | Authenticated customer |
| Starting point | What event initiates the journey? | User confirms the shopping cart |
| Expected outcome | What final state counts as success? | A valid order is created and payment status is unambiguous |
| Key steps | What actions must occur? | Validate price, reserve inventory, create order, pay, confirm |
| Expected deadline | When must the outcome appear? | Order confirmation within a timeframe acceptable to the user |
| Failure impact | What impact do users or the business suffer? | Lost order, wrong charge, duplicate order, or inability to fulfill |
| Degradation option | Is there a safe way to continue or recover? | Hold pending-payment status and allow status lookup |

There is no need to describe every UI interaction. Focus on steps that change business state, data, or user decisions.

## 3. Listing Journeys and Selecting Critical Ones

Gather journeys from multiple sources to avoid relying only on what the development team remembers:

- Product goals, business workflows, and customer requirements.
- Usage analysis, analytics events, funnels, and drop-off rates.
- Support tickets, complaints, production incidents, and user feedback.
- API contracts, integration flows, event catalogs, and architecture diagrams.
- Contractual, legal, security, and partner commitment requirements.
- Experience from operations, customer support, and data teams.

Build an end-to-end list of journeys, then group variants that share the same business outcome. For example, paying by card and by e-wallet may be two branches of the "complete payment" journey, but they should be separated if they have different dependencies, risks, or recovery methods.

### Criteria for Determining Criticality

Do not select journeys solely by highest traffic volume. A rarely used journey can still be critical if it involves sensitive data, administrative access, payments, refunds, or disaster recovery.

Evaluate each journey along the following dimensions:

| Criterion | Guiding Question | Priority Signal |
|---|---|---|
| Business value | Which goals or commitments does the journey contribute to? | Revenue generation, transaction completion, sustaining core operations |
| Usage frequency | How many users or transactions depend on it? | High traffic or multiple user groups depending on it |
| Impact severity | What happens if the journey is unavailable or returns wrong results? | Financial loss, data loss, outage, major customer impact |
| Time sensitivity | How much delay makes the outcome no longer useful? | Interactive transactions, deadline-bound processing, or real-time tasks |
| Recoverability | Can the user retry or complete it later? | Hard to recover, irreversible actions, or requiring manual intervention |
| Security and compliance risk | Does the journey handle identity, permissions, sensitive data, or legal obligations? | Unauthorized access, data exposure, invalid transactions |
| Dependencies | Does the journey cross multiple teams or third-party providers? | Many failure points, difficult coordination, or dependencies without an owner |

A low/medium/high scale can be used to discuss and rank priorities. If the organization uses numerical scores, document the scale, weights, and rationale; do not let a total score mask a severe consequence. A journey with data-loss or unauthorized-access risk must be reviewed even if its frequency is low.

### Journey Classification

A practical classification:

- **Core:** directly produces primary business outcomes, such as order creation, payment, transaction confirmation, or essential request processing.
- **Important supporting:** helps users complete or track core journeys, such as sign-in, status lookup, notifications, or customer support.
- **Auxiliary:** enhances the experience but can temporarily degrade without losing the primary outcome, such as product recommendations or optional reporting.
- **Administrative and recovery:** not a routine customer journey, but essential to protecting the service, such as access provisioning, refunds, reconciliation, backup, and restore.

This classification is not a rigid rule. An "auxiliary" function can become critical in a specific context—for instance, transaction status lookup becomes essential during a payment outage.

## 4. Mapping End-to-End Journeys and Identifying Points That Cannot Fail

After selecting a journey, describe its steps in chronological order. For each step, record the actor, action, outcome, data state, dependencies, and how failures are detected.

Example of an ordering journey:

~~~mermaid
flowchart TD
    A["Customer confirms cart"] --> B["Check price and inventory"]
    B --> C["Create order in pending state"]
    C --> D["Send payment request"]
    D --> E{"Payment succeeded?"}
    E -->|Yes| F["Confirm order and deduct/reserve inventory"]
    E -->|Unknown result| G["Reconcile transaction status"]
    E -->|Failed| H["Keep failed state or allow safe retry"]
    G --> F
    G --> H
    F --> I["Notify customer with order ID"]
~~~

This diagram highlights several points that need protection:

- An order must have a unique identifier and must not be duplicated when the client retries.
- Price and inventory must be validated against business rules at the time of ordering.
- Payment status must be unambiguously determined; a timeout does not equal a failed payment.
- Asynchronous events must be processed safely when delivered repeatedly or late.
- Users must receive an outcome they can look up, even if notifications are delayed.

Not every step has the same criticality. Product recommendations can pause without breaking an order; misidentifying payment status can cause double charges or broken reconciliation. Mark steps that change critical state, steps with irreversible effects, and steps that produce evidence of the outcome.

### Checking Failure Paths as Well

For each critical step, ask what happens if:

- A component does not respond or responds slowly.
- A request is sent multiple times.
- A response is lost in transit after the system has already processed it.
- Events arrive late, out of order, or are replayed.
- A dependency returns an ambiguous result.
- Part of a transaction succeeds while the subsequent part fails.
- The user closes the browser or loses connectivity mid-flow.
- The system restarts while processing is in flight.

These scenarios help identify which functions require idempotency, intermediate states, bounded retries, reconciliation, timeouts, circuit breakers, or manual handling procedures.

## 5. From Journeys to Functions Requiring Protection

Do not attempt to protect every function at the same priority level. Decompose the journey into functions and determine the consequences if each function degrades.

| Function | Role in Journey | Consequence on Failure | Protection Direction |
|---|---|---|---|
| Authentication and authorization | Verify the right user and permissions | Legitimate users cannot access the service or unauthorized users gain access | Protect login flow, enforce authorization checks, monitor auth failures and access control |
| Price and inventory validation | Ensure orders are created with valid data | Wrong pricing, overselling, or unfulfillable orders | Consistency checks, concurrency control, and conflict handling |
| Order creation | Record purchase intent and transaction ID | Lost orders or duplicate creation | Data transactions, idempotency keys, and state validation |
| Payment | Collect funds and link outcome to the order | Incorrect charge, undetermined outcome, or lost revenue | Idempotency, reconciliation, explicit timeouts, and dependency tracking |
| Status update | Reflect the final outcome | Users see wrong status or systems fall out of sync | Valid state transitions, safe event processing, and discrepancy detection |
| Notifications | Inform users of the outcome | Delayed notifications or increased support tickets | Retries, dead-letter handling, and status lookup capability |
| Order lookup | Enable verification and follow-up processing | Users do not know whether the transaction completed | Read path with appropriate availability and consistent status information |

A single function may need multiple types of protection. For example, payment requires availability, correctness, duplicate-submission prevention, security, and reconcilability. Measuring only the uptime of the Payment API will not detect transactions recorded incorrectly.

### Defining Acceptable Degradation Levels

For each function, distinguish between:

- **Must operate:** without it, the core journey cannot complete or severe consequences may occur.
- **Degradable:** the function remains useful at a reduced level, such as slower lookups or temporarily hiding recommendations.
- **Deferrable:** the outcome can be processed asynchronously after the primary step completes, such as sending confirmation emails.
- **Safely disableable:** the function can be turned off without corrupting data or primary transactions.

For deferrable or disableable functions, define time limits, how pending work is stored, how it recovers, and what signal triggers when wait times exceed thresholds. "Disableable" never means bypassing security controls or data integrity checks.

## 6. Defining Quality Objectives from User Needs

Once critical journeys and functions are known, translate business expectations into measurable or verifiable quality attributes.

| Attribute | Question from User Perspective | Example Signal |
|---|---|---|
| Availability | Can users complete the required step? | Percentage of valid transactions completing successfully |
| Latency | Does the result arrive fast enough? | End-to-end p50/p95/p99 completion time per journey |
| Correctness | Does the result match business rules? | Percentage of orders with valid state, reconciliation mismatch rate |
| Durability | Are confirmed results retained? | Number of confirmed transactions lost or unretrievable |
| Consistency | Do related steps and systems reflect the same state? | Rate of mismatches between order and payment state |
| Security | Are only authorized actors allowed to perform the operation? | Rate of unauthorized access blocked, anomalous authorization events |
| Recoverability | Can the service recover within an acceptable timeframe? | Recovery duration, restore test results, and reconcilability |
| Capacity | Can the service handle expected and peak load? | Throughput, queue lag, saturation, and controlled rejection rate |

A single journey often requires multiple quality objectives simultaneously. High availability with low correctness is still a failed experience. A system can respond quickly by returning an incorrect default status; that does not count as success.

### Translating Expectations into SLIs

An SLI (Service Level Indicator) measures one aspect of service quality. Select SLIs from journey outcomes, and specify exactly which events count as good and which requests form the denominator.

For example, for the ordering journey:

- **Valid order completion rate:** number of journeys producing a valid order with the right final state divided by eligible journeys.
- **Completion latency:** time from user confirmation until the order outcome becomes queryable.
- **Non-duplicate transaction rate:** number of transactions not created or charged twice divided by total transactions.
- **Reconciled state rate:** number of transactions whose order and payment states match after the defined deadline divided by total transactions requiring reconciliation.

Define how legitimately canceled requests, user drop-offs, business rejections, and system errors are handled. If the denominator is unclear, an SLI can make metrics look better by excluding failure cases that should be counted.

### From SLIs to SLOs

An SLO (Service Level Objective) sets a target for an SLI over a specific time window. Target levels must be grounded in user needs, business impact, operational data, technical capability, and the cost to achieve them.

There is no single availability percentage or latency threshold suitable for every journey. Consider:

- How much delay users can tolerate.
- The consequences of a failed transaction or inaccurate result.
- Current quality levels and variance under load.
- Contractual commitments, regulations, or business requirements.
- Cost and complexity of raising the target.
- Measurability and actions taken when the SLO is at risk of breach.

An SLO must specify the SLI, target, measurement window, applicability scope, and exclusions for conditions outside the system's responsibility. If there is not yet enough data to lock in a target, mark it explicitly as an initial target along with an owner and review date. Never present an assumed number as an approved commitment.

## 7. Prioritizing Protection by Journey Criticality

When resources are limited, teams need to know which functions must be protected first. A guiding matrix can be used:

| Priority Level | Characteristics | Approach |
|---|---|---|
| P0 – Mission-critical | Failure can cause data loss, incorrect transactions, unauthorized access, or halt core operations | Protect correctness and safety; direct alerting; verified runbooks and recovery plans |
| P1 – Core | Failure prevents users from completing key journeys or causes major impact | Clear SLOs, end-to-end monitoring, on-call coverage, and priority incident response |
| P2 – Supporting | Failure degrades experience or increases manual work while preserving primary outcomes | Allow controlled degradation, monitor backlogs and recovery deadlines |
| P3 – Auxiliary | Function can be paused with minimal impact on primary business outcomes | Safely disableable, recover later, and monitor errors at an appropriate level |

Priority level names are illustrative conventions. The organization must align on the meaning, escalation authority, and response times for each level. Never assign P0 merely to get attention; priority levels must be based on impact and confirmed by the owner.

For journeys spanning multiple functions, prioritize the entire journey by its bottlenecks and the consequences of each step. A function rated P3 in another flow may be a mandatory dependency of a P1 journey. Evaluate actual relationships rather than keeping static priority labels across all contexts.

## 8. Example: Selecting Journeys to Protect for an Ordering Service

Suppose a service provides product search, login, order creation, payment, order lookup, and product recommendations. The team compiles a list:

| Journey | Expected User Outcome | Illustrative Criticality | Rationale |
|---|---|---|---|
| Sign in | Access the account as the right user with the right permissions | P1 | Prerequisite for identity-dependent actions |
| Search and view products | Find product information | P2 | Important for discovery; can partially degrade |
| Place order and pay | Create a valid order with unambiguous payment status | P0/P1 | Directly tied to transactions and financial correctness |
| Order lookup | View status of created orders | P1/P2 | Reduces uncertainty and supports handling when transactions are slow |
| Product recommendations | Receive relevant suggestions | P3 | Can be disabled without breaking orders |
| Refunds and reconciliation | Restore accurate financial state | P0/P1 | Direct impact on money and customer obligations |

Priority levels are illustrative only. In another system, sign-in might be P0 if authorization bugs pose severe risk; order lookup might become P1 during a payment incident because it helps users check whether a transaction completed.

For the ordering journey, the team can choose objectives such as:

| Step | Outcome to Protect | Suggested SLI | Failure Modes to Verify |
|---|---|---|---|
| Cart validation | Valid pricing and inventory | Validation success rate; validation latency | Stale inventory data, price changes between validation and order creation |
| Order creation | One valid request creates exactly one order | Valid order creation rate; duplicate order rate | Client retries, timeout after write, partial transaction failure |
| Payment | Consistent money and order state | Determined payment outcome rate; transactions needing reconciliation | Timeout with unknown result, duplicate callbacks, slow provider |
| Confirmation | Users can look up accurate results | Latency to queryable status; wrong-status rate | Queue backlog, stopped worker, late events |
| Notification | Users receive updates after outcome is finalized | Notification delivery latency; notification backlog | Email/SMS provider failure, duplicate sends |

From this table, the team can place high-priority alerts on order creation failures and payment mismatches, while allowing a longer time threshold on notification backlogs. The team also needs runbooks for reconciling transactions with unknown outcomes and safely replaying events. Alerts must reflect journey impact, not merely an anomalous CPU spike or pod state.

## 9. Protecting Journeys in Degraded Scenarios

Selecting journeys helps teams design how the service responds when a function or dependency fails. For each critical journey, define:

- **Graceful degradation:** which functions can be disabled, throttled, or temporarily substituted?
- **Fallback:** is there a safe alternative data source or process?
- **Retry:** which operations can be retried, and with what limits and backoff?
- **Idempotency:** how do you ensure repeated requests do not cause additional side effects?
- **Queues and backlogs:** which work is deferred, what is the maximum deadline, and how are backlogs drained?
- **Reconciliation:** how are state mismatches across systems detected and repaired?
- **Manual operation:** can operations switch to manual handling, who is authorized, and how is it audited?
- **Recovery:** what conditions allow re-enabling the function and confirming data consistency?

For example, when a payment provider stops responding, the system should not automatically mark the transaction as failed and let the user pay again immediately. It can store a "verifying" state, query the transaction with the provider, and allow the next action only once the status is clear. This protects journey correctness, even if it increases completion time.

## 10. Translating Journeys into Monitoring and Alerting

After defining objectives, design observability around how users experience the service:

1. Propagate a correlation ID or trace context across all steps of the journey.
2. Record start events, key milestones, and final outcomes.
3. Define SLIs from verifiable business events.
4. Combine end-to-end metrics with per-component signals to isolate root causes.
5. Configure alerts by impact, severity, and duration.
6. Route alerts to the responsible on-call team and link to the appropriate runbook.

For example, a rise in worker CPU is not necessarily a user-facing incident. However, if order completion latency climbs, the backlog exceeds processing deadlines, and the journey SLO is at risk of breach, that is an actionable signal.

Distinguish between:

- **Symptom alerts:** users cannot complete the journey, error rates rise, or latency exceeds targets.
- **Cause alerts:** database connection pool exhaustion, growing queue backlogs, or provider timeouts.
- **Trend alerts:** capacity, traffic, or error budget approaching limits.

Symptom alerts identify impact; cause alerts help narrow down root causes; trend alerts enable action before users are affected. Every alert needs an owner, severity, trigger condition, verification method, and link to response procedures.

## 11. Verifying Journeys Before Production Release

Quality objectives must be validated through scenarios reflecting real-world behavior. You can use:

- **Journey tests:** automated end-to-end flows using production-like data and conditions.
- **Synthetic monitoring:** scheduled simulations of user actions to detect failures from outside.
- **Load tests:** testing journeys under normal load, peak load, and abnormal traffic spikes.
- **Failure injection / game days:** simulating slow dependencies, stopped workers, full queues, or lost database connections in a controlled environment.
- **Data integrity tests:** checking for duplicate orders, mismatched states, missing transactions, or unrecoverable data.
- **Recovery exercises:** practicing rollbacks, restores, reconciliation, and safely returning the service to serving traffic.

Verification results must specify the version, environment, test data, load conditions, failure modes, and conclusions. A test that only checks whether an API returns success is insufficient to prove that the end-to-end journey meets requirements.

### Per-Journey Verification Checklist

| Question | Expected Evidence |
|---|---|
| Are users and success outcomes clear? | Journey description and completion criteria |
| Are steps and dependencies identified? | Journey map, dependency map, and owners |
| Are critical functions and failure modes clear? | Function list, impact assessment, and failure scenarios |
| Are quality objectives measurable? | SLIs/SLOs, denominator definitions, and measurement windows |
| Are there signals detecting impact? | Dashboards, journey metrics, synthetic tests, and alerts |
| Is someone assigned to receive and handle alerts? | On-call schedule, routing, and runbooks |
| Are safe degradation and recovery mechanisms in place? | Fallbacks, retries, idempotency, reconciliation, and recovery plan |
| Was verification performed in an appropriate environment? | Results of journey tests, load tests, failure exercises, or restore tests |

## 12. Records to Maintain in ORR

The results of selecting journeys and functions to protect should be stored alongside the service profile. A useful record may include:

| Field | Content |
|---|---|
| Journey ID and name | Stable identifier and journey name |
| Actor and goal | User/system and desired outcome |
| Success condition | Business state considered complete |
| Key steps | Action sequence and state-transition points |
| Critical functions | Capabilities requiring protection at each step |
| Components and dependencies | APIs, workers, datastores, queues, platforms, and providers |
| Criticality level | Priority tier and impact-based rationale |
| Quality objectives | Availability, latency, correctness, durability, security, recoverability, and capacity where applicable |
| SLIs/SLOs | Definitions, data sources, windows, targets, and owners |
| Failure modes | How failures occur, impact, and detectability |
| Protection measures | Fallbacks, retries, idempotency, alerts, runbooks, and recovery |
| Verification evidence | Tests, dashboards, alerts, exercises, and verification dates |
| Owner and sign-off date | Accountable owner, supporting teams, and review schedule |

Records must be updated whenever journeys, users, dependencies, or business rules change. If a new function is added to a core flow, related quality objectives and alerts must be reviewed before release.

## 13. Common Pitfalls

**Starting from a list of microservices.** This approach easily misses business outcomes and asynchronous steps. Describe the journey first, then map down to components.

**Prioritizing solely by traffic volume.** High frequency matters, but data loss, broken transactions, or unauthorized access can be severe even when rare. Consider impact and recoverability thoroughly.

**Treating an HTTP success response as completion.** A journey may continue through queues or external providers. Define success at the final business state the user can verify.

**Setting the same SLO for every function.** Search, payment, recommendations, and notifications have different needs. Targets must reflect the outcome and consequences of each function.

**Measuring only availability.** A system that stays up while creating duplicate orders or recording wrong states still fails. Measure correctness, consistency, latency, and recoverability where appropriate.

**Ignoring retries and ambiguous states.** A timeout does not always mean an operation never happened. Operations that create transactions or mutate data require idempotency and reconciliation.

**Skipping administrative and recovery journeys.** Permission grants, refunds, reconciliation, and restores happen less often, yet they are vital to safe operations.

**Not tying alerts to accountable owners.** A great dashboard does not resolve an incident if there is no owner, on-call rotation, threshold, or runbook.

## 14. Completion Criteria for Journey Selection

Selecting journeys and functions to protect is complete when:

- User groups or actors and their expected outcomes are documented.
- A journey inventory is established and critical journeys are selected based on impact, frequency, time sensitivity, recoverability, and risk.
- End-to-end steps, business functions, components, and dependencies are mapped.
- Mandatory, degradable, deferrable, and safely disableable functions are distinguished.
- Key failure modes and user consequences are documented.
- Quality objectives and SLIs/SLOs have definitions, data sources, owners, and verification methods.
- Dashboards, alerts, runbooks, and degradation/recovery plans are tied to critical journeys.
- Appropriate test evidence or verification plans exist before release.
- The service owner and relevant teams have confirmed criticality, boundaries, and responsibilities.

Only when the team can pinpoint what users are trying to complete, which steps guarantee the outcome, which failures cause impact, and which signals show the journey is in trouble do quality objectives truly focus on what must be protected in production.
