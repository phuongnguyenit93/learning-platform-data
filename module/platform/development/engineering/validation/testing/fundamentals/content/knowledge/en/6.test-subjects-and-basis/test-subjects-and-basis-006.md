# Internal Dependencies, External Systems, and Integration Touchpoints

**Chapter:** Test Subjects and Basis  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Identify the **test object** and distinguish it from the **test basis** used to define expected behavior.
2. Recognize internal dependencies, external systems, and the touchpoints between them in an application.
3. Analyze responsibility boundaries, data flows, and contracts across APIs, events, databases, files, callbacks, and other integration channels.
4. Select appropriate test levels and methods: component testing, integration, contract, system/end-to-end; using real dependencies, sandboxes, or test doubles deliberately.
5. Design test cases for communication failures, timeouts, retries, malformed data, duplicates, out-of-order messages, version changes, and partial failures.
6. Prepare environments, data, observability, and evidence to assess risks at system boundaries.

## 1. Why Understand Dependencies and Touchpoints?

A feature rarely operates in isolation. When a buyer confirms an order, the application may check inventory, compute shipping, apply promotions, call a payment gateway, save the order, and send notifications. Each component can pass isolated tests yet the whole flow can fail when components exchange data.

Examples:

- Order service sends amount `200000`, while the payment gateway interprets the field in minor currency units, scaling the amount up or down improperly.
- Inventory service responds slowly; order service times out and retries the reservation, creating multiple reservations for one order.
- An internal service emits `OrderPaid`, while invoicing still expects the old `paymentStatus` field; both sides no longer share the same contract.
- The email provider accepted the send request, yet its response dropped. The application retries and sends duplicate notifications.

These issues surface at **touchpoints**: where one component sends or receives data, invokes operations, publishes/consumes events, shares state, or relies on another component's behavior.

Testing must see both the component under test and the dependency web able to alter its behavior. With clear boundaries, teams know what to test, which source sets expectations, what to simulate, and where to gather evidence.

## 2. Test Object and Test Basis

These two concepts relate yet answer different questions.

| Concept | Question | Examples |
|---|---|---|
| **Test object** | Which product, component, interface, or artifact are we evaluating? | Order service, payment API, gateway adapter, event schema, end-to-end ordering flow. |
| **Test basis** | Based on what information do we define conditions and expected results? | Approved business rules, API contracts, architecture diagrams, data rules, security standards, acceptance criteria. |
| **Test condition** | Which aspect of the object needs evaluation? | Order transitions to PAID only upon valid payment confirmation. |
| **Test case** | Which specific inputs, conditions, steps, and expected results test that condition? | Send valid payment response; verify order status, transaction, and emitted events. |

### 2.1. Test Objects Span Multiple Scopes

Depending on the goal, the object can be:

- **A function or class:** fee calculator, permission checker, data mapper.
- **A component or service:** order, inventory, identity, or notification service.
- **An interface:** REST API, RPC, queue, webhook, UI, or file exchange format.
- **A group of integrated components:** order + inventory + payment.
- **A whole system or journey:** from buyer building a cart to order confirmation appearing in purchase history.
- **A non-executable artifact:** requirements, designs, schemas, deployment scripts, ops runbooks.

One test may evaluate multiple objects at once. For instance, an end-to-end test traverses UI, API, database, and sandbox payment provider. Document scope clearly so failures can be localized and routed to the right owners.

### 2.2. Where Does the Test Basis Come From?

Common basis sources:

| Source | Information extracted | Example test questions |
|---|---|---|
| Business requirements, user stories, acceptance criteria | Rules and outcomes users need | When is an order considered paid? |
| Architecture diagrams, data flows, design decisions | Components, boundaries, sequences, dependencies | Which component owns order status? |
| API contracts, schemas, SDK docs | Structures, types, response codes, versions | What unit and precision does `amount` use? |
| Event contracts, queues/topics, retry rules | Event names, schemas, ordering, delivery guarantees | Does the consumer accept duplicate events? |
| Data models, migrations, DB constraints | Data types, keys, relationships, consistency | Can two transactions share an idempotency key? |
| Security rules, privacy policies, standards | Authentication, authorization, encryption, data handling | Does the token carry right scope and expiry? |
| SLA/SLO, performance & ops requirements | Latency thresholds, load, availability, recovery | How does the system react when a dependency slows? |
| Logs, metrics, traces, incident reports | Actual behavior and past failure patterns | Which service concentrates timeouts? |
| User feedback, support workflows | Expectations and pain points in real usage | Do buyers understand "verifying payment" status? |

Not all sources share equal trustworthiness. When requirements, contracts, and current behavior conflict, log the conflict and clarify with business/technical owners. Never quietly adopt current source-code behavior as expected, as the code itself may hold the defect.

**A basis needs versions and provenance.** Record document ID/title, contract version, effective date, or commit. When contracts change, re-evaluate affected test cases and old results against the right version.

## 3. Classifying System Dependencies

### 3.1. Internal Dependencies

Internal dependencies are components within the product or technical ecosystem directly controlled by the organization. Examples:

- **Modules/libraries:** pricing functions, auth checkers, date-time conversion libraries.
- **Internal services:** orders calling inventory, user profiles, promotions, invoicing.
- **Databases:** order, transaction, inventory tables, indexes, and constraints.
- **Caches:** session, pricing, permission, or temporary stock data.
- **Message brokers:** internal queues/topics and event consumers.
- **Background jobs/schedulers:** reservation expiration, reconciliation, or notification jobs.
- **Files and storage:** imports/exports, attachments, reports, internal object storage.
- **Configuration and feature flags:** endpoints, retry limits, load thresholds, feature toggles.

Internal dependencies give teams visibility into code, logs, schemas, and versioning. Yet control does not erase risk: services may be owned by other teams, deployed on different schedules, hold separate data, or maintain legacy contracts.

### 3.2. External Systems

External systems sit outside the deployment boundary or direct control of the testing team. Examples:

- Payment gateways, banks, e-wallets.
- SMS, email, and push notification providers.
- Federated login (OAuth/OIDC) and identity verification services.
- Shipping, mapping, geolocation, tax, or FX-rate APIs.
- Data partners and customer ERP/CRM systems.
- Third-party cloud, storage, analytics, or fraud-prevention services.
- Customer devices or software connecting over public protocols.

For external dependencies, teams rarely edit provider code or control release schedules. Integration quality depends on contracts, service limits, sandboxes, auth policies, quotas, networks, and vendor change notices.

**External does not mean always unreliable.** Even a high-SLA service can time out, rate-limit, reject deprecated versions, or alter payloads. Your system must handle those states per agreed requirements.

### 3.3. Classifying by Dependency Mechanism

Beyond ownership boundaries, classify by interaction style:

| Dependency style | Characteristics | Risks to examine |
|---|---|---|
| Synchronous request/response | Caller waits for immediate reply | Timeouts, latency, HTTP/RPC errors, retries, connection limits |
| Asynchronous messaging/events | Sender need not wait for consumer completion | Duplicates, out-of-order, lost messages, poison messages, slow consumers |
| Shared database | Multiple components read/write or rely on schema | Write contention, constraints, migrations, access rights, coupling |
| File/batch exchange | Data transferred in batches or schedules | Missing/corrupt files, schema drift, encoding, duplicate rows, partial runs |
| Callbacks/webhooks | External system calls back into application | Signature checks, replays, duplicate events, out-of-order, endpoint downtime |
| Config/infrastructure dependencies | Behavior relies on DNS, certs, secrets, flags, clocks | Misconfiguration, expired secrets, clock skew, env drift |

One system often uses multiple mechanisms simultaneously. For instance, a payment gateway is called synchronously to initiate a charge, then sends an asynchronous webhook delivering final status.

## 4. Touchpoints: Where Contracts Are Enforced

A **touchpoint (interface/boundary)** is where two components exchange information or rely on each other's behavior. Touchpoints carry high risk because each side can make different assumptions about data, timing, state, and responsibility.

### 4.1. Common Touchpoint Types

| Touchpoint | What to specify | Test examples |
|---|---|---|
| REST/HTTP API | Method, path, headers, auth, schema, status codes, timeouts | Valid data, missing fields, wrong types, expired tokens |
| RPC/gRPC | Service/method, protobuf schema, deadlines, statuses, compatibility | Old client calling new server; exceeded deadline |
| Events/messages | Topic, event name, schema, key, ordering, delivery guarantees | Consumer handles duplicate messages or new fields |
| Database | Schema, transactions, constraints, isolation, ownership | Concurrent writes, rollbacks, compatible migrations |
| File/batch | Format, encoding, delimiter, filename, checksum, schedule | Empty files, missing columns, bad rows, resent batch |
| Webhook/callback | Endpoint, signature, timestamp, replay protection, retries | Bad signature, duplicate callbacks, callback arriving before sync reply |
| SDK/library | Version, initialization, exceptions, defaults, lifecycle | Upgrading library version and checking defaults |
| User interface | State, validation, formatting, interactions | Slow or failing APIs; UI shows truthful state |

### 4.2. A Contract Is More Than JSON Structure

A solid integration contract covers multiple dimensions:

1. **Structure:** field names, types, required/optional, enums, schema version.
2. **Semantics:** what fields mean, currency units, timezones, rounding rules, state meanings.
3. **Protocol:** methods, headers, response codes, error format, exchange order.
4. **Security:** auth, permissions, scopes, signatures, encryption, sensitive data limits.
5. **Timing:** timeouts, deadlines, SLAs, ordering, expiration, retry windows.
6. **Safe repeatability:** idempotency, correlation IDs, duplicate request/message handling.
7. **Compatibility:** rules for adding/removing fields, enum changes, client/server versioning, migration windows.
8. **Operations:** quotas, rate limits, circuit breakers, retry policies, monitoring, incident handling.

For example, both sides may agree on an integer `amount` field, yet one side means **200,000 VND** while the other expects **200,000 minor currency units**. Field names and types match, yet mismatched semantics cause severe discrepancies.

### 4.3. Defining Ownership and Responsibility Boundaries

In multi-service architectures, different teams own different pieces. Document clearly:

- Who owns the source of truth?
- Which component holds authority to create/update state?
- Does the caller or receiver manage timeouts/retries?
- Who publishes schemas and announces contract changes?
- When a dependency stops responding, who decides fallback or halts the flow?
- Where are logs, traces, and correlation IDs created, and across which boundaries do they propagate?

For instance, the order service owns order status while the payment gateway owns provider-side transaction status. Never infer HTTP 200 means funds were captured; follow contract rules for initiation replies, webhooks, and reconciliation.

## 5. Test Basis for Touchpoints

Reliable expected results require combining multiple basis types:

### 5.1. Business Basis

States the intent and invariants to protect:

- Orders mark PAID only after payment confirms per rules.
- Never create two capture transactions for one business intent.
- Never deduct inventory beyond sellable quantity.
- Users view only data within their permissions.
- Invoices and orders match on order ID, amount, currency, and status.

### 5.2. Technical Basis

Includes API specs, event schemas, sequence diagrams, data models, retry configs, deadlines, auth rules, SDK docs, and architectural decisions. These define exact inter-component mechanics.

### 5.3. Quality and Operational Basis

Includes performance thresholds, SLOs, security policies, recovery runbooks, logs/metrics/traces, and past incidents. These guide error conditions and measurement criteria.

### 5.4. Resolving Basis Conflicts

Suppose:

- Business requirements say orders confirm after successful payment.
- Legacy API docs say `PENDING` counts as success.
- Current code maps every HTTP 2xx to `PAID`.

Never treat current code as truth and mark tests PASS. Clarify the exact meaning of `PENDING`, applicable contract version, final confirmation rules, and decision authority. Until resolved, log a **basis ambiguity** rather than inventing business-risky expected results.

## 6. Characteristic Risks at Integration Boundaries

### 6.1. Communication and Timing Failures

- **Timeouts:** caller receives no reply before deadline. Never assume the receiver did not process the request.
- **Latency spikes:** system replies yet too slowly, exhausting threads, connection pools, or queues.
- **DNS/TLS/certificates:** unresolved hostnames, expired certificates, or hostname mismatches.
- **Mid-flight disconnects:** connection closes after request was sent or processed by receiver.
- **Clock skew:** drifting clocks across systems affecting tokens, signatures, timestamps, and event ordering.

Tests must verify deadlines, timeout triggers, post-timeout transaction state, and status-lookup mechanisms. **A timeout does not equal a business failure**: the far side may have succeeded while the reply dropped.

### 6.2. Retries, Duplicates, and Ordering

Retries overcome transient errors yet risk duplicate side effects. Verify:

- Do retries cap attempt counts and apply backoff?
- Do retries target only transient errors or mistakenly retry business errors like "card declined"?
- Do retries of the same operation keep the same idempotency key?
- Can messages arrive more than once? Do consumers deduplicate safely?
- Can out-of-order events roll state backward?
- When retries exhaust, are dead-letter queues, alerts, and manual recovery available?

### 6.3. Data and Semantics

Test required fields, null/empty values, encoding, numeric precision, units, timezones, identifiers, unknown enums, oversized payloads, pagination, and schema evolution. Distinguish:

- **Validation:** does data conform to contract?
- **Transformation/mapping:** are fields renamed, unit-converted, or normalized properly?
- **Persistence:** is data saved accurately and consistently?
- **Presentation:** does displayed data preserve accurate meaning?

An API can return 200 while corrupting transformed data. Checking HTTP status alone is never enough.

### 6.4. Security and Privacy

At every touchpoint, check:

- Tokens/credentials transmitted and stored securely, never logged.
- Access control enforced at the authoritative side, not solely in the UI.
- Webhook signatures verified; timestamps/nonces or equivalents block replays.
- Sensitive data minimized, encrypted, and masked in logs or errors.
- External errors never expose stack traces, secrets, or internal details to users.
- Test accounts, sandboxes, and synthetic data cannot cross into real user data.

Never use real personal data or real payment info arbitrarily to reproduce bugs. Follow organizational access, retention, and anonymization policies.

### 6.5. Partial Failures and Consistency

In distributed systems, step one may succeed while step two fails—for example, gateway captures money yet order service fails to persist status. Systems need reconciliation, safe retries, or business compensation.

Scenarios to verify:

- DB write succeeds yet event publish fails.
- Event sent yet consumer fails to update DB.
- One service processes while another times out.
- Callback arrives before or after expected timing.
- Stale cache diverges from source of truth.
- One step rolls back while external effects cannot roll back.

Never assume a single database transaction spans multiple services and external vendors. Verify the actual consistency and recovery mechanisms implemented in the architecture.

## 7. Choosing a Test Strategy: Real Dependencies, Sandboxes, or Test Doubles?

No single approach fits every situation. Choose based on evidence goals, risk, accessibility, and environment cost.

### 7.1. Component Testing with Simulated Dependencies

At component level, replace dependencies with test doubles to control inputs and responses.

| Test double | Role | Example |
|---|---|---|
| **Stub** | Returns predefined data/values | Simulated payment gateway returns APPROVED or DECLINED. |
| **Mock** | Verifies configured interaction expectations | Verifies service sends right amount, currency, and idempotency key. |
| **Fake** | Simplified working implementation | In-memory store replacing real DB in component tests. |
| **Spy** | Records calls to observe interactions | Records how many events were sent or retry attempts made. |

Test doubles keep tests fast, stable, and able to trigger rare conditions. Yet they reflect only what the author simulated. If a stub always returns schema-compliant data, tests do not prove the real vendor does; if a mock mirrors flawed code assumptions, tests still PASS.

**Rule of thumb:** use test doubles to test component logic; use contract/integration tests to verify real compatibility between sides.

### 7.2. Contract Testing

Contract tests verify whether provider and consumer follow the agreed contract.

- **Consumer-driven contracts:** consumer defines how it uses provider; provider verifies it satisfies those interactions.
- **Provider contract/schema validation:** provider verifies actual responses/events obey published schemas and rules.
- **Compatibility tests:** check old and new versions cooperate during rolling upgrades.

Contract tests excel for APIs and events across independently deployed teams/services. They do not replace all end-to-end tests: valid contracts can still suffer misconfiguration, unexpected real data, or broken multi-step business flows.

### 7.3. Integration Testing with Real or Sandbox Dependencies

When real communication needs verification, use controlled integration environments:

- Test databases to check transactions, constraints, and migrations.
- Test brokers to check publish/consume, acks, retries, and dead-lettering.
- Payment gateway sandboxes to check auth, requests, callbacks, and transaction states.
- Partner staging environments where permitted, with test credentials and synthetic data.

Sandboxes often differ from production in data, load, latency, quotas, and error modes. Document differences and supplement with post-release observability.

### 7.4. System/End-to-End Testing

End-to-end tests verify journeys spanning multiple boundaries per business scenarios. Example:

1. Buyer confirms order.
2. System checks/reserves inventory.
3. Order initiates sandbox payment.
4. Callback confirms transaction.
5. Order transitions and emits event.
6. Notification service receives event and sends test email.
7. Purchase history displays accurate status and amount.

E2E tests carry high value yet run slower, depend heavily on environments, and isolate faults poorly. Keep critical E2E scenarios lean while pushing data variants and detailed logic to lower levels.

## 8. Mapping Dependencies and Selecting Checkpoints

Before designing a test suite, build a **dependency map** for critical flows.

~~~mermaid
flowchart LR
    UI["Web / Mobile UI"] --> API["Order API"]
    API --> ORD["Order Service"]
    ORD --> INV["Inventory Service"]
    ORD --> PROMO["Promotion Service"]
    ORD --> DB[("Order Database")]
    ORD --> PAY["Payment Adapter"]
    PAY --> EXT["External Payment Gateway"]
    EXT -. "Webhook / callback" .-> PAY
    PAY --> ORD
    ORD -. "OrderPaid event" .-> BUS[["Internal Event Broker"]]
    BUS --> NOTIFY["Notification Service"]
    NOTIFY --> EMAIL["External Email Provider"]
~~~

This diagram is illustrative. Real maps should add protocols, call directions, owners, exchanged payloads, timeouts, retry policies, and test environments.

### 8.1. Dependency Inventory Template

| Component/touchpoint | Type | Data or contract | Owner | Key risks | How to test |
|---|---|---|---|---|---|
| Order → Inventory | Internal, API | SKU, quantity, reservation ID | Order/Inventory teams | Double reservation, negative stock, timeouts | Contract + integration + concurrency tests |
| Order → Promotion | Internal, API | subtotal, code, currency, discount | Promotion team | Threshold errors, unit errors, stacking rules | Component + contract + boundary tests |
| Order → Payment Adapter | Internal, API | order ID, amount, currency, idempotency key | Payment team | Mapping errors, unsafe retries | Component + integration |
| Payment Adapter → Gateway | External, API | auth, charge request, response code | Vendor + integration team | Timeouts, quotas, API changes | Contract + sandbox + fault simulation |
| Gateway → Webhook | External inbound | event ID, signature, transaction status | Integration team | Spoofed callbacks, duplicates, out-of-order | Security + integration |
| Order → Event Broker | Internal, async | OrderPaid schema/version | Platform team | Lost/duplicate events, slow consumers | Contract + integration |
| Notification → Email | External, API | recipient, template, locale | Vendor + notifications team | Duplicate sends, rate limits, wrong content | Stub + sandbox + safe end-to-end |

### 8.2. Risk-Based Prioritization

A simple prioritization scores **likelihood × impact** on an agreed scale, optionally factoring detectability, external coupling, change frequency, and recovery difficulty. This is a prioritization aid, not exact statistical probability.

| Touchpoint risk | Potential impact | Suggested priority |
|---|---|---|
| Gateway timeout after charging funds | Double charge or wrong order status | Very high |
| Promotion API misinterprets currency unit | Wrong order total charged | High |
| Duplicate notification event | Customer receives multiple emails | Medium, depending on impact |
| Secondary icon loads slowly | Minor UI degradation | Lower unless blocking tasks |

Priorities must come from real context, never guessed from system names. A tiny touchpoint handling permissions or money can carry higher risk than a large integration serving secondary content.

## 9. Process for Designing Tests at a Touchpoint

### Step 1. Define Boundary and Questions to Answer

Example: "Order Service calls Payment Adapter; when the gateway times out, does the order avoid duplicate charges and resolve final status?"

Identify caller, receiver, protocol, owners, exchanged data, and observation points.

### Step 2. Select Authoritative Basis

Gather business requirements, API contracts, gateway docs, retry policies, transaction state diagrams, and ops criteria. If rules for post-charge timeouts are missing, log the gap and get owner decisions.

### Step 3. Identify Invariants and States

Examples:

- One order never holds two successful charges for the same payment attempt.
- Same idempotency key behaves consistently per contract.
- Order moves to PAID only with valid confirmation evidence.
- Timeouts never auto-transition transactions to DECLINED while outcome remains unknown.

### Step 4. Design Data and Conditions

Prepare valid, declined, pre-gateway timeout, post-processing timeout, duplicate callback, invalid signature, expired token, and retry scenarios. Every dataset needs defined initial state and post-test cleanup.

### Step 5. Choose Test Levels and Environments

Test adapter logic with stubs/mocks; contracts with contract tests; live protocols with sandboxes; key journeys with E2E. Avoid using production to intentionally induce errors or unauthorized load.

### Step 6. Define Expected Results and Observations

Assert beyond HTTP status. Check charge counts, order states, transaction IDs, emitted events, correlated logs/traces, and stored records. Ensure logs redact tokens, card numbers, and personal data.

### Step 7. Record Limitations and Outcomes

Document contract versions, environments, sandbox limits, test data, actuals, defects, and untested areas. A PASS only confirms the executed scope and conditions.

## 10. Practical Example: Order and Payment Gateway Integration

### 10.1. Context and Assumed Contract

An e-commerce application has:

- **Order Service** owning order status.
- **Payment Adapter** translating internal contracts to provider contracts.
- **Payment Gateway** external system processing transactions.
- **Webhook endpoint** receiving async outcomes from gateway.

Assumed contract:

1. Order sends `orderId`, `amountMinor`, `currency`, `idempotencyKey`.
2. `amountMinor` is an integer in the declared currency's smallest unit; e.g., 200,000 VND follows the contract's currency rules without guessing units.
3. Gateway can return `APPROVED`, `DECLINED`, or `PENDING`.
4. Final outcome may arrive via signed webhook.
5. Resending the same idempotency key must create no new charge per provider guarantee.
6. Order transitions to `PAID` only when outcome is validly confirmed.

This is an assumed contract for learning test design; real integrations must follow the vendor's official API docs and version.

### 10.2. Boundary Test Case Table

| ID | Condition | Action | Expected result |
|---|---|---|---|
| PAY-01 | Valid request, gateway returns APPROVED | Send payment request | One transaction recorded; order moves to PAID per contract |
| PAY-02 | Gateway returns DECLINED | Send valid request | Order does not move to PAID; proper message; no successful charge logged |
| PAY-03 | Gateway returns PENDING | Send valid request | Order stays awaiting confirmation; never assumed PAID |
| PAY-04 | Timeout before gateway processes | Simulate early connection failure | System applies retry/lookup policy; no corrupt state created |
| PAY-05 | Gateway charged yet response dropped | Intentionally drop response in sandbox | Safe retry; zero duplicate charges; state reconciled |
| PAY-06 | Valid webhook delivered twice | Send same event ID twice | Idempotent update; zero duplicate side effects |
| PAY-07 | Webhook with invalid signature | Send unauthenticated payload | Rejected; order state unchanged |
| PAY-08 | Webhook arrives out of order | Send PENDING after APPROVED or stale event | State does not regress unlawfully |
| PAY-09 | Wrong currency or amount | Send contract-violating data | Rejected/routed to proper error handling; never charges wrong sum |
| PAY-10 | Expired token or missing scope | Call gateway with invalid credential | Auth error handled safely; secrets never leaked |

### 10.3. Example Duplicate-Webhook Check

Illustrative pseudocode:

~~~python
def handle_webhook(event):
    verify_signature(event)

    if event.id in processed_event_ids:
        return "ALREADY_PROCESSED"

    with transaction():
        record_event_id(event.id)
        update_payment_state(event.payment_id, event.status)
        update_order_if_allowed(event.order_id, event.status)

    return "ACCEPTED"
~~~

This illustrates the concept only. Real implementations must handle atomicity of recording `event.id` and state updates, concurrent webhooks, vendor-standard signature validation, secure persistence, and valid state rules. If `event.id` were recorded separately before updating state and the process crashed, the system could mark the event processed while leaving business state incomplete.

Tests should resend the same event ID, fire concurrently, interrupt between persistence steps, then inspect final states and recovery—not just check HTTP 200.

### 10.4. Evidence to Collect

- Requests/responses stripped of tokens and sensitive data.
- Test correlation IDs, transaction IDs, event IDs, and idempotency keys.
- Pre/post order and payment statuses.
- Actual transaction count in sandbox.
- Logs/traces across touchpoints and response times.
- API, adapter, schema versions, and timeout/retry configs.
- Webhook signature and duplicate-event check outcomes.

If a sandbox cannot simulate post-charge timeouts or out-of-order callbacks, note the gap and test at an appropriate layer via controlled test doubles/fault injection. Never claim real-vendor behavior was verified for unexecuted scenarios.

## 11. Environments and Data for Integration Testing

### 11.1. Distinguishing Environments

| Environment | Purpose | Caveats |
|---|---|---|
| Local/unit | Fast logic checks with test doubles | Does not prove config or real communication. |
| Component/integration test | Connects internal components and test dependencies | Needs deterministic seed data and cleanup. |
| Third-party sandbox | Tests vendor-simulated protocol and behavior | Often differs from production load, data, or errors. |
| Staging/pre-production | Tests near-prod config and integrated journeys | Strictly govern credentials, data, and access. |
| Production | Operational monitoring and authorized safe checks | Never inject risky transactions or excessive load. |

### 11.2. Data to Prepare

- Unique identifiers per run to prevent collisions.
- Valid data, boundaries, schema-invalid payloads, and legacy states.
- Sandbox accounts/credentials with least privilege.
- Duplicate, out-of-order, and concurrent-contention scenarios.
- Data cleanup or test-data tagging to avoid polluting reports.
- Synthetic data free of real personal data unless strictly required and authorized.

### 11.3. Reproducibility

A trustworthy integration test records:

- Application and dependency versions.
- Endpoint, timeout, retry, and feature flag configs.
- Schema/API versions.
- Seed data and external states.
- How simulated responses or faults were triggered.
- Observed evidence and cleanup steps.

If outcomes depend on leftover state from prior runs, tests turn flaky and useless as release evidence. Isolate data, reset cleanly, or use separate namespaces.

## 12. Touchpoint Test Design Checklist

Before finalizing a plan, ask:

- [ ] Defined test object, boundaries, and owners on both sides?
- [ ] Gathered correctly versioned business basis and contracts?
- [ ] Clarified data types, units, nullability, enums, encoding, and time rules?
- [ ] Covered auth, permissions, signatures, and sensitive data handling?
- [ ] Considered timeouts, retries, idempotency, duplicates, and out-of-order events?
- [ ] Checked partial failures, recovery, reconciliation, and final states?
- [ ] Deliberately chosen test doubles, contract tests, sandbox, or E2E per goal?
- [ ] Prepared isolated data/environment and cleanup procedures?
- [ ] Defined expected results, oracles, logs/metrics/traces, and evidence to retain?
- [ ] Documented sandbox limits and untested residual risks?

Checklists prevent missed questions; they never replace product-specific risk analysis.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Every service passed unit tests, so integration will pass." | Combined behavior, contracts, ordering, timeouts, and cross-boundary data can still fail. |
| "HTTP 200 means business success." | Interpret body, business state, and persisted evidence per contract. |
| "Mocking the provider is enough to test integration." | Mocks verify consumer logic under simulated rules; contracts/sandboxes add real compatibility evidence. |
| "External systems have SLAs, so error testing isn't needed." | SLAs do not eliminate timeouts, quotas, auth errors, schema changes, or outages. |
| "More retries always increase reliability." | Unbounded or non-idempotent retries amplify load and duplicate side effects. |
| "Just validating JSON schema is enough." | Semantics, units, states, permissions, timing, and operational rules are also part of the contract. |
| "Sandboxes behave identically to production." | Sandboxes differ in data, load, quotas, latency, and error paths; note limits explicitly. |
| "The more E2E tests, the better." | E2E is costly and hard to isolate; balance component, contract, and integration tests by risk. |

## 14. Practice Exercises

### Exercise 1 — Mapping Touchpoints

**Scenario:** A food-delivery app consists of Mobile App, Order Service, Restaurant Service, Delivery Service, and an external map provider. When a customer orders food, the system confirms restaurant acceptance, finds a driver, and displays ETA.

Tasks:

1. Identify at least five touchpoints and classify internal/external, sync/async.
2. Choose test basis sources for each touchpoint.
3. State one risk and one test case with expected result for at least three touchpoints.

**Suggested Answer:**

- Mobile App → Order API: internal, synchronous; basis is API contract and acceptance criteria; test expired token, missing items payload, order-creation response.
- Order → Restaurant Service: internal, via API/events; test restaurant rejection or slow response ensuring order never marks accepted falsely.
- Order → Delivery Service: internal, typically async; test no driver found, duplicate trip requests, redelivered events.
- Delivery Service → Map Provider: external, synchronous; test quotas, timeouts, bad coordinates, API version, fallback.
- Delivery → Mobile App: internal event/API; test ETA updates ensuring stale events never overwrite newer states.

### Exercise 2 — Choosing Test Doubles vs. Sandbox

**Scenario:** An SMS service needs tests for content formatting, provider error handling, callback signatures, and quotas.

Choose suitable methods for each goal and explain evidence limits.

**Suggested Answer:**

- Content logic, templates, recipient selection: unit/component tests with stubs/fakes.
- Provider returning rate limit or timeout: mocks/stubs for repeatable fault injection; verify retry/backoff and no unintended duplicate sends.
- Request schema, auth, response mapping: contract tests.
- Real protocol, sandbox credentials, callbacks: integration tests with sandbox.
- Limits: sandbox does not prove delivery speed, carrier reachability, or production high-load behavior; document limits and monitor operationally per approved policy.

### Exercise 3 — Analyzing Timeouts and Indeterminate Outcomes

**Scenario:** Order Service calls Inventory Service to reserve stock. The request times out after 2 seconds. Inventory Service may have created the reservation yet the reply dropped. Order Service retries and risks double-reserving.

Identify:

1. What must be clarified in the contract?
2. Key test cases for safe retries?
3. What evidence proves only one reservation exists?

**Suggested Answer:**

- Contract must define reservation key/idempotency, TTL, status-lookup API, error codes, retry policy, and reservation-release ownership.
- Tests: timeout before Inventory processes; timeout after reservation created; retry same key; retry different key; two concurrent requests; release reservation when payment fails.
- Evidence: reservation ID, record count per order/key, inventory state, logs/traces with correlation ID, reconciliation check. Checking HTTP response alone is insufficient.

## 15. Self-Check Questions

**Question 1.** Is an API a test object or a test basis?  
**Answer:** The API can be the test object; the API contract and business requirements serve as the test basis defining expected behavior.

**Question 2.** Why is a test double that always returns APPROVED insufficient to prove payment gateway integration works?  
**Answer:** It only simulates a preset response; it does not verify auth, schema, mapping, real state, webhooks, timeouts, or vendor quirks.

**Question 3.** Does a gateway timeout guarantee the transaction failed?  
**Answer:** No. The gateway may have processed the transaction while the reply dropped; look up/reconcile and retry safely per contract.

**Question 4.** If a consumer receives the same event twice, what needs verification?  
**Answer:** Idempotent handling, event ID tracking, side effects, persisted state, and ack/response; duplicate messages must not trigger duplicate business effects.

**Question 5.** When API docs and business requirements conflict, should testers pick current source code as expected?  
**Answer:** No. Log the conflict, confirm the governing version and authorized owner, and clarify before drawing verdicts.

## Key Takeaways

An application is a web of components and dependencies. **Test objects** state what we evaluate; the **test basis** defines what counts as right; **touchpoints** are where inter-component contracts are enforced.

When designing tests, map internal and external dependencies, grasp both structural and semantic contracts, cover timeouts/retries/duplicates/out-of-order/partial failures, choose test doubles or real environments intentionally, and collect evidence on both sides of the boundary. Solid integration testing catches incompatibilities early and builds trustworthy grounds for assessing system-wide risk.
