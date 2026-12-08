# Identifying Evidence Still Needed from Real Integration or End-to-End Flows

In the validation testing strategy (**VALIDATION_TESTING_STRATEGY**), unit tests and contract tests provide fast evidence of local logic and communication agreements. However, they do not always prove that components actually work together in a deployed environment. When a change spans multiple services, databases, queues, configurations, or user interfaces, teams must identify what evidence is missing and decide whether real integration testing or end-to-end (E2E) testing is needed.

The goal is not to run E2E for every scenario. Teams must pinpoint which questions remain unanswered by existing evidence, which risks can occur at real boundaries, and which test layer provides the most reliable evidence. This lesson guides how to spot evidence gaps, assess the limits of simulated tests, choose integration or E2E tests by risk, and document the rationale behind decisions.

## 1. Understanding the Evidence Each Test Layer Provides

A test result supports conclusions only within the conditions and environment tested. When reviewing a business flow, know what each layer has proven and what remains an assumption.

### 1.1. Unit Tests Prove Local Logic

Unit tests typically verify a function, class, or logic unit with controlled dependencies. They are suitable for checking:

- Business rules, calculations, and state transitions.
- Boundary values, invalid data, and error cases.
- Conditional branches, exception handling, and return values.
- Validation and authorization rules enforced within that unit.

If a `CheckoutService` unit test mocks `PaymentGateway`, it can prove the service constructs payment requests with the right parameters. It does not prove that the real provider's API accepts the request, certificates and network configuration are right, or real callbacks are processed successfully.

### 1.2. Contract Tests Prove Two Sides Follow an Agreement

Contract tests check that producers and consumers conform to an agreed schema or interface. They can verify:

- Field names, data types, and required fields.
- Request, response, or message structures.
- Response codes and error representations.
- Compatible or incompatible contract changes.

Contract tests help detect interface drift before joint deployment. However, a valid contract does not prove the real service is running, routing is configured properly, access permissions are valid, or the entire processing chain completes.

### 1.3. Integration Tests Prove Components Coordinate at Boundaries

Integration tests verify that two or more components actually exchange data or coordinate across a boundary. Depending on the goal, they can use a real database, message broker, internal service, or real adapter in a test environment.

For example, integration tests can prove:

- Repositories write and read data through a real database.
- Producers emit messages that the broker can receive.
- Consumers process messages and update state.
- API gateways route requests to the right service.
- Transactions roll back when a write step fails.

An integration test usually targets one or a few specific boundaries, making root-cause diagnosis easier than a large E2E flow.

### 1.4. End-to-End Tests Prove Complete Journeys

E2E tests verify a flow from start to finish against an outcome observable by a user or external system. They can traverse UI, APIs, multiple services, databases, and integrations.

For example, a payment E2E test can verify a user creates an order, pays through a sandbox, receives the result, and sees the order status updated. This test catches defects from multi-component coordination, configuration, or data mapping that isolated unit tests cannot detect.

E2E tests do not automatically prove every business branch or every error condition. A single happy-path flow cannot cover duplicate callbacks, timeouts, wrong permissions, or boundary values.

### 1.5. Comparing Evidence Scope

| Layer | Primary Evidence | What Is Not Automatically Proven |
|---|---|---|
| Unit test | Logic and state of a small unit. | Communication with real dependencies, deployment config, and cross-system behavior. |
| Contract test | Both sides conform to a schema or interface. | Real service availability, working network and config, full flow completion. |
| Integration test | Components coordinate across specific boundaries. | Full user journey or every integration in the system. |
| End-to-end test | One complete journey in a defined environment. | Every data combination, load condition, state, and possible error. |

Layers reinforce one another with complementary evidence. Teams must tie results to concrete goals and risks rather than treating the number of executed layers as a complete metric.

## 2. Identifying Evidence Gaps

Before deciding to add integration tests or E2E tests, list the conclusions the team needs to make and the existing evidence supporting each conclusion.

### 2.1. Start from Business Flows and Boundaries

Decompose the flow into steps and identify participating components. For each step, note:

- Inputs and outputs.
- Components sending and receiving data.
- Where data is stored or mutated.
- Configurations, permissions, and external dependencies.
- Expected behavior on success and failure.

For example, an ordering flow might involve the web UI, order API, database, payment service, payment provider, callback handler, and message broker. A unit test of the order API does not prove that entire chain coordinates properly.

### 2.2. Ask What Assumptions Existing Evidence Relies On

For each conclusion, ask:

1. Which dependencies are mocked, stubbed, or faked?
2. Does data traverse real protocols and real schemas?
3. Are configurations and permissions equivalent to the target environment?
4. Are persistence, read-back, and data consistency checked?
5. Are asynchronous components, retries, or callbacks left unexecuted in reality?
6. Is the outcome verified from the end user's or final consumer's perspective?
7. If a real service stops responding or responds slowly, is the behavior verified?

The answers reveal gaps. For example, if tests mock the repository, there is no evidence for SQL, transactions, and mapping. In that case, an integration test with a test database fits better than a full-system E2E test.

### 2.3. Categorizing Gaps

| Gap Type | Example | Potentially Needed Evidence |
|---|---|---|
| Communication | Producer sends wrong header or consumer fails to decode payload. | Contract test and integration test with real broker or service. |
| Persistence | In-memory data works, yet real migrations or transactions fail. | Integration test with a compatible database. |
| Configuration | URLs, credentials, timeouts, or feature flags differ from target environment. | Deployment integration test with representative config; post-deploy smoke test. |
| Asynchronous | Delayed callbacks, duplicate events, or out-of-order handling. | Integration test with real broker/callback and controlled retry scenarios. |
| Cross-system authorization | Gateway authenticates, yet downstream service enforces wrong permissions. | Integration test across auth boundary; representative role-based E2E. |
| User journey | API succeeds, yet UI fails to display the right result. | E2E test from UI to final state. |
| Operations | Health checks, routing, or recovery fail after deployment. | Checks in deployed environment, smoke tests, and appropriate recovery testing. |

Not every gap requires E2E. Choose the closest layer capable of proving the risk under evaluation.

## 3. When Is Real Integration Needed?

Real integration means testing with actual components or a compatible deployment sufficiently representative of the boundary being evaluated. This does not necessarily require using production. Containers, sandboxes, staging environments, or managed test services can be used.

### 3.1. Integration Tests Are Needed When Real Dependencies Can Alter Outcomes

Consider integration tests when:

- SQL statements, transactions, indexes, or constraints affect behavior.
- Serialization, protocols, or data mappings carry failure risk.
- Connection configuration, access permissions, or routing can cause communication failures.
- Message brokers, queues, or consumers implement retry and deduplication mechanisms.
- Multiple services coordinate via APIs or events.
- A test double cannot simulate key characteristics of a dependency.

For example, a mock repository can verify that `save` was called, yet cannot prove data is written to the right table or a transaction rolls back on error. An integration test with a test database provides more direct evidence for that risk.

### 3.2. Selecting Real Dependencies with Focus

You do not need to boot the entire system if only one boundary carries risk. Identify the minimal set of components that must be real:

- Real database for persistence checks.
- Real broker or compatible broker environment for message flows.
- Real internal service for communication and authentication checks.
- Provider sandbox for contract and callback checks.
- Real adapter or filesystem for resource-operation checks.

Unrelated dependencies can still be replaced with test doubles. This keeps test scope realistic enough while reducing complexity and execution time.

### 3.3. Defining Environment Representativeness

An integration test is valid only under the conditions established. Document:

- Versions of services, databases, brokers, and runtimes.
- Connection, timeout, retry, and permission configurations.
- Schemas or artifacts under test.
- Initial data and post-test cleanup mechanisms.
- Parts that are simulated or substituted.
- Significant differences compared to production.

If staging runs a different database version or config than production, interpret results within that boundary. For high-impact risks, add checks in a production-like environment or post-deployment checks.

### 3.4. Testing Both Success and Failure at Boundaries

An integration that works on the happy path can still fail on timeouts, dropped connections, or malformed data. Choose failure scenarios by risk:

- Dependency unresponsive or responding slowly.
- 4xx or 5xx error responses.
- Payloads missing fields or using wrong formats.
- Connection dropped mid-transaction.
- Duplicate or out-of-order messages.
- Expired or invalid access credentials.
- Retries producing duplicate side effects.

You do not need to test every error code at every layer. Prioritize scenarios with severe consequences or prior incident history.

## 4. When Is End-to-End Testing Needed?

E2E tests are appropriate when teams need evidence of a complete journey, especially when multiple boundaries jointly produce the outcome observed by the user.

### 4.1. When Defects Can Emerge from Multi-Component Coordination

Consider E2E tests when:

- A critical flow spans multiple services or user interfaces.
- Data mapping between components can go wrong.
- Configuration, authentication, or feature flags affect end-to-end behavior.
- Final outcomes depend on multiple synchronous and asynchronous steps.
- A failure in the UI, API, or downstream service could break the user journey.
- You need confirmation that the deployed product can actually perform a critical task.

For example, unit tests verify order-creation logic, integration tests verify order persistence and event emission, yet only an E2E test proves a user can complete the journey from the UI to the confirmation screen with connected components.

### 4.2. Selecting Few High-Value Flows

E2E tests are typically slow and environment-sensitive. Choose a small set of representative journeys based on:

- Usage frequency and importance to users.
- Consequences if the journey fails.
- Number of boundaries and participating dependencies.
- History of defects escaping lower layers.
- Reproducibility and observability of outcomes.
- Necessity for release decisions.

For example, an e-commerce system may pick login, product search, checkout, and payment as core E2E flows. Edge-case variations in tax or discount calculations belong deeper in unit tests rather than creating hundreds of similar E2E tests.

### 4.3. Defining Clear Start and End Points

An E2E test must state:

- Who or what component initiates the flow.
- Preconditions and initial data.
- Systems traversed.
- Observable outcome at the end.
- Maximum wait times and how asynchronous steps are handled.
- How data is cleaned up and state restored after the test.

Example: an authorized buyer logs in with a test account, places an order for an in-stock product, pays on sandbox, and sees the order in `PAID` status on the order history page. Final outcomes must be verified via the UI or appropriate public APIs, avoiding direct inspection of internal structures unless that is explicitly the goal.

### 4.4. Do Not Use E2E to Replace All Other Tests

A passing E2E test verifies only one specific scenario. It is usually inefficient for testing hundreds of boundary values, every permission, or all error codes. When E2E fails, the root cause may lie across many components, making diagnosis harder.

Use unit tests for detailed logic, integration tests for boundaries, and E2E for high-risk journeys. This structure gives teams multi-layered evidence without depending on an oversized E2E suite.

## 5. Decision Process for Supplementary Evidence

Use the following process when reviewing test plans or preparing for release.

### Step 1: List Conclusions Needed

Write conclusions as verifiable behaviors, for example:

- The order is persisted properly and created only once.
- The payment service sends requests with the right amount.
- Provider callbacks are verified and processed.
- Order status updates after payment.
- The user sees the accurate final status.

### Step 2: Map Existing Evidence to Each Conclusion

Link each objective to existing unit tests, contract tests, integration tests, E2E tests, reviews, or operational observations. Specify whether tests use real dependencies or test doubles.

### Step 3: Find Unverified Assumptions

Flag conclusions relying on assumptions such as:

- Mocks are assumed equivalent to the real provider.
- Schemas are assumed identical between staging and production.
- Callbacks are assumed to always arrive once and in order.
- Feature flags are assumed enabled for the right group.
- Test data is assumed representative of real data.

### Step 4: Assess Consequence and Likelihood

Prioritize gaps involving money, data integrity, security, access permissions, transactions, or core journeys. Factor in defect history and how hard bugs are to detect post-deployment.

### Step 5: Select the Minimal Additional Layer Sufficient for Proof

- If the gap lies in logic, add unit tests.
- If it lies in communication, schemas, or persistence, add appropriate contract or integration tests.
- If it lies in multi-service coordination or user experience, add a representative E2E test.
- If it appears only in deployment environments, add smoke tests or checks in a production-like environment.
- If it relates to load or recovery, design specialized non-functional tests.

### Step 6: Define Environment and Data Conditions

Record dependency versions, configurations, data, accounts, permissions, and reproduction steps. If real integration is impossible, explicitly document simulated parts and evidence limitations.

### Step 7: Record Decisions and Remaining Risks

State which tests were added, which objectives are covered, who owns them, when they run, and what remains unverified. When accepting a gap, the decision must carry proper authority and conditions for re-evaluation.

## 6. Example: Evidence for a Payment Flow

Suppose a system has a checkout API, an order database, a payment service, a payment provider, and a callback handler. The current suite has unit tests for amount calculation, contract tests for payment requests, and some integration tests using mocks.

The team can review as follows:

| Conclusion to Prove | Existing Evidence | Gap | Supplementary Evidence |
|---|---|---|---|
| Total amount is calculated properly | Unit tests with boundary values. | No significant gap in calculation logic. | Keep unit tests; no need to repeat all variants in E2E. |
| Payment request has valid schema | Contract tests. | Has not proved sandbox configuration and credentials work. | Integration test calling sandbox with test account. |
| Order and transaction persist consistently | Unit tests with mocked repository. | Has not verified real transactions, constraints, and mapping. | Integration test with a compatible database. |
| Callback is verified and processed | Unit tests for signature and state logic. | Has not tested endpoint, routing, and payload over real HTTP. | Integration test sending callback to running handler. |
| Duplicate callbacks do not create duplicate transactions | Unit tests for idempotency. | Has not verified uniqueness and state in the data store. | Integration test sending repeated callbacks and reading back data. |
| User completes payment | None yet. | No end-to-end evidence from UI to final outcome. | One E2E test on staging or equivalent environment. |
| Behavior when provider times out | Stub simulating timeout. | Has not verified real timeout, retry, and configuration. | Controlled integration test or fault-supporting sandbox; test recovery by risk. |

From this matrix, the team does not need to re-run all pricing calculation variants in E2E. Remaining gaps lie mainly in the database, real callbacks, sandbox config, and the user journey.

A test plan could include:

1. Retain unit tests for pricing rules, validation, and idempotency.
2. Run integration tests against a real database to verify transactions and data.
3. Run integration tests against sandbox to verify requests, callbacks, and error handling.
4. Run one happy-path payment E2E test from UI to order status.
5. Run one additional E2E or integration scenario for a high-consequence failure, such as payment failure or delayed callback.
6. Document what sandbox cannot simulate and monitor remaining risks during deployment.

## 7. Evaluating Integration and E2E Evidence Quality

A passing test does not automatically provide strong evidence. Evaluate the quality of test conditions and how outcomes are observed.

### 7.1. Is the Environment Representative?

Check service versions, schemas, configuration, networking, permissions, data, and deployment setup. Note differences that could skew results. A test environment need not mirror production in every detail, yet must remain compatible with the risks being tested.

### 7.2. Does the Test Observe the Right Outcome?

An E2E test that only checks whether a web page shows a "success" banner might miss that data was never persisted. For critical flows, verify outcomes at a meaningful boundary, such as order status via a public API or an independent business check.

Avoid coupling E2E directly to internal databases if the goal is user behavior and doing so ties tests tightly to implementation. Use separate integration tests to verify persistence.

### 7.3. Is the Test Stable and Reproducible?

Shared data, fixed sleep durations, execution ordering, and unstable dependencies create flaky tests. Use isolated data per run, synchronize on state conditions rather than arbitrary sleeps, clean up after tests, and log enough detail for investigation.

### 7.4. Does the Test Produce Useful Diagnostic Signals?

When failures happen, you must know which component, request, or step failed. Store trace IDs, sanitized logs, response codes, and timestamps. Never put credentials, tokens, or personal data into test logs.

### 7.5. Are Results Linked to the Right Version?

Record commits, builds, image digests, service versions, and key configurations. If artifacts or configs change after testing, re-evaluate which evidence must be re-run.

## 8. Managing Limitations When Real Integration Is Not Possible

Sometimes teams cannot call production services or sandboxes are unavailable. In those cases, test doubles or controlled simulations can be used, provided limitations are clearly recorded.

A good report distinguishes:

- Verified with real dependencies.
- Verified with a sandbox or compatible environment.
- Verified with mocks, stubs, or fakes.
- Unverified due to missing environment, permissions, or data.

When simulation is required, ensure it mirrors essential characteristics such as schemas, errors, latency, or retries. Do not extrapolate mock results into proof that the real provider works properly.

For significant gaps, determine the next action: wait for the environment, run bounded substitute tests, perform controlled post-deployment checks, or request risk acceptance. Decisions must record the owner, deadline, and trigger conditions.

## 9. Evidence Gap Record Template

The following template can be used when reviewing a flow or release:

~~~text
Flow / feature name:
Version / artifact:
Objective and risks to verify:

Components and boundaries:
- Producer / caller:
- Consumer / callee:
- Database / broker / provider:
- Related configuration and permissions:

Existing evidence:
- Unit test:
- Contract test:
- Integration test:
- End-to-end test:
- Operational checks:

Assumptions or simulated parts:
Evidence gaps:
Consequences if gap goes untested:

Selected supplementary evidence:
- Test layer:
- Real dependency or environment:
- Data and configuration:
- Expected outcome:

Owner:
Deadline:
Residual risk:
Decision / approver (if any):
~~~

## 10. Common Pitfalls

- **Assuming contract tests prove real integration:** contract tests verify agreements, not live configuration, networking, and running services.
- **Assuming mock success means real provider success:** mocks only return pre-programmed responses.
- **Using E2E for everything:** slows pipelines, complicates diagnosis, and increases flakiness.
- **Testing only the happy path:** misses timeouts, retries, duplicate callbacks, and recovery.
- **Skipping real persistence checks:** in-memory results do not prove transactions and data are persisted accurately.
- **Using non-representative environments without stating limits:** readers may over-extrapolate conclusions beyond the evidence.
- **Not tying results to versions:** hard to tell whether the deployed artifact matches the tested artifact.
- **Adding tests without identifying gaps:** raises cost without clarifying which risk was reduced.
- **Leaving unverified parts unmanaged:** gaps can be forgotten when moving to release decisions.

## 11. Pre-Sign-Off Evidence Review Checklist

- [ ] Conclusions needing proof are expressed as concrete behaviors.
- [ ] Each conclusion is linked to existing tests and test layers.
- [ ] Mocked or simulated dependencies are identified.
- [ ] Gaps in communication, persistence, configuration, async flows, and user journeys are reviewed.
- [ ] Integration tests are selected for boundaries needing verification with real dependencies.
- [ ] E2E tests are limited to critical journeys with clear start and end points.
- [ ] High-consequence failure cases are considered alongside happy paths.
- [ ] Reproducible environments, versions, data, and configurations are documented.
- [ ] Results are observable, diagnosable, and linked to artifacts.
- [ ] Limitations of sandboxes, mocks, or environments are clearly stated.
- [ ] Remaining gaps have owners, deadlines, and appropriate decisions.

## Conclusion

To determine whether real integration or end-to-end testing is needed, teams must start from the conclusions that require proof and the evidence already in hand. Unit tests verify logic; contract tests verify agreements; integration tests verify real boundaries; E2E tests verify critical end-to-end journeys. Adding tests where meaningful gaps exist, documenting environment limits, and tying results to exact versions give teams a reliable basis for release decisions without creating redundant tests.
