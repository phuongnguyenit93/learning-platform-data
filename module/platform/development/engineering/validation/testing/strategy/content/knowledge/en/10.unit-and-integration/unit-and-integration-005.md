# Distinguishing Component Integration from System Integration

Within the `VALIDATION_TESTING_STRATEGY` testing strategy, integration testing helps detect defects at boundaries where software parts exchange data, invoke functions, or coordinate processing. Two scopes that often need to be distinguished are **component integration testing** and **system integration testing**. Both verify interactions, yet they differ in the boundary tested, dependency types, evidence goals, and environment conditions.

Component integration focuses on how components inside one system collaborate with each other. System integration focuses on how the system under test exchanges data with other independent systems, such as payment, inventory management, identity, or external partner systems. Distinguishing these two scopes accurately helps the team choose appropriate environments, data, simulation tools, coordinators, and completion criteria.

## 1. First, Understand Integration Boundaries

A software product usually consists of multiple parts: modules, classes, internal services, databases, queues, APIs, and external systems. These parts may be developed by one team or several teams, deployed together or independently, and share data or own separate data.

To classify integration activities, identify the architectural boundaries the project has agreed upon:

- **Component:** a part with relatively clear responsibilities inside a system, providing or consuming an interface with another part. A component can be a module, package, internal service, adapter, or software unit controlled within the product scope.
- **System:** a software system with its own functional boundaries and responsibilities, usually having defined integration interfaces with other systems. A system can be deployed, operated, or managed independently.
- **Integration interface:** where parts exchange data or control, such as function calls, APIs, events, queue messages, exchange files, network protocols, or database operations.

These boundaries depend on architecture and product organization. In a monolithic architecture, two modules in the same application are typically considered two components. In a distributed architecture, a microservice might be viewed as a product component from a high-level architectural perspective, yet tested as an independent system when evaluating contracts and interactions with other services. Therefore, document the boundary explicitly in the plan rather than relying solely on naming.

## 2. Component Integration Testing

Component integration testing evaluates interactions between components inside a system. The goal is to confirm that internal interfaces, data flows, call ordering, error handling, and state coordination work properly when parts are connected.

Typical aspects verified include:

- Components invoke the right interface and pass accurate parameters.
- Returned data has the expected structure, types, units, and meaning.
- Data transformation rules between modules do not drop or corrupt information.
- Execution order and dependencies between components match the design.
- Exceptions, errors, and invalid states are propagated or handled properly.
- Transactions, rollbacks, caches, and shared state are managed consistently.
- Components can substitute or configure dependencies as designed.

### Example in an Ordering System

Suppose an ordering application consists of internal components:

1. `OrderController` receives requests from the UI.
2. `OrderService` orchestrates order creation.
3. `PricingComponent` calculates prices, taxes, and discounts.
4. `InventoryComponent` checks and reserves stock within the application scope.
5. `OrderRepository` saves orders to the database.

Unit tests can independently confirm that `PricingComponent` computes a set of inputs accurately. Component integration tests verify that `OrderService` calls `PricingComponent`, `InventoryComponent`, and `OrderRepository` in the right order, passes accurate data, and handles cases properly when a component declines stock reservation or saving fails.

For example, when stock is insufficient, `InventoryComponent` returns an unsuccessful result. The test must verify that `OrderService` does not create an order in confirmed status and leaves no invalid reservation data. When saving the order fails after stock reservation, the team must verify the reservation-release or compensation mechanism per design.

### Common Methods and Tools

- Run real components together in a single process or isolated test environment.
- Use test doubles, stubs, fakes, or mocks for dependencies outside the scope under test.
- Verify internal interfaces, schemas, data types, exceptions, and states.
- Verify database transactions, caches, internal queues, or adapters depending on component boundaries.
- Use logs, assertions, and traces to pinpoint which component produced a discrepancy.
- Run automated tests close to each change to detect defects early.

Test doubles help isolate a dependency to focus on the target interaction, though they do not prove the real dependency works properly. Therefore, combine tests using real dependencies at boundaries carrying significant risk.

## 3. System Integration Testing

System integration testing evaluates interactions between the system under test and one or more other independent systems. Those systems may belong to the same organization, another team, a vendor, or an external partner.

The goal is to confirm that cross-system communication works properly under realistic or representative conditions. The team must consider both technical protocols and the business meaning of exchanged data.

Typical aspects verified include:

- Endpoints, protocols, authentication methods, and access permissions are accurate.
- API or message contracts match between sender and receiver.
- Versions, schemas, data types, units, encoding, and compatibility rules are handled properly.
- Timeouts, retries, rate limits, circuit breakers, and network errors behave appropriately.
- Duplicate, late, out-of-order, or lost events are handled as designed.
- Data is reconciled and consistency is maintained across systems.
- Privacy, security, encryption, auditing, and secret management are upheld at integration boundaries.
- Cross-system workflows can complete, or fail in a safe and recoverable manner.

### Example: Ordering System Connecting to Payment and Warehouse

The ordering system needs to exchange data with three independent systems:

- **Payment Gateway:** accepts payment requests and sends outcomes via API or webhooks.
- **Warehouse Management System (WMS):** checks stock, reserves inventory, and confirms shipment.
- **Notification Service:** sends emails or messages notifying order status.

System integration tests verify that the ordering system sends valid requests to the Payment Gateway, verifies webhook signatures, updates order status on successful payment, and coordinates with WMS. The team also tests cases where the payment gateway times out even though the transaction succeeded, webhooks arrive multiple times, WMS is temporarily unavailable, or Notification Service rejects a message.

A test might send a payment request through the provider's sandbox, receive a test webhook, and then verify order status and reconciliation data. If the sandbox cannot simulate an important scenario, the team must document the limitation and supplement with other methods such as fault simulation, contract checks, or vendor confirmation.

### Common Methods and Tools

- API or message contract testing between consumer and provider.
- Integration testing against partner sandboxes or test environments.
- Service virtualization or simulators when real systems are unavailable.
- Verifying APIs, webhooks, message brokers, exchange files, or network protocols.
- Simulating timeouts, dropped connections, authentication failures, rate limits, and malformed responses.
- Reconciling data and state across systems using correlation IDs or transaction codes.
- Verifying version compatibility and independent deployability of parties.

## 4. Comparing the Two Integration Scopes

| Aspect | Component Integration | System Integration |
|---|---|---|
| Boundary | Between components inside a single system | Between the system under test and other independent systems |
| Focus | Internal interfaces, calls, data flows, and state coordination | APIs/protocols, contracts, messages, versions, and cross-system workflows |
| Dependencies | Modules, packages, adapters, repositories, internal services | Other systems, vendors, partners, shared platforms |
| Environment conditions | Usually controllable in development or integration test environments | Requires network configuration, accounts, certificates, sandboxes, endpoints, and permissions from stakeholders |
| Data | Internal data, transactions, states, and shared structures | Exchanged data, mappings, synchronization, identifiers, and cross-system reconciliation |
| Typical defects | Calling wrong function, passing wrong arguments, bad exception handling, improper rollback | Timeouts, authentication errors, incompatible schemas, duplicate retries, late or out-of-order events |
| Methods | Real components combined with test doubles, interface and state checks | Contract tests, sandboxes, service virtualization, protocol checks, and reconciliation |
| Collaboration | Usually within one team or closely aligned internal teams | May require teams owning other systems, vendors, or partners |
| Evidence | Internal interaction results, data states, logs, and component errors | Requests/responses, messages, traces, transaction IDs, logs on both sides, and reconciliation results |

The core difference is the **integration boundary being tested**. A single test may span both boundary types. For example, the ordering system calls an internal `PaymentAdapter`, which in turn communicates with an external payment gateway. The interaction between `OrderService` and `PaymentAdapter` is component integration; communication from the adapter to the Payment Gateway is system integration.

## 5. Do Not Confuse System Integration with System Testing

The names sound similar, but their goals differ:

- **System testing:** evaluates the complete system against that system's own requirements. It may include functionality, performance, security, usability, and other quality attributes.
- **System integration testing:** evaluates interactions between this system and other systems at integration boundaries.

For example, verifying all order creation, search, and cancellation functions within the ordering system is system testing. Verifying that orders sync properly to WMS, payments are recorded from the payment gateway, and webhooks are handled properly is system integration testing.

System testing may use real or simulated dependent systems depending on goals and environments. What matters is that reports clearly state what was verified with real dependencies, what used test doubles, and which boundaries lack evidence.

## 6. Designing Component Integration Tests

To achieve clear scope and easy diagnosability, the team should start from internal interfaces and data paths.

### Identify Critical Interactions

From the architecture and requirements, list components, responsibilities, inputs/outputs, states, and dependencies. Prioritize paths with complex logic, frequent changes, shared data, or severe consequences if coordination fails.

### Identify Cases to Verify

- Happy-path flow across components.
- Null, missing, wrong-type, out-of-bounds, or inconsistent values.
- Component returning errors, throwing exceptions, or failing to respond.
- Call order changing or a step failing after a prior step already mutated state.
- Transaction commit/rollback, internal retries, and concurrency handling.
- Different configurations or substituted dependencies.

### Decide How to Combine Real Components and Test Doubles

Keep components within the test objective real to confirm interactions. Replace out-of-scope dependencies if needed to isolate defects or create hard-to-reproduce conditions. For critical boundaries, add tests using real dependencies to avoid verifying only mock behavior.

### Record State and Root Cause

When a test fails, capture inputs, before/after state, expected results, actual results, logs, and build version. Good integration tests should help the team pinpoint whether a failure lies in the caller, the callee, the internal contract, or connection configuration.

## 7. Designing System Integration Tests

System integration often involves dependencies outside the team, making contract, environment, and data preparation vital.

### Clarify Contracts and Two-Sided Responsibilities

For each interface, document:

- Who is the consumer and who is the provider.
- Endpoints, protocols, authentication methods, and permissions.
- Schemas, data types, units, required fields, and optional fields.
- Status codes, error codes, error formats, and business meaning.
- Timeouts, retries, rate limits, idempotency, and processing order.
- Versioning rules, backward compatibility, and change schedules.
- Technical owners and escalation contacts during incidents.

Consumer-driven contract testing lets the consumer describe interactions it needs the provider to support. The provider can verify that its implementation satisfies those contracts. Contract tests catch interface mismatches early, though they do not fully replace end-to-end testing with real systems when assessing networking, configuration, security, or cross-system business processes.

### Prepare Integration Environments

Confirm environment-specific endpoints, DNS, firewalls, TLS certificates, accounts, keys, secrets, allowlists, API versions, and connectivity. Sandbox environments may differ from production in data, load, features, and error simulation; document differences that affect results.

Never place real secrets or tokens in source code, test reports, or logs. Use organization-approved secret management and least-privilege test accounts.

### Prepare Data and Reconciliation

Define how data is created on both sides, shared identifiers, mapping rules, synchronization states, and cleanup procedures. With asynchronous processing, define reasonable wait times, completion criteria, duplicate-message detection, and reconciliation when two systems are temporarily inconsistent.

For example, an order may be created in the sales system before WMS receives the event. During that window, the two systems may display different states under an eventual consistency design. Tests must specify convergence timeouts and valid intermediate states, rather than asserting immediate consistency if the architecture does not guarantee it.

### Verify Failures and Resilience

Scenarios to consider include:

- Provider unavailable or responding slowly.
- Connection dropped after the provider processed the request but before the consumer received the response.
- Consumer resending requests or provider re-emitting events.
- Messages arriving out of order, late, or routed to a dead-letter queue.
- Schema changes, newly added fields, or deprecated fields removed.
- Expired tokens, expired certificates, revoked permissions, or triggered rate limits.
- One system succeeding while the other fails, requiring retries or compensation workflows.

Do not assume retries are always safe. For operations creating transactions or updating states, ensure idempotency mechanisms or reconciliation exist to avoid duplicate processing.

## 8. End-to-End Example: Order Creation and Fulfillment Workflow

Suppose an e-commerce platform has an Order Management System (OMS), Payment Gateway, Warehouse Management System (WMS), and a shipping service. OMS orchestrates the ordering flow, while each system maintains its own data and lifecycle.

### Component Integration Scope Inside OMS

OMS contains `OrderService`, `PricingService`, `StockReservationAdapter`, and `OrderRepository`. The team verifies:

1. `OrderService` calls `PricingService` and receives the right total.
2. Pricing results are passed accurately to the order creation step.
3. If the repository fails to save the order, orchestration state and internal stock reservation are handled per design.
4. Errors from one component are translated into appropriate business outcomes.
5. No invalid order state is created when an intermediate step fails.

This tests internal interactions inside OMS. The team can use a real test database for the repository and stubs for external dependencies, provided evidence limits are clearly documented.

### System Integration Scope Across Systems

The team verifies these integrations:

| Connection | Main Cases | Error or Edge Cases |
|---|---|---|
| OMS ↔ Payment Gateway | Create payment request, receive result and webhook | Timeout, duplicate webhooks, invalid signature, transaction succeeded but response lost |
| OMS ↔ WMS | Reserve stock, confirm shipment, and receive status | Out of stock, late events, duplicate messages, WMS downtime |
| OMS ↔ Shipping Service | Create waybill, receive tracking ID and delivery status | API rate limiting, invalid address, out-of-order delivery statuses |

The team must verify contracts, authentication, data mapping, error handling, reconciliation, and cross-system business outcomes. For every transaction, use a correlation ID or reference code traceable across involved systems.

### A Typical Failure Scenario

1. OMS sends a payment request to the Payment Gateway.
2. The gateway processes it successfully, but the response times out on the return path.
3. Because OMS does not know the transaction succeeded, it may retry.
4. The gateway sends a webhook confirming the transaction.
5. The webhook is delivered twice due to network glitches.

Tests must confirm that OMS does not create duplicate payments or duplicate orders, can correlate the webhook with the original request, handles retries safely, and ultimately brings the order to the right status. A test that only mocks the gateway cannot prove real webhook behavior, signature validation, or network settings; appropriate sandbox or integration tests must be added.

## 9. Choosing Test Order and Depth

Not every project needs to run every check on every build. Testing can be organized by layer and risk:

- Run component integration tests early in the pipeline when related modules change.
- Run contract tests when consumers or providers modify interfaces.
- Run system integration tests in environments with sufficient dependencies and representative data.
- Run critical cross-system scenarios before release milestones or after major workflow changes.
- Add performance, security, resilience, and compatibility checks according to connection risk.

Some checks can run frequently using simulated environments; others require sandboxes or scheduled coordination with partners. Results must document the environment, party versions, data, network conditions, and dependencies used.

### Completion Criteria

For component integration, criteria may include:

- Critical internal interfaces are tested with valid and invalid data.
- Happy paths, errors, exceptions, and transaction states are verified.
- Critical component coordination defects are resolved.
- Tests are repeatable and results are tied to build versions.

For system integration, criteria may include:

- Contracts, authentication, and communication with in-scope systems are verified.
- Cross-system data flows and business states are reconciled.
- Timeouts, retries, dependency failures, and duplicate/late events are tested per risk.
- Limitations of sandboxes, simulated systems, and unverified real-system areas are recorded.
- Evidence exists for permissions, security, observability, and error-handling ownership.

Do not use test pass rate alone to conclude that integration is complete. A suite can pass while checking only happy paths or mocking all dependencies. Examine which boundaries were actually verified and how representative the environment was.

## 10. Common Mistakes

**Calling any multi-module test "system integration testing."** Determine whether the parts are independent systems according to agreed architectural boundaries. If they are internal components, it is usually component integration testing.

**Confusing system integration testing with system testing.** System testing evaluates the complete system against requirements; system integration testing evaluates interactions with other systems. One test may cover both, but goals and evidence must be stated explicitly.

**Testing only the happy path.** Integration typically breaks on timeouts, retries, auth errors, malformed data, duplicate messages, or wrong ordering. Design failure cases based on contracts and risks.

**Using mocks and treating them as proof of real system compatibility.** Mocks only verify how the caller interacts with a programmed model. Contract tests, sandboxes, or checks with real providers are needed for critical boundaries.

**Not tracking versions of participating parties.** A test may fail or pass differently because a provider changed. Record API versions, schemas, configurations, and run timestamps to support investigation.

**Ignoring asynchronous data and state.** Events can arrive late or repeat; two systems may converge after a delay. Define valid intermediate states, convergence windows, and reconciliation methods.

**No clear owner for boundary failures.** When multiple teams or vendors participate, defects easily bounce back and forth. Define consumer, provider, interface owner, and coordination contact before execution.

**Not stating environment limitations.** Sandboxes or simulators do not fully represent production. Report what was tested, what was not tested, and remaining risks.

## 11. Checklist for Selecting and Executing Integration Tests

Before designing:

- [ ] System and component boundaries are agreed upon, with an interface diagram or inventory.
- [ ] Requirements, data flows, states, and risks of each connection are identified.
- [ ] Goals of component integration, system integration, and system testing are distinguished.
- [ ] Consumer, provider, and interface owner are clear.

During preparation:

- [ ] Contracts, schemas, versions, authentication, and access permissions are confirmed.
- [ ] Environments, endpoints, certificates, secrets, data, and simulation tools are ready.
- [ ] Appropriate scenarios exist for success, failure, timeouts, retries, boundary data, and async processing.
- [ ] Mechanisms exist to trace and reconcile transactions across components/systems.

During execution and wrap-up:

- [ ] Evidence is stored alongside build, dependency versions, configuration, and environment.
- [ ] Failures and intermediate states are verified according to risk.
- [ ] Limitations of mocks, sandboxes, and environments are documented.
- [ ] Critical defects have owners and remediation plans.
- [ ] Completion criteria and residual risks are reviewed before release decisions.

## 12. Check Your Understanding

**Scenario 1:** `OrderService` calls `PricingComponent` and `OrderRepository` within the same application. The team verifies that calculated pricing data is saved accurately and repository failures leave no invalid order state. This is component integration because the boundary under test lies inside one system.

**Scenario 2:** The ordering system sends requests to a vendor-operated payment gateway and then receives webhooks. The team verifies contracts, signatures, timeouts, retries, and transaction states. This is system integration because communication crosses the boundary of an independent system.

**Scenario 3:** The team tests all order creation, search, and cancellation features in the ordering application. The goal is to evaluate the complete system against requirements, so this is system testing. If tests focus on whether orders sync properly to WMS, that is system integration testing.

**Scenario 4:** A microservice within the same product is deployed independently with its own API. Depending on agreed boundaries, verifying interactions between this service and another service may be classified as system integration from the perspective of independently deployable units. The test plan should explicitly state the classification and scope rather than relying on the word "microservice."

**Scenario 5:** Integration tests against the payment sandbox all pass, yet production encounters TLS certificate errors. This shows that sandbox evidence did not fully cover production configuration. The team needs to add safe checks for configuration, certificates, and connectivity in the target environment.

When designing an integration test, ask: **are the two communicating sides components inside the same system or two independent systems, which interface is being verified, and what evidence confirms that data and state coordinate properly?** Answering clearly helps select the right test type and avoid conclusions beyond the tested scope.

## Conclusion

Component integration verifies coordination among parts inside one system; system integration verifies communication and workflows across independent systems. Both must confirm interfaces, data, state, and error handling, yet they differ in boundaries, dependencies, environments, and collaboration models. By defining architectural boundaries clearly, selecting tests by risk, preparing contracts and data, verifying both errors and happy paths, and documenting evidence limits, the team can assess integration quality more reliably.
