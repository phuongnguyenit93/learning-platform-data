# Selecting Core Flows from the User or External Actor Perspective

**Chapter:** System and E2E  
**Module scope:** `VALIDATION_TESTING_STRATEGY`

System testing and end-to-end (E2E) testing evaluate software in a context close to how it is actually used. Instead of calling a single function or testing an isolated component, the team follows a meaningful flow from the moment a user or external actor initiates an action until the system produces the required outcome.

However, not every operation requires an E2E scenario. Trying to automate every path makes the test suite slow, hard to maintain, and fragile against minor UI or environment changes. Conversely, choosing only easy-to-run flows can miss primary value-creating journeys, critical integration points, or scenarios with severe consequences.

This lesson presents how to identify actors, map journeys, assess criticality, and select core flows to test at the system or E2E level. The goal is to build a small suite of scenarios that provide clear evidentiary value for users, the business, and dependent systems.

After this lesson, learners can:

- Distinguish system testing and end-to-end testing by the scope to verify.
- Identify users, external systems, and actors that initiate flows.
- Describe journeys from the actor's goal to observable outcomes.
- Select core flows based on business value, usage, risk, and dependencies.
- Define primary flows, alternative flows, error scenarios, and boundaries to cover.
- Design stable E2E scenarios with clear data and outcome criteria.
- Maintain the test flow inventory as the product or user behavior changes.

## 1. System testing and E2E look at overall behavior

### 1.1. System testing

System testing evaluates a complete system or an integrated system configuration against functional and non-functional requirements. The scope may include multiple services, interfaces, databases, configurations, and infrastructure components belonging to the product.

System testing can verify:

- Functions work properly when components are integrated.
- The system meets selected performance, security, usability, and reliability requirements.
- Business flows and states are handled properly in the expected deployment configuration.
- The system handles dependent service or environment failures appropriately.

System testing is typically executed by the testing team in a controlled environment. Scenarios may start from an API, UI, command line, message, or another entry point, depending on the verification goal.

### 1.2. End-to-end testing

E2E testing verifies a continuous journey from a starting point meaningful to an actor through to the final outcome, crossing relevant components and boundaries. Journeys typically reflect a real-world task such as placing an order, registering an account, transferring funds, submitting an application, or syncing a transaction from a partner system.

An E2E scenario typically answers:

- Who or which system initiates the action?
- What goal is the actor trying to complete?
- Through which interface or protocol does the system receive input?
- Which components or services participate?
- What final outcome proves the goal is complete?
- Are there side effects to verify, such as records, notifications, or state in other systems?

For example, a purchasing journey may start when a customer searches for a product, adds it to the cart, enters an address, applies a discount code, pays, and receives order confirmation. The scenario is valuable when it verifies both the outcome visible to the user and that the business state is saved properly.

### 1.3. Relationship between the two test types

The two concepts overlap, and terminology can vary across organizations. System testing emphasizes evaluating the integrated product against system requirements. E2E emphasizes an end-to-end journey from an entry point to an outcome. An E2E scenario is often part of the system test suite, while system testing can also include checks that do not simulate a full user journey—such as load measurement, recovery checks, or configuration verification.

The key is to clearly describe the scope and objective of each scenario. Do not rely on the label "system" or "E2E" to guess what a test covers.

## 2. Starting from actors and goals

An actor is a user, role, or external system that interacts with the system under test to achieve a goal. An actor may be a human, partner service, device, scheduler, or another system sending requests.

### 2.1. Common types of actors

- **End users:** customers, employees, administrators, or operators.
- **Business roles:** approvers, support staff, accountants, or transaction controllers.
- **External systems:** payment gateways, identity providers, shipping systems, email providers, or data platforms.
- **Automated actors:** schedulers, webhooks, background processes, or event-emitting devices.
- **Data-consuming systems:** other applications calling APIs or reading events emitted by the product.

A system may have multiple actors with different permissions and goals. A customer wants to complete payment; a support agent wants to look up status; a payment gateway wants to send transaction results; a background job wants to reconcile unresolved transactions. Each actor can drive its own critical flow.

### 2.2. Describing goals instead of listing screens

A journey should be described by the goal the actor needs to achieve, not merely by screens or buttons. For example:

| UI-based description | Actor-goal-based description |
|---|---|
| Open product page, click buy button, open cart | Customer selects a product and creates a valid order |
| Open admin page, enter order ID, click update | Staff confirms order delivery after valid proof |
| Send POST to callback endpoint | Payment gateway notifies transaction result so store updates state |
| Run a job at midnight | Scheduler initiates reconciliation of transactions without final results |

Goal-based descriptions stay more stable when UI layouts change and help the team understand the business outcome that needs to be proven. UI steps remain necessary when designing browser-based E2E automation, but should not be the sole definition of the journey.

### 2.3. Defining system boundaries

Before selecting flows, determine which components belong to the system under test and which are considered external. An actor may interact via web UI, API, queue, or webhook. A payment service may lie outside the team's control, yet its responses remain a critical part of the journey.

Clear boundaries help decide:

- Which components must run live in the test environment.
- Which components can be simulated in certain scenarios.
- Which contracts need separate verification.
- Which states must be observed to prove outcomes.
- Which system holds responsibility for error handling.

Do not call a scenario E2E if most of the critical journey is replaced by mocks without stating the limitations. A scenario using a sandbox or simulated service can still be useful, provided you document the exact boundary tested and what has not been verified against the real system.

## 3. Mapping journeys and business flows

After identifying actors and boundaries, describe the meaningful journeys. You can use use cases, user journeys, activity diagrams, sequence diagrams, or event tables.

### 3.1. Structure of a journey

A useful journey description typically includes:

1. **Actor:** who or which system initiates the flow.
2. **Goal:** the outcome the actor wants to achieve.
3. **Preconditions:** required state, permissions, data, and configuration.
4. **Trigger:** action or event that starts the flow.
5. **Main flow:** steps or interactions leading to the normal outcome.
6. **Alternative flows:** other valid choices that can lead to the same goal.
7. **Exception flows:** what happens when data is wrong, dependencies fail, or permissions are insufficient.
8. **Postconditions:** observable state, data, notifications, or events.
9. **Risks and dependencies:** what could cause the flow to fail or produce significant consequences.

Not every scenario needs lengthy documentation. For simple flows, a short table may suffice. For journeys with multiple roles or branches, diagrams help expose overlooked conditions and dependencies.

### 3.2. Example ordering journey

**Actor:** Logged-in customer.

**Goal:** Order an in-stock product and receive order confirmation.

**Preconditions:** active account; product available for sale; test payment environment ready.

**Main flow:**

1. Customer searches for and selects a product.
2. Adds product to cart with a valid quantity.
3. Enters shipping address and selects shipping method.
4. Applies discount code if eligible.
5. Confirms total amount and submits order request.
6. Completes payment via test gateway.
7. Receives order confirmation and views order status.

**Alternative flows:** customer does not use a discount code; selects a different shipping method; pays using another supported method.

**Exception flows:** discount code expired; inventory changes before confirmation; payment gateway declines or times out; customer resubmits request.

**Expected outcome:** order is created with accurate details and total; only one valid payment transaction is recorded; order status reflects transaction result; customer receives appropriate notification.

### 3.3. Example journey initiated by an external system

**Actor:** payment gateway sending a webhook to the store.

**Goal:** notify payment result so the store updates the transaction and order.

**Preconditions:** transaction already created; callback endpoint configured; signature verification key ready.

**Main flow:**

1. Payment gateway sends callback with transaction ID and status.
2. Store verifies signature and transaction identifier.
3. System checks whether callback matches current state.
4. Store updates transaction and order status per rules.
5. Endpoint returns acknowledgment response.

**Exception flows:** invalid signature; duplicate callback; out-of-order callback; nonexistent transaction; database temporarily unavailable.

**Expected outcome:** valid callbacks are processed safely; forged callbacks are rejected; duplicate callbacks do not create duplicate transactions or revert state to an older status; transient failures can be retried or reconciled per contract.

This journey involves no human interaction yet remains an important E2E flow because it originates from an external actor and directly affects business state.

## 4. Identifying which flows are core

It is impossible to automate every journey at the E2E level with equal depth. Select flows with the highest evidentiary value based on product goals and risks.

### 4.1. Business value

Prioritize flows that directly create or protect the core value of the product. For example:

- For an online store: searching products, placing orders, paying, canceling, and refunding.
- For a banking system: logging in, viewing balances, transferring funds, and looking up transactions.
- For a recruiting platform: creating profiles, posting jobs, applying, and processing applications.
- For an internal management system: creating requests, approving, executing, and recording results.

An infrequently used flow can still be core if it carries high legal, financial, or operational impact.

### 4.2. Usage frequency and reach

Frequently used flows have more opportunities to impact users. However, frequency is not the only criterion. A rarely executed admin flow with broad data-modification privileges may warrant high priority.

Use product analytics, operational logs, support reports, and discussions with product owners to understand usage. If data is unavailable, note assumptions explicitly and verify once metrics arrive.

### 4.3. Consequences of flow failure

Assess consequences across:

- Users unable to complete tasks.
- Data lost, corrupted, or inconsistent.
- Money, access rights, or sensitive information mishandled.
- Contractual, legal, or regulatory obligations violated.
- Operations disrupted or requiring manual intervention.
- Dependent systems receiving bad data and propagating errors.

Flows with severe consequences need testing even at low frequency.

### 4.4. Complexity and number of integration boundaries

Flows crossing multiple services, protocols, roles, or data stores have more potential points of failure. Boundaries such as payment gateways, identity services, shipping systems, and webhooks often require dedicated attention.

A large component count does not automatically make a flow more critical. Identify which boundaries carry risk and what outcomes need to be proven.

### 4.5. Representativeness

One flow can represent multiple shared capabilities. For instance, a login journey can verify authentication, session management, navigation, and basic authorization. Still, do not assume one representative journey covers all roles, authentication methods, or devices.

Choose flows that provide evidence for multiple important requirements while keeping clear objectives. Avoid packing too many goals into one scenario, which makes failures hard to diagnose.

## 5. Using a matrix to rank E2E candidates

Teams can evaluate journeys on a qualitative or semi-quantitative scale. A simple method is scoring each criterion from 1 to 5:

| Criterion | Question | What a high score indicates |
|---|---|---|
| Business value | Does the flow directly support product goals? | Flow creates or protects primary value |
| Usage level | Do users or systems execute it frequently? | High frequency or wide usage reach |
| Failure consequence | What happens if the flow fails or gives wrong results? | Severe loss, risk, or impact |
| Integration risk | Does the flow have many dependencies or error-prone boundaries? | Multiple critical integration points |
| Late detectability | Are defects easily missed if tested only at lower layers? | Requires end-to-end behavior verification |

Example preliminary ranking:

| Journey | Value | Usage | Consequence | Integration | Hard to catch at lower layers | Assessment |
|---|---:|---:|---:|---:|---:|---|
| Customer places and pays for order | 5 | 5 | 5 | 5 | 4 | Very high priority |
| Customer updates profile avatar | 2 | 3 | 1 | 2 | 1 | Lower priority |
| Payment gateway sends callback | 5 | 4 | 5 | 5 | 5 | Very high priority |
| Staff views summary report | 3 | 3 | 3 | 3 | 2 | Consider based on data risk |
| Admin changes user permissions | 4 | 2 | 5 | 3 | 4 | High priority despite low frequency |

Scores in the table only illustrate how to structure discussions. If the team sums or weights scores, publish the formula and assumptions. Do not use a total score to trade off mandatory requirements or critical risks. Record the rationale and decision owner.

### 5.1. Defining the minimum flow set

After ranking, select a set of flows covering primary objectives:

- Cover core value-creating tasks.
- Cover actors and roles with distinct permissions.
- Cover critical integration boundaries.
- Cover at least success outcomes and selected high-consequence failure scenarios.
- Cover key non-functional requirements at the system level with appropriate checks.

You do not need an E2E test for every data combination. Many combinations fit unit tests, API tests, or integration tests better. E2E should verify representative journeys and overall outcomes.

## 6. Selecting main, alternative, and exception flows

A core journey consists of more than its happy path. The team must decide which branches must be verified end-to-end and which should be tested at other layers.

### 6.1. Main flow (happy path)

The main flow is the standard path when conditions and dependencies are met. It is usually the first E2E scenario because it verifies task completion from start to finish.

Example successful order:

- Customer logs in.
- Selects an in-stock product.
- Confirms shipping address and delivery method.
- Completes payment successfully.
- Receives order ID and confirmed status.

The scenario must verify the final outcome and critical side effects—such as the order being created only once and the transaction linking to the right order.

### 6.2. Alternative flow

An alternative flow is another valid way to achieve the same goal. Examples include using an e-wallet instead of a card, choosing store pickup instead of delivery, or using a saved address instead of entering a new one.

Include an alternative flow in E2E only when it represents important behavior or distinct risk. If two methods differ only in how an API is called while sharing the same business logic, test the details in contract or integration tests and keep one representative flow in E2E.

### 6.3. Exception flow

An exception flow occurs when preconditions are not met or a dependency fails. Examples:

- User lacks sufficient permissions.
- Inventory changes before order confirmation.
- Payment is declined.
- External service times out.
- Callback is sent repeatedly or out of order.
- Login session expires mid-journey.

Select exceptions with significant impact or cross-cutting state implications. Minor data variations, numerous edge cases, or internal function errors usually belong at lower test layers.

### 6.4. Cancellation, retry, and recovery

Real-world journeys can be interrupted. Determine whether the actor can cancel, go back, retry, or resume from a prior state. Verify that repeated actions do not create duplicate data and recovery does not corrupt state.

For example, after a buyer clicks pay and the browser receives no response, the user may refresh the page or resubmit the request. The system must display the appropriate status and avoid creating a new transaction if the previous action was already processed.

## 7. Designing an E2E scenario with clear criteria

An E2E scenario needs enough detail for others to understand the objective, rerun it, and evaluate outcomes.

### 7.1. Recommended fields

- **ID and name:** unique identifier and description of the objective.
- **Actor:** initiating role or system.
- **Business goal:** what the actor needs to accomplish.
- **System scope:** participating components and services.
- **Preconditions:** account state, configuration, data, and environment.
- **Main steps:** actions or events in sequence.
- **Expected results:** final state and observable information.
- **Evidence:** transaction ID, logs, reports, events, or appropriate screenshots.
- **Cleanup:** how data and state are restored so subsequent runs remain independent.
- **Risks and limitations:** which dependencies are simulated and which situations remain uncovered.

### 7.2. Example: customer completes an order

| Field | Description |
|---|---|
| ID | `E2E-ORDER-001` |
| Actor | Logged-in customer |
| Goal | Order a product and pay successfully |
| Preconditions | Product in stock; active test account; payment sandbox ready |
| Step 1 | Open product page and add one unit to cart |
| Step 2 | Select valid shipping address and delivery method |
| Step 3 | Confirm total amount and submit order request |
| Step 4 | Complete payment using test payment method |
| Step 5 | Open order page and verify confirmation |
| Expected results | One order created; total amount accurate; successful transaction links to right order; order status accurate; confirmation displayed or sent as required |
| Evidence | Order ID, sandbox transaction ID, final status, and run report link |

This scenario verifies the customer's journey. Detailed calculations for tax, fees, and discounts should still be thoroughly checked with unit tests; E2E verifies that the result is displayed and saved properly across the integrated flow.

### 7.3. Example: system receives payment callback

| Field | Description |
|---|---|
| ID | `E2E-PAYMENT-002` |
| Actor | Sandbox payment gateway |
| Goal | Notify successful transaction so the store updates the order |
| Preconditions | Pending transaction exists; callback endpoint and verification key configured |
| Step 1 | Sandbox sends valid callback for the transaction |
| Step 2 | Store verifies signature and transaction identifier |
| Step 3 | Store updates transaction and order |
| Step 4 | Resend the same callback to verify safe duplicate handling |
| Expected results | Transaction and order have appropriate status; duplicate callback creates no second transaction or duplicate notification; endpoint returns response per contract |
| Evidence | Sanitized payload, transaction ID, correlation logs, and re-read state |

If the sandbox does not support sending controlled duplicate callbacks, use a contract testing tool or controlled event emitter for that branch. Clearly document what runs through the sandbox versus what uses simulation.

## 8. Defining observable outcomes

An E2E scenario cannot be deemed passed solely because no errors appeared in the browser. Many discrepancies only show up in persisted state, dependent systems, or side effects.

Depending on the flow, outcomes may include:

- Messages or statuses visible to the user.
- Business identifiers such as order ID, application ID, or transaction ID.
- Final system state and related records.
- Events or messages emitted the exact expected number of times.
- Responses from external systems and reconciliation state.
- Logs or metrics carrying a correlation ID for traceability.
- Completion time or success rate when specified as quality requirements.

Choose an appropriate test oracle: the source or rule used to determine correctness. For example, UI content can be cross-checked against an order-read API; transaction status can be checked against business records and sandbox responses. Do not rely on the same potentially faulty component to both produce the outcome and serve as the sole verification source.

### 8.1. Avoiding shallow verification

For example, checking only for a "Payment successful" message can miss cases where:

- No transaction was saved.
- The transaction was attached to the wrong order.
- A transaction was recorded twice.
- The order remained in awaiting-payment status.
- Notifications were sent repeatedly.

For financially impactful flows, check key states and data links, not just UI text.

### 8.2. Avoiding reliance on unstable UI details

When automating via browser, locate elements by role, label, or stable attributes provided by the product. Avoid relying on pixel positions, overly deep DOM structures, or arbitrary fixed wait times. If the goal is verifying API or business state, use APIs or suitable observation interfaces instead of driving every step through the UI.

Using APIs to check postconditions does not diminish a UI-based E2E journey, provided the entry point and interaction scope still reflect the verification objective. Document how actions are triggered and how outcomes are observed.

## 9. Choosing real boundaries vs. simulated dependencies

An E2E flow often crosses multiple systems, but it does not have to depend on every production-like service in every run. Balance representativeness against stability.

### 9.1. When to use real components

Prefer real components in the test environment when the verification goal depends on their actual behavior, such as:

- Application integration with databases and migrations.
- Authentication, authorization, and session management.
- Routing rules, gateways, or signature verification mechanisms.
- Data write flows and communication between owned services.
- Message broker behavior when message ordering or acknowledgment is required.

### 9.2. When sandbox or simulation is appropriate

Sandboxes or simulation may be appropriate when:

- External services carry high cost or strict rate limits.
- Real transactions cannot be created in automated tests.
- Rare failures such as timeouts, rejections, or malformed responses must be reproduced.
- Stable, repeatable results are needed.
- External services lack a sufficiently reliable test environment.

Simulations must adhere closely to the agreed contract and be verified separately. A homegrown mock may not accurately reflect provider behavior. Maintain a set of contract or sandbox tests to verify compatibility alongside fault-simulation scenarios.

### 9.3. Documenting scope limitations

In reports, state clearly:

- Which components ran live.
- Which components used a sandbox, stub, or fake.
- Which contracts have been verified.
- Which provider behaviors were not tested.
- Residual risks and supplemental verification activities if needed.

This prevents readers from mistaking a passing sandbox scenario for complete proof across all production scenarios.

## 10. Data, accounts, and environments for E2E flows

E2E flows often touch multiple components and create long-lived state. Shared data or unstable environments make results hard to reproduce.

### 10.1. Isolated data per run

Generate data with unique identifiers per run or per worker:

- Role-based test accounts.
- Products and inventory prepared under control.
- Promotional codes with clear validity windows.
- Orders and transactions using unique correlation IDs.
- Test addresses, shipping methods, and payment methods.

Avoid having concurrent scenarios modify the same account, discount code, or product without isolation mechanisms. Clean up data after execution or use lifecycle-managed data.

### 10.2. Managing accounts and secrets

Test accounts should have the minimum privileges required to execute the flow. Access secrets must reside in the environment's secret management system—never hardcoded in source code, logs, or reports. For administrative flows, use dedicated accounts and verify actual permissions.

### 10.3. Controlling time and background jobs

A journey may rely on email, webhooks, queues, or scheduled jobs. Rather than waiting a long fixed interval, wait for an observable condition with a clear maximum deadline. If the system processes asynchronously, define intermediate states and termination criteria.

For scheduled jobs, provide a trigger mechanism in the test environment or clock control if the architecture supports it. Verify actual scheduler behavior within an appropriate scope, but avoid tying the test suite uncontrollably to real-world wall-clock timing.

### 10.4. Cleanup and restoration

After execution, delete or disable test data per policy, release resources, and restore shared configuration. If complete cleanup is impossible, use identifier prefixes and a clear garbage-collection process. Never let a failed run corrupt data for subsequent runs.

## 11. Organizing the system and E2E test suite

A good test suite is more than a list of selected scenarios. It needs structure so the team knows which flows run when, which block release, and how to handle unavailable dependencies.

### 11.1. Grouping by objective

Tests can be organized into groups:

- **Smoke tests:** quick checks confirming the build and environment are ready for deeper testing.
- **Core flows:** primary journeys creating value for users or external systems.
- **Authorization flows:** key role-based actions, including denied cases.
- **Integration flows:** exchanges with external systems or critical services.
- **Recovery flows:** retries, cancellations, timeouts, duplicate callbacks, and resumption after errors.
- **Non-functional tests:** performance, security, usability, compatibility, and reliability at the system level.

Not every group needs browser UI E2E implementation. Some system-level checks fit APIs, load tools, security tools, or operational checks better.

### 11.2. Tiering by execution schedule

Example arrangement:

| Timing | Test group | Objective |
|---|---|---|
| Post environment deployment | Smoke tests | Confirm system and key dependencies are ready |
| Every release candidate build | Short core flows | Quickly catch defects breaking critical journeys |
| Scheduled or pre-release | Extended E2E and system tests | Cover roles, alternative branches, and high risks |
| Dedicated schedule | Performance, security, recovery, and compatibility | Evaluate quality attributes requiring special conditions |

Release-blocking flows must be defined upfront. If an external service is unavailable, distinguish environment-blocked tests from product defects; never automatically mark blocked tests as passed.

### 11.3. Keeping each scenario focused on one primary objective

A scenario can verify multiple related outcomes, yet it should have one primary objective. If a single scenario registers an account, places an order, processes a refund, and changes permissions, failures become hard to pinpoint. Split into independent journeys and reuse setup steps where appropriate.

### 11.4. Avoiding duplicating the same checks across layers

Some behaviors need verification at multiple layers because each layer provides different evidence. However, do not repeat hundreds of data combinations in E2E when unit or API tests already cover them well. Reserve E2E for meaningful journeys and integrations, using lower layers for detailed checks.

## 12. Evaluating stability and maintainability

E2E tests typically have more dependencies than lower test layers. Suites become unreliable when tied to shared data, hardcoded waits, volatile environment states, or frequently changing UI details.

### 12.1. Avoiding fixed wait times

Instead of always waiting 10 seconds after clicking a button, wait for a specific state such as the order ID appearing, the API returning a final status, or the event being recorded. Set a maximum timeout and provide diagnostic details upon expiration.

### 12.2. Handling asynchrony

With webhooks, email, or queues, results may arrive after the initiating action. Scenarios must define completion conditions and how state is queried. Do not check immediately and declare failure when the system is designed for asynchronous processing.

### 12.3. Tracking unstable tests

A flaky test passes and fails inconsistently despite unchanged code and inputs. Common causes include race conditions, shared data, network dependencies, clocks, execution order, or brittle UI locators.

Record run counts, environments, logs, screenshots, and correlation IDs. Classify root causes, assign owners, and track resolution deadlines. Do not blindly rerun until green and ignore the initial failure.

### 12.4. Maintaining tests when UI changes

If the objective is verifying a user task, prefer locators based on meaningful roles and labels. When the UI changes while business behavior stays constant, update only the necessary interaction layer. If the journey or business outcome changes, revisit the scenario's objective and criteria.

## 13. Maintaining the flow map as the product evolves

The core flow list is not static forever. The product may add actors, change workflows, integrate new providers, or shift tasks to another channel.

Review the flow map when:

- New features or changes to primary journeys occur.
- New roles or permissions are introduced.
- External systems are added, removed, or replaced.
- Usage data shows a new flow has become critical.
- Production incidents reveal an untested flow or missed branch.
- Quality commitments, regulations, or risks change.

For each flow, maintain an owner, priority level, environment, automation status, and last review date. When retiring a scenario, document the reason and identify what other evidence protects that behavior.

## 14. Common mistakes

### 14.1. Selecting scenarios by screen instead of goal

A list of UI interactions can overlook why users perform them and what business outcome must be reached. Start from actors and goals before deciding how to interact.

### 14.2. Testing only end users

Webhooks, schedulers, partner services, and API-consuming applications are also actors. If they create or modify critical state, include their flows in the test map.

### 14.3. Testing only the happy path

Happy paths verify task completion, but miss rejections, timeouts, retries, cancellations, or recovery. Select high-consequence exceptions and test them at the appropriate layer.

### 14.4. Using one E2E scenario to prove everything

A successful purchase journey does not prove every calculation, permission, and data combination is correct. Combine unit, API, integration, contract, system, and E2E tests according to objectives.

### 14.5. Simulating too much while claiming full coverage

If the payment gateway, database, and identity system are all mocked, the scenario does not prove those boundaries work in reality. Document what is simulated and supplement with contract or sandbox tests as appropriate.

### 14.6. Selecting flows merely because they are easy to automate

Simple, stable flows can serve smoke tests, yet they should not consume all resources while larger risks lie elsewhere. Rank by value and consequence, not ease of scripting.

### 14.7. Checking only success notifications

UI notifications alone are insufficient to prove data and side effects are accurate. Verify final states, identifier links, and key events.

### 14.8. Letting test data depend on other tests

Earlier scenarios may alter inventory, discount codes, or accounts, causing later scenarios to fail. Create dedicated data, isolate state, and enforce clear cleanup.

## 15. Checklist for selecting core flows

Before adding a journey to the system or E2E test suite, verify:

- [ ] Actor and business goal are clearly defined.
- [ ] System boundary and participating components are described.
- [ ] Preconditions, main flow, and observable final outcome exist.
- [ ] Alternative flows and high-consequence exceptions are considered.
- [ ] Business value, usage level, and failure consequences are evaluated.
- [ ] Critical integration boundaries are identified.
- [ ] Selected test layer matches the question requiring proof.
- [ ] Real components, sandboxes, and simulations are clearly distinguished.
- [ ] Data, accounts, time, and environments are reproducible.
- [ ] Outcomes are verified via appropriate evidence sources, not solely UI messages.
- [ ] Scenario has a clear primary goal, deadline, and diagnostic information.
- [ ] Ownership and review triggers when the product changes are defined.

## 16. Conclusion

Selecting core flows for system and E2E testing must start from actors and the goals they want to achieve—including human users, business roles, and external systems. Teams should define system boundaries, describe main journeys along with meaningful branches, and rank candidates by business value, usage, failure consequences, and integration risk.

A valuable E2E suite does not need every data combination. It needs to prove critical journeys from entry point to final outcome using appropriate data, environments, and oracles. Combining representative E2E flows with unit, integration, contract, and specialized system tests yields stronger evidence while keeping the test suite stable and maintainable.
