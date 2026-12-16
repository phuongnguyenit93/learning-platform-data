# Defining the Boundary of the System Under Test

## Learning Objectives

In a product comprising multiple services, databases, user interfaces, and external systems, the question "which system are we testing?" does not always have an obvious answer. A team might test a single API in isolation, test coordination among several services, or evaluate the entire business flow from UI to payment system. Each choice establishes a different **test boundary** and leads to different conclusions.

After this lesson, learners can:

- Explain the concepts of **test object**, **system under test (SUT)**, and **test boundary**.
- Identify components, data, behaviors, and interfaces within test scope; distinguish them from actors, environment, and external dependencies.
- Draw a simple context diagram showing data flows and communication points crossing the boundary.
- Adjust the boundary according to test objectives and test levels, avoiding the inference that a passing test case verified the entire product.
- Document inclusions, exclusions, assumptions, dependencies, and the basis of the test scope so others can review it.

## 1. What Questions Does a Test Boundary Answer?

Imagine a customer placing an order on a website. The order flow might pass through the web UI, cart service, pricing service, order service, data store, inventory service, payment gateway, and email service. If a team reports "we tested the order placement feature," we still do not know which part of that chain was tested.

They might have tested only the order-creation API with fake data. They might have tested the order service with a test database. Or they might have run the entire flow from the website to a sandbox payment gateway. All three activities can be valid tests, yet **the verified object and scope differ**.

A **test boundary** defines which part of a product or process is treated as the object to evaluate in a specific test activity, and which parts are treated as surrounding context or dependencies. The boundary helps answer:

- Which components or behaviors are being checked?
- Which components are considered part of the test object?
- Which actors, services, or systems lie outside the object yet interact with it?
- Which data and signals cross the interface points?
- How far do the conclusions of the check apply?

The boundary does not always align with a server, a repository, a development team, a network subnet, or a deployment unit. It is determined by **test objectives and the test basis**. The same service can be the object under test in one case, yet merely an external dependency in another.

## 2. Concepts to Distinguish

### 2.1. Test Object and SUT

A **test object** is a product, system, component, or artifact selected for testing. An object can be:

- A function, class, module, or library.
- A service, API, web application, or mobile application.
- A system composed of multiple cooperating components.
- A business process, configuration, migrated data, or document, depending on the evaluation goal.

**System under test (SUT)** is the system currently being tested. In an API test, the SUT may be the service providing the API. In an end-to-end test, the SUT may be a system spanning multiple services and UIs. The word "system" here describes the object from a testing perspective; it does not require a monolithic application or a single process.

In this lesson, "test object" is used in the broad sense. "SUT" is used when emphasizing the system or subsystem placed inside the test boundary.

### 2.2. Test Context and External Dependencies

**Test context** comprises surrounding factors that influence how the SUT is used or evaluated: users, integrated systems, devices, networks, runtime environments, configurations, data, and operational conditions.

A **dependency** is a component with which the SUT must interact to complete a behavior. For example, the order service may call the inventory service to reserve stock. A dependency may be developed by the same organization or operated by an external vendor. Ownership alone does not determine whether it sits inside the boundary.

In a given test case, a dependency can be:

- Included inside the SUT if the objective is to evaluate its integrated behavior.
- Kept outside the boundary and used as a real instance to observe interaction.
- Replaced with a simulated component (*test double*) to isolate the SUT.

What matters is documenting that choice clearly. If the payment gateway is mocked, the test case can evaluate how the order service handles simulated payment responses; it has not yet verified real connectivity with the payment provider.

### 2.3. Interfaces and Boundary Crossing Points

An **interface** is where the SUT receives inputs, provides outputs, or exchanges information with its context. Examples:

- HTTP APIs, message queues, or events.
- Function calls between two modules.
- Forms, touch interactions, and rendered content on a UI.
- Database tables, exchange files, data streams, or device connections.
- Operational signals such as response codes, logs, metrics, and transaction states.

These interfaces are often critical observation points. A well-defined boundary specifies **which inputs enter, which outputs exit, which states change, and which dependencies are called**.

### 2.4. Test Basis

The **test basis** is the information used to determine what needs to be checked and which criteria are used for evaluation. The basis can be requirements, user stories, acceptance criteria, API contracts, business rules, architecture, designs, regulations, or identified risks.

The basis answers "why is this part in scope?" and "what behavior is expected?" Boundaries should not rely solely on deployment diagrams or whatever the team finds easiest to run. Scope must link to the requirements and risks needing verification.

## 3. Illustrating Boundaries via an Ordering System

Suppose a simplified architecture looks like this:

```mermaid
flowchart LR
    U[Customer] --> W[Website]
    W --> C[Cart API]
    C --> P[Pricing Service]
    C --> O[Order Service]
    O --> I[Inventory Service]
    O --> D[(Order Database)]
    O --> G[Payment Gateway]
    O --> M[Email Provider]
```

The diagram only illustrates relationships to consider; in a real system, flows may traverse gateways, message brokers, or multiple intermediate layers.

### 3.1. When Testing Order Service in Isolation

The objective may be to verify that Order Service creates valid orders, computes order states, and handles dependency responses. The team may choose:

| Element | Treatment in this scope |
| --- | --- |
| Order Service and order-processing logic | Part of SUT |
| API receiving order-creation requests | Inbound interface of SUT |
| Order Database | Dependency; adapter/persistence layer may be included if goal is verifying data writes |
| Inventory Service | Dependency; may be mocked or use an integration environment |
| Payment Gateway | Dependency; may return simulated success, decline, or timeout |
| Website | External actor/caller out of scope |
| Email Provider | External dependency if not the focus of this test case |

With this boundary, the conclusion "Order Service handles payment timeout responses and keeps order state consistent" can be supported by tests. The conclusion "customers actually receive emails" cannot, if the email provider is out of scope and untested.

### 3.2. When Testing the Full Ordering Flow

If the objective is to evaluate the purchasing journey from browser to order confirmation, the SUT can include Website, Cart API, Pricing Service, Order Service, Inventory Service, and necessary persistence. Payment Gateway can connect via a sandbox. The real payment provider and banking infrastructure remain outside the test environment boundary.

Results now support conclusions about the ordering flow in the integrated environment used. They still do not prove that every bank, every production configuration, or every provider works.

### 3.3. The Same Component Can Change Roles

| Component | Testing Order Service | End-to-end ordering test |
| --- | --- | --- |
| Website | External caller | Can be part of SUT |
| Order Service | SUT | One component of a larger SUT |
| Payment Gateway | External dependency or simulated | Integrated dependency, typically sandbox |
| Order Database | Dependency or part of persistence scope | Can be within the evaluated system scope |
| Buyer | Actor supplying actions and data | Actor interacting with SUT |

No project has permanent "inside" or "outside" labels. Document the exact boundary of **the test run being described**.

## 4. Dimensions to Consider When Defining a Boundary

Do not just draw boxes around an architecture diagram. A useful boundary examines multiple dimensions tied to behavior and risk.

### 4.1. Components and Features

List the modules, services, APIs, processes, or workflows involved in the behavior to evaluate. Explicitly state which features are checked and which are outside the current objective.

For example, testing "order creation" may include verifying order data and initial created state, without necessarily including monthly revenue reports or marketing campaign dispatches.

### 4.2. Data and State

Identify input data, read data, created or modified data, and required initial state. For an ordering flow, data may include accounts, carts, prices, inventory, addresses, and payment methods.

Pay special attention to side effects: creating records, reserving stock, charging funds, publishing events, sending notifications, or updating state. A UI displaying "success" does not prove all side effects occurred properly.

### 4.3. Interfaces and Interaction Flows

Map entry and exit points: who calls the SUT, whom the SUT calls, which protocols are used, which data is exchanged, and which responses are expected. An API-level boundary may differ from a UI-level boundary.

### 4.4. Environment and Configuration

Record versions, environments, feature flags, access permissions, devices, browsers, networks, and supporting services involved. Configuration can alter behavior, making the test environment a key part of context.

For example, a payment sandbox may return simulated statuses; it does not perform real financial transactions. Note this so readers interpret collected evidence accurately.

### 4.5. Actors and Permissions

Identify users, roles, calling systems, and permissions held by each actor. For administrative features, the boundary must clarify which APIs require authentication, which roles are authorized, and which data is accessible.

### 4.6. Trust, Security, and Dependency Failures

A **trust boundary** is where data or control crosses into a zone with a different trust level. It may or may not coincide with the SUT boundary. For example, an API receives untrusted data from a browser; a service must also treat partner data as potentially malformed or tampered input.

Where relevant to the objective, examine authentication, authorization, input validation, encryption, timeouts, retries, error responses, and consistency when a dependency goes down. Never ignore a critical dependency merely because another vendor manages it.

## 5. An Applicable Seven-Step Process for Defining Boundaries

You can follow these seven steps. For a small change, the steps can be captured concisely in a test plan or test case; for a complex system, maintain a dedicated diagram and scope table.

### Step 1: State the Test Objective

Write one sentence describing the behavior or risk to evaluate. Avoid overly broad goals like "test the system" or "check quality."

Example: "Verify that an order only transitions to `CONFIRMED` after stock is successfully reserved and payment is accepted."

### Step 2: Locate the Test Basis

Read relevant requirements, acceptance criteria, API contracts, business rules, and architecture documents. Record versions or sources of the basis if they may change. When documents conflict, clarify with the requirement owner before turning assumptions into expected results.

### Step 3: Identify the Primary Object

Select the product, component, or process directly responsible for the behavior. State the name and version of the SUT where available. When testing a cross-component flow, list all components considered part of the SUT.

### Step 4: Draw the Context and Interfaces

Place the SUT at the center; add actors, integrated systems, data stores, and surrounding environment. Draw arrows for data or control crossing interfaces. Mark the points where tests can supply inputs and observe results.

### Step 5: Lock In Inclusions and Exclusions

Specify components, behaviors, data, and interfaces in scope. For each excluded dependency, state why and how it is handled: real instance, sandbox, stub, mock, fixed data, or untested in this pass.

### Step 6: Review Risks and Failure Paths

Ask: if an external component times out, returns bad data, or rejects a request, what must the SUT do? If data is partially written, does the system recover or preserve consistency? Does the boundary cover high-risk interaction points?

### Step 7: Confirm and Communicate

Cross-check the scope against requirements and stakeholders. Record assumptions, limits, and untestable conditions. Then reuse that same description in test plans, test cases, result reports, and defect discussions so everyone shares the same scope understanding.

## 6. Scope Table: Example for Order Confirmation

Suppose the objective is to verify that the system confirms an order properly when stock is sufficient and payment succeeds. The team selects integration testing across Order Service, Inventory Service, and Payment Adapter in a test environment.

| Item | Selected scope | Rationale / verification method |
| --- | --- | --- |
| Order Service | Included | Primary component to evaluate |
| Inventory Service | Included via test integration | Need to verify stock hold and inventory response |
| Payment Adapter | Included | Need to verify mapping payment response to order state |
| Payment Provider | Outside SUT, using sandbox | Real provider is not in this test environment |
| Order Database | Order-state persistence included | Need to verify state and transaction ID are stored accurately |
| Website | Out of scope | Test cases call the API directly; UI is tested in another pass |
| Email Provider | Out of scope | Sending email is not an objective of this case |
| Order data | Controllable test data included | Need valid orders and sufficient stock |

From this table, the conclusion can be: "In the test environment, with sufficient stock and the payment sandbox returning accepted, the integrated flow persisted the order in confirmed status." Never condense this into "the entire ordering feature is verified," because the website, email delivery, and real payment transactions were out of scope.

## 7. Boundaries Shift Across Test Levels

Test levels typically focus on different scopes. The same business requirement can be checked at multiple levels, with each level supplying a distinct type of evidence.

| Level | Typical object and boundary | What can be evaluated |
| --- | --- | --- |
| **Component testing** | Individual function, class, module, or service; dependencies usually isolated | Internal logic, data handling, boundary cases |
| **Component integration testing** | Two or more communicating components | Contracts, exchanged data, call ordering, error handling between components |
| **System testing** | The system viewed as a complete product in a defined environment | End-to-end behavior, functional and non-functional requirements within system scope |
| **System integration testing** | The system connected to external systems | Data exchange, protocols, configuration, failures, cross-system compatibility |
| **Acceptance testing** | Product or process from user/business perspective and acceptance criteria | Fitness for needs and agreed acceptance conditions |

Naming and divisions may vary across organizations, yet the rule holds: clearly describe which object is placed in scope at the level being executed. A component test using mocks can verify timeout-handling logic; it does not prove real network connectivity or real provider contracts work.

### Illustrating Shifting Boundaries

```mermaid
flowchart TB
    subgraph C[Component Testing]
      C1[Order Service]
      C2[Mock Inventory]
      C3[Mock Payment]
      C1 <--> C2
      C1 <--> C3
    end
    subgraph I[Integration Testing]
      I1[Order Service]
      I2[Inventory Service]
      I3[Test Payment Adapter]
      I1 <--> I2
      I1 <--> I3
    end
    subgraph S[System / End-to-End Testing]
      S1[Website]
      S2[Cart + Pricing]
      S3[Order + Inventory]
      S4[Payment Sandbox]
      S1 --> S2 --> S3 --> S4
    end
```

The diagram shows the scope expanding as the objective shifts from a single component's logic to multi-component coordination and then to system flows. Expanding scope generally increases fidelity to real behavior, yet also increases dependencies, setup effort, and fault-localization difficulty. Therefore, avoid forcing every dependency into every test case.

## 8. Using Test Doubles While Accurately Describing the Boundary

To isolate the SUT, teams can use test replacements in the test environment. Common types:

- **Stub:** returns predetermined data or responses so the SUT can proceed.
- **Mock:** allows setting interaction expectations, e.g., verifying a call is made with specific arguments.
- **Fake:** simplified working implementation, e.g., an in-memory store instead of a real database.
- **Spy:** records calls or interactions for post-execution inspection.

Teams sometimes use these names differently; describe the specific role of the replacement component in the test case.

For example, when Payment Gateway is replaced with a stub returning `APPROVED`, the test case can verify that Order Service transitions the order to the appropriate state. However, it does not test certificates, credentials, actual request formatting, network latency, or how the real provider processes transactions.

Test doubles are valuable for testing isolated logic, reproducing rare scenarios, and reducing environment coupling. Yet relying solely on test doubles can miss contract or configuration defects during integration. Add contract or integration tests against real/sandbox systems where those risks matter.

When writing test cases, specify which dependencies are replaced, which responses are configured, and which interactions are verified. Never write "tested payment gateway" if only an internal stub was called.

## 9. Practical Example: Defining the Boundary for a Password Reset API

Suppose the business requirement is: users with valid accounts can request a password reset; the system sends a single-use, time-limited link. Invalid or expired links must be rejected.

Before writing test cases, define the scope. If the goal is checking token validation logic of Password Reset Service, a reasonable choice is:

| Component / actor | Role in the test case |
| --- | --- |
| Password Reset Service | SUT; validates token, expiration, and updates password |
| Reset-request API and new-password confirmation API | Inbound interfaces of SUT |
| Token store | Dependency; may use test store or include token read/write in integration scope |
| Email Provider | External dependency; email sending may be simulated |
| User | Actor providing email, token, and new password |
| External identity service (if any) | External dependency; state explicitly whether it participates |
| System clock | Condition affecting expiration checks; must be controlled or recorded |

Cases can focus on:

1. A valid, unexpired, unused token is accepted.
2. An expired token is rejected.
3. A previously used token cannot be used a second time.
4. A non-existent or tampered token is rejected.
5. After a successful password change, the new password works and the old password is no longer valid per requirements.

If Email Provider is simulated, the test case does not yet prove real emails reach user inboxes. If the token store is replaced with a fake, results do not prove production storage configuration either. If the goal is end-to-end testing, expand the boundary and verify those integrations in an appropriate environment.

## 10. Test Boundary Description Template

Use the following template in a test plan or at the top of a test suite. Not every field needs lengthy prose; match detail to risk and complexity.

```text
Test activity name:
Objective / risk to verify:
Test basis (requirements, contracts, acceptance criteria):
SUT / test object:
Tested version or configuration:

In scope:
- Components and behaviors:
- Interfaces and data flows:
- Data / states to verify:

Out of scope:
- Components or behaviors:
- Reason for exclusion:

Dependencies and handling:
- Dependencies using real / sandbox / stub / mock / fake:
- Signals or interactions observed:

Environment and assumptions:
Limits of conclusions:
Scope confirmer:
```

A good boundary description must be specific enough for two different people to prepare the same environment and share the same understanding of what will be tested. If "In scope" only names a large product without stating behaviors, interfaces, and dependencies, the scope remains vague.

## 11. Common Mistakes When Choosing Boundaries

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Treating the whole system as SUT without listing components | Unclear what was actually checked | List specific components, features, and interfaces |
| Choosing scope by repository or one team's ownership | Misses critical dependencies owned by other teams | Choose by objective, behavior, and interaction flow |
| Using mocks while reporting real integration was tested | Conclusions overreach the evidence | Explicitly note test doubles and add contract/integration tests when needed |
| Checking only UI success indicators | May miss bad data or missing side effects | Observe relevant state and data via trustworthy signals |
| Omitting environment and configuration | Hard to reproduce; runs cannot be compared | Record version, configuration, and environment conditions |
| Omitting actors and permissions | Misses wrong behavior across roles or access rights | List roles, authentication states, and permissions to check |
| Merging all levels into one conclusion | Unclear whether evidence comes from component, integration, or system tests | State level and boundary for each test group |
| Failing to state what is out of scope | Readers infer everything was verified | State exclusions and conclusion limits |

## 12. Pre-Testing Checklist

Before preparing data or running test cases, check:

1. **Objective:** Can the behavior or risk to verify be stated in one clear sentence?
2. **Basis:** Are requirements, contracts, acceptance criteria, or rules backing expectations?
3. **SUT:** Are component/system names and relevant versions or configurations specified?
4. **Inclusions:** Are features, data, states, and interfaces in scope listed?
5. **Exclusions:** Are out-of-scope dependencies and behaviors identified with rationale?
6. **Integration:** Is it documented which dependencies use real instances, sandboxes, or test doubles?
7. **Environment:** Are conditions sufficient to reproduce and interpret results?
8. **Risks:** Which faults at communication points, permissions, data, or dependencies must be checked?
9. **Limits:** Can the report state accurately what was verified and what was not?

If any answer is vague, clarify before drawing conclusions. In exploratory testing, scope may adapt as new information emerges; update notes so readers know how the boundary shifted.

## 13. Self-Check

### Scenario A

A team tests Order Service by calling its API directly. Inventory Service and Payment Gateway are replaced by stubs returning predetermined responses. All cases PASS. The team reports: "Verified production payment integration."

**Question:** Does this conclusion fit the chosen boundary?

### Scenario B

A team tests the full ordering website in staging. Payment Gateway uses a sandbox, and emails are written to a test mailbox. The team verifies that users can create orders and receive test emails.

**Question:** Can they conclude that real-money transactions and delivery to real inboxes both work?

### Scenario C

A service belongs to the same development team as the SUT, yet is deployed separately. The team is evaluating the SUT's logic and mocks that other service.

**Question:** Does the mocked service automatically belong to the SUT because the same team owns it?

### Scenario D

An order-creation API test checks only HTTP 201. Requirements also state the order must be saved, stock must be reserved, and the transaction ID must be linked.

**Question:** Are the current boundary and observation points sufficient to evaluate the requirement?

<details>
<summary>Suggested Answers</summary>

- **A — No.** Stubs provide simulated responses only. The test cases support conclusions about how Order Service handles those responses, not real integration with production payment systems.
- **B — No.** Sandbox and test mailbox prove behavior in the chosen staging environment. Neither real-money transactions nor real email delivery were verified.
- **C — No.** Organizational ownership does not determine boundaries. In this case, that service is treated as an external dependency and replaced with a mock.
- **D — Not yet.** HTTP 201 verifies only one response signal. You must observe order state, stock reservation, and transaction ID linkage or equivalent evidence per requirements.

</details>

## Key Takeaways

The test boundary specifies **which part of the product is being evaluated, in what context, and through which interfaces**. Start from the test objective and test basis, identify the SUT, map actors and dependencies, and clearly document inclusions, exclusions, and assumptions. When boundaries are cleanly described, the team selects the right data, environments, and observation methods; reports accurately reflect what has been verified and what remains out of scope.
