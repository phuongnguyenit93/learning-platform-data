# Designing a Strategy for a New Feature with Many Integration Points

A new feature may look simple on the interface yet trigger many behind-the-scenes interactions: calling internal service APIs, writing data across multiple stores, publishing messages, waiting for workers to process, and calling external providers. If a team only tests individual screens or individual APIs in isolation, it can miss bugs in event ordering, data consistency, retries, timeouts, authorization, or duplicate side effects. If it relies solely on a large end-to-end scenario, defects become hard to localize, run times climb, and tests depend heavily on environments.

Within **VALIDATION_TESTING_STRATEGY**, designing a strategy for a new feature with many integration points means turning requirements into an executable validation model: defining journeys and boundaries, mapping dependencies, identifying risks, selecting test levels and techniques, preparing data and environments, organizing execution order, defining quality gates, and gathering evidence. The strategy must verify both successful behavior and how the system responds when one or more dependencies are slow, failing, returning duplicate results, or unavailable.

This lesson uses the example of a new ordering feature in an e-commerce system. The ordering journey integrates with identity, cart, pricing and promotions, inventory, payment, shipping, notifications, and analytics. Service names are examples; when applying this, replace them with your product's actual components, contracts, and risks.

## 1. Defining Feature Goals and Scope

### Start from user behavior and business outcomes

Before selecting tests, describe the feature from the user and business perspective. For the ordering feature, a successful flow might be:

1. The user is logged in and authorized to place an order.
2. The system confirms the cart and current prices.
3. The system applies promotions and calculates taxes and fees.
4. The system checks or reserves inventory.
5. The system creates an order in the appropriate state.
6. The system requests payment via a provider.
7. The system confirms the payment result and updates order status.
8. The system creates a shipping request.
9. The system sends a notification to the user.
10. The system records events for reconciliation and analytics.

Do not assume all steps must occur synchronously within a single request. There may be synchronous steps, asynchronous steps, and steps processed after the main transaction completes. This architectural choice directly affects how testing is designed.

### Define inputs, outputs, and business invariants

For each behavior, specify:

- Required and optional inputs.
- Required roles and permissions.
- Preconditions before the operation.
- Business rules and order of application.
- Initial and final states.
- Data created, updated, or emitted.
- Side effects on external services.
- Behavior when a step fails.
- Success conditions observable by the user.

Examples of invariants:

- An order belongs only to the correct tenant and authorized user.
- Totals on the order, payment request, and invoice must follow the same rounding rules.
- Payment cannot be confirmed for an invalid order.
- A resent order request does not create multiple orders beyond defined rules.
- Inventory is not reserved or deducted multiple times for the same order.
- A canceled order must not transition to shipped merely because a late event arrives.
- Notifications must not contain another user's data.

Invariants establish clearer oracles than merely checking HTTP 200 or a success banner on the UI.

### Define system-internal and external scope

Separate components controlled by the team from external components:

- Internal components: services, databases, queues, workers, caches, and API gateway.
- External dependencies: payment gateway, shipping carriers, email/SMS providers, or identity services.
- Operational components: CI runners, secret stores, monitoring, feature flags, and deployment systems.
- Consumers or callers: web/mobile apps, partners, back-office tools, and data platforms.

This boundary determines where to use contract tests, sandboxes, stubs, test doubles, or end-to-end checks with real providers. Never treat every dependency as controllable like an internal service.

### Finalize what is out of scope

Explicitly record unimplemented features, unsupported areas, and sandbox limitations. Anything outside test scope needs a rationale and a risk acceptor if it affects release decisions.

## 2. Mapping Integration Points

### List providers, consumers, and data flows

For each boundary, identify the sender, receiver, and exchanged data:

| Integration point | Provider | Consumer | Key data or contract |
|---|---|---|---|
| Identity | Identity service | Order API | User, tenant, role, token claims |
| Cart | Cart service | Order API | Item, quantity, price reference |
| Pricing and promotions | Pricing service | Order API | Discount, tax, currency, quote expiry |
| Inventory | Inventory service | Order workflow | Availability, reservation, release |
| Payment | Payment provider | Payment adapter | Amount, currency, payment reference, callback |
| Shipping | Shipping provider | Fulfillment service | Address, parcel, shipment status |
| Notification | Notification service | Email/SMS provider | Template, recipient, event |
| Analytics | Event platform | Data consumer | Order event, schema, event time |

This table is a starting point. Add API versions, protocols, authentication mechanisms, timeouts, retries, quota limits, and owners on both sides.

### Distinguish synchronous and asynchronous interactions

Synchronous interactions typically involve a request and response within the same processing flow. Check deadlines, error codes, schemas, retries, and caller timeout behavior.

Asynchronous interactions typically flow through queues, event buses, or callbacks. Check:

- Is the event published reliably when the business transaction commits?
- Does the consumer handle duplicate events safely?
- Is event ordering guaranteed, or must out-of-order events be handled?
- Do failed messages retry, delay, or move to a dead-letter queue?
- Can reconciliation occur when the provider succeeded but the caller missed the response?
- Which authoritative data source determines the final state?

Do not assume queues guarantee exactly-once processing. Many systems provide at-least-once delivery, so consumers need idempotency or duplicate-side-effect protection.

### Draw a dependency graph

A diagram highlights paths and fault propagation points:

~~~mermaid
flowchart TD
    U["Web / Mobile"] --> G["API Gateway"]
    G --> I["Identity"]
    G --> C["Cart"]
    G --> O["Order API"]
    O --> P["Pricing"]
    O --> V["Inventory"]
    O --> D["Order Database"]
    O --> Q["Outbox / Event Bus"]
    Q --> W["Payment Worker"]
    W --> X["Payment Adapter"]
    X --> S["Payment Provider"]
    Q --> F["Fulfillment Worker"]
    F --> H["Shipping Provider"]
    Q --> N["Notification Worker"]
    N --> M["Email / SMS Provider"]
    Q --> A["Analytics Consumer"]
~~~

Adjust the diagram to your real architecture. Add return data paths, callbacks, webhooks, retry queues, and shared dependencies when they affect outcomes.

### Identify failure points and trust boundaries

For each integration point, ask:

- At which point can the network disconnect?
- Can a request time out after the provider has already executed the side effect?
- Can a response arrive late or be resent?
- Can data be missing, wrong version, or invalid?
- Can credentials expire or lack permissions?
- Does the provider have rate limits or maintenance windows?
- Can the consumer restart mid-processing?
- Does sensitive data cross the boundary?

Mark trust boundaries, sensitive data zones, and points where one defect can affect multiple tenants or multiple orders.

## 3. Turning the Integration Map into a Risk Model

### Identify risks at each boundary

Do not just list "API error." Describe conditions, consequences, and detectability. Examples:

| Risk | Condition that could cause it | Consequence |
|---|---|---|
| Inconsistent price | Quote expires between order creation and payment | Over/under-charging or wrong invoice |
| Duplicate inventory reservation | Request retries after timeout | Stock deducted multiple times |
| Duplicate payment | Callback or message redelivered | Charged multiple times |
| Order stuck in PROCESSING | Consumer error or lost event | User does not know the outcome |
| Out-of-order events | Callback arrives after order cancellation | Invalid order state |
| Tenant leakage | Wrong token or ownership check | User views another user's data |
| Duplicate shipment creation | Worker retries after provider already created shipment | Multiple shipments for one order |
| Lost notification | Provider failure or exhausted quota | User does not receive status |
| Wrong analytics data | Incompatible event schema | Incorrect reports and business decisions |

### Score and prioritize

Evaluate each risk by:

- Severity of consequence.
- Likelihood of occurrence.
- Exposure or frequency of the flow.
- Ability to detect before impacting users.
- Recoverability and existence of workarounds.
- Blast radius across services.

You do not necessarily need a complex arithmetic formula. If using a scoring scale, clearly define each level and how ties are handled. Data, security, and financial transaction risks require separate attention even when frequency is low.

### Distinguish functional risks from integration risks

Functional risks relate to business rules, such as an incorrect discount. Integration risks relate to how multiple components coordinate, such as an event delivered twice or states failing to converge. One defect can belong to both groups.

For each risk, identify where the error originates, where it can be observed, and where side effects can be prevented. This helps place tests at the right boundary rather than checking only the final outcome.

### Define oracles and authoritative data sources

An oracle is the basis for deciding whether a result is right or wrong. For a multi-integration feature, do not rely on a single data source for every check.

Examples:

- Order database is the authoritative source for order state.
- Payment provider reference or ledger is the source for payment reconciliation.
- Inventory reservation is the source for confirming held stock.
- Event log or outbox is the source for verifying event emission.
- Shipping provider reference is the source for confirming shipments.
- Audit log is the source for verifying sensitive actions.

Explicitly state acceptable convergence time if the system is eventually consistent. A test should not fail immediately after an overly short wait when the architecture permits asynchronous processing, yet it must not wait indefinitely.

## 4. Choosing Test Levels for Each Boundary

### Unit and component tests for local logic

Place independently verifiable rules at unit or component levels:

- Calculating totals, taxes, and discounts.
- Validating legal order state transitions.
- Determining authorization to place an order.
- Building payloads sent to providers.
- Retry and backoff rules.
- State transition rules upon receiving events.
- Mapping provider errors to business errors.

Use dependency injection to control clocks, randomness, provider adapters, and data. Tests should verify behavior and invariants rather than fragile implementation details.

### Contract tests at each API and event boundary

Contract tests suit:

- Request/response between Order API and Pricing.
- Reservation payloads sent to Inventory.
- OrderCreated or PaymentConfirmed events.
- Callbacks from the Payment Provider.
- Shipment creation requests.
- Payloads sent to Notification or Analytics.

Check schemas, required fields, data types, enums, semantics, versioning, error codes, and compatibility. When providers and consumers deploy independently, verify both consumer expectations and provider fulfillment per team process.

### Integration tests for selective real interactions

Use integration tests to verify what mocks cannot prove:

- Transaction and outbox committing together.
- Database constraints and locking.
- Publishing and consuming messages.
- Idempotency when handling duplicate messages.
- Retry and dead-letter behavior.
- Cache or read-model updates.
- Adapters talking to provider sandboxes.
- Authenticated callbacks linked to the right transaction.

Select real dependencies based on risk. You do not need to spin up the entire system for every test; use containers or isolated sandboxes for the boundary under verification.

### System and E2E for critical journeys

Keep a representative set of journeys:

- Successful order placement and payment.
- Declined payment.
- User cancels before payment completes.
- Payment succeeds but callback arrives late.
- Stock runs out during checkout.
- Order is refunded or shipment completes.
- Unauthorized user cannot access another tenant's order.

E2E verifies that deployed components coordinate properly. Do not repeat every input combination in E2E; boundary cases belong at cheaper, more stable levels.

### Acceptance tests for business criteria

The product owner or business representative must confirm conditions meaningful to users: totals, order statuses, display while awaiting payment, cancellation policies, and notifications. Acceptance tests can use concrete examples or business scenarios with pre-agreed data and oracles.

## 5. Selecting Test Types and Techniques by Risk

### Functional and data integrity

Use equivalence partitioning, boundary values, decision tables, and invariant checks for:

- Zero, negative, maximum, or over-stock quantities.
- Expired, invalid, or item-restricted discount codes.
- Currencies and rounding rules.
- Missing or unsupported addresses.
- Order and payment state transitions.
- Totals and reconciliation data across systems.

For instance, a decision table can combine account status, tenant, product type, and payment method to determine whether an order can be created.

### Reliability and resilience

Test timeouts, retries, backoffs, circuit breakers, failovers, and recovery:

- Pricing times out before returning a quote.
- Inventory returns an error after the reservation request was already processed.
- Payment provider receives the request but the response is lost.
- Callbacks are redelivered.
- Queue slows down or consumer restarts.
- Shipping provider is unavailable.
- Notification provider throttles rate limits.

For each case, specify expected state, retry count, idempotency key, processing deadline, and reconciliation approach. Never blindly retry operations with financial side effects or external resource creation.

### Security and privacy

Check:

- Expired or invalid-signature tokens.
- User tampering with order ID to access other data.
- Service accounts having excessive permissions.
- Callbacks without valid signatures.
- Webhook replay.
- Sensitive data appearing in logs or messages.
- Spoofed or unchecked tenant IDs at receiving services.
- Sandbox secrets leaking into artifacts.

Use role/tenant matrices, negative testing, audit checks, and data inspections across boundaries. Test data must be de-identified and access-controlled.

### Performance and capacity

Define representative workloads: concurrent checkouts, items per cart, slow-provider rates, events per order, and traffic spikes. Measure per-service latency, end-to-end latency, throughput, queue lag, retry rate, and resource usage.

A fast E2E under low load does not prove the integration chain handles high load. Use boundary integration/load tests and system load tests for the overall flow.

### Compatibility and contract evolution

Test API versions, event schemas, old and new consumers, data migrations, and staggered rollouts. If a producer deploys before a consumer or vice versa, prove compatibility during the transition period.

## 6. Designing Strategies for Partial Failures and Side Effects

### Build a failure matrix per integration point

For each provider, consider at minimum:

- Normal success.
- Business rejection.
- Authentication or authorization error.
- Timeout before provider processes.
- Timeout after provider processes.
- HTTP 5xx or transient errors.
- Rate limits.
- Malformed schema or missing-field responses.
- Delayed responses.
- Duplicate responses or events.
- Connection drop mid-send/receive.
- Provider recovery after an outage.

Not every test must run at every level. Pick key cases at component/integration and verify representative journeys at system/E2E.

### Distinguish failure before vs. after side effects

This is critical in multi-integration systems. When a caller times out, you cannot infer the provider did not execute the operation. For example, a create-payment request may have been accepted while the response was lost.

Test design should verify:

1. Requests carry a stable operation ID or idempotency key.
2. Retries reuse the same key for the same business intent.
3. The system can query status by reference.
4. No duplicate side effects occur on retry.
5. If the outcome is uncertain, the order transitions to a pending-reconciliation state.
6. Final reconciliation outcomes are recorded and audited.

Tests should simulate both timeouts before provider processing and timeouts after the provider completes while the caller misses the response.

### Verify event ordering and state convergence

Events may arrive out of order or late. Determine:

- Which events carry a version, sequence, or occurredAt?
- Which states are terminal and which are reversible?
- Are stale events ignored?
- Does a valid late event require reconciliation?
- Can multiple events for the same order be processed concurrently?
- How quickly do read models and caches converge?

Test sequences such as PaymentFailed arriving before PaymentPending, or OrderCancelled arriving before PaymentConfirmed. The system must enforce clear state-transition rules and prevent late events from overwriting states illegally.

### Test compensations and sagas

If a workflow spans multiple steps that cannot sit inside one distributed transaction, the architecture may use sagas or compensating actions:

- Reserve stock.
- Create order.
- Request payment.
- Confirm payment.
- Create shipment.

If payment fails after reserving stock, the reservation must be released. If shipment creation fails after capturing funds, retries, pending states, or refunds may be required per rules.

Tests must verify both forward and compensating actions, including when a compensating step itself fails. Document final states and manual operational intervention when a saga cannot self-recover.

## 7. Designing Test Data and Integration Environments

### Create identifiable, isolated data

Each run should have its own run ID and dedicated data:

- Isolated tenant, user, and role.
- Dedicated cart and order.
- Isolated simulated or sandbox payment reference.
- Dedicated inventory reservation.
- Dedicated shipment and notification IDs.
- Isolated queue namespace or correlation ID.

Use immutable baseline data where possible. Data with side effects must be created within the run's namespace and cleaned up by its owner. Never share one account or order that parallel tests could mutate concurrently.

### Prepare scenario-based datasets

A minimal dataset might include:

- Single-item and multi-item carts.
- In-stock, out-of-stock, and near-threshold products.
- Valid, expired, and inapplicable discount codes.
- Valid and unsupported addresses.
- Authorized and unauthorized users.
- Approved, declined, and pending payments.
- Providers returning timeouts, rate limits, and error responses.
- Duplicate or out-of-order events.

Each fixture should record its purpose, version, initial state, and recreation method.

### Use sandboxes and test doubles deliberately

Real sandboxes are useful for checking contracts and provider-like behavior, but they can be slow, unstable, or quota-limited. Test doubles enable simulating rare failures and deterministic responses.

Allocate as follows:

- Unit/component: fakes or stubs to test logic branches.
- Contract: verify schemas and semantics with providers/consumers.
- Integration: real sandboxes or containers for critical boundaries.
- E2E: a few representative journeys against a controlled sandbox.
- Resilience: fault-injecting test doubles to trigger timeouts, duplicates, and out-of-order events.

Explicitly state which parts are verified against a sandbox and which are simulated. Never claim live provider verification if tests used only stubs.

### Manage cleanup and reconciliation

Cleanup must follow dependency order and ownership:

- Stop workers or test producers.
- Verify asynchronous tasks have finished or been recorded.
- Reconcile sandbox payments and shipments if required.
- Delete data by run ID.
- Purge temporary queue messages, caches, and objects.
- Revoke temporary credentials or tokens.
- Retain investigative artifacts per retention policy.

If a provider created non-deletable transactions or resources, record references and cleanup status. Never report a clean environment while unreconciled side effects remain.

## 8. Building the Test Matrix and Evidence Plan

### Integration and risk matrix

A practical matrix to use:

| Boundary/risk | Primary level | Type | Technique | Evidence |
|---|---|---|---|---|
| Order–Pricing: wrong total | Unit, contract, integration | Functional/data integrity | Boundary, decision table, schema | Quote, order total, tax breakdown |
| Order–Inventory: duplicate reservation | Component, integration | Reliability/data integrity | Retry, concurrency, invariant | Reservation ID and stock count |
| Order–Payment: duplicate callback | Contract, integration, E2E | Reliability/security | Signature, replay, idempotency | Payment reference, event ID, order state |
| Order–Shipping: duplicate shipment | Integration | Reliability | Timeout-after-side-effect, deduplication | Shipment reference |
| Order–Notification: wrong recipient | Component, integration | Security/functional | Recipient matrix, event assertion | Redacted message metadata |
| Order–Analytics: schema drift | Contract, integration | Compatibility/data quality | Schema validation, replay | Event schema version and consumer result |
| Full ordering journey | System/E2E, acceptance | Functional/regression | Scenario and state transition | Trace, order state, payment and shipment state |

The matrix must indicate whether tests exist, need creation, or represent a gap. If a risk is tested at multiple levels, state the specific purpose of each layer.

### Link tests to requirements and pipeline stages

Each test or suite should link to:

- Requirement/behavior ID.
- Risk ID.
- Service or boundary.
- Test level and test type.
- Technique and oracle.
- Dataset/fixture.
- Environment.
- Pipeline stage.
- Owner.
- Results and artifacts.

This lets you change an API or schema and immediately locate affected tests, data, and gates to review.

### Define pass/fail and convergence times

For asynchronous interactions, specify:

- Expected final condition.
- Overall deadline.
- Polling interval or event-wait mechanism.
- Permissible intermediate states.
- Data sources used for verification.
- Behavior if the deadline expires.
- Artifacts to preserve on failure.

Avoid long fixed sleeps when condition-based polling with a deadline works. Never wait indefinitely, as tests will hang if a consumer stops processing.

## 9. Organizing Execution Order and Quality Gates

### Run from fast feedback to cross-system evidence

A sample sequence:

1. Static analysis, lint, and config checks.
2. Unit and component tests for new logic.
3. Contract tests for APIs and events.
4. Integration tests for databases, queues, and adapters.
5. Resilience tests for critical integration risks.
6. E2E for representative journeys.
7. Acceptance, security, and performance per release conditions.
8. Post-deploy smoke/synthetic checks.

Order may vary by dependencies and time. Fast, stable checks should run early for quick feedback; checks needing sandboxes or expensive environments can run after cheaper layers pass.

### Define risk-based gates

Examples of blocking conditions:

- No severe authorization or tenant-isolation defects.
- Mandatory contracts compatible with supported providers/consumers.
- Amount, inventory, and idempotency invariants pass.
- Indeterminate transaction states stay within threshold.
- Core journeys pass in a representative environment.
- Migrations and data compatibility pass.
- Mandatory tests are not skipped or quarantined outside approved exceptions.

Gates must state who can grant exceptions and what evidence is required. Never let green status on other suites obscure mandatory tests that did not run.

### Fallback when test dependencies are unavailable

If a provider sandbox or integration environment is unavailable:

- Identify which tests can still run using contracts or test doubles.
- Explicitly note missing evidence.
- Run approved substitute checks.
- Assess residual risk level.
- Block release if mandatory evidence is missing without suitable compensating controls.
- Schedule reruns once the dependency recovers.

Never mark a blocked test as passed. Never treat a broken sandbox as proof that the product passes or fails.

### Manage timeouts, retries, and cancellation

Set timeouts on requests, tests, jobs, and whole workflows. Use retries only for safe operations with strict bounds. On cancellation:

- Propagate signals to child processes and workers.
- Stop generating new side effects.
- Save state and artifacts.
- Reconcile requests with unclear outcomes.
- Clean up by run ID.
- Record leftover resources if cleanup fails.

Especially for payments or shipments, a timeout does not mean the provider did not process the call. Query by operation reference before retrying or deleting data.

## 10. Cross-Service Observability and Diagnosis

### Use correlation IDs and traces

A journey may cross gateway, order, pricing, inventory, payment, and notification. Use correlation IDs or trace context to connect:

- Initial request.
- Service calls.
- Published events.
- Consumer handling.
- Provider callbacks.
- Compensating actions.
- Final outcomes.

Do not put sensitive data in trace attributes. Ensure IDs propagate across async boundaries per system standards.

### Collect metrics per boundary

Useful metrics:

- Request rate, error rate, and latency per provider.
- Timeout and retry rates.
- Queue lag and dead-letter queue message count.
- Rates of valid, duplicate, and rejected callbacks.
- Time from order creation to terminal state.
- Rate of released reservations.
- Rate of payments needing reconciliation.
- Rate of duplicate shipments or notifications.
- Number of sagas stuck waiting past deadline.

Metrics need thresholds and owners. Tests can verify metrics or alerts fire in controlled failure scenarios.

### Design diagnosable reports

When a test fails, reports should include:

- Run ID, test ID, and build.
- Order ID and redacted references.
- Service and boundary under test.
- Relevant requests/responses or events.
- Timestamps and before/after states.
- Correlation ID and trace link.
- Expected/actual values.
- Retry attempts and final state.
- Resources remaining after cleanup.

A report saying only "E2E failed" is insufficient for a multi-integration flow.

## 11. Testing Transitions, Rollouts, and Compatibility

### Test staggered deployments

Services may deploy at different times. Check:

- Can new consumers read events from old producers?
- Do new producers emit payloads old consumers understand?
- Do schemas support optional fields or versioning?
- Are migrations compatible with both app versions?
- Does rollback keep data in a readable state?

Use expand-and-contract when appropriate: expand schemas, deploy compatible consumers, switch producers, and only remove old fields once no consumers use them.

### Test feature flags and phased rollouts

If a feature is enabled by tenant, region, or traffic percentage:

- Verify both enabled and disabled branches.
- Test toggling flag states.
- Check data created by the new version when the flag is turned back off.
- Verify behavior does not bleed across tenants.
- Define rollback metrics and thresholds.
- Test behavior when the flag service is unavailable.

Feature flags do not replace migrations or compatibility. Verify every version combination that can coexist during rollout.

### Test rollbacks and recovery

Simulate a failed rollout after some services have updated. Verify:

- Which versions are serving.
- Whether written data is readable by the prior version.
- Whether queued messages are handled by old consumers.
- Whether reservations/payments/shipments need reconciliation.
- Whether feature flags can be turned off safely.
- Whether deployment can resume without duplicate side effects.

Do not equate code rollback with rolling back all external side effects. Dedicated compensation or reconciliation processes are needed.

## 12. Practical Example: Creating a Strategy for an Ordering Feature

### Step 1: Describe the journey and acceptance criteria

The team defines behaviors:

- Authorized users can create orders from valid carts.
- Prices, taxes, and discounts are calculated consistently.
- Stock is reserved before confirming orders per business rules.
- Payment reaches a single reconcilable outcome.
- Orders transition accurately on payment success, failure, or pending.
- Shipping is created only when fulfillment conditions are met.
- Notifications go to the right recipient without leaking data.

### Step 2: List boundaries and owners

| Component | Assumed owner | Boundary to verify |
|---|---|---|
| Order API | Commerce team | Requests, state, and transactions |
| Pricing | Pricing team | Quotes, taxes, and discounts |
| Inventory | Supply team | Reservations and releases |
| Payment adapter | Payments team | Provider contract and idempotency |
| Shipping adapter | Fulfillment team | Creating and canceling shipments |
| Notification | Messaging team | Recipients, templates, and retries |
| Event platform | Platform team | Delivery, ordering, and retention |

Owner names must be replaced with actual teams. Each boundary needs coordination on both provider and consumer sides.

### Step 3: Build an initial risk register

| ID | Risk | Suggested priority | Primary evidence |
|---|---|---|---|
| R-01 | Wrong total calculated | High | Unit, component, integration |
| R-02 | Duplicate stock reservation | High | Integration, concurrency |
| R-03 | Duplicate charge after retry | Very high | Payment idempotency, replay |
| R-04 | Forged or replayed callback | Very high | Signature, security tests |
| R-05 | Order stuck in intermediate state | High | Async integration, E2E |
| R-06 | Duplicate shipment created | High | Provider reference, retry tests |
| R-07 | Tenant data leakage | Very high | API/system security |
| R-08 | Incompatible event schema | Medium to high | Contract and compatibility |

Priorities must be confirmed using product risk criteria, user scope, and real consequences.

### Step 4: Choose tests and oracles

- R-01: check boundary values, multiple discount types, and total invariants.
- R-02: run two concurrent requests to reserve the last unit of stock, verifying only valid quantity is held.
- R-03: simulate provider succeeding while response times out, then retry with the same idempotency key.
- R-04: send invalid-signature callbacks, stale callbacks, and duplicate callbacks; verify rejection or idempotent handling.
- R-05: stop consumer, send events, then restart; verify order state converges within deadline.
- R-06: simulate timeout after shipment creation and verify no second shipment is created.
- R-07: use another tenant's token to access an order ID; verify rejection and no data leak.
- R-08: run consumer contracts against old and new schemas during transition.

Oracles must come from authoritative data sources and verify both business state and side effects.

### Step 5: Prepare data and environments

Create tenants, users, carts, products, inventory, discounts, and provider references scoped by run ID. Use a sandbox for selected real journeys, and test doubles to inject timeouts and out-of-order events. Each run has its own queue namespace and resource registry. Prepare cleanup and reconciliation before running tests with side effects.

### Step 6: Arrange the pipeline

- Pull request: unit, component, contract, and static security.
- Post-integration: database/queue/provider adapters, idempotency, and concurrency.
- Nightly: journey E2E, partial failures, and broad regression.
- Pre-release: performance, security, migration, and acceptance.
- Post-deploy: smoke/synthetic, metrics, and scoped canary.

Mandatory gates cover financial invariants, tenant isolation, contracts, and indeterminate transaction states. If the sandbox is unavailable, clearly report missing evidence and apply release decisions per policy.

### Step 7: Verify strategy completeness

The team reviews:

- Does every high risk have a test or compensating control?
- Do boundaries have owners on both sides?
- Are timeouts after side effects tested?
- Are duplicate and out-of-order events handled?
- Is data isolated and cleanly removed?
- Does the pipeline have fallbacks when providers or environments fail?
- Are artifacts sufficient for cross-service investigation?
- Does rollback account for data and external side effects?

Review findings must generate an action list with owners and deadlines before the feature enters release gates.

## 13. Common Mistakes

- **Testing only individual service APIs:** misses cross-system journeys and states.
- **Having only one huge E2E:** hard to pinpoint defects and prone to flakiness.
- **Mocking all dependencies:** misses contracts, transactions, and real integration behavior.
- **Believing timeout means the provider never processed:** causes duplicate side effects on retry.
- **Assuming at-most-once message delivery:** misses duplicates and idempotency.
- **Not testing out-of-order events:** states can be overwritten illegally.
- **Checking only HTTP 200:** fails to verify persisted data and side effects.
- **Lacking a clear oracle source:** marks passing based on non-authoritative data.
- **Sharing data across runs:** causes collisions and order-dependent tests.
- **Skipping cleanup and reconciliation:** leaves stale transactions or sandbox resources.
- **No fallback when providers fail:** blocks pipelines without explicit risk decisions.
- **Testing only happy paths:** ignores partial failures, retries, callbacks, and recovery.
- **Not testing multi-version rollouts:** producers and consumers may become incompatible.
- **Lacking cross-service tracing:** wastes investigation time when tests fail.
- **Not linking tests to risk IDs:** obscures which gaps to prioritize.

## 14. Deliverables Needed Before Finalizing a Multi-Integration Feature Strategy

A sufficient strategy should contain:

1. **Behavior and acceptance description:** inputs, outputs, states, and business invariants.
2. **Architecture and integration map:** providers, consumers, protocols, data, and owners.
3. **Risk register:** trigger conditions, consequences, likelihood, and priorities.
4. **Level/type/technique matrix:** which test checks which risk and why.
5. **Contract and compatibility plan:** APIs, events, schemas, versioning, and rollouts.
6. **Partial failure plan:** timeouts, retries, duplicates, out-of-order, rate limits, and recovery.
7. **Data plan:** fixtures, namespaces, seeds, sandboxes, and reconciliation.
8. **Environment plan:** required services, configs, readiness, quotas, and cleanup.
9. **Oracles and evidence:** authoritative data sources, traces, metrics, and artifacts.
10. **Pipeline plan:** stage order, gates, fallbacks, and release conditions.
11. **Rollout/rollback plan:** feature flags, multi-version compatibility, and compensating actions.
12. **Ownership and review schedule:** accountable people, dependencies, and post-incident updates.

Before finalizing, review:

- Are journeys and business invariants clearly described?
- Does every integration point have a provider, consumer, contract, and owner?
- Are synchronous and asynchronous flows distinguished?
- Are timeout-after-side-effect, retry, duplicate, and out-of-order event risks tested?
- Are authorization, tenant isolation, and sensitive data tested?
- Are oracles anchored in authoritative data sources?
- Does each major risk have tests at the right level with evidence?
- Are sandboxes, test doubles, and real dependencies used deliberately?
- Is data isolated per run and cleanly reconciled/cleaned up?
- Does the pipeline have clear gates and fallbacks when environments or providers are unavailable?
- Are traces and artifacts sufficient for cross-service debugging?
- Do rollouts and rollbacks handle data, messages, and external side effects?
- Are owners and open action items recorded?

Designing a strategy for a new feature with many integration points requires looking across the entire journey as well as the boundaries where data and side effects cross. When teams combine dependency mapping, risk analysis, multi-level testing, partial-failure simulation, isolated data, and traceable evidence, the strategy verifies both business outcomes and interaction resilience. Start from high-consequence risks, verify each boundary, and expand to the end-to-end journey before locking release conditions.
