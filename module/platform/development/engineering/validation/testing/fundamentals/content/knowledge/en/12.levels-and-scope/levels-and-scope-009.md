# How Entry Conditions, Test Objects, and Environments Change by Level

## Learning Objectives

After this lesson, learners can:

1. Distinguish **test level**, **test basis**, **test object**, and **test environment**.
2. Explain why entry conditions, scope, data, tools, and observation points change across component, integration, system, and acceptance testing.
3. Choose test objects and environments suited to the testing question, avoiding using one environment for every goal.
4. Prepare data, configurations, dependencies, and entry conditions at each level.
5. Identify limitations of test doubles, simulated environments, and gathered evidence.
6. Plan risk-based testing with traceability and clear exit criteria.

## 1. Why Does Test Level Change How You Prepare?

An online retail system may have many parts: cart pricing, applying discount codes, calculating shipping fees, creating orders, deducting inventory, payment, and sending notifications. A test case checking addition correctness does not need all those services. Conversely, a test case checking the purchase journey from browser to confirmation must traverse multiple components and dependencies.

Using a full environment, real data, and many services for every small case slows execution, complicates fault isolation, and increases maintenance effort. Testing only individual functions in isolation misses defects in integration interfaces, API contracts, configurations, transactions, or user journeys.

**Test level** helps define the scope and objective of testing. As scope changes, what must be prepared changes too:

- **Test basis:** documents or information used to derive what to test.
- **Test object:** the component, system, or interface under test.
- **Entry conditions:** states and prerequisites required to start.
- **Test data:** data representing the scenarios to verify.
- **Test environment:** hardware, software, configurations, services, and tools for execution.
- **Observation points:** where evidence is captured to determine actual behavior.

~~~mermaid
flowchart TD
    A["Test basis: requirements, design, risks"] --> B["Determine level and objective"]
    B --> C["Select test object and scope"]
    C --> D["Define entry conditions and data"]
    D --> E["Prepare environment, tools, dependencies"]
    E --> F["Execute and gather evidence"]
    F --> G["Compare outcomes, assess residual risks"]
~~~

No single dataset or environment suits every level. An isolated environment enables rapid checking of a function; a near-production environment enables evaluating business flows and realistic dependencies. Choices must follow what you want to prove.

## 2. Four Concepts to Distinguish

### 2.1. Test Level

A test level is a group of test activities organized around a specific scope or objective in the development lifecycle. Common levels:

1. **Component testing / unit testing:** focuses on an individual component.
2. **Component integration testing:** checks interactions between components or modules.
3. **System testing:** evaluates the complete system within defined scope.
4. **System integration testing:** checks exchanges between the system under consideration and external systems/services.
5. **Acceptance testing:** evaluates whether the system satisfies user or responsible-party needs and acceptance criteria.

Naming and divisions vary across organizations. Some teams group integration levels; what matters is clearly stating **the boundary under test** and which components lie outside that boundary.

### 2.2. Test Basis

The test basis is the source of information used to determine behaviors to test and expected results. Examples:

- Business requirements and user stories.
- Acceptance criteria.
- Architecture designs, component designs, and data flow diagrams.
- API contracts, data schemas, and protocol specifications.
- Business rules, regulations, and relevant standards.
- Source code, configs, or operational docs where appropriate.

At the component level, the test basis may be function design, input conditions, and module contracts. At the system level, the test basis is usually functional/non-functional requirements and business flows. At the acceptance level, the test basis typically aligns with user goals, real workflows, and criteria confirmed by product owners.

If the test basis is incomplete or conflicting, clarify before inventing expected results. Never take current program output as the sole source for deciding whether the program is right.

### 2.3. Test Object

The test object is the part of the product tested in a run or test activity. Examples:

- A total calculation function.
- A shipping fee calculation module.
- Collaboration between cart service and promotion service.
- Complete retail application.
- Interface between the retail app and payment gateway.
- User purchasing workflow in an acceptance environment.

The test object needs clear boundaries. When a test checks a fee function, a payment gateway outage should not fail that test if the gateway is out of scope. When checking a cross-system purchasing journey, the payment gateway can be an essential dependency.

### 2.4. Test Environment

The test environment is the collection of hardware, software, configs, data, services, and tools needed to run tests. It can include:

- OS, servers, devices, browsers, or runtime platforms.
- Databases, queues, caches, and dependent services.
- Application versions, APIs, configs, and feature flags.
- Accounts, access rights, data, and initial states.
- Load generators, time simulators, logging, tracing, and result collectors.
- Network, DNS, certificates, ports, and security configs.

An environment is not merely a URL like staging. Two environments with the same name may differ in service versions, data, permissions, or configs, producing different outcomes.

## 3. Running Scenario: Testing the Order Checkout Flow

We use a hypothetical online store. The rules below are illustrative facts for test design, not universal policy for all stores.

| Code | Business Rule |
| --- | --- |
| BR-01 | Subtotal equals sum of unit price times quantity for each valid line item. |
| BR-02 | Orders with subtotal from 500,000 VND get free shipping; below threshold incur a 30,000 VND fee. |
| BR-03 | Total equals subtotal plus shipping fee. |
| BR-04 | An order succeeds only when products have enough inventory at transaction confirmation time. |
| BR-05 | Resending a payment request with the same identifier does not create duplicate orders or payment transactions. |
| BR-06 | After payment is confirmed successfully, customer receives an order ID and payment status consistent with persisted data. |

The hypothetical system includes: web UI, cart service, promotion service, order service, inventory service, payment service, and notification service.

### 3.1. Boundaries of Each Level

~~~mermaid
flowchart TB
    subgraph Component["Component"]
      A["Subtotal function"]
      B["Shipping fee function"]
    end
    subgraph Integration["Component integration"]
      C["Cart"] <--> D["Promotion"]
      D <--> E["Order"]
      E <--> F["Inventory"]
    end
    subgraph System["System"]
      G["Web + API + internal services + data"]
    end
    subgraph External["System integration"]
      G <--> H["Payment gateway"]
      G <--> I["Notification service"]
    end
    J["Buyer / business"] --> K["Full-journey acceptance testing"]
    K --> G
~~~

The diagram illustrates boundaries only. In practice, architectures differ; teams must use diagrams and contracts of the actual system under test.

## 4. Component Testing: Small Scope, Isolated Conditions

### 4.1. Objectives and Test Objects

Component testing evaluates an individual unit or component, typically focusing on logic, data processing, conditional branches, input errors, and local attributes.

Example objects:

- Cart subtotal calculation function.
- Threshold-based shipping fee function.
- Valid product quantity checker.
- Order state transition function.

At this level, teams can use source code, function design, component contracts, and business rules as the test basis. The goal is usually not proving the whole store works, but verifying a small part behaves correctly on defined inputs.

### 4.2. Entry Conditions and Data

Preconditions should be simple and controlled:

- Component can be invoked independently or via a test harness.
- Needed configuration is explicitly set.
- Input data has deterministic values independent of shared system state.
- Success, failure, empty, boundary, and invalid branches are defined.
- Expected results are derived independently from rules.

Example for shipping fee function per BR-02:

| Subtotal | Expected Result |
| ---: | ---: |
| 499,999 VND | 30,000 VND |
| 500,000 VND | 0 VND |
| 500,001 VND | 0 VND |
| 0 VND | Must determine from input contract: can an empty cart call the function or must it be blocked earlier? |

Exact threshold values are critical because defects can hide in `<` vs. `<=` comparisons. For money, define units and representations to avoid floating-point errors. If money is stored as integers in smallest units or decimal types with conventions, test data must follow that contract.

### 4.3. Environment and Tools

Component environments are typically lightweight:

- Language runtime or test execution environment.
- Test framework, assertions, and data generators.
- Mocks/stubs for out-of-scope dependencies.
- Coverage or code analysis tools when needed.
- Does not necessarily require a browser, real payment service, or full database.

For example, the shipping fee function accepts an amount and returns a fee. There is no need to call a payment gateway API to verify a threshold comparison.

### 4.4. Limitations of Component Testing

A function may PASS every test yet the system still fail if:

- The calling service passes the wrong currency unit.
- The API passes missing or mistyped fields.
- Environment threshold config differs from the rule.
- Inventory deduction and order creation are inconsistent.

Therefore, component results support conclusions only within the tested component and contract scope.

## 5. Component Integration Testing: Checking Communication Between Parts

### 5.1. Objectives and Test Objects

Component integration testing focuses on communication and interaction between modules or components within a system. Common defects:

- Calling in wrong order or passing wrong arguments.
- Mismatched data types, formats, or schemas.
- Mishandling error codes or timeouts.
- Desynchronized states between components.
- Transaction, retry, or duplicate message bugs.

For example, the order service calls the inventory service to reserve stock. The total function may be right, yet if the order is created before inventory confirms, the system may persist orders for out-of-stock items.

### 5.2. Basis and Entry Conditions

Test basis can include:

- Architectural designs and dependency diagrams.
- Internal API contracts or message schemas.
- Cross-component state rules.
- Timeout, retry, idempotency, and error-handling policies.
- Defined integration scenarios.

Entry conditions must clearly identify participating components, compatible versions, shared data, connection configs, and initial state. When testing cart → order → inventory flows, clarify how product, inventory, and order data can be reset or isolated.

### 5.3. Environment and Test Doubles

The environment can combine some real components with some dependencies replaced by test doubles:

- **Stub:** returns preset responses to test the calling component.
- **Mock:** simulates a dependency and can verify how a component is called.
- **Fake:** simplified implementation usable as a test substitute, e.g., lightweight in-memory data store.
- **Service virtualization:** simulates a service or API to produce varying response scenarios.

For example, when checking how the order service handles inventory, the team can stub sufficient stock, out-of-stock, timeout, or error responses. This checks error branches cleanly without relying on a real warehouse environment.

However, test doubles simulate only the programmed contract. If a stub always returns the right schema while the real service returns a differently named field, stubbed integration tests still PASS. Thus some verification with real services or appropriate sandboxes/contracts is needed to prove compatibility.

### 5.4. Integration Test Case Examples

| Case | Input State | Action | Expected Result |
| --- | --- | --- | --- |
| CI-01 | Cart has in-stock item | Order service requests stock hold | Inventory confirms; order created per contract. |
| CI-02 | Insufficient stock | Send order creation request | Order not in confirmed state; returns out-of-stock reason. |
| CI-03 | Inventory service times out | Send order creation request | Handled per timeout policy; no false success or invalid partial state. |
| CI-04 | Same order creation request resent | Send same request ID | No duplicate order or stock reservation created. |

Expected results must be confirmed against real contracts and rules. For instance, whether inventory hold commits before order creation depends on transaction design; the test basis must specify valid final states.

## 6. System Testing: Evaluating the Complete Product

### 6.1. Objectives and Test Objects

System testing evaluates the completely integrated system against specified requirements. Test objects can include UI, APIs, internal services, data, configurations, and components inside the product boundary.

System testing can cover:

- Functional: shopping flow, login, cart, checkout, order cancellation.
- Non-functional: performance, usability, reliability, security, accessibility, and compatibility.
- Error flows: out of stock, failed payment, timeouts, retries, and recovery.
- End-to-end workflows: from user actions to order status and notifications.

At this level, the question is not just "is the function right?" but "does the complete system satisfy requirements under defined usage conditions?"

### 6.2. Entry Conditions

Example entry conditions for system testing:

- Integrated build deployed at the right version.
- In-scope components can start and communicate.
- Environment configs match the scenario.
- Product, account, inventory, and order data prepared.
- Core flows executable at a basic level.
- Ways to observe order, inventory, and payment states exist.
- Severe build-blocking defects resolved or have clear decisions.

Entry conditions do not mean every feature is flawless. They define the minimum readiness needed for system testing to yield useful evidence.

### 6.3. Data and Environment

System environments typically mirror deployment more closely:

- UI and APIs deployed alongside internal services.
- Real databases, caches, queues, and configs at test scale.
- Accounts with varying roles and states.
- Data with multiple line items, stock levels, orders, and payment methods.
- Representative browsers, devices, and resolutions within support scope.
- Logs, metrics, and traces sufficient to diagnose cross-component defects.

Never copy real personal data into test environments without an authorized process. Create synthetic data or use suitably anonymized data.

### 6.4. End-to-End System Flow Example

**SYS-01 — Buying an order qualifying for free shipping**

1. Prepare a valid buyer account.
2. Prepare an in-stock product with cart value reaching exactly 500,000 VND.
3. Open the store in a supported browser.
4. Add product to cart and proceed to checkout.
5. Verify subtotal, shipping fee, and total.
6. Complete payment via appropriate test dependency.
7. Verify order ID, payment status, inventory, and notification.

Expected result per BR-01 through BR-06: shipping fee 0 VND; total 500,000 VND; order created once; inventory updated per rules; order ID and payment status consistent.

A run may FAIL even if every component PASSED—for example, UI sends the wrong total to the API or the order stores a different total than displayed on screen. That is the core value of system testing.

## 7. System Integration Testing: Checking External Boundaries

### 7.1. How Does It Differ from Component Integration?

Both levels test interactions, yet at different boundaries:

| Criterion | Component Integration | System Integration |
| --- | --- | --- |
| Scope | Modules/components inside one system. | System under consideration exchanging with another system or service. |
| Example | Cart calls internal promotion service. | Store calls external payment gateway or shipping service. |
| Basis | Internal contracts, interfaces, schemas, state flows. | APIs/protocols, vendor contracts, webhooks, security, integration agreements. |
| Environment | Can use many real components in the same test environment. | Usually needs sandboxes, mock gateways, test credentials, or controlled connections. |
| Prominent risks | Interface, data, and state mismatches across modules. | Protocol, auth, network, vendor limits, webhooks, and external reliability mismatches. |

Names can vary by architecture. If an organization has independently deployed services, teams must define explicit boundaries to avoid calling the same activity by conflicting names.

### 7.2. Basis and Entry Conditions

Test basis may include:

- Vendor API documentation.
- Webhook contracts and event structures.
- Authentication, signature, certificate, and access rules.
- Timeout, retry, rate limit, and error-handling policies.
- Reconciliation or recovery procedures when two systems go out of sync.

Entry conditions typically include:

- Authorized sandbox or integration environment.
- Valid test credentials without production secrets.
- Proper endpoints, DNS, certificates, and network configs.
- Test data accepted by the vendor.
- Ways to simulate or observe webhooks, callbacks, and async responses.
- Post-test data reset/reconciliation procedures.

### 7.3. Payment Gateway Example

| Scenario | Behavior to Verify |
| --- | --- |
| Payment accepted | Store receives right transaction ID and updates order per contract. |
| Payment declined | Order is not marked paid; user sees appropriate status. |
| Provider times out | System does not blindly assume failure or success when status is unknown; queries/reconciles per contract. |
| Duplicate webhook | One transaction does not cause multiple duplicate business updates. |
| Invalid webhook signature | Event rejected or quarantined per security policy; order not marked successful. |
| Delayed webhook | Status handled per agreed timing and reconciliation rules. |

Sandboxes do not always match production in load, data, latency, or full behavior. Sandbox results prove integration under sandbox conditions; they do not automatically prove all production scenarios are verified.

## 8. Acceptance Testing: Confirming the System Meets Needs

### 8.1. Objectives and Test Objects

Acceptance testing evaluates how well the system satisfies needs, workflows, and acceptance criteria of users or responsible parties. Common forms:

- **User acceptance testing (UAT):** users or business representatives confirm workflows and usage goals.
- **Operational acceptance testing:** evaluates operability, monitoring, backups, recovery, support, and maintenance.
- **Contractual/regulatory acceptance:** checks criteria per contracts or regulations where applicable.
- **Alpha/beta testing:** evaluates the product with limited user groups or controlled real-world usage environments.

Not every project needs every form. Choose based on users, product type, contracts, and risk.

### 8.2. Basis and Entry Conditions

Test basis typically includes:

- Business objectives and user needs.
- Real working workflows.
- Approved acceptance criteria.
- Contracts, policies, or operational requirements.
- Usage scenarios and representative data.

Entry conditions may include:

- System has reached required stability through earlier levels.
- Core business flows are executable.
- Representative data and accounts are prepared.
- Users or business representatives have needed guides and permissions.
- Environment is sufficiently close to intended usage conditions.
- Acceptance criteria, feedback logging, and defect handling processes are agreed.

Acceptance testing need not be executed by QA alone. Business users may run tasks directly; QA supports scenarios, data, and evidence recording.

### 8.3. Environment and Data

Acceptance environments usually resemble production in configuration, workflows, and integrations, while using safe data and accounts. Consider:

- Roles and permissions matching real users.
- Data representing real workflows without exposing personal info.
- External integrations using sandboxes or suitable test modes.
- Devices, browsers, and accessibility within user scope.
- Support guides, notifications, logs, and operational procedures.

The goal is verifying usability and need satisfaction in a realistic context. If users must follow a workflow unlike their actual job, UAT outcomes may fail to reflect real experience.

### 8.4. Acceptance Criteria Example

Buyers can:

1. Find products and add them to cart.
2. Clearly see subtotal, shipping fee, and total.
3. Complete payment through supported methods.
4. Receive order ID and know payment status.
5. Look up the order after leaving and returning to the page.

Business representatives evaluate whether the flow fits work and policy. Users can give feedback on clarity and confusing steps. A technically PASSing transaction in system testing does not automatically mean users understand and accept the workflow.

## 9. Comparing Entry Conditions, Test Objects, and Environments by Level

| Level | Primary Test Object | Typical Test Basis | Entry Conditions / Input Data | Typical Environment |
| --- | --- | --- | --- | --- |
| Component | Function, class, individual module | Design, code, component contract | Boundary values, valid/invalid data, local state | Lightweight runtime, test framework, mocks/stubs |
| Component integration | Interactions among internal modules | Interfaces, internal APIs, schemas, state flows | Cross-module data, error responses, timeouts, retries | Selected components, service virtualization, test DB |
| System | Complete product in scope | Functional/non-functional requirements, business flows | Accounts, products, stock, and user journeys | Integrated deployed environment, realistic synthetic data |
| System integration | Connections to external services/systems | APIs, protocols, vendor contracts, webhooks | Test credentials, sandbox data, network faults, duplicate/late events | Sandbox, test endpoints, network/security configs |
| Acceptance | User/business workflows and outcomes | Needs, acceptance criteria, processes, contracts | Representative data, realistic role accounts, work scenarios | Near-production environment, users/business reps |

This table is a general guide. One level can use multiple environments; one environment can serve multiple levels if boundaries, data, and objectives are clearly defined.

## 10. Entry Conditions, Exit Conditions, and Inter-Level Dependencies

### 10.1. Entry Conditions Vary by Objective

Examples:

- **Component:** code and contracts exist; test harness runs; external dependencies isolated.
- **Component integration:** modules to integrate have compatible versions; endpoints/schemas and data ready.
- **System:** complete build deployed; basic flows launchable; required services and data ready.
- **System integration:** sandboxes/endpoints, test credentials, and integration contracts exist.
- **Acceptance:** system sufficiently stable; acceptance criteria approved; representative users and data ready.

If a critical entry condition is unmet, mark BLOCKED or defer the activity with rationale. Never lower entry criteria just to report having run tests.

### 10.2. Exit Conditions Also Differ

- **Component:** in-scope logic and branches tested; key defects handled or recorded.
- **Component integration:** contracts and states among key modules verified.
- **System:** in-scope functional and non-functional requirements have evidence; residual risks reported.
- **System integration:** exchange flows, errors, retries, security, and reconciliation tested per scope.
- **Acceptance:** authorized parties evaluate criteria and decide on acceptance or log risks.

Never use a single PASS percentage as the exit condition for every level. One failing high-risk case can outweigh many passing low-risk cases.

### 10.3. Levels Do Not Have to Form a Rigid Queue

In sequential models, component testing usually precedes integration, then system and acceptance. In continuous development or multi-service architectures, activities can run in parallel:

- New components are tested as soon as code exists.
- Contract tests run when APIs change.
- System tests run on periodic integrated builds.
- UAT runs on sufficiently stable flows.

Whether organized sequentially or in parallel, ensure dependencies are ready and results link to the exact versions. Never take a component's result on an old build to claim the system on a new build is tested.

## 11. Selecting Environments by Fidelity and Controllability

### 11.1. Isolated vs. Near-Production Environments

Isolated environments help:

- Run fast and repeatably.
- Control data, time, and errors.
- Isolate root causes when a component fails.
- Avoid external service dependencies.

Near-production environments help:

- Verify configs, integrations, and cross-system behavior.
- Catch issues from networking, permissions, certificates, data, or load distribution.
- Evaluate user and operational workflows more realistically.

In return, near-production environments are usually costlier, harder to reset, and less controllable. Teams should combine both types rather than forcing one type for every objective.

### 11.2. Dimensions to Compare When Evaluating Environments

| Dimension | Question |
| --- | --- |
| Versions | Do services match target builds and compatibility? |
| Configuration | Do feature flags, limits, timezones, and env vars match target conditions? |
| Data | Is data representative and is initial state verifiable? |
| Integrations | Real services, sandboxes, or mocks? Which differences are known? |
| Security | Are credentials, permissions, certificates, and access policies appropriate? |
| Load and resources | Are CPU, memory, network, and connection limits sufficient for the test goal? |
| Time | Are clocks, timezones, job schedules, and timeouts controlled? |
| Observability | Are logs, metrics, traces, and state data available for investigation? |
| Recovery | Can data be reset, rolled back, or cleaned up after runs? |

### 11.3. Documenting Environment Differences

If staging uses a payment sandbox while production uses a real provider, the report must note this. If a test runs with a mocked inventory service, conclusions only confirm behavior against the mocked contract; the team still needs an appropriate activity to verify integration with the real service or equivalent environment.

Do not call two environments "identical to production" merely because they run the same app version. Fidelity depends on configs, data, topology, permissions, dependencies, and operations.

## 12. Test Data by Level

### 12.1. Component: Small, Precise, Discriminating Data

Data usually focuses on:

- Typical values.
- Boundary and near-boundary values.
- Empty, missing, malformed, or out-of-range values.
- Combinations exercising each conditional branch.
- Values exposing type, unit, and rounding errors.

For example, checking BR-02 requires 499,999, 500,000, and 500,001 VND. Thousands of accounts or orders are unnecessary when testing a single fee function.

### 12.2. Integration: Data Must Reflect Cross-Component Relationships and States

Examples:

- One product with sufficient stock and one out of stock.
- One cart with multiple line items.
- Valid, expired, and item-ineligible discount codes.
- Resent request ID.
- Dependent service returning timeout, error, or schema-invalid data.

Data needs clear linking keys to reconcile across cart, order, inventory, and transactions.

### 12.3. System: Data Representative of Journeys and Authorization

Examples:

- New customer, returning customer, and locked accounts.
- Carts with one or multiple products.
- Orders in draft, paid, failed, canceled, or refunded states.
- Low, sufficient, and changing inventory during purchase.
- Different devices/browsers within support scope.

Maintain a data creation and cleanup strategy so runs do not depend on execution order.

### 12.4. System Integration and Acceptance: Controlled and Safe Data

At external integration levels, data must suit sandboxes, test credentials, and vendor limits. At acceptance levels, data must reflect user workflows without exposing real info. Use synthetic, simulated, or policy-compliant anonymized data.

Never use production payment cards, personal info, accounts, or secrets in tests without an explicit authorized process.

## 13. Choosing Levels Aligned with Risks and Questions

Before designing a case, ask:

1. Which claim needs proving?
2. Which components sit inside the boundary to test?
3. Could the defect reside in local logic, communication, whole system, or external integration?
4. Which observation point is reliable enough?
5. What minimum environment can reproduce the risk?
6. Do users/business need to participate in evaluation?

Examples:

| Risk / Question | Best First Level | Possible Additional Evidence |
| --- | --- | --- |
| Wrong shipping fee right at threshold | Component | Re-check on UI/system to confirm accurate data passing. |
| Cart passes wrong total to order | Component integration | Check system flow. |
| Buyer cannot complete journey in browser | System | UAT to evaluate real workflow. |
| Payment gateway sends duplicate webhooks | System integration | System test to verify end-to-end order status. |
| Workflow displayed confusingly to users | Acceptance | Task observation and user feedback. |

One risk may need evidence at multiple levels. Component tests find logic bugs quickly; system tests verify integration inside product scope; acceptance tests verify usage goals. Do not force every problem into a single level.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using full system environment for every small test | Slow runs, hard fault isolation, high cost. | Pick levels and boundaries matching the question. |
| Running only component tests | Misses interface, config, and user-flow defects. | Add integration, system, and acceptance per risk. |
| Treating stubs as proof of real integration | Can miss schema differences and vendor behavior. | Check contracts and test with suitable sandboxes/services. |
| Calling staging production-like without checking configs | Conclusions fail to reflect target conditions. | Compare versions, data, dependencies, permissions, and topology. |
| Using shared data without resets | Order-dependent outcomes and flaky tests. | Isolate data, tag runs, and maintain cleanup procedures. |
| Confusing component integration with system integration | Misses boundaries and dependency responsibilities. | Note explicitly which components are inside vs. outside the test object. |
| Assuming acceptance is just rerunning system tests | Misses needs, workflows, and usability. | Let users/business evaluate criteria in realistic context. |
| Using one PASS rate as quality conclusion | Hides high risks and untested gaps. | Report by requirements, risks, levels, and evidence. |

## 15. Practice Exercises

### Exercise 1 — Choosing Level

You need to test the free-shipping rule when subtotal equals exactly 500,000 VND. Choose the first level and state test basis, data, and environment to prepare.

**Self-check hint:** Component testing is the first choice if verifying the fee function. Test basis is BR-02/function contract; data includes 499,999, 500,000, and 500,001; environment is runtime/test framework with isolated dependencies. Afterward, integration testing can verify accurate passed values.

### Exercise 2 — Distinguishing Two Integration Types

Cart calls an internal promotion service; store calls an external payment gateway. Classify both activities and state environment differences.

**Self-check hint:** Cart-to-promotion is component integration if both are internal modules of the system under test. Store-to-payment-gateway is system integration; usually requires sandbox, test credentials, API/webhook contracts, and checks for auth, timeouts, and retries.

### Exercise 3 — Evaluating Evidence from Stubs

Integration tests use a payment gateway stub and all cases PASS. Can you conclude the real vendor connection works properly?

**Self-check hint:** No. Results prove only that the application interacts properly with the stub per simulated contract. Check contracts and test against a sandbox or authorized integration environment to verify real compatibility.

### Exercise 4 — Entry Conditions

A system test requires testing purchases, yet the inventory service has not deployed a compatible build. How should you proceed?

**Self-check hint:** If inventory is an essential dependency for the case, entry conditions are unmet; mark BLOCKED or defer, noting missing version/dependency. Partial testing may continue with stubs if objectives and limits are stated, without attributing those results to real-service system testing.

### Exercise 5 — Assessing Acceptance Scope

All payment system tests PASS, yet business staff cannot look up orders to assist customers after transactions finish. Where does the gap lie?

**Self-check hint:** Operational and acceptance criteria regarding support workflows may be missing. Identify business users, access rights, lookup needs, and required data; add acceptance/operational acceptance tests. Passing system tests does not prove support workflows meet needs.

## Key Takeaways to Apply

When choosing a test level, start from the question to answer, then define **test basis, test object, entry conditions, data, environment, and observation points**. Components need isolated environments and precise data; integration needs contracts and cross-part states; system needs complete flows; system integration needs external dependencies; acceptance needs realistic context and users.

No single level or environment proves every quality aspect. Combine levels by risk, state limits of test doubles and environments clearly, and tie results to exact versions so the team understands what is proven and what residual risks remain.
