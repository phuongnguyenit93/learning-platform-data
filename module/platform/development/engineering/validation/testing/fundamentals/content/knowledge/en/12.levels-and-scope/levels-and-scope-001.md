# Test Levels, Test Scope, and Objectives to Distinguish

> **Chapter: Levels and Scope** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> When planning testing, three questions are often conflated: **at which level are we testing**, **what scope is being included in the check**, and **what objective does that activity aim to achieve**. A unit test may target the correctness of a formula; an integration test may verify consistency between orders and payments; an acceptance test may confirm that staff can complete a business workflow. Levels describe where testing focuses, while scope defines boundaries and objectives explain the reason for testing. Distinguishing them properly helps select the right tests, avoid leaving risk gaps, and report evidence accurately.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **test level**, **test scope**, and **test objective**; distinguish them from test types.
2. Describe common objectives, targets, and evidence in unit/component, component integration, system, system integration, and acceptance testing.
3. Choose an appropriate level for a risk while recognizing that a single requirement may need evidence at multiple levels.
4. Clearly define **in scope**, **out of scope**, system boundaries, interfaces, data, environment, and assumptions for a test cycle.
5. Distinguish functional, non-functional, structural, and change-related testing from test levels.
6. Design test examples across the same business flow from small functions up to system and acceptance levels.
7. Use risk, test basis, traceability, and entry/exit criteria to plan and report testing.

## 2. Three Distinct Questions: Level, Scope, and Objective

In a planning meeting, saying "We will test payments" is not enough to understand what the team intends to do. Three dimensions must be separated:

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Test level** | Are we checking a single component, collaboration between components, the whole system, or business acceptance? | Unit test for the total calculation function; integration test between Order Service and Payment Gateway |
| **Test scope** | Which components, behaviors, versions, data, interfaces, and conditions are included or excluded? | Only test the card payment flow on staging; exclude refunds and e-wallet payments |
| **Test objective** | What evidence do we want to gather or which risk do we want to reduce? | Verify no double charge occurs when callbacks are repeated |

These three dimensions are independent yet related:

- **Level** locates the test target and testing boundary.
- **Scope** defines the specific slice included in a test activity or cycle.
- **Objective** explains why testing is performed and what conclusion it needs to support.

For example, the same objective "do not create duplicate payment transactions" can be tested at multiple levels:

- Unit test verifies the idempotency key handling function.
- Component/integration test verifies that Payment Service records duplicate callbacks.
- System test checks the entire order flow when the payment gateway sends a callback twice.
- Acceptance test confirms that the buyer sees only one order and one logical payment.

The scope of each activity can still differ: one test run uses only a sandbox and one payment method; another checks multiple methods and deployment configurations.

### 2.1. Do Not Confuse Test Levels with Test Types

**Test level** describes where or at what boundary testing focuses. **Test type** describes the attribute or characteristic being evaluated. A single test type can appear at multiple levels:

| Test Type | Unit/Component | Integration | System | Acceptance |
| --- | --- | --- | --- | --- |
| **Functional** | Function calculates fee according to rules | Order service coordinates with inventory | End-to-end purchase flow | Buyer completes the ordering task |
| **Performance** | Measure calculation function if justified | Measure communication latency between services | Full system load | Confirm operational capacity meets needs under agreed conditions |
| **Security** | Test authorization check function or input validation | Test authentication/authorization between services | Test the application attack surface | Confirm workflows and access rights are appropriate |
| **Usability** | Usually not the primary goal of unit tests | Can check messages or contracts | Evaluate UI flows | Representative users perform tasks |
| **Resilience** | Test isolated retry logic | Test retries between services | Test the system when dependencies are disrupted | Confirm recovery and work resumption procedures |

Therefore, saying "we did system testing" does not specify whether **functional, performance, security, or resilience** characteristics were checked. Reports must state the level, type, scope, and objective.

## 3. Common Test Levels

A common model divides activities into four main levels: **component/unit**, **component integration**, **system**, and **acceptance**. In distributed systems, teams often add or emphasize **system integration testing** to check connections with external systems. Naming and boundaries may vary by organization; what matters is explicitly stating the object under test.

```mermaid
flowchart TD
    A["Unit / Component Testing"] --> B["Component Integration Testing"]
    B --> C["System Testing"]
    C --> D["System Integration Testing"]
    D --> E["Acceptance Testing"]
    A -. "early feedback" .-> A
    E -. "requirements / product feedback" .-> A
```

The diagram illustrates a common way of organizing levels, **not a rule that every project must follow a strict linear sequence**. Teams can run levels in parallel, iteratively, or by feature slices in Agile/continuous delivery models.

### 3.1. Unit / Component Testing

**Target:** a small unit or a component with a defined boundary. A unit can be a function, class, module, component, or isolated service depending on the architecture.

**Common objectives:**

- Verify logic and calculations with valid, boundary, and invalid inputs.
- Check conditions, branches, exception handling, and state rules.
- Detect defects early and provide fast feedback to developers.
- Keep behavior stable during refactoring or changes.

**Example:** a shipping fee calculation function takes the post-discount total and returns the fee based on thresholds. Unit tests can check 499,999, 500,000, and 500,001 VND.

**Characteristics:**

- Typically runs fast and can be heavily automated.
- Should isolate dependencies for repeatable results; fakes, stubs, or mocks can be used when appropriate.
- Does not require starting the entire application or connecting to real services for every test.
- Can directly inspect the component's output or postconditions.

**Limitations:** unit tests do not prove that APIs, databases, queues, UIs, or external services integrate properly. A correctly calculating function can still be called incorrectly, passed the wrong unit, or have its result miswritten at another layer.

Example:

```python
# shipping.py
def shipping_fee(amount_after_discount_vnd: int) -> int:
    if amount_after_discount_vnd < 0:
        raise ValueError("Total amount must not be negative")
    return 0 if amount_after_discount_vnd >= 500_000 else 30_000
```

```python
# test_shipping.py
import pytest
from shipping import shipping_fee


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (0, 30_000),
        (499_999, 30_000),
        (500_000, 0),
        (500_001, 0),
    ],
)
def test_shipping_fee_at_boundaries(amount, expected):
    assert shipping_fee(amount) == expected


def test_negative_amount_is_rejected():
    with pytest.raises(ValueError):
        shipping_fee(-1)
```

This is an illustrative example of a unit-level test, not evidence run on a real project. Fee rules and handling of negative totals must be defined in requirements before being used as an official oracle.

### 3.2. Component Integration Testing

**Target:** communication and interaction between two or more components/modules within the same system or a selected service boundary.

**Common objectives:**

- Verify whether data passed between components has the correct structure, type, and meaning.
- Verify calls, ordering, error handling, and outcomes when components collaborate.
- Detect contract, data mapping, transaction, event, or state defects.
- Verify that one component uses another component's output properly.

**Example:** Order Service calls Inventory Service to reserve stock. The team checks:

1. An eligible order creates a reservation request with the right product ID and quantity.
2. If Inventory Service reports out of stock, Order Service does not confirm the order.
3. If Inventory Service times out, Order Service handles it according to the defined retry/timeout policy.
4. If stock reservation succeeds but saving the order fails, the reservation state is released or compensated by design.

**Characteristics:** usually requires some real components combined with test doubles for dependencies not yet under test. Tests should verify contracts and postconditions at the boundary.

**Limitations:** if Inventory Service is replaced with a mock, the test does not prove that the real service, real schema, network configuration, or integration data work properly. If all dependencies are simulated, it may be closer to a component test than an integration test with real systems; the scope must be named accurately.

### 3.3. System Testing

**Target:** the complete system or a subsystem defined as a test object, with necessary components integrated.

**Common objectives:**

- Evaluate whether the system meets functional and non-functional requirements.
- Test flows spanning multiple components, data stores, and states.
- Evaluate behavior from the UI or public API through to system outcomes.
- Check authorization, error handling, performance, reliability, resilience, and other in-scope attributes.

**Example:** a buyer logs in, selects a product, applies a promo code, confirms the order, pays via sandbox, and receives the order status. System testing observes the entire flow:

- Totals and fees are calculated accurately.
- The order is created with the appropriate status.
- The payment transaction is linked to the right order.
- No duplicate order or charge is created when the user resends the request under defined conditions.
- UI and API reflect the same state.

**Characteristics:** requires an environment and data closer to real system operation than unit tests; may encompass multiple test types.

**Limitations:** a passing system test does not prove that every external system works under all conditions, especially if dependencies are still simulated or only certain configurations were tested.

### 3.4. System Integration Testing

**Target:** communication between the system under test and external systems, services, or partners.

**Common objectives:**

- Verify contracts and data flows across organizational/technical boundaries.
- Check authentication, permissions, schemas, response codes, timeouts, retries, rate limits, and API versions.
- Evaluate synchronous/asynchronous behavior, events, callbacks, duplicate data, and message ordering.
- Check compatibility with partner system configurations and environments.

**Example:** an online store integrates with a payment gateway. Tests must verify:

- Payment creation requests contain the right amount, currency unit, and reference code.
- Success/failure callbacks are verified and mapped correctly to the order.
- Duplicate callbacks do not create duplicate charges or orders.
- Timeouts do not cause the system to automatically conclude payment failed if the actual status is unknown.
- Secrets, certificates, endpoints, and sandbox configurations are used properly.

**Characteristics:** requires coordination with external service owners, sandboxes, or authorized integration environments; may use contract tests, simulators, and test doubles.

**Limitations:** a sandbox is not necessarily identical to production; contract tests do not fully replace verification in real operations. What is simulated and what has been verified against real systems must be documented clearly.

### 3.5. Acceptance Testing

**Target:** the solution or system in its intended context of use, checked against agreed needs, rules, and acceptance criteria.

**Common objectives:**

- Confirm the product satisfies business needs and objectives within scope.
- Validate end-to-end workflows with representative roles, data, and usage contexts.
- Provide evidence for acceptance, pilot, or handover decisions.
- Confirm operational/user conditions if included in acceptance criteria.

**Example:** a customer support agent performs the task of finding the right order and reporting its status to a customer under the agreed support workflow. Acceptance testing may evaluate task completion rate, accuracy, and time under defined test conditions.

**Common forms of acceptance testing:**

- **User Acceptance Testing (UAT):** representative users/business stakeholders confirm the solution supports their work.
- **Operational Acceptance Testing (OAT):** evaluates operational readiness such as backup/restore, monitoring, alerting, deployment, and recovery.
- **Contractual / regulatory acceptance:** checks contractual terms or compliance requirements where applicable.
- **Alpha/Beta testing:** controlled trials by internal groups or external user groups depending on the release model.

Naming and approval processes vary across organizations. Users participating in UAT do not necessarily evaluate technical aspects on their own; security, performance, and operational requirements still need appropriate specialist evidence.

**Limitations:** passing acceptance within one user group and scenario set does not prove suitability for all groups, all data, or all environments. Scope, participants, criteria, and generalization limits must be documented.

## 4. Testing the Same Feature at Multiple Levels

Consider an online purchasing flow with the rule:

> **REQ-ORDER-01:** When a valid order is confirmed, the system must reserve sufficient inventory, record the order, and confirm payment only upon a valid result from the payment gateway. A single logical transaction must not create duplicate orders or duplicate charges when callbacks are sent repeatedly.

Such a requirement cannot be proven by a single test. It can be decomposed:

| Level | Target | Test Example | Expected Evidence |
| --- | --- | --- | --- |
| Unit | Total calculation, condition checks, and idempotency handling | Same idempotency key returns the same logical outcome | Correct value/output, no divergent result when repeated |
| Component integration | Order Service coordinating with Inventory Service | If stock reservation fails, order is not confirmed | Consistent order and reservation states |
| System | Integrated shopping application | Buyer completes placing an order | UI/API, order, and payment status synchronized |
| System integration | Application with payment gateway | Duplicate callbacks, delayed callbacks, timeouts | Correct contract, signature, state, and retry handling |
| Acceptance | Purchasing workflow against user goals | Buyer places an order and looks up status | Task completed accurately, clear information, meets criteria |

### 4.1. Illustrating Boundaries via a Component Diagram

```mermaid
flowchart LR
    UI["Web / Mobile UI"] --> API["Order API"]
    API --> ORD["Order Service"]
    ORD --> INV["Inventory Service"]
    ORD --> PAY["Payment Adapter"]
    PAY --> EXT["External Payment Gateway"]
    ORD --> DB[("Order DB")]
    INV --> STOCK[("Inventory DB")]
    EXT --> CB["Payment Callback"]
    CB --> API
```

Depending on how testing is organized:

- Checking logic inside `Order Service` can be unit/component testing.
- Checking that `Order Service` calls `Inventory Service` per contract can be component integration.
- Checking the full UI/API/DB flow is system testing.
- Checking `Payment Adapter` against the external payment gateway is system integration testing.
- Checking that staff/buyers complete the workflow is acceptance/validation.

A team may choose different boundaries based on its actual architecture. Explicitly document **real components, simulated components, entry points, and observation points**, avoiding naming tests purely by intuition.

## 5. Distinguishing Test Scope from Product Scope

**Product scope** describes the features or solution being built. **Test scope** describes which parts of the product and which conditions are included in a specific test activity. The two scopes may differ:

- The product supports card, e-wallet, and bank transfer payments; this system test cycle only tests card payments.
- A service has multiple APIs; component tests only check the order creation and status update APIs.
- A release changes shipping fees; regression testing expands to cart, promo codes, and refunds because those flows may be impacted.

### 5.1. What Needs to Be Defined in Test Scope

| Scope Component | Questions to Answer |
| --- | --- |
| **Target/behavior** | Which modules, services, APIs, features, or business flows are tested? |
| **Boundaries** | Which entry/exit points, and which dependencies are real vs. simulated? |
| **Requirements/test basis** | Which requirement IDs and versions are in scope? |
| **Test types** | Functional, performance, security, resilience, or others? |
| **Data** | What valid, boundary, invalid, historical, and sensitive data are used? |
| **Environment** | Local, CI, test, staging, sandbox, or production-like environment? |
| **Configuration/version** | Which builds, feature flags, browsers, devices, configs, and dependencies? |
| **Roles** | Which users, permissions, tenants, organizations, and test accounts? |
| **Time/load** | Which timezones, durations, loads, concurrency levels, and network conditions? |
| **Exclusions/limits** | Which scenarios are not tested, why, what residual risk remains, and who accepts it? |

### 5.2. In Scope and Out of Scope Must Be Written Explicitly

Example test plan for a shipping fee change:

**In scope**

- Domestic standard shipping fee calculation API.
- Free-shipping threshold based on post-discount total per REQ-SHIP-01.
- Boundary values 499,999, 500,000, and 500,001 VND.
- Integration between Cart Service and Shipping Service in staging.
- Verifying that the fee is saved to the order and displayed consistently.

**Out of scope**

- International shipping fees, as this change does not affect them and they have a separate test suite.
- Payment reconciliation with real banks, as this cycle uses a sandbox.
- Platform-wide load testing, as it is managed in a separate performance test cycle.

**Conditions and risks to record**

- Test data uses simulated products and promo codes.
- Shipping fee service uses the recorded staging version.
- No evidence yet for integration with real shipping carriers.
- Authorized acceptance or non-acceptance of residual risk must be recorded per the release process.

Out of scope is not a way to "erase" a risk. If an excluded area is significant, record the **reason, impact, and risk acceptance decision**.

## 6. Distinguishing Scope, Test Basis, and Test Coverage

These three terms are related but not synonymous:

- **Test basis:** information used to design tests, such as requirements, user stories, acceptance criteria, designs, API contracts, or risks.
- **Test scope:** the portion of the test basis, system, configurations, data, and conditions that the test activity intends to cover.
- **Test coverage:** the degree to which selected elements in scope have actually been tested against a measurement criterion.

Example:

| Concept | Example |
| --- | --- |
| Test basis | REQ-SHIP-01 specifies free shipping from 500,000 VND after discount |
| Scope | Domestic standard shipping fee via Cart API and Shipping Service on staging |
| Coverage | Tested 3/3 planned boundary values; international shipping not tested; real carrier not checked |

Do not report "100% coverage" without stating the denominator and definition. 100% branch coverage of the fee function does not mean 100% of shipping fee requirements were checked; 100% requirement coverage does not mean every input value was tried.

### 6.1. Traceability from Requirements to Evidence

Simple traceability matrix:

| Requirement ID | Risk | Test ID | Level | Result / Evidence |
| --- | --- | --- | --- | --- |
| REQ-SHIP-01 | Wrong fee at threshold | TC-SHIP-01, 02, 03 | Unit | Results for each boundary value |
| REQ-SHIP-01 | API uses wrong total amount | TC-SHIP-04 | Component integration | Request/response between Cart and Shipping |
| REQ-SHIP-01 | UI and saved order out of sync | TC-SHIP-05 | System | UI, API, and order record |
| REQ-ORDER-01 | Duplicate payment/callback | TC-PAY-07 | System integration | Callback trace and transaction count |
| Business goal | Buyer completes order | AT-ORDER-01 | Acceptance | Task result and user feedback |

This matrix helps answer: which requirements lack tests, which risks lack evidence, and which tests are impacted when requirements change. Links alone do not prove test quality; content and oracles must still be reviewed.

## 7. Selecting Levels by Risk Type

Not every risk should be tested at the same level. Ask: **where can the defect reside, and what evidence can detect it?**

| Risk | Level to Consider | Reason |
| --- | --- | --- |
| Fee formula wrong at boundary | Unit/component | Can be tested quickly with many data points |
| Order Service sends wrong product ID to Inventory Service | Component integration | Defect lies in contract and mapping between two components |
| UI displays different status than DB | System | Need to observe end-to-end flow from UI to data |
| Payment gateway callback processed twice | System integration | Depends on external system contract and behavior |
| Staff cannot complete lookup task | Acceptance/validation | Requires representative users and business context |
| Backup cannot be restored after incident | Operational acceptance/system-level recovery | Needs evaluation of operational procedures and recovery data |

### 7.1. A Risk May Require Multiple Levels

The risk "no double charge" requires multiple forms of evidence:

1. **Unit:** the same idempotency key is recognized consistently.
2. **Component integration:** Payment Service stores the result and callback within the same handling logic.
3. **System integration:** payment gateway sends duplicate or delayed callbacks.
4. **System:** buyer retries an action after timeout and the whole flow still yields one logical transaction.
5. **Acceptance:** buyer sees consistent payment and order status; is not asked to pay again for the same order.

One level cannot prove every aspect. A unit test can prove the key-handling function works under test conditions, but cannot prove the gateway actually sends callbacks per contract or that the database enforces uniqueness.

### 7.2. Risks Should Not All Be Pushed Up to System Tests

If a simple calculation bug is only caught in end-to-end tests, investigation can be hard because it traverses many components. Catching defects early at unit/component levels helps pinpoint root causes. Conversely, with only unit tests, the team does not know whether components collaborate properly.

A sound strategy typically distributes tests across multiple levels, with many small tests where appropriate and fewer end-to-end tests targeting critical flows. This is a design guideline, not a rigid test ratio applicable to every project.

## 8. Distinguishing System, Integration, and Acceptance Tests

These three levels are easy to confuse because all can run in realistic environments:

| Question | Integration Testing | System Testing | Acceptance Testing |
| --- | --- | --- | --- |
| Primary target? | Communication between components/systems | Complete system within defined boundaries | Solution in usage context / acceptance criteria |
| Objective? | Find interface, contract, data, and coordination defects | Verify system requirements and quality attributes | Confirm needs and acceptance conditions |
| Participants? | Developers, testers, integration specialists | Testers/QA, supporting developers | PO/SME, representative users, supporting testers |
| Evidence? | Contracts, traces, data across boundaries | Cross-system outcomes, logs, data, metrics | Task outcomes, acceptance criteria, decisions |
| Example? | Order Service calls Payment Adapter | Buyer completes order from UI to DB | Buyer/staff performs purchase workflow meeting needs |

Acceptance tests do not have to be "manual UI tests"; they can be automated via APIs if the criteria and objectives fit. System testing also does not include every non-functional attribute by default; type and scope must be stated explicitly.

## 9. Test Strategy Models and the Test Pyramid

The test pyramid is a common mental model for balancing test volume and maintenance cost:

```mermaid
flowchart TD
    A["Acceptance / E2E: fewer, high-value flows"] --> B["System / API / Integration: check boundaries and coordination"]
    B --> C["Unit / Component: many small tests, fast feedback"]
```

Common takeaways:

- Unit/component tests have low execution cost and isolate faults well.
- Integration/API tests check real contracts and coordination among several components.
- E2E/acceptance tests verify high-value flows, but are usually slower and more dependent on data and environment.

**Do not turn the pyramid into a rule about counts.** An event-driven system, embedded software, or UI-heavy product may require a different distribution. What matters is placing each test at the right level with a clear objective and complementary evidence, without repeating the exact same assertion across layers without adding value.

### 9.1. Low-Level and High-Level Tests Complement Each Other

Shipping fee example:

- Unit tests check hundreds of input values in fee calculation logic.
- API/component tests check that Cart Service passes the right post-discount total.
- System tests check the UI, saved order, and displayed total.
- Acceptance tests check that the buyer understands the fee and completes the ordering workflow.

Using only E2E makes each test slow and hard to diagnose; using only unit tests misses mapping or UI defects. Pick the lowest level that can detect a risk, then add higher levels for integration and real-usage risks.

## 10. Levels and Scope Across Different SDLC Models

### 10.1. Sequential Models

In sequential models, test levels are typically planned after corresponding development activities:

- Component testing after components are built.
- Integration testing when components are assembled.
- System testing once the system is sufficiently integrated.
- Acceptance testing when the solution is ready for user/business evaluation.

The advantage is clear gates and documentation. The drawback is that if testers only engage late, requirements and design issues may be found after fix costs have risen.

### 10.2. Agile / Iterative / Continuous Delivery

In Agile or iterative development:

- Tests across multiple levels can run in every iteration or every pull request.
- Acceptance criteria are clarified during refinement.
- Unit and integration tests run automatically in CI.
- System/E2E and acceptance tests are selected for feature slices.
- Regression runs according to changes and risk.
- Validation and user feedback can occur continuously after pilot/release.

Levels do not disappear in Agile; they are organized **continuously and iteratively**. "Testing early" does not mean only unit tests; requirements, design, security, and operations can also be reviewed early.

### 10.3. Shift-Left and Shift-Right

- **Shift-left:** bringing checking and prevention activities earlier in the SDLC, such as requirements reviews, risk analysis, unit tests, and contract tests.
- **Shift-right:** gathering evidence from near-release or post-release environments such as monitoring, canary releases, telemetry, recovery checks, and user feedback.

Shift-right does not replace pre-release testing. Its goal is to observe real behavior and residual risks in operation, with proper controls. Do not use real users as uncontrolled test subjects for preventable risks.

## 11. Entry and Exit Criteria for Each Activity

A test level or test scope needs appropriate **entry criteria** and **exit criteria**. These are conditions supporting start/stop decisions, not absolute guarantees of quality.

### 11.1. Entry Criteria

Example for system testing:

- Correct build/artifact version delivered.
- Required components and dependent services deployed.
- Environment, configs, feature flags, and access permissions ready.
- Test data is reproducible; reset mechanism exists after tests.
- Test basis and acceptance criteria are clearly versioned.
- Smoke tests confirm the system starts and key entry points work.
- Severe blocking defects from the previous level are resolved or have an explicit decision.

### 11.2. Exit Criteria

Example:

- Tests in the defined scope and priority have been executed or have a documented reason for not running.
- Pass/fail/blocked results are recorded alongside build and environment.
- Significant defects are triaged with owners and handling decisions.
- Untested risks are described, with owners accepting them or mitigation plans.
- Traceability evidence and reports are archived.
- Required security, operational, or business gates are completed where applicable.

Do not set an exit criterion of just "100% tests pass" if tests do not cover key risks or some tests were skipped. Similarly, 100% coverage of one type does not prove every quality attribute is met.

## 12. Example Test Planning for a Change

Suppose a release changes how promo codes are applied and how order totals are calculated.

### 12.1. Objectives

1. Verify discount rules and shipping fees are accurate at boundary values.
2. Verify Cart Service passes accurate data to Order Service.
3. Verify order total and status are consistent across UI/API/DB.
4. Assess duplicate payment risk when requests are resent.
5. Confirm buyers can complete the ordering workflow per acceptance criteria.

### 12.2. Scope

**In scope**

- Fixed-amount discount codes and single-code eligibility rules.
- Post-discount total and domestic standard shipping fee.
- Order API, Cart Service, and Payment Adapter in sandbox.
- Desktop and mobile web UI per specified configurations.
- Success and duplicate callbacks in the integration environment.

**Out of scope**

- Enterprise-specific promotions.
- Cash-on-delivery payments.
- Real bank reconciliation.
- Platform-wide performance under peak load, as there is a separate test cycle.

### 12.3. Levels, Types, and Evidence

| Test ID | Level | Type | Objective/Evidence |
| --- | --- | --- | --- |
| TC-PRICE-01 | Unit | Functional | Values below/at/above fee threshold calculated accurately |
| TC-PROMO-02 | Unit | Functional | Expired code is rejected |
| TC-CART-03 | Component integration | Functional | Cart passes correct post-discount total to Order |
| TC-ORDER-04 | System | Functional | UI/API/DB reflect identical total and status |
| TC-PAY-05 | System integration | Functional/reliability | Duplicate callback creates no duplicate logical transaction |
| TC-SEC-06 | System/API | Security | Unauthorized users cannot view/edit orders |
| AT-ORDER-07 | Acceptance | Business validation | Buyer completes ordering task and understands total |

### 12.4. Conditions and Limitations

- Build, commit, schema, and configs are explicitly recorded.
- Test data uses simulated accounts and products.
- Payment sandbox does not prove reconciliation with real banks.
- Platform-wide performance is out of scope; this risk must be managed separately.
- Tests blocked by missing policy must be noted, not counted as pass.

This plan shows **what was tested, where, for what objective, and what was not tested**. That provides a much stronger basis than reporting "tested payment functionality."

## 13. Common Mistakes When Defining Level and Scope

| Anti-pattern | Consequence | How to Improve |
| --- | --- | --- |
| Calling every API test an integration test | Unclear how many real components are integrated | Specify boundaries and real vs. simulated dependencies |
| Calling every UI test an acceptance test | Technical UI tests may not evaluate business needs | State objectives and users/acceptance criteria |
| Writing only "system test" | Unknown type, data, config, or risk | Describe level, type, scope, and objective |
| Scope lists only features | Misses data, roles, environments, versions, and dependencies | Expand scope across all relevant dimensions |
| Out of scope without rationale | Risks become hidden | Record rationale, impact, and risk acceptor |
| Mocking at every level | No evidence with real systems | Note mocks/fakes and add appropriate integration tests |
| Testing only at E2E | Slow, hard to diagnose, environment-dependent | Distribute tests down to unit/component/integration |
| Testing only unit | Misses contracts, configs, UI, and workflows | Add integration, system, and acceptance |
| Using coverage as the sole goal | Optimizes metrics instead of risk and quality | Combine coverage, defects, risk, and evidence |
| Not updating scope on change | Misses impacted areas | Perform impact and regression analysis per change |

## 14. Practice Exercises and Reference Answers

### Exercise 1 — Distinguishing Level, Scope, and Objective

A team tests the login feature:

- Only tests the login API on staging.
- Uses active accounts and locked accounts.
- Objective is to verify locked accounts are not issued tokens.

**Question:** What are the level, scope, and objective?

**Suggested answer:** Level may be system/API testing or integration depending on boundaries and which real components are included; merely saying "API" is insufficient to determine the level. Scope is the login API on staging with two account states and stated configs. Objective is to verify the account lock policy and that no token is issued.

### Exercise 2 — Choosing the Appropriate Level

Defect: when Order Service receives an out-of-stock notice from Inventory Service, the order still transitions to CONFIRMED.

**Question:** At which level should this be tested?

**Suggested answer:** Unit tests check the logic handling out-of-stock results; component integration tests check the contract and mapping between Order and Inventory; system tests check the purchase flow and the postcondition that no confirmed order is created. Multiple levels contribute different evidence.

### Exercise 3 — Distinguishing Integration and System Integration

An application calls two internal components, Order Service and Inventory Service; it also calls a payment gateway operated by an external vendor.

**Question:** Which tests belong to component integration, and which belong to system integration?

**Suggested answer:** Checking Order–Inventory communication is usually component integration; checking the application against the external payment gateway is usually system integration. Exact boundaries depend on how the system is organized and what the test object is; real components and contracts must be explicitly stated.

### Exercise 4 — Writing Scope

A release changes only domestic standard shipping fee calculation, but regressions could affect Cart and Order.

**Task:** State three in-scope items, two out-of-scope items, and one risk to record.

**Suggested answer:** In scope: fee boundary values, Cart–Shipping integration, UI/saved-order total. Out of scope: international shipping fees, real bank reconciliation if unaffected and tested separately. Risk: integration with real shipping carriers has not been tested; owner and acceptance decision must be recorded.

### Exercise 5 — Identifying Test Type

A test checks that an unauthorized user cannot view an order via API.

**Question:** Is this a level or a type? At which levels can it run?

**Suggested answer:** "Security/authorization" is a test type/objective. It can be tested at unit (authorization logic), integration (services passing identity/roles), system/API, and acceptance for access workflows. The level depends on the test object/boundary.

### Exercise 6 — Reading Coverage Reports

The team reports "100% unit tests pass, 95% branch coverage" for a payment change. There are no tests yet for duplicate callbacks from the payment gateway.

**Question:** What can and cannot be concluded?

**Suggested answer:** We can conclude that the executed unit test suite passed and the tool measured 95% branch coverage within the reported scope. We cannot conclude that payment integration works or that duplicate transactions will not occur. System integration tests with duplicate callbacks and data postcondition checks are needed.

### Exercise 7 — Distinguishing Acceptance from Demo

The PO watches a developer demonstrate a successful order flow and says "pass."

**Question:** Is that sufficient acceptance evidence?

**Suggested answer:** Not necessarily. It must be checked against acceptance criteria, users/roles, data, exceptions, outcomes, and scope. A guided demo shows only one path; UAT/acceptance needs tasks and evidence matching the objective.

### Exercise 8 — Choosing Multiple Levels for One Risk

Risk: the same payment request is resent after a timeout and creates two charges.

**Task:** Propose at least three tests at different levels.

**Suggested answer:**

1. Unit: the same idempotency key does not produce two logical outcomes.
2. Component/system integration: Payment Service handles duplicate callbacks from the gateway.
3. System: buyer retries action after timeout; order and transaction have only one logical record.
4. Acceptance: buyer is not asked to pay again and sees consistent status.

## 15. Level and Scope Planning Checklist

- [ ] Test objective is clearly stated: what to prove, explore, or mitigate?
- [ ] Level is chosen based on where defects may arise.
- [ ] Levels are distinguished from test types and test techniques.
- [ ] Component/system boundaries and integration points are clearly documented.
- [ ] In scope and out of scope include rationale, scope details, and risk acceptors.
- [ ] Test basis has source, ID, and version.
- [ ] Data, roles, configs, environment, build, and dependencies are specified.
- [ ] Real parts, mocks/fakes/simulators, and environment limitations are stated.
- [ ] Test cases have appropriate expected results, oracles, and postconditions.
- [ ] Traceability exists from requirements/risks to tests and evidence.
- [ ] Entry/exit criteria do not rely solely on passing test counts.
- [ ] Reports clearly state what was tested, what was not tested, and residual risks.

---

## Key Takeaways

**Test level** indicates whether you are evaluating a unit/component, integration, the whole system, or acceptability in usage context. **Test scope** defines which parts, versions, data, environments, and conditions are included or excluded. **Test objective** explains the evidence and risks to address. These differ from **test types** like functional, performance, or security; one type can appear at multiple levels. Choose levels based on where risk may arise, define scope transparently, link tests to requirements, and report limitations. A passing unit test does not prove integration works; a passing system test does not automatically prove user acceptance; an acceptance test passing in a small scope does not prove all configurations are safe. Quality requires complementary evidence at the right level and for the right objective.
