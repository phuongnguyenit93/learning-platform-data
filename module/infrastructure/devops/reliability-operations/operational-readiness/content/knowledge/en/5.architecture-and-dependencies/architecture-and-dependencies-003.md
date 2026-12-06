# Classifying Mandatory Dependencies and Degradable Functions

A service rarely operates in isolation. An ordering API may require an identity service to authenticate users, a database to record orders, a pricing system to calculate totals, a promotion service to apply discounts, and an email provider to send confirmations. When a dependency fails, the critical questions are which functions must stop, which can continue, and what data must be protected.

A **mandatory dependency** is a component without which a function cannot complete safely or with business correctness. An **optional dependency** is a component whose unavailability allows the core function to continue, typically by skipping, deferring, or using an approved alternative result. A **degradable function** is a function capable of switching to a restricted mode while preserving essential outcomes when part of its dependencies or capacity is unavailable.

This classification always depends on a specific function, business flow, and failure condition. The same service may be mandatory for the payment flow yet optional for viewing order history. In the DevOps Reliability Operations module, classifying dependencies helps architecture and operations teams forecast blast radius, design graceful degradation, set SLI/SLO targets, and prepare runbooks before moving a service to production. Results must be documented as evidence in the Operational Readiness Review (ORR).

## 1. What Do Dependencies Mean to a Function?

A dependency is any component, service, data source, platform, or organizational capability required by the function under consideration. Dependencies may reside within the same application, in shared infrastructure, or under external vendor management.

For example, when a customer places an order, the system may need:

- An identity provider to authenticate the user and check permissions.
- A catalog to determine products and availability status.
- A pricing service to calculate accurate prices.
- A promotion service to apply discount codes.
- An inventory service to check or reserve stock.
- A payment provider to confirm payment.
- A database to store the order and transaction status.
- A message broker to emit events for warehouse, shipping, and notifications.
- An email or SMS provider to send confirmations.

Not all dependencies play the same role. If the email provider fails, an already recorded order remains valid and the notification can be resent later. If the pricing service cannot supply valid prices, the system may not be allowed to guess prices to continue the transaction. If the payment provider times out, payment status may be unknown; blind retries could cause double charging.

Therefore, asking "is service X mandatory?" is not specific enough. Ask: "Is service X mandatory for function Y, at step Z, under which failure conditions, and according to which business rules?"

### Distinguishing Dependencies from Functions

A component does not inherently carry a mandatory or optional label for all situations. Classifying dependencies per function helps avoid overly broad decisions.

| Dependency | Function | Possible Role | Reason |
|---|---|---|---|
| Identity provider | Login | Mandatory | Cannot grant new access without valid authentication |
| Identity provider | View public content | May not be needed | Public flows do not require identity |
| Promotion service | Calculate base price | Optional | Can compute non-promotional price if policy permits |
| Promotion service | Apply committed discount code | Mandatory for benefit confirmation step | Cannot confirm eligibility without verifying conditions |
| Email provider | Create order | Usually optional | Order can be saved and notification sent later |
| Payment provider | Confirm online payment | Mandatory | Cannot mark transaction paid without a valid outcome |
| Message broker | Write order to database | May not be synchronously mandatory | Events can be published later via outbox if design supports it |
| Inventory service | Display product list | Degradable | Can display catalog info without confirming real-time stock |
| Inventory service | Promise immediate delivery | Mandatory | Cannot promise delivery dates without reliable reservation data |

Classification must reflect the business contract. A technical mechanism such as a cache or queue only creates an alternative path; it does not prove by itself that the fallback result is valid.

## 2. Types of Dependencies to Identify

Dependencies can be categorized by how they participate in processing, followed by evaluating whether their role is mandatory or optional for each function.

### Synchronous and Asynchronous Dependencies

**Synchronous dependencies** sit directly on the request processing path. The caller typically waits for a response to proceed. If the dependency is slow or fails, caller processing time, connections, and threads can be held.

Example: The checkout API calls the pricing service to retrieve the final price before confirming an order.

**Asynchronous dependencies** communicate through queues, event streams, or durable event stores. The producer can continue once the event is durably recorded, while the consumer processes it later.

Example: After saving an order, the system emits events to send emails and update analytics. If the email consumer pauses temporarily, the order still exists, provided the event is safely stored and replayable.

Asynchronous does not equate to optional. If an event drives ledger updates or stock reservations, failing to process the event can compromise business correctness even though the initial API returned success.

### Runtime and Startup Dependencies

- **Runtime dependency:** Needed while processing requests or jobs, such as a database, authorization service, or payment provider.
- **Startup dependency:** Needed for the application to start, such as loading config, fetching secrets, or decrypting keys. A component may stay off the request path yet still block all instances from starting if it fails.
- **Periodic dependency:** Needed periodically, such as data sync, certificate renewal, or batch runs. Failure may not hurt immediately but causes stale data or backlogs.
- **Recovery dependency:** Needed during failover, restore, or incident response, such as backup catalogs, KMS, administrative DNS, or deployment tools.
- **Control-plane dependency:** Governs configuration, scheduling, rollouts, or resource provisioning. A control-plane outage might not stop the data plane immediately, yet can remove the ability to scale, patch, or fail over.

Record when each dependency is used. A service may continue running when the secrets manager fails briefly because credentials are already loaded and valid, yet be unable to launch new instances or rotate credentials. That risk differs from placing the secrets manager on every request.

### Data Dependencies and Organizational Capabilities

Data dependencies include data sources, schemas, sync pipelines, storage locations, and consistency verification systems. Stale, missing, or incorrect data can cause consequences equivalent to an unavailable service.

Organizational dependencies include on-call engineers, vendor management teams, approval authorities, break-glass accounts, and support capacity. A service may recover technically yet still be unable to proceed safely without an authorized person confirming the next step.

### Distinguishing Dependency Criticality Levels

Use the following four descriptive levels as a starting point:

| Level | Interpretation | Behavior on Dependency Failure |
|---|---|---|
| **Critical / mandatory** | Missing the dependency prevents the function from continuing safely or correctly | Stop or reject the affected function; notify and recover per procedure |
| **Important / conditionally required** | Can continue under restricted conditions or for a defined time window | Use an approved fallback mode, narrow scope, or require confirmation |
| **Optional / best-effort** | Core function does not depend on immediate results from this component | Skip, defer, or reprocess later |
| **Informational / advisory** | Provides supplemental info; does not determine validity of core results | May show stale data or hide supplemental sections per policy |

Names and tier counts can vary across organizations. What must be standardized are the definitions, failure behavior, allowed durations, approvers, and verification evidence.

## 3. Identifying Mandatory Dependencies from Business Rules

A dependency is mandatory when its absence could cause the system to produce wrong results, break commitments, or introduce unacceptable risk. Assessment must be grounded in user journeys and business outcomes.

For each function, answer:

1. Which outcomes must be accurate for the function to be considered successful?
2. Which dependencies supply data or decisions needed for those outcomes?
3. If a dependency is unavailable, is there an approved alternative data source?
4. Is the alternative data fresh, accurate, and comprehensive enough?
5. Can the operation be deferred without corrupting state or harming user entitlements?
6. Can it fall back safely to a manual process?
7. What are the consequences of proceeding without the dependency?
8. Who has the authority to approve a degraded mode or exception?

### Example: Dependencies in Checkout

A checkout flow can be divided into steps:

~~~mermaid
flowchart TD
    A["Customer starts checkout"] --> B["Authenticate and authorize"]
    B --> C["Calculate price and tax"]
    C --> D["Check / reserve inventory"]
    D --> E["Confirm payment"]
    E --> F["Write order and transaction state"]
    F --> G["Emit order event"]
    G --> H["Send confirmation email"]
~~~

These steps can have different dependency requirements:

| Step | Dependency | Classification | Behavior on Failure |
|---|---|---|---|
| Authentication | Identity provider | Mandatory for authenticated accounts | Reject actions requiring identity; never skip authorization |
| Pricing | Pricing and tax rules | Mandatory | Do not confirm order with unverified prices |
| Promotions | Promotion service | Conditional | May omit discounts if terms allow; if price was already promised, handle per policy |
| Inventory reservation | Inventory | Mandatory for orders promising stock | Do not promise delivery time without holding stock |
| Payment | Payment provider | Mandatory to mark paid | Keep pending/unknown state and reconcile; do not assume success or failure |
| Order persistence | Transaction database | Mandatory | Do not return success unless order state is durably saved |
| Event emission | Durable outbox / broker | Can be asynchronous | Persist event durably and republish; monitor backlog |
| Email delivery | Email provider | Usually optional | Enqueue and retry within limits; order is not canceled solely due to email failure |

The same dependency can change role by order type. For unlimited digital products, inventory might be merely informational. For fixed-capacity event tickets, an inventory or reservation service is mandatory to avoid overselling.

### Do Not Infer Completion from a Successful Request Response

An API may return HTTP 202 after accepting an event, but that confirms only that the request was accepted under the API contract. It does not automatically mean payment, inventory, or all consumers have finished. Response statuses must accurately convey completion level and provide mechanisms to query status or receive final outcomes later.

Similarly, a timeout from the payment provider does not prove the transaction failed. The provider may have processed the transaction while the response was lost. Callers need a pending or unknown state, idempotency keys, and inquiry/reconciliation procedures to prevent duplicate execution.

## 4. Designing Degradable Functions

**Graceful degradation** is the ability to preserve partial service or essential outcomes when an auxiliary component fails. The system transitions from full mode to a deliberately designed restricted mode instead of letting one dependency failure collapse the entire flow.

A well-designed degraded mode must answer:

- Which functions remain available?
- Which functions are disabled, deferred, or served with stale data?
- How are users informed?
- What data is persisted and resynchronized when the dependency recovers?
- Is there any risk of wrong results, duplicates, or data loss?
- What conditions allow returning to normal mode?

### Common Degradation Patterns

| Degradation Pattern | How It Works | Example |
|---|---|---|
| Drop auxiliary features | Turn off a feature that does not determine core outcomes | Hide product recommendations when recommendation service fails |
| Bounded stale data | Use cache or snapshots within allowed age limits | Display product catalog from cache |
| Deferred processing | Persist work and execute when dependency returns | Send confirmation emails via queue |
| Read-only mode | Allow reads while blocking writes when consistency cannot be guaranteed | View order history while database read replicas remain available |
| Functional restriction | Permit only a subset of operations or user groups | Pause checkout while allowing catalog browsing |
| Approved fallback | Use an alternative source or method with clear rules | Fail over to a backup provider |
| Manual process | Route work to a controlled human workflow | Reconcile pending transactions per runbook |

Degradation is not always better than rejection. If fallback data is untrustworthy or continuing could cause financial loss, incorrect permissions, or overselling, rejecting the affected function is safer.

### Distinguishing Core Functions from Skippable Functions

A practical approach is dividing functionality into three tiers:

- **Core function:** Outcomes users must receive and mandatory checks ensuring correctness. Never skip critical checks just to boost response success rates.
- **Supporting function:** Improves experience or efficiency but can be paused, deferred, or substituted.
- **Optional enhancement:** Supplemental capabilities that can be disabled under stress without corrupting business state.

For example, in checkout, authentication, price verification, policy-compliant stock reservation, and payment state are core conditions. Product suggestions, notification emails, and behavioral analytics are typically supporting or optional functions, though final classification must reflect customer commitments and specific regulations.

## 5. Fallback Patterns and Their Limits

A fallback is alternative behavior used when the primary dependency is unavailable. Every fallback must define trigger conditions, duration limits, data sources, error behavior, and recovery criteria.

### Caching and Stale Data

Caching can maintain read availability when a data source fails temporarily. Specify:

- Maximum TTL per data type.
- Timestamp of last data refresh.
- Whether stale data is permitted for this function.
- Which data must never be cached for security or correctness reasons.
- Behavior on cache miss or when the cache itself fails.
- How to prevent cache stampedes when the data source recovers.

Catalog data may tolerate being minutes stale. Inventory or pricing may require much shorter limits. Account balances, access permissions, and payment statuses usually cannot rely on arbitrary stale data to confirm actions.

### Queues and Deferred Processing

Queues decouple producers from consumers. To serve safely as a fallback:

- Persist events durably before returning an accepted response.
- Include event IDs or idempotency to avoid duplicate processing.
- Define a retry policy, exponential backoff, and retry caps.
- Maintain a dead-letter queue and a process for handling failed messages.
- Monitor queue depth, oldest message age, and consumption rate.
- Support safe replay after fixes.
- Define the maximum duration an event may be delayed.

If the queue is full or cannot persist durably, the producer must not pretend work was accepted. Return an appropriate status, throttle traffic, or reject requests to protect data.

### Backup Providers

Switching to a secondary provider can improve availability, but evaluate:

- Does the alternative provider support the same features and data contracts?
- Are there differences in pricing, fees, latency, or supported regions?
- Can transaction statuses be queried consistently across both providers?
- Can processing the same transaction on both providers be prevented?
- Are personal data and security requirements satisfied?
- Is failover automatic, or does it require an on-call decision?

Do not automatically switch providers when the transaction state at the first provider is unknown. First query or reconcile to determine whether the transaction was already processed.

### Read-Only Mode

Read-only mode helps when reads remain safe while writes cannot maintain consistency. Clarify the read source, replica lag, how users are informed that data may be stale, and which write operations are disabled. Hiding a "save" button in the UI while the API still permits writes is not a safe read-only mode.

### Manual Processes

Manual procedures can act as a fallback for low-frequency or high-value tasks. They require:

- Clear assignees and approvers.
- Execution instructions and result verification steps.
- Access controls and audit trails.
- Processing volume limits.
- A method to sync results back into the system upon recovery.
- A reconciliation process to avoid duplicates or omissions.

Do not assume "the team will handle it manually" without confirmed personnel, tools, time, and procedures.

## 6. Controlling Timeouts, Retries, and Error Propagation

An optional dependency can turn into a service-wide outage cause if callers wait indefinitely, hold too many connections, or retry without limits.

### Timeouts

Every dependency call needs a timeout aligned with the overall request latency budget. If a request has a 2-second deadline, you cannot configure three sequential calls with 2-second timeouts each and expect the flow to finish within 2 seconds.

Timeouts must account for:

- Deadlines from users or gateways.
- Remaining internal processing time.
- Number and ordering of dependency calls.
- Time needed for data persistence or rollback.
- Remaining retry budget.

Timeouts that are too short cause false errors during brief slowdowns; timeouts that are too long tie up resources and amplify cascading latency.

### Bounded Retries

Retries help only when errors are likely transient and operations can repeat safely. Use exponential backoff, jitter, and caps on attempt counts or total retry time. Retries do not make an unavailable dependency available; they can add load precisely when the system is weakest.

In particular, write or payment operations must enforce idempotency or status verification before retrying. Do not retry a non-idempotent operation merely because the caller received no response.

### Circuit Breakers

A circuit breaker stops sending requests to a failing dependency once thresholds are crossed, preventing callers from wasting resources waiting. After a cooldown period, the breaker allows probe requests to determine whether the dependency has recovered.

A circuit breaker needs:

- Trip thresholds based on error rate, timeouts, or latency.
- Open duration and probe request count.
- Fallback behavior or error responses while open.
- Metrics and logs so operators know its state.
- Testing under flapping dependency recovery scenarios.

A circuit breaker does not replace timeouts, retry budgets, or concurrency limits. If no safe fallback exists, the circuit breaker should fail fast on the affected function rather than fabricate results.

### Bulkheads and Resource Limits

Bulkheads partition thread pools, connection pools, queues, or quotas so failure in one dependency cannot exhaust all resources. For example, calls to a recommendation service can use a separate pool so checkout requests retain resources even when recommendations stall.

Define limits per dependency and monitor utilization. Pools that are too small trigger premature rejections; pools that are too large increase load on providers. Tests must simulate sustained latency and errors, not only complete provider shutdowns.

## 7. Protecting Data Correctness and Consistency

Graceful degradation must preserve business outcomes. A system returning HTTP 200 while persisting corrupted state can cause greater harm than a system returning an explicit error.

Key principles to evaluate:

- **Never assume success:** A timeout or missing response means neither confirmed failure nor confirmed success.
- **Idempotency:** Resending the same request causes no unintended duplicate side effects.
- **Durable writes:** Confirm work acceptance only once data or events are durably persisted per contract.
- **Consistency boundaries:** Define where data can be eventually consistent and where strong consistency is required.
- **Reconciliation:** Establish reconciliation workflows when different systems hold divergent states.
- **Ordering:** Where event order matters, implement mechanisms to guarantee ordering or detect out-of-order arrivals.
- **Data freshness:** Publish and enforce maximum data age limits used in degraded modes.

For instance, when the inventory service fails, the system may continue letting users browse the catalog yet must not confirm an in-stock order without checking or reserving inventory per policy. When the email service fails, orders can still be created if the email event is durably recorded. Both are "dependency failures", yet their data requirements differ.

### Distinguishing Degraded Success from Partial Failure

A request may finish its core function while supporting features remain incomplete. APIs must represent status clearly:

- **completed:** Primary outcome is confirmed.
- **accepted** or **pending:** Work is durably accepted, but asynchronous processing is not yet finished.
- **partial:** Some parts succeeded while others are waiting or degraded.
- **rejected:** Cannot execute safely or business preconditions were not met.
- **unknown:** Dependency outcome is undetermined and requires inquiry or reconciliation.

These status names are illustrative; the API contract must precisely define meanings, error codes, retryability, and how clients query status.

## 8. Building a Dependency and Degradation Matrix

A dependency inventory should link dependencies to functions, owners, and failure behavior. The following template can be used:

| Function | Dependency | Level | Failure Behavior | Data / Risk | Owner |
|---|---|---|---|---|---|
| Login | Identity provider | Mandatory | Reject new authentications; never skip authorization | Never grant access without verified identity | Identity team |
| Browse catalog | Catalog cache | Conditionally optional | Serve stale data within approved TTL | Show update timestamp; never use stale data for stock commitments | Catalog team |
| Checkout pricing | Pricing service | Mandatory | Halt checkout confirmation without valid price | Prevent charging incorrect prices | Commerce team |
| Product suggestions | Recommendation service | Optional | Hide recommendation block or show defaults | No impact on pricing or orders | Personalization team |
| Payment | Payment provider | Mandatory | Hold pending/unknown state, inquire and reconcile | Prevent duplicate charges or lost state | Payments team |
| Send confirmation | Email provider | Optional / async | Enqueue and retry | Monitor backlog; do not lose notifications | Messaging team |
| Update reports | Analytics consumer | Deferrable | Continue recording transactions; reprocess events later | Monitor freshness and queue age | Data team |

A thorough matrix should also capture:

- Timeouts and retry budgets.
- TTL or freshness limits for fallback data.
- Circuit breaker trip thresholds and concurrency limits.
- Conditions to enter and exit degraded mode.
- How users and calling systems are notified.
- Recovery criteria and verification to return to normal mode.
- RTO/RPO or backlog drain deadlines where applicable.
- Exception approvers and on-call contacts.

### Sample Dependency Profile

~~~yaml
function:
  name: checkout
  business_outcome: "Create order with valid price and payment state"

dependencies:
  - name: pricing-service
    criticality: mandatory
    interaction: synchronous
    failure_behavior: reject-checkout
    timeout_ms: 400
    retry:
      max_attempts: 1
      idempotent: true
    owner: commerce-pricing

  - name: recommendation-service
    criticality: optional
    interaction: synchronous
    failure_behavior: hide-recommendations
    timeout_ms: 100
    retry:
      max_attempts: 0
    owner: personalization

  - name: email-provider
    criticality: optional
    interaction: asynchronous
    failure_behavior: queue-and-retry
    max_queue_age_minutes: 120
    owner: messaging

degradation:
  mode: checkout-without-recommendations
  preserve:
    - price-correctness
    - payment-state
    - order-durability
  disable:
    - product-recommendations
  recovery_check:
    - dependency-health
    - queue-backlog
    - reconciliation-complete
~~~

This is a structural example for discussion, not a standard schema or deployment configuration. Timeouts, retries, TTLs, and state names must be designed around real latency budgets, API contracts, and business requirements. Do not copy sample values into production commitments without validation.

## 9. Process for Classification and Degradation Design

Follow these steps:

1. **Select the function and business outcome.** Define the user journey, output states, and success conditions.
2. **List dependencies.** Include runtime, startup, periodic, data, control plane, external providers, and organizational capabilities.
3. **Identify how each dependency is used.** Record sync/async, read/write, frequency, timing, and whether it sits on the mandatory path.
4. **Assess consequences of missing the dependency.** Examine correctness, security, data, customer commitments, revenue, and recoverability.
5. **Classify per function.** Assign mandatory, conditionally required, optional, or informational; document the rationale and approver.
6. **Design failure behavior.** Choose fail closed, stale read, queue, fallback, read-only, functional restriction, or manual process.
7. **Set limits and recovery conditions.** Define timeouts, retries, TTL, queue age, circuit breakers, acceptable data, and recovery paths.
8. **Test and observe.** Simulate dependency failures, check SLIs/SLOs, data integrity, user experience, and recoverability.
9. **Record in the service profile and ORR.** Assign owners, evidence, residual risks, runbooks, and acceptance decisions.

~~~mermaid
flowchart TD
    A["Select function and business outcome"] --> B["List dependencies"]
    B --> C["Identify how and when each is used"]
    C --> D["Assess impact of dependency failure"]
    D --> E{"Safe to continue?"}
    E -->|"No"| F["Mandatory: reject or stop function"]
    E -->|"Yes, with limits"| G["Conditionally required: controlled degradation"]
    E -->|"Yes, core outcome unaffected"| H["Optional / informational: skip or defer"]
    F --> I["Define behavior and notifications"]
    G --> I
    H --> I
    I --> J["Set timeouts, retries, and recovery conditions"]
    J --> K["Test and record ORR evidence"]
~~~

### Assigning Owners to Every Decision

The function owner must confirm business outcomes and acceptable limits. Dependency owners must provide contracts, SLIs/SLOs, limits, and support procedures. Operations/SRE must verify monitoring, alerting, timeouts, retries, and runbooks. Security or compliance must participate whenever fallbacks affect access controls, data, or mandatory obligations.

An engineer should not unilaterally decide to bypass a security check just because a provider is failing. Likewise, a business owner should not insist on confirming payment without evidence of transaction status.

## 10. Testing Degraded Modes Before Production

Degraded modes must be tested as intentional product behavior. Checking only that the application does not crash is insufficient.

### Test Scenarios

| Scenario | What to Verify |
|---|---|
| Optional provider timeout | Primary request completes within latency budget; auxiliary feature is cleanly bypassed |
| Mandatory provider unavailable | Function is cleanly rejected; no invalid business state is created |
| Cache stale | Data stays within TTL/freshness limits; UI indicates data may be stale |
| Queue unavailable / full | Producer does not confirm work that was not durably persisted |
| Slow consumer | Backlog is detected; message age limits and replay work |
| Provider timeout after processing | No duplicate transactions created; status is inquired or reconciled |
| Circuit breaker open | Caller returns fallback or contract-compliant error without holding resources indefinitely |
| Recovery | System returns to normal without burst traffic, duplicates, or ordering loss |
| Feature flag / manual fallback | Toggle permissions, audit trail, and reversion steps are verified |

### Pass Criteria

A test passes when:

- Core functions uphold business rules.
- Mandatory dependencies fail safely when unavailable.
- Optional dependencies do not exhaust resources or bring down the caller.
- Data is durably persisted without duplicates or loss beyond bounds.
- Users receive clear status with no false promises.
- Alerts route to the right owners and runbooks are executable.
- Degradation and recovery times fit approved SLOs, RTO/RPO, and limits.
- Return to normal mode happens in a controlled fashion.

Store results alongside application version, configuration, test data, timestamps, telemetry, executor, and test limitations. A successful staging test does not automatically prove identical production behavior if configs, load, or dependencies differ.

## 11. Feeding Results into the Operational Readiness Review

ORR must confirm that critical dependencies are identified, failure behaviors are clear, and degraded modes have operational evidence.

Questions to review:

- Does the dependency inventory cover essential business flows?
- Does every dependency have an owner, criticality tier, and operational agreement?
- Do mandatory/optional classifications have business rationale and sign-off?
- Do degraded modes preserve correctness, security, and data integrity?
- Are timeouts, retries, circuit breakers, and resource limits aligned with latency budgets?
- Do caches, queues, and fallbacks define freshness limits, capacity limits, and recovery?
- Are there alerts for provider errors, queue backlogs, open circuit breakers, and pending states?
- Do runbooks describe mode switching, backlog handling, and recovery verification?
- Do residual risks have owners, approvers, and due dates?

ORR outcomes can be interpreted as:

| Status | Dependency-Related Criteria |
|---|---|
| **Ready** | Mandatory dependencies are controlled; degraded modes and recovery are verified with appropriate evidence |
| **Ready with actions** | Acceptable gaps remain under proper authority; compensating controls, owners, deadlines, and review triggers exist |
| **Not ready** | Mandatory dependencies are uncontrolled, fallbacks can corrupt data, or no response exists within risk limits |

An optional dependency does not automatically mean low risk. If it can exhaust resources, trigger retry storms, or slow down the entire caller, it can still cause an outage. Conversely, a mandatory dependency does not block launch if independent redundancy, verified failover, and complete runbooks exist.

## 12. Comprehensive Example: Ordering Service Under Partial Dependency Failure

An e-commerce platform wants to keep accepting orders when the recommendation service or email provider fails. The team designs these behaviors:

- Recommendation failure: hide the recommendation area; checkout and pricing keep working.
- Email failure: write notification events to an outbox; workers resend once the provider recovers.
- Pricing failure: do not confirm checkout without a valid price; do not use cached prices past the freshness limit.
- Inventory failure: allow browsing the catalog, but do not promise stock reservation or delivery dates without confirmation.
- Payment provider timeout: keep the transaction in an unknown state; inquire or reconcile before retrying.
- Database failure: do not confirm orders without durable persistence; trigger the database recovery runbook.

Operational table:

| Failing Dependency | User Experience | System Action | Operational Signals |
|---|---|---|---|
| Recommendation | No personalized suggestions | Disable recommendation module | Fallback count, dependency latency |
| Email | Order created, email arrives late | Outbox and bounded retry | Queue depth, oldest event age, delivery failures |
| Pricing | Cannot complete checkout | Reject with explanation, preserve cart | Pricing error rate, checkout rejection |
| Inventory | Can view products without reservation guarantee | Restrict order step per policy | Inventory timeout, reservation failure |
| Payment | Transaction status verifying | Pending/unknown, idempotency, reconciliation | Pending age, provider timeout, duplicate detection |
| Database | Cannot confirm order | Fail safe, trigger recovery procedure | DB health, connection errors, recovery duration |

Once a provider recovers, the system must not replay every pending request simultaneously without throttling. Rate-limit replays, prioritize messages by business rules, monitor backlogs, and enforce idempotent processing. Operations must verify queue drain, reconciliation of pending transactions, and return of SLIs/SLOs to normal before closing the incident or disabling degraded mode.

## 13. Common Mistakes

**Labeling a dependency optional just because it is off the main request path.** An async consumer might handle ledgers, stock reservations, or mandatory data sync. Evaluate consequences if the job misses its deadline.

**Caching every dependency.** Stale data may work for catalogs, not for prices, balances, access rights, or payment statuses. Each data type needs a freshness policy.

**Retrying infinitely to raise success rates.** Unbounded retries can overload the provider and bring down callers. Enforce timeouts, backoff, jitter, retry budgets, and circuit breakers.

**Treating timeouts as guaranteed failures.** For writes or payments, outcomes may be unknown. Require idempotency, status inquiry, and reconciliation.

**Bypassing security checks in degraded mode.** Fallbacks must never skip authorization, validation, or mandatory data policies.

**Using unbounded queues.** Backlogs can grow indefinitely, exhausting storage and stretching recovery time. Enforce capacity, retention, alerts, and dead-letter handling.

**Not testing return to normal.** A recovering provider can suffer burst traffic or duplicate processing during backlog replay. Recovery is part of the test plan.

**Failing to communicate degraded status.** Users or clients might mistake a pending response for completion. APIs and UIs must represent state accurately.

**Failing to update classifications when business rules change.** A once-optional feature may become mandatory under new commitments. Review dependency profiles as requirements evolve.

## Conclusion

Classifying mandatory and optional dependencies must start from each function's business outcome. Mandatory dependencies must be controlled so the system never produces wrong outcomes when they are missing; optional dependencies may be skipped, deferred, or substituted when business rules allow. Degradable functions require explicit modes, data and duration bounds, user communication, owners, and recovery criteria.

A dependency inventory delivers value when it ties each dependency to functions, criticality, failure behavior, data, SLIs/SLOs, and accountable owners. Testing both failure and recovery confirms that graceful degradation truly protects the service. This evidence enables ORR to assess real risk and make controlled launch and handoff decisions.
