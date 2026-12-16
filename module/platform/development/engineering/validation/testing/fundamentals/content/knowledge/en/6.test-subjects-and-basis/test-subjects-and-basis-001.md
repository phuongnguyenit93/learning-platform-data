# Test Object: Function, Component, Service, System, or Product

> **Chapter:** Test Subjects and Basis  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building the foundations of software testing, from error, defect, failure, verification, and validation to test levels and test types; test case design, test data and environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage assessment.

## 1. Why Must You Identify the Right Test Object?

Suppose you are responsible for testing a **movie ticket booking** feature. When a customer selects two tickets and a promo code, the development team reports: "The price calculation function has 100% tests passing." However, users can still be overcharged or undercharged if the booking service sends the wrong quantity, the payment system applies a different rounding rule, or the UI displays the pre-discount price while charging the post-discount price.

The price calculation function passing is a **valuable piece of evidence** for a specific scope. It does not prove that the component uses the function properly, that the service communicates properly, that the system operates properly, or that the entire product meets the buyer's needs.

For testing to be meaningful, you must first answer:

1. **Which object is being tested?** A function, component, service, system, or product?
2. **Where is its boundary?** Which inputs/outputs, states, and dependencies are in scope?
3. **What basis is used to judge right/wrong?** Pricing rules, API interfaces, contracts, business requirements, user needs?
4. **What kind of evidence needs to be collected?** Return values, database state, HTTP responses, reconciliation transactions, real user journeys?
5. **What remains out of scope?** Simulated components, environments that differ from production, untested scenarios, and residual risks?

Choosing the wrong object or describing the boundary vaguely can lead to two extremes: **running many tests yet missing critical risks**, or **testing too broadly, making tests slow and root-cause analysis difficult when failures occur**.

### Learning Objectives

After this lesson, learners can:

- Explain the concepts of **test object / test item**, **system under test (SUT)**, and **test basis**.
- Distinguish objects at the **function, component, service, system, and product** scopes by boundary, dependencies, oracle, and observable failure types.
- Understand the relationship without equating **test object**, **test level**, and **test type**.
- Design test cases and choose data/environments suited to the defined scope.
- Combine evidence from multiple objects to evaluate requirements, user experience, coverage, and risk.
- Clearly present what has been tested, what remains unknown, and who needs to act when a failure occurs.

## 2. Foundational Concepts

### 2.1. What Is a Test Object?

A **test object** is an artifact or element selected for evaluation through a testing activity. It can be a function, class, module, component, service, API, configuration, requirements document, system, or product. This lesson focuses on five commonly encountered technical and product scopes.

A test object does not have to be a running program. For example, **a payment flow design document** can be the object of a static review; **a deployed payment service** can be the object of dynamic testing.

**Test item** usually refers to a specific element or version under test, such as library package v2.3, build `rc-4`, or an endpoint in a deployment. **SUT** is the system or set of elements currently treated as the object in that test run. Organizations and tools may use these terms slightly differently; reports must state the **exact name, version, and actual boundary**.

For example: `PricingService` is the same entity, yet in unit testing the SUT may be a single discount-calculation function; in integration testing the SUT is the entire pricing service with its database and cache; in system testing the SUT may be the full ticket-booking application calling that service.

### 2.2. What Is a Test Basis?

A **test basis** is the source of information used to analyze, design, and determine expected results for testing: requirements, acceptance criteria, business rules, API contracts, design diagrams, state machines, threat models, user journeys, business regulations, or quality constraints.

A **test oracle** is the means of determining whether the outcome of a test attempt is right or wrong. A test basis can lead to an oracle, but is not identical to it. For example:

- **Basis:** "The total ticket price equals unit price multiplied by quantity, followed by applying a valid discount according to the rounding rule."
- **Oracle:** For 2 tickets at 120,000 VND/ticket and a 10% order-wide discount, the payment amount must be **216,000 VND**, assuming no other fees.
- **Object:** The `calculateTotal` function or the entire checkout service, depending on the question to be answered.
- **Evidence:** Actual value, code/build version, input data, and assertion or reconciliation.

If the requirement does not specify a service fee, assuming "no fee" on your own is only appropriate when explicitly stated in the test; where rules are undefined, clarify with business stakeholders before treating a result as a failure.

### 2.3. Scope, Boundary, and Dependencies

When defining an object, you should be able to write the statement:

> "In this test run, the SUT is **[name + version]**; we control **[inputs/conditions]**, observe **[outputs/states/effects]**, use **[basis + oracle]**, and dependencies are **[real/simulated/excluded]**."

Example:

> "The SUT is the booking service build `rc-4`, running on staging; HTTP requests are sent via the real API, using a test database, while the payment gateway is a sandbox. The oracle consists of status codes, booking records, remaining seat counts, and the rule that one seat cannot be double-sold."

The claim "the booking service passed" is only credible when accompanied by that scope.

## 3. Five Common Test Object Scopes

| Object | Illustrative boundary | Observable inputs/outputs | Typical failures | Limits if tested only here |
|---|---|---|---|---|
| **Function** | A single function/method or small unit of logic. | Parameters, return values, exceptions, controlled side effects. | Wrong algorithm, wrong boundary values, branching errors. | Does not prove callers send correct data or real interactions work. |
| **Component** | A module/library/small subsystem with clear responsibilities and interfaces. | Internal APIs, component state, data from controlled dependencies. | Mis-coordination between functions, wrong cache/state, module interface mismatch. | May not use real infrastructure and external components. |
| **Service** | A unit providing functionality over API/messaging, with its own deployment/config/dependencies. | HTTP/gRPC/messages, database, events, timeouts, retries, state. | Broken API contract, persistence, authorization, retry, or dependency communication. | Does not prove cross-service flows and user experience. |
| **System** | Integrated set of components/services delivering end-to-end functionality. | Journeys across API/UI, data across services, event flows, operational qualities. | Broken flows, inconsistent state, integration failures, performance defects. | May not fully evaluate product usefulness in real-world context. |
| **Product** | Solution experienced by users/customers, including supporting processes and service interactions in scope. | User tasks, business outcomes, usability, accessibility, real operations. | Technically correct yet fails to solve needs, misleading flows, lack of business recoverability. | Testing the product on a finite sample does not guarantee every user/situation succeeds. |

**The five scopes do not always nest neatly like five concentric boxes.** A component may be a shared library across multiple services; a service may act as a standalone system for API consumers; a product may depend on multiple internal systems and external partners. Boundaries are determined by **test objectives and actual architecture**.

### 3.1. Test Object Differs from Test Level and Test Type

Three dimensions are frequently confused:

| Classification dimension | Question to answer | Examples |
|---|---|---|
| **Test object** | "What are we testing?" | Pricing function, seat-hold component, booking service, ticketing system, ticket-purchasing product. |
| **Test level** | "At what scope of integration/responsibility do we organize testing?" | Component/unit, integration, system, acceptance testing. |
| **Test type / quality characteristic** | "What do we want to test for?" | Functional, security, performance, reliability, compatibility, usability, accessibility. |

A **service** can be the test object at the component level when testing its internal logic in isolation; one party in an integration test when tested with a database or another service; or the system under acceptance when customers consume its standalone API. Likewise, **security testing** can apply to an authorization-checking function, a service endpoint, a system, or a product.

### 3.2. Static and Dynamic Testing Apply Across Multiple Scopes

- **Static:** reviewing function rules, component interfaces, service OpenAPI contracts, system architecture, user journeys, and product specifications; without executing code.
- **Dynamic:** running function tests, component tests, API/integration tests, system tests, usability/acceptance tests; observing actual results.

Combining both helps find issues early. Do not wait for the entire system to exist to discover that the requirement "hold a seat for 10 minutes" fails to define when the timer starts or what happens at expiration.

## 4. Running Example: Ticket Booking Platform

Suppose a ticketing product provides the capabilities: search showtimes, select seats, hold seats, calculate prices, pay, and deliver e-tickets. Simplified model:

```mermaid
flowchart TD
    U["Ticket Buyer"] --> UI["Web/Mobile UI"]
    UI --> B["Booking API / Booking Service"]
    B --> SEAT["SeatHold Component"]
    B --> PRICE["Pricing Component"]
    B --> DB[("Booking Database")]
    B --> PAY["Payment Service"]
    PAY --> PSP["External Payment Gateway"]
    B --> MAIL["Ticket Delivery Service"]
    MAIL --> MSG["Email/SMS Provider"]
```

Arrows indicate **illustrative relationships**, not exact protocols, call sequences, or mandatory architecture.

From a single business rule "one seat can only be sold to one valid order," multiple objects can be selected:

1. **Function:** `canHoldSeat(status, expiresAt, now)` decides whether a seat can still be held.
2. **Component:** `SeatHoldComponent` coordinates status checks, hold placement, and expiration handling.
3. **Service:** `BookingService` receives seat-booking requests, persists to the database, handles errors and retries.
4. **System:** the web app together with booking, payment, and ticket delivery executes a complete ticket purchase transaction.
5. **Product:** buyers find seats, understand hold durations, pay safely, receive tickets, and know how to handle flaky payments.

Each scope provides **a different slice of evidence**. To make a release decision, choose a combination suited to risk rather than letting one level substitute for all others.

## 5. Function as Test Object: Checking Small, Precise Logic

### 5.1. Boundaries to Define

A function can be a *pure function* or have side effects. For a pure function, the same inputs yield the same output with no external state changes; tests are typically fast and easy to reproduce. For a function that reads a clock, database, or service, dependencies must be controlled for reliable results.

Illustrative pricing function in TypeScript:

```typescript
type PriceInput = {
  unitPrice: number;      // VND, non-negative integer
  quantity: number;       // positive integer
  discountPercent: number; // from 0 to 100
};

function calculateTotal(input: PriceInput): number {
  const { unitPrice, quantity, discountPercent } = input;
  if (!Number.isInteger(unitPrice) || unitPrice < 0) {
    throw new Error("Invalid unitPrice");
  }
  if (!Number.isInteger(quantity) || quantity <= 0) {
    throw new Error("Invalid quantity");
  }
  if (!Number.isInteger(discountPercent) ||
      discountPercent < 0 || discountPercent > 100) {
    throw new Error("Invalid discountPercent");
  }
  // The rounding rule is solely an illustrative assumption.
  return Math.round(unitPrice * quantity * (100 - discountPercent) / 100);
}
```

This is a teaching example: it assumes no additional fees, integer percentage discounts, and inputs small enough to compute within JavaScript's exact integer range. Real financial systems require currency rules, numeric types, rounding, and overflow controls defined precisely by business requirements.

### 5.2. Test Basis and Test Cases

| Test ID | Input data | Expected result | Purpose |
|---|---|---|---|
| `FN-PRICE-01` | Price 120,000; quantity 2; discount 10%. | **216,000 VND**. | Valid flow with discount. |
| `FN-PRICE-02` | Price 120,000; quantity 1; discount 0%. | **120,000 VND**. | Boundary value with no discount. |
| `FN-PRICE-03` | Price 120,000; quantity 1; discount 100%. | **0 VND**. | Maximum discount boundary under assumptions. |
| `FN-PRICE-04` | Quantity 0. | Raises input error per function contract. | Invalid data partition. |
| `FN-PRICE-05` | Discount 101%. | Raises input error. | Out-of-range value. |

These tests apply **equivalence partitioning** and **boundary value analysis**. To test the algorithm further, you can check the *property* "given valid data and holding other parameters constant, increasing the discount percentage never increases the total," while remaining careful about rounding effects.

### 5.3. Evidence and Limits

- **Good evidence:** test ID, inputs, assertions, actual results, code version, and how dependencies were substituted if any.
- **Defects detectable:** wrong formula, wrong conditional branch, improper handling of bad inputs.
- **Not yet proven:** web UI sends the right promo code, database saves properly, payment service charges the right amount, users understand the price breakdown.

Never state "the payment feature passed" based solely on tests of a pricing function.

## 6. Component as Test Object: Checking Responsibilities and Internal State

A **component** is a functional part with defined interfaces and responsibilities, which may include multiple functions/classes and internal state. Its boundary does not necessarily align with a single directory or class.

For example: `SeatHoldComponent` receives seat-hold requests, drives the `AVAILABLE → HELD → SOLD/EXPIRED` state transitions, and coordinates state persistence and expiration handling. When testing this component, you care about **coordination among functions and component invariants**, beyond individual functions alone.

### 6.1. Key Questions

- When two seat-hold requests arrive nearly simultaneously, does the component guarantee **at most one valid hold**?
- If one update step fails, does state remain consistent?
- Does seat expiration transition state accurately at **boundary values**?
- Does repeating the same operation create duplicate state or lose data?
- Does the component interface return clear, stable errors to callers?

Example state table:

| Prior state | Event | Expected state | Notes on oracle |
|---|---|---|---|
| `AVAILABLE` | Valid seat hold | `HELD` | One hold exists with clear owner and expiration time. |
| `HELD`, not expired | Another customer requests hold | Remains `HELD` by prior customer | No second hold is created. |
| `HELD`, expired | Expiration handler runs | `EXPIRED` or state per specification | Must clarify conditions allowing re-hold. |
| `HELD`, valid payment | Payment confirmed | `SOLD` | Cannot be sold to a second order. |
| `SOLD` | New hold request | Remains `SOLD` | Returns error/response per contract. |

**Note:** Some architectures transition back to `AVAILABLE` after expiration instead of storing `EXPIRED` as a primary state. Tests must follow the **approved real state model**, not treat example conventions as ground truth.

### 6.2. Dependencies and Test Doubles

When testing a component, you can use:

- **Stub/fake clock:** control time to test before, exactly at, and after expiration.
- **Fake repository:** store data in memory behind the repository interface to test logic.
- **Spy/mock:** verify the component calls collaborators according to contract when observing interaction is truly needed.
- **Real database in test:** used when testing data constraints, transactions, or concurrency handling.

Substituting dependencies makes tests fast and stable, yet creates a **gap from reality**. A sequential fake repository may not reflect transaction isolation; a mock will not catch schema or index defects. When data consistency is a high risk, add integration tests against a representative database.

## 7. Service as Test Object: Contracts, Persistent State, and Dependencies

A **service** typically has a deployment boundary or exposes a clear API/messaging interface. A service may run independently with its own database, queues, caches, and configuration. When testing a service, examine both its **external contract** and **observable internal behavior**.

Example: `BookingService` receives a request:

```http
POST /api/bookings
Content-Type: application/json
Idempotency-Key: booking-req-1001

{
  "showId": "SHOW-01",
  "seatId": "A12",
  "customerId": "C-1001"
}
```

This is an illustrative contract, not a mandatory API. Questions to clarify from the **test basis**:

1. Does the API return `201 Created`, `200 OK`, `202 Accepted`, or another response upon successful creation?
2. If the seat is already held, what is the response? Does it leak another buyer's information?
3. If the same `Idempotency-Key` is resent, does the service return a consistent result and avoid creating duplicate orders?
4. How does the system authenticate `customerId`? Can a caller claim someone else's identity?
5. When the database, queue, or dependent service loses connectivity, is partial state persisted?
6. If the API gets a new version, do older consumers keep working under compatibility commitments?

### 7.1. Contract Testing and Integration Testing

Two complementary scopes:

- **Contract testing:** verifies that providers and consumers adhere to agreed request/response/message structures and communication semantics; may use schemas, consumer-driven contracts, or approved examples.
- **Integration testing:** verifies that components **actually interact under test conditions**, e.g., booking service with a database, message broker, or payment sandbox.

Passing contract tests does not prove the system persists data accurately or handles concurrent retries properly. Passing integration tests with one consumer does not prove all production consumers remain compatible. Choose based on changes and risks.

### 7.2. A Service Can Fail Even When All Functions Pass

| Service-level issue | Example | Evidence to collect |
|---|---|---|
| Data mapping error | UI sends `quantity` as 2, but service converts it to 1. | Request, response, sanitized logs, final record. |
| Persistence/transaction bug | One seat is held in two parallel orders. | Both request IDs, transactions, reconciliation data, concurrency tests. |
| Retry side effects | Resending a request creates two orders. | Retry results, idempotency key, record count. |
| Authorization flaw | User views another user's order. | Role–resource matrix and actual API results. |
| Broken timeout/fallback | Service reports failure while transaction was actually created. | Distributed trace, external state, and re-query capability. |
| Broken API contract | Renaming a JSON field breaks consumer parsing. | Contract test and consumer integration results. |

### 7.3. Service Test Environment

Specify:

- Build/container image, API version, and feature flag configuration.
- Test database: DB engine, schema/migrations, seed data, and isolation.
- Queue/cache/service discovery and real or simulated retry characteristics.
- External services: real, sandbox, mock, or fault injection.
- Authentication: test tokens, roles, and expiration; never include real secrets in reports.
- Infrastructure conditions: timeouts, connection limits, network zones, resources.

A test run in a sandbox environment only supports conclusions under **corresponding conditions**; clarify what remains unproven about production.

## 8. System as Test Object: Functional Flows Across Multiple Components

At the system level, you examine **a set of cooperating components** producing required behavior. The object may be the ticketing application comprising UI, booking, payment, and ticket delivery running together in an integrated environment.

### 8.1. End-to-End Scenario

```gherkin
Feature: Successful ticket purchase

  Scenario: Customer buys an available seat
    Given showtime SHOW-01 has seat A12 available
    And customer C-1001 is validly logged in
    When the customer selects seat A12 and proceeds to payment
    And the test payment gateway confirms a successful transaction
    Then the order has a successful payment status
    And seat A12 can no longer be sold to another order
    And the customer is issued one valid ticket per business rules
    And the amounts on the order, payment, and receipt are consistent
```

A UI test reporting "Payment successful" is insufficient if actual payment failed, no ticket was issued, or the database still marks the seat open. A system oracle should verify **results across multiple layers** with independent reconciliation capability.

### 8.2. Defects That Only Surface When Components Are Combined

- The pricing function is right, but checkout passes the **wrong currency** to the payment service.
- Booking service persists the order, yet the ticket-issuance event is lost during a broker restart.
- The API satisfies its contract, yet the proxy/gateway caps request size below what is required.
- Individual services enforce authorization, yet a route through the gateway leaves an entry point unprotected.
- Components handle timeouts properly in isolation, yet layered retries cause an event to be processed multiple times.
- Services handle valid data, yet UI interaction corrupts Vietnamese characters or timezone formatting.

These failures require understanding **end-to-end** flows and real dependencies, and are hard to detect with small isolated tests alone.

### 8.3. System Testing Is Not Just Functional Testing

Beyond the happy path, examine risky quality attributes:

| Characteristic | System-level question | Example evidence |
|---|---|---|
| Performance | At representative load, do transactions meet committed latency and error rates? | p95, throughput, error rate, load configuration, infrastructure. |
| Security | Is unauthorized data access or privilege escalation possible across services? | Permission matrix results, session and token checks. |
| Reliability | When a third party disconnects, does the system recover without duplicate transactions? | Fault injection, retries, reconciliation, and logs. |
| Compatibility | Does the flow work on supported browsers/devices? | Browser matrix, versions, and execution results. |
| Observability | Can hung transactions, lost events, or data drift be detected early? | Metrics, traces, alerts, and incident drills. |
| Recoverability | Can data be rolled back or repaired after failure as planned? | Rollback drills, reconciliation, and recovery procedures. |

Never claim "meets p95" without recording **load level, duration, environment, and measurement method**. System testing cannot represent every production state either.

## 9. Product as Test Object: Fitness for Need and Real-World Context

**Product** focuses on user/customer value. This scope may encompass software, messages, support processes, terms, staff operations, and external services when they form the promised experience.

For example, the booking system might issue the right ticket, yet the product still fails fitness for purpose if:

- Buyers do not realize the seat is only **held**, not yet paid.
- The email contains a ticket code, yet the link fails to open on common phones.
- Users cannot look up transaction outcomes if the network drops during payment.
- Ticket cancellation/exchange handling does not match the policy shown to customers.
- Error messages confuse target users or fail accessibility needs.

These are **validation** questions about fitness for purpose, which may also contain technical requirements requiring verification.

### 9.1. Example Task-Based Testing Session

**Task:** "Purchase a ticket for seat A12 for tonight's showtime and verify whether your purchase succeeded."

The facilitator observes:

- Does the participant find the right seat and understand the hold state?
- Can they complete payment without live guidance?
- After a network error, do they know the transaction status and how to proceed safely?
- Can they locate the ticket code and usage instructions?
- Do device, language, or accessibility constraints prevent completing the task?

Record evidence such as participant steps, points of friction, interpretation of messages, task completion, and sample limitations. **Observations on a small group are not the success rate across all users**. Measuring effectiveness at scale requires proper study design and sampling, avoiding causal claims from a single metric shift.

### 9.2. Product Validation Is Not "System Testing by Another Name"

System testing mainly confirms **integrated system behavior** against requirements. Product validation examines **whether the solution is usable, helpful, understandable, and fits real workflows**. There is overlap; a realistic acceptance trial can support both when criteria and evidence are clearly specified.

For example: a UI requirement to "display the text *Holding seat*" may pass a UI test, yet users still mistake it for a purchased ticket. Here the system **conforms to the current specification**, yet the product may need revised copy and flow to meet user needs. Validation feedback must become new acceptance criteria and undergo verification in the next cycle.

## 10. Turning Object Boundaries into a Test Plan

### 10.1. Six Design Questions for Every Object

Before writing test cases, fill out:

1. **What?** Object, version, responsibilities, behaviors, or attributes to evaluate.
2. **Why?** Requirements, past defects, consequences of failure, and risks to mitigate.
3. **Boundary?** Components inside the SUT; which callers, databases, payment gateways, and users lie outside.
4. **Oracle?** Rules, worked examples, invariants, contracts, or task goals used to judge right/wrong.
5. **How?** Reviews, static/dynamic tests, test levels/types, data, environment, manual/automated.
6. **Evidence?** Actual/expected, results, build, environment, logs, defects, coverage, and unknowns.

If a test basis is missing, never fill in expected results from what the program currently does. Asking the product owner/architect to clarify criteria is a valuable quality activity.

### 10.2. Object and Test Strategy Matrix

| Scope | Primary test basis | Useful techniques | Environment/inputs | Automated or manual? |
|---|---|---|---|---|
| Function | Algorithms, function contracts, business rules. | Equivalence partitioning, boundary values, decision tables, property tests. | Small data, controlled dependencies; fake clock if needed. | Prioritize automating stable rules. |
| Component | Interfaces, state machines, invariants, designs. | State transitions, combinatorial testing, dependency fault testing. | Appropriate fakes/stubs or real repository when risk warrants. | Mostly automated, paired with reviews. |
| Service | API/event contracts, schemas, authorization, SLOs, transaction rules. | API/contract/integration, retry, fault injection, security. | Service deployment, DB/queue, controlled sandbox/real dependencies. | Automate regression and contracts; exploratory as needed. |
| System | System requirements, cross-service journeys, quality attributes. | End-to-end, security, performance, resilience, compatibility. | Production-like integrated environment, representative data and actors. | Combine automation with purposeful manual testing. |
| Product | User needs, acceptance criteria, user journeys, operational processes. | UAT, task testing, usability, accessibility, pilot/observability. | Representative users/domain experts, real devices and usage contexts. | Structured manual observation; automate stable metrics/criteria where fit. |

Do not treat this table as rigid rules. For instance, security may need testing **right at a token-validation function**; performance may be measured on a single component; usability can begin on a prototype before running software exists.

### 10.3. Checkpoint Selection Model

```mermaid
flowchart TD
    A["Identify requirements and risks"] --> B["Describe target failure/consequence to detect"]
    B --> C{"Observable at which smallest boundary?"}
    C -->|Function/Component| D["Test logic, invariants, state"]
    C -->|API/Service| E["Test contract, persistence, retries, authorization"]
    C -->|Cross-service| F["Test system, E2E, non-functional attributes"]
    C -->|Real journey| G["Task testing / UAT / product pilot"]
    D --> H["Evaluate evidence and gaps"]
    E --> H
    F --> H
    G --> H
    H --> I{"Sufficient evidence for risk?"}
    I -->|No| J["Add scopes or test conditions"]
    J --> C
    I -->|Yes| K["Report conclusions with stated limits"]
```

**Practical rule:** find the **smallest scope capable of observing the target failure** for fast feedback, then add evidence at larger boundaries when risk involves integration, infrastructure, or user experience. Not every requirement needs a test at all five scopes.

## 11. Data and Environments Change as Scope Expands

### 11.1. Data Must Represent Failure-Inducing Conditions

| Object | Data typically needed | Common mistakes |
|---|---|---|
| Function | Valid/invalid values, boundaries, parameter combinations. | Using only a single average value set. |
| Component | State sequences, pre-existing state, expired data, dependency errors. | Not resetting state; tests depend on prior runs. |
| Service | Request IDs, idempotency keys, accounts/roles, DB records, messages/events. | Using mocks that hide DB constraints or retries. |
| System | Cross-component orders, cross-service synced data, partner states. | Checking only UI without reconciling final outcomes. |
| Product | Representative users, realistic tasks, contexts, devices, access conditions. | Sampling unrepresentative testers and generalizing to all users. |

Data must be **reproducible, isolated, and cleanly torn down**. For concurrent or asynchronous cases, record correlation IDs, timestamps, and attempt counts. When testing payment flows, prefer authorized test accounts and synthetic data; never put card details, tokens, or personal data in shared logs.

### 11.2. Production Fidelity Is a Risk-Based Choice

You neither can nor need to replicate production for every unit test. However, when the object is a service/system requiring verification of transactions, queues, infrastructure, load, or security, an environment too far from reality weakens conclusions.

A good report clearly states:

- Build/commit and feature flags actually tested.
- Database version, queue configuration, and relevant differences from production.
- Which dependencies were mocks, stubs, sandboxes, or real services.
- Whether test data reflects transaction states, history, volume, and access permissions.
- Which failure modes could not be evaluated due to environment or access restrictions.

**Blocked** by environment is neither a pass nor a fail of the product; it is an **evidence gap** to manage by risk.

## 12. Using Multiple Objects to Analyze One Failure

Suppose a buyer sees **"Payment successful"**, yet no e-ticket appears in their account.

Do not jump to "the ticket-issuance function is broken." Examine evidence and partition the scope:

| Investigative question | Appropriate object | Signals / evidence |
|---|---|---|
| Does the ticket-code generator return a valid code? | Function | Inputs, return values, exceptions; logic/boundary tests. |
| Does the ticket-issuance component transition state properly? | Component | Pre/post state, local data, error conditions. |
| Does the ticket-delivery service receive events and persist data? | Service | Consumer logs, event ID, DB record, retry/dead-letter queue. |
| Are booking, payment, and ticket delivery synchronized? | System | Cross-service trace, final states, reconciliation. |
| Can users find their ticket and know how to recover? | Product | Task observation, email/app, support guidance. |

Once root cause is found, **confirmation testing** verifies that the known failure is fixed under reproducible conditions. **Regression testing** checks functionalities potentially impacted by the change. Both activities may span multiple objects: retesting service consumers, regressing other system flows, and re-validating the experience if UI or workflows changed.

Distinguish:

- **Error:** human mistake leading to an incorrect design/implementation.
- **Defect/fault:** flaw in code, documentation, or configuration.
- **Failure:** observable behavior failing to meet criteria, such as payment completed without issuing a ticket.

A single failure can have multiple causes; investigation must rely on logs and controlled checks rather than guessing from symptoms alone.

## 13. Assessing Coverage and Risk per Object

"Having many tests" does not equal "good risk coverage." Trace **requirement → risk → object → test → evidence → status**.

### 13.1. Illustrative Traceability Matrix

| Requirement / risk | Objects to test | Tests / evidence needed | Gap if tested at only one scope |
|---|---|---|---|
| Total matches pricing rules | Pricing function; checkout service; payment system. | Boundary unit tests, API amounts, charge reconciliation. | Function is right, yet wrong amount sent to gateway. |
| No double-sold seats | SeatHold component; booking service/DB; system. | State tests, concurrent integration tests, E2E reconciliation. | Fake DB passes while real transactions hit a race condition. |
| Buyers cannot view others' orders | Authorization function; API service; UI/system. | Permission matrix, unauthorized API calls, access-flow checks. | UI hides button while endpoint still allows access. |
| Failed payment does not lose order | Payment/booking services; system; product. | Timeout/retry/fault injection, reconciliation, lookup task check. | Server recovers cleanly yet buyer has no idea of status. |
| Buyers understand seat-hold limit | UI/system; product. | UI test showing countdown; user observation. | Copy matches spec yet users still misinterpret it. |

A single requirement may need **multiple tests on the same object** or across different objects. A good strategy gathers sufficient evidence for high-impact scenarios while avoiding redundant tests that add no new value.

### 13.2. Coverage Types Cannot Substitute for One Another

| Metric | Meaning | Does not prove on its own |
|---|---|---|
| **Code/branch coverage** | Fraction of code or branches executed when running tests. | Assertions are right, data is representative, or system is secure. |
| **Requirement coverage** | How many requirements link to tests or have execution results, per definition. | All critical branches were tested. |
| **Risk/scenario coverage** | Whether identified risk scenarios have evidence. | Unidentified scenarios do not exist. |
| **Interface/integration coverage** | Which contracts, interactions, and consumer/provider pairs were checked. | End-to-end system works under all conditions. |
| **Environment/user coverage** | Configurations, devices, and user cohorts tested. | All users and production behave identically. |

If reporting "80% coverage," state **80% of which denominator, measured when, and how**. A team achieving 95% branch coverage on a payment function can still miss duplicate-callback handling between two services.

### 13.3. Consequence-Based Prioritization

When resources are constrained, weigh:

1. **Impact:** financial loss, data corruption, data exposure, business disruption, user-experience harm.
2. **Likelihood / exposure:** common conditions, affected user/transaction volume, recent changes.
3. **Difficulty of detection:** whether failures surface early via tests/monitoring or linger silently.
4. **Quality of existing evidence:** pass/fail/blocked/not run, environment, dependency fidelity.
5. **Cost and information value:** which test reduces the most uncertainty before a decision.

For example, prioritize one integration test confirming no double-sold seats over adding 50 low-risk UI notification unit tests, **if** double-selling seats is an untested critical hazard.

## 14. Test Object Description and Result Reporting Templates

### 14.1. Short Test Object Charter

```text
TEST OBJECT:
  Name/version: [BookingService rc-4]
  Type/scope: [Service, API + persistence]
  Responsibilities: [Create/hold orders, manage booking states]
  Inside SUT: [API process, database schema, queue consumer...]
  External dependencies: [Payment sandbox, email stub...]

TEST BASIS:
  Requirements/contracts: [REQ-BOOK-01, OpenAPI vX, state machine...]
  Oracle: [one seat never has two active holds...]
  Risks: [double-selling, lost state, unauthorized access...]

DESIGN/EXECUTION:
  Test cases: [IDs, test types, priorities]
  Data/environment: [fixtures, build, DB, flags, clock, load]
  Evidence: [expected/actual, traces, DB queries, logs, defect IDs]

CONCLUSION:
  Pass/fail/blocked/not run: [counts + denominator]
  Verified: [exact conditions and scope]
  Unknowns: [untested scenarios and dependencies]
  Residual risks: [impact, priority]
  Next actions: [fix, retest, regression, additional tests]
```

*"Test object charter" here is a short working template, not a mandatory format for every organization.*

### 14.2. Example Report Interpretation

> "On `BookingService rc-4` in staging, basic seat-hold API tests and invalid-state tests passed per `REQ-BOOK-01/02`. Concurrent-request tests against a real database revealed two requests holding seat A12 simultaneously, logged as defect `BUG-27`. Payment sandbox timeout tests were blocked, leaving no evidence on disconnect recovery. The team recommends fixing the data defect, retesting concurrency, adding payment regression tests, and evaluating release readiness only after high-priority risks are addressed."

This report identifies **object, version, environment, basis, results, gaps, and actions**; it does not turn "API passed" into a claim that the whole product passed.

## 15. Common Misconceptions

| Misleading claim | Why it is wrong/incomplete | Accurate understanding |
|---|---|---|
| "Function unit tests pass, so the feature passes." | Callers, data, integration, and UX can still fail. | State conclusions within function scope; add larger-boundary tests per risk. |
| "Component and service are always the same level." | A component may be an in-process module; a service has an independently deployed API, though boundaries depend on architecture. | Describe the specific object before choosing test levels. |
| "End-to-end tests replace unit tests." | E2E is slow, hard to isolate, and may miss boundary logic. | Combine fast small tests with purposeful integration/E2E tests. |
| "100% code coverage proves the feature is right." | Executed code is not necessarily verified properly. | Combine oracles, test data, and requirement/risk coverage. |
| "Service passes with mocks, so integration is safe." | Mocks may diverge from real contracts/behavior. | Add contract/integration tests with representative dependencies. |
| "System tests pass, so product validation is unnecessary." | Spec conformance does not guarantee user need fit. | Test realistic tasks and evaluate fitness for purpose. |
| "Product testing only checks the UI." | Product encompasses experience, workflows, business outputs, and support where applicable. | Evaluate end-to-end journeys and value within defined scope. |
| "Blocked means no defects." | Execution evidence is missing. | Report blind spots and associated risks. |
| "The more tests at every layer, the better." | Redundant tests carry cost without reducing key risks. | Choose observation points and test types by consequence, reliability, and information value. |

## 16. Practice Exercise: Choosing Appropriate Test Objects

### Scenario

A banking app displays the account balance after a money transfer. The development team has:

- 40 unit tests for the amount-formatting function, all passing.
- 12 integration tests for the transfer API: 11 passed and 1 blocked because the environment cannot simulate timeouts.
- No end-to-end run for when a transfer succeeds on the server but the network response is lost.
- Several pilot users say "I don't know whether the transfer completed or if I should tap again."

**Tasks:**

1. Identify at least **four reasonable test objects** and the questions to ask for each.
2. Propose one high-priority test case, specifying SUT, test basis, data, and oracle.
3. Distinguish **verification** findings from **validation** findings.
4. Write a two-sentence report summarizing what has evidence and what residual risks remain.

### Suggested Solution

| Object | Questions to test |
|---|---|
| Amount-formatting function | Does it round, insert thousand separators, and show units per rules? |
| Transaction-state management component | Does it distinguish `PENDING/SUCCESS/FAILED` and avoid showing premature success? |
| Transfer service | On timeout/retry, does it prevent duplicate transfers and expose queryable status? |
| Banking system | From transfer action to ledger, balances, and transaction history, is data consistent? |
| Banking product | Do users clearly understand status, know how to check history, and avoid risky retries? |

**High-priority test:** Execute a transfer where the client loses the response after the service processes the transaction, then resend per the defined retry mechanism. The SUT can be the transfer service with representative ledger dependencies. The test basis includes anti-duplicate-transfer rules, transaction states, and the retry/idempotency contract. Data comprises two test accounts, unique transaction ID, valid amount, and fault-injection conditions. The oracle must confirm **only one valid ledger entry is recorded**, balances/ledger are consistent, and users can query the outcome.

**Verification** focuses on conforming to transfer rules, state transitions, balances, API contracts, and timeout handling. **Validation** observes whether users understand and safely complete the task during network loss. Both evidence types complement each other; unit test results for money formatting cannot prove transaction and experience risks are resolved.

Example report:

> "Amount-formatting function tests all passed and most transfer API tests completed, yet the timeout scenario is blocked and the user flow for lost post-transfer responses lacks evidence. Service/system-level tests for anti-duplication and ledger consistency, plus validation of status-recovery UX, are needed before concluding release readiness."

## 17. Checklist for Identifying Test Objects

### Scope Identification

- [ ] Stated **name, version, and purpose** of the test object?
- [ ] Identified what lies **inside the SUT**, what are dependencies, or what is out of scope?
- [ ] Distinguished **test object** from **test level** and **test type**?
- [ ] Identified requirements/contracts/user tasks as the **test basis**?
- [ ] Defined concrete oracles to judge expected vs. actual?

### Design and Execution

- [ ] Selected cases by risk, covering boundaries, error states, and key interactions?
- [ ] Recorded data, environment, mocks/sandboxes, build, and configuration?
- [ ] Selected automated or manual testing based on observability and repeatability?
- [ ] Where risks sit at integration boundaries or user experience, added corresponding-scope tests?
- [ ] Collected traceable evidence: test ID, expected/actual, logs, defects, pass/fail/blocked/not run status?

### Conclusions and Feedback

- [ ] Conclusions apply only to the **tested object and conditions**, without overgeneralizing?
- [ ] Coverage clearly states its denominator and coverage type?
- [ ] Untested scenarios/dependencies presented as **evidence gaps**?
- [ ] Defects carry impact and fix priority, with confirmation/regression plans?
- [ ] Assigned owners and next actions to reduce critical risks?

## 18. Core Takeaways

**The test object answers "what are we testing?"** Functions verify logic; components verify responsibilities and state; services verify contracts, persistence, and dependencies; systems verify integrated journeys; products validate fitness for user need.

**The test basis answers "what tells us whether it is right?"** A single requirement may require evidence across multiple objects, yet wider-scope testing is not always better: checkpoints must match the failure modes and consequences to detect. Choose a scope narrow enough for fast defect detection, wide enough to prove key risks are controlled, and always state what remains unverified.

Before saying "testing is done," ask: **Which object and version were tested? What basis supports the evidence? Which critical boundaries and risks are still missing?**
