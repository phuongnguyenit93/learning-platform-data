# Blind Spots When Relying Only on Tiny Tests or Only on E2E

A system with thousands of passing unit tests can still fail to log in when running through an API gateway. A full end-to-end (E2E) flow can Pass yet still miss a tax calculation bug at a rare boundary value. These two scenarios show that no single test level by itself provides sufficient evidence for every category of risk.

Small tests focused on a single function or component verify local logic quickly and pinpoint faults accurately. E2E tests traverse multiple components to verify wiring, configuration, and business journeys in a near-real environment. Between these two extremes lie component, contract, and integration tests, which inspect specific boundaries at appropriate cost and scope.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, selecting manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on the blind spots of strategies relying only on tiny tests or only on E2E, leading to a balanced suite aligned with risk, observability, and cost.

After this lesson, learners can:

- Explain how small tests and E2E tests supply different kinds of evidence.
- Identify logic defects that E2E is unlikely to catch and integration defects that unit tests cannot detect.
- Compare local correctness, diagnostic precision, end-to-end wiring, and production-like confidence.
- Distinguish unit, component, contract, integration, API, and E2E tests by scope.
- Evaluate speed, stability, maintenance cost, and diagnosability across each layer.
- Select test levels based on claims, risk, and observation sources.
- Design a multi-layered suite without mechanically enforcing a fixed test ratio.
- Practice allocating tests for a checkout flow and explaining remaining gaps.

## 1. Why One Test Level Is Not Enough

A test only proves what falls within the scope it actually executes and observes. A test calling a billing calculation function directly can prove that function's formula for the selected inputs. It does not by itself prove that the API receives the right currency, the database persists the right value, the message broker receives an event, or the UI renders the right status.

Conversely, an E2E test traversing UI, API, and multiple services can prove a specific journey works in one configuration. However, it does not automatically test every input combination, every logic branch, every concurrency condition, or every error state. A happy-path E2E test can run with a typical value and miss defects at rounding boundaries, authorization checks, or retries.

### 1.1. Test Scope Determines What a Test Can Prove

For example, in a payment feature:

- Unit tests can check total calculation formulas across multiple tax and discount rates.
- Component tests can check that Payment Service handles provider responses according to contract.
- Contract tests can check that provider and consumer share the same schema.
- Integration tests can verify transactions and accurately persisted records.
- E2E tests can verify that users complete checkout and see confirmation.

Each layer answers a different set of questions. A passing test does not extend evidence to components it neither traversed nor observed.

### 1.2. Balance Does Not Mean Equal Counts

A balanced suite does not need equal numbers of unit, integration, and E2E tests. It needs sufficient evidence at critical boundaries, prioritization of high risks, and acceptable feedback time.

A complex tax calculation module may require many unit tests. An application integrating numerous services may require many contract and integration tests. E2E is typically reserved selectively for high-value business journeys.

## 2. Small Tests: Local Correctness and Diagnostic Precision

In this lesson, "small tests" primarily refer to fast, narrow-scope checks such as unit tests and isolated component tests. They check a unit of logic or a single component through a clear interface, typically controlling dependencies with fixtures or test doubles.

### 2.1. Local Correctness

Local correctness is the degree to which a function, class, or component implements rules accurately within the tested scope.

For example, an order total function accepts line items, taxes, and discounts. Unit tests can check:

- Total with no discount.
- Total with a percentage discount.
- Total with a fixed discount.
- Values at the free-shipping threshold.
- Currency rounding.
- Negative or invalid inputs.
- Totals near large numeric limits.

With appropriate data and oracles, small tests can check many cases at high speed.

### 2.2. Diagnostic Precision

Diagnostic precision is the ability to help developers pinpoint the faulty area quickly and accurately. Small tests hold an advantage because:

- Few components participate.
- Few external dependencies are involved.
- Inputs and initial state are easy to control.
- Failures usually tie directly to a specific assertion.
- Tests can be rerun rapidly.

If a unit test for the tax function fails on a special tax-rate input, the initial investigation scope is far narrower than an E2E test reporting checkout failure after 40 seconds.

### 2.3. Speed and Repeatability

Small tests typically:

- Start up fast.
- Have minimal environment dependencies.
- Can run on every code change.
- Parallelize easily.
- Allow generating many datasets effortlessly.

These traits make small tests ideal for developer feedback loops and frequent regressions.

### 2.4. Blind Spots of Small Tests

Small tests do not by themselves prove:

- Modules are wired together properly.
- Dependency injection or runtime configuration is right.
- Serialization and deserialization are compatible.
- Database schemas, migrations, and transactions work properly.
- Authentication and authorization middleware are configured properly.
- HTTP routes, gateways, proxies, and TLS work properly.
- Real queues, event brokers, and consumers communicate.
- External providers accept requests.
- The UI renders the final state properly.

If all dependencies are mocked, tests can Pass even after contracts between components have drifted apart.

## 3. E2E: Wiring and Production-Like Confidence

E2E tests exercise a journey across multiple system boundaries, from an input actor or interface to the final business outcome. E2E can traverse browsers, API gateways, services, databases, brokers, and dependency sandboxes or production-like environments.

### 3.1. End-to-End Wiring

Wiring means components are connected and configured correctly to collaborate. E2E can detect:

- UI calling the wrong endpoint.
- API gateway routing to the wrong service.
- Tokens not being forwarded properly.
- Service unable to connect to the database.
- Events failing to reach consumers.
- Misconfigured feature flags.
- Responses not translating into expected UI states.

These failures typically sit outside the scope of isolated unit tests.

### 3.2. Production-Like Confidence

Production-like confidence is increased trust gained when tests run under conditions close to how the system is actually deployed and used. That may include:

- Real services deployed together.
- Production-like configuration and middleware.
- Databases or brokers matching production engines.
- Realistic authentication and permission flows.
- Real network boundaries and serialization.
- Provider sandboxes or test environments.

E2E in a production-like environment provides evidence of collaboration. However, if the payment provider is replaced with a mock, the test does not prove a real provider will accept the transaction. Reports must state clearly which dependencies are real, sandboxed, or test doubles.

### 3.3. Value of an E2E Journey

Example checkout journey:

1. User logs in.
2. Adds a product to the cart.
3. Applies a promo code.
4. Selects a shipping address.
5. Submits payment via sandbox.
6. System creates the order.
7. User sees the confirmation page.

An E2E test verifies the coordinated steps and final outcome. It is particularly effective for catching wiring and cross-cutting configuration defects.

### 3.4. Blind Spots of E2E

E2E is usually ineffective for exhaustively testing:

- Every boundary value of an algorithm.
- All discount rule combinations.
- Every minor validation branch.
- All domain errors and error codes.
- Every rare concurrency scenario.
- Every timezone, locale, and precision combination.
- The exact root cause of a failure buried across multiple services.

An E2E test may Pass on one common dataset while missing a logic defect that triggers only on large amounts or a special state.

## 4. Comparing Small Tests and E2E Tests

| Criterion | Small tests (isolated unit/component) | E2E |
| --- | --- | --- |
| Scope | One function, class, or component | Journey across multiple components |
| Primary strength | Local logic, rules, and branches | Wiring, configuration, and business flows |
| Diagnostic precision | Usually high | Usually lower due to many participating components |
| Speed | Usually fast | Usually slow |
| Dependencies | Usually controlled or substituted | Many real or sandbox dependencies |
| Data | Easy to create and isolate | Requires preparing multiple related states |
| Stability | Usually easy to keep stable | Vulnerable to environment and timing shifts |
| Authoring cost | Low to moderate per test | Usually higher |
| Maintenance cost | Can rise when tightly coupled to internals | Can rise when UI, workflows, or environments change |
| Commonly missed failures | Wiring, configuration, contracts, real integration | Rare logic branches, large input combinations, algorithmic details |
| Best evidence | Local outcomes with a clear oracle | Realistic journey across boundaries |

Do not read this table as an absolute rule. A component test backed by a real database can catch migration defects; an E2E test can catch certain business bugs if given suitable inputs and assertions. Actual coverage depends on what a test traverses and observes.

## 5. Failures That Small Tests Can Miss

### 5.1. Wrong Route or Gateway Configuration

Unit tests for Order Service call the service directly and Pass. Yet the API gateway routes `/orders` to an old service version or the wrong path. Users receive `404`.

Small tests never pass through the gateway, so they miss it.

### 5.2. Incompatible Serialization

Unit tests use internal objects and verify `amount` is an integer. Yet the API serializer outputs `amount` as a string or renames the field. Consumers cannot parse the response.

Contract or API integration tests catch this bug.

### 5.3. Faulty Database Migration

Repository tests use an in-memory fake containing the new field, whereas the migration on the real database has not added the column or constraint. Small tests Pass, yet deployment fails.

Integration tests against a compatible database engine running actual migrations guard this boundary.

### 5.4. Non-Atomic Transactions

Unit tests verify the status-update function and Pass. In the real environment, however, the order update commits before writing the payment record; if the second step fails, data is left in a partial state.

Integration tests using real transactions or targeted failure injection are needed to verify atomicity.

### 5.5. Missing Authentication Middleware

Domain authorization tests call the policy directly and Pass. Yet the production route forgot to attach the middleware or extracts the wrong identity claim. Unauthorized users gain access.

API security integration tests and role-based E2E checks detect defects at this boundary.

### 5.6. Events Never Reach Consumers

Unit tests verify the mock publisher was invoked. Yet the broker topic is wrong, credentials are missing, or consumer subscriptions are inactive. No notification or downstream update occurs after the action.

Contract and messaging integration tests verify payloads and connectivity; selective E2E tests can confirm final side effects.

## 6. Failures That E2E Can Miss

### 6.1. Unselected Boundary Values

Checkout E2E uses an order of 100,000 VND and Passes. A tax calculation bug when the total hits the exact 1,000,000 VND threshold goes undetected.

Unit or component tests using equivalence partitioning and boundary-value analysis catch this.

### 6.2. Untraversed Error Branches

E2E tests only successful payment. It does not test provider declines, timeouts after the provider collects funds, webhooks with invalid signatures, or retries.

Small tests and contract/integration tests can verify each branch with deterministic data.

### 6.3. Data Combinations Too Broad

One E2E flow cannot exercise every product type, currency, locale, coupon, and role. When logic involves numerous combinations, small tests can cover a wide data matrix at far lower cost.

### 6.4. Hard to Pinpoint Root Cause

An E2E failure at the confirmation step could stem from:

- API returning the wrong value.
- Database failing to commit.
- Event not reaching the consumer.
- Wrong UI selector.
- Browser failing to update.
- Sandbox provider timing out.

Without traces and assertions at intermediate boundaries, the test only signals that the journey failed, not why.

### 6.5. One Passing E2E Test Does Not Prove All Paths

A passing happy path supports claims only about that specific journey with the executed data and environment. It does not prove every user, permission, browser, configuration, load level, and failure mode works.

## 7. The Role of Middle Layers

Between tiny tests and E2E sit layers that balance scope, confidence, and diagnosability.

### 7.1. Component Tests

Test one component through its interface, potentially spanning multiple classes and selected dependencies.

Example: Order Component receives a request, invokes the repository, and returns a result; the database can be a real test container or a fake depending on the claim.

Component tests verify internal collaboration within part of a system without running the full application.

### 7.2. Contract Tests

Verify that provider and consumer comply with an agreed schema and semantics.

Examples:

- Consumer sends `amount` and `currency` matching the schema.
- Provider returns a response with required `status` and fields.
- Events carry compatible versions, keys, and payloads.

Contract tests detect contract drift early without spinning up full E2E.

### 7.3. Integration Tests

Verify real components communicating across specific boundaries:

- Repository with database.
- Service with message broker.
- Adapter with provider sandbox.
- Middleware with tokens and identity provider.

Integration tests catch defects in serialization, transactions, configuration, and real communication.

### 7.4. API Tests

API tests exercise endpoints over HTTP or actual protocols:

- Status codes and response schemas.
- Validation and error contracts.
- Authentication and authorization.
- Idempotency.
- Persistence or side effects where needed.

API tests are broader than unit tests yet smaller and more diagnosable than UI E2E journeys.

### 7.5. Not Every Test Level Needs Real Dependencies

Test doubles work well when isolating logic or simulating hard-to-reach situations. Still, separate tests at boundaries must verify real integration. Every test should record which dependencies are real, sandboxed, or test doubles.

## 8. End-to-End Example: Checkout and Payment

Suppose the requirements are:

1. Order total must reflect price, tax, fees, and discounts accurately.
2. Only authenticated customers can create orders.
3. Duplicate requests with the same idempotency key must not create two transactions.
4. An order transitions to `PAID` only after payment confirmation.
5. Users see a confirmation once the transaction finishes.

### 8.1. If Only Small Tests Exist

Current suite has:

- Unit tests calculating totals.
- Unit tests checking eligibility.
- Unit tests handling payment status.
- Unit tests checking idempotency with a fake repository.

All Pass. Yet these can still happen:

- Gateway skips authentication middleware.
- Adapter sends the wrong currency to the provider.
- Database migration lacks a unique constraint.
- Webhook route is unregistered.
- Consumer subscribes to the wrong topic.
- UI fails to update when the event arrives.

Small tests prove the inspected logic in isolation, not full system wiring.

### 8.2. If Only One E2E Happy Path Exists

Suite only logs in, checks out one item, pays via sandbox, and sees the confirmation page.

The test may Pass while missing:

- Wrong total at tax thresholds.
- Retries with the same key creating duplicate transactions.
- Other users accessing someone else's order.
- Invalid-signature webhooks still updating order state.
- Timeouts after provider processing leaving inconsistent state.
- Two buyers grabbing the last seat simultaneously both getting confirmed.

E2E proves one journey with one dataset, not all conditions.

### 8.3. Multi-Layered Suite

| Requirement / risk | Suitable tests | Primary evidence |
| --- | --- | --- |
| Order total formula | Unit/property tests | Independent expected values across inputs and boundaries |
| Domain eligibility and permissions | Unit tests | Policy results and branches |
| API auth and error contracts | API/component tests | HTTP status, responses, no data leaks |
| Payment adapter schema | Contract tests | Request/response schemas and semantics |
| Database constraints, transactions | Integration tests | Records, constraints, commit/rollback |
| Webhook verification | Component + API integration | Valid/invalid signatures and resulting states |
| Broker and consumers | Messaging integration | Events, correlation IDs, side effects |
| Successful checkout | E2E | UI-to-confirmation journey |
| Declined payment | API/integration + one selective E2E | No charge collected, order not `PAID`, proper message |
| Two competing requests | Concurrency integration test | Only one logical transaction and valid final state |

Each requirement is checked at the layer offering the clearest evidence. Certain risks require multiple complementary layers.

## 9. Costs and Trade-offs of Each Layer

Execution time is not the only cost driver. Account for authoring, setup, debugging, maintenance, and operations.

| Cost | Small tests | Contract / integration | E2E |
| --- | --- | --- | --- |
| Initial authoring | Usually low | Moderate | Usually high |
| Environment setup | Low when isolated | Needs services or containers | Needs many components |
| Execution time | Low | Moderate | Higher |
| Failure diagnosis | Usually easy | Moderate, depending on boundary count | Usually harder |
| Flakiness | Usually low if deterministic | Dependency-dependent | Can be higher |
| Maintenance | Logic and fixtures | Contracts, schemas, service setup | UI, workflows, browsers, environments |
| Evidence scope | Local | Specific boundaries | Cross-system journey |

### 9.1. Opportunity Cost of Too Many Tiny Tests

If only unit tests are written:

- Teams may spend time testing extensive internal details.
- Integration bugs appearing only in real environments are caught late.
- Test doubles can drift out of sync with real contracts.
- A green suite can breed overconfidence.

### 9.2. Opportunity Cost of Too Many E2E Tests

If every rule is tested through E2E:

- Pipelines stretch out.
- Failures become hard to isolate.
- Tests flake due to networking, timing, and data.
- Minor UI tweaks break dozens of tests.
- Large data combinations become impractical to scale.
- Developers wait longer for feedback.

### 9.3. Total Lifecycle Cost

A mental model:

\[
Lifecycle\ Cost = Build + Run + Diagnose + Maintain + Environment
\]

Costs must be weighed against risk reduction and feedback latency. Do not choose a test level simply because a tool is available or familiar.

## 10. Designing a Risk-Balanced Suite

A practical strategy usually has many small tests, targeted boundary tests, and selective E2E tests. Exact proportions depend on architecture and risk.

### 10.1. Allocation Principles

- Verify detailed logic at the fastest layer able to observe the claim accurately.
- Verify every critical boundary with suitable contract or integration tests.
- Reserve E2E for high-value business journeys.
- Avoid repeating identical assertions across layers if they add no new evidence.
- Dedicate specialized tests to concurrency, security, performance, and resilience.
- Retain manual exploratory testing for under-specified behaviors.

### 10.2. The Test Pyramid as a Guideline

The test pyramid commonly depicts many unit tests at the base, fewer integration/component tests in the middle, and few E2E tests at the apex.

~~~text
              / E2E \
             /-------\
            / Contract \
           / Integration\
          /--------------\
         / Unit / Component\
        /------------------\
~~~

This shape suggests speed and cost trade-offs, not a rigid rule. An event-driven system may need many contract and messaging integration tests. A desktop application may need many UI component tests. Allocate according to architecture and failure modes.

### 10.3. Every Layer Needs a Distinct Purpose

Avoid writing three identical tests across unit, API, and E2E without distinct claims.

For example:

- Unit tests verify pricing formulas.
- API tests verify requests/responses and permissions.
- Integration tests verify transactions and persistence.
- E2E verifies the user completes the journey.

Tests complement one another rather than duplicating the exact same check.

### 10.4. Allocating by Risk Level

For high risk:

- Small tests may be needed across multiple branches.
- Contract/integration tests verify boundaries.
- E2E or operational tests verify critical journeys or failure modes.
- Appropriate evidence and monitoring exist.

For low risk, a single small test or review may suffice. Decisions must be justified.

## 11. Selecting Where to Catch Bugs by Failure Type

| Failure to detect | Typically suitable layer | Why |
| --- | --- | --- |
| Wrong boundary operator in formula | Unit | Small inputs, clear oracle, exact diagnosis |
| Renamed JSON field | Contract/API | Checks schema at boundary |
| Migration missing constraint | Database integration | Requires real or equivalent database |
| Missing middleware | Role-based API integration / E2E | Must pass through routing and middleware |
| Event not reaching consumer | Messaging integration | Needs real broker/consumer or equivalent environment |
| UI fails to show confirmation | UI/E2E | Must observe user-facing behavior |
| Two requests over-reserve capacity | Concurrency integration | Needs controlled real resource contention |
| Retry creates duplicate payment | Unit + integration + selective E2E | Idempotency logic, provider boundary, and journey |
| Latency exceeds threshold | Performance/load test | Requires controlled workload and measurement |

One failure may need multiple test levels to pinpoint the cause and prevent regressions after fixing.

## 12. Avoiding Two Extremes in Test-Level Selection

### 12.1. Do Not Test Everything Through Mocks

Mocks isolate logic but can conceal:

- Changed contracts.
- Mis-serialized fields.
- Wrong endpoint configuration.
- Missing database constraints.
- Unresponsive event brokers.

Identify boundaries requiring real integration and maintain contract tests for communication.

### 12.2. Do Not Test Everything Through the Full System

Running every test through a full environment can:

- Be slow and resource-heavy.
- Make rare states hard to trigger.
- Depend on external providers and networks.
- Make failures hard to reproduce.
- Increase risks of real side effects.

Use fakes or stubs for logic not requiring integration, while adding real tests at critical boundaries.

### 12.3. Do Not Treat the Test Pyramid as a Numerical Goal

A 70/20/10 or any other ratio is at best a starting reference. Treated as a hard KPI, teams may inflate low-value unit tests or cut necessary E2E tests just to match the chart.

Evaluate suites by protected risks, stability, diagnosability, and feedback time.

## 13. Reading Suite Results by Layer

A useful dashboard shows test level, claim, and status rather than a single aggregate green badge.

### 13.1. Distinguishing Outcomes

- **Pass:** assertion ran and succeeded.
- **Fail:** assertion detected incorrect behavior.
- **Error:** harness or environment prevented test completion.
- **Blocked:** could not execute because a dependency or precondition was unavailable.
- **Skipped:** bypassed according to configuration or policy.
- **Inconclusive:** insufficient evidence to reach a conclusion.

Never fold Blocked, Error, Skipped, or Inconclusive into Pass.

### 13.2. Localizing E2E Failures

When E2E fails:

1. Identify the first step where actual differs from expected.
2. Gather request IDs, correlation IDs, screenshots, and traces.
3. Inspect API responses.
4. Inspect persistence state or events if relevant.
5. Determine whether test harness, environment, or product caused the failure.
6. Add a small test or integration test reproducing the root cause if appropriate.

When a defect is found via E2E, a smaller regression test usually prevents recurrence faster. Keep the E2E test if it continues to add value by verifying the cross-system journey.

### 13.3. Checking Boundaries on Small-Test Failures

If a unit test fails, verify logic and oracle first. If the bug could also affect integration, add boundary tests rather than assuming unit tests prove the entire flow.

## 14. Example: A Bug Appearing Only When Two Services Collaborate

Suppose Order Service emits an `OrderCreated` event and Inventory Service reserves stock.

### 14.1. Existing Unit Tests

- Order Service constructs the event object properly.
- Inventory handler processes sample payloads properly.
- All tests Pass.

### 14.2. Real Failure

In the integration environment, Order Service publishes to topic `orders.v2`, while Inventory Service still subscribes to `orders.v1`. Orders are created, yet inventory is never reserved.

Unit tests missed this because publisher and handler were tested separately with in-memory objects.

### 14.3. Additional Tests

- Contract test verifying topic/schema/version between publisher and consumer.
- Messaging integration test publishing an event through a test broker and verifying consumer receipt.
- Selective E2E creating an order and checking final reservation status.

### 14.4. Value of Each Layer

Contract tests catch protocol mismatches fast. Integration tests verify broker and consumer wiring. E2E verifies the business journey. Adding only an E2E test might catch the bug, yet make localization hard and slow down every regression run.

## 15. Practice Exercise: Designing a Balanced Checkout Suite

An e-commerce application has the following requirements:

| ID | Requirement / risk | Risk level |
| --- | --- | --- |
| REQ-01 | Calculate total accurately with tax and discounts | High |
| REQ-02 | Unauthenticated users cannot create orders | High |
| REQ-03 | Same idempotency key must not create duplicate payments | Very high |
| REQ-04 | Orders transition to `PAID` only upon valid webhook | Very high |
| REQ-05 | Inventory reserves stock when an order is confirmed | High |
| REQ-06 | Confirmation page displays order ID | Medium |

Current state:

- 80 unit tests exist for pricing and domain rules.
- One happy-path E2E test runs on a browser with sandbox payment.
- No contract tests exist between payment provider adapter and consumer.
- Database integration tests check only basic read/write.
- Invalid-signature webhooks are untested.
- Concurrent requests grabbing the last item are untested.

### 15.1. Tasks

1. Identify risks the 80 unit tests cannot prove on their own.
2. Identify failures the happy-path E2E test might miss.
3. Recommend test levels for REQ-01 through REQ-06.
4. Choose which E2E tests to keep and explain why.
5. Identify evidence to collect for webhooks and inventory events.
6. Propose a CI/CD execution order.
7. Discuss trade-offs in speed, stability, and maintenance cost.

### 15.2. Suggested Solution

| Requirement | Supplementary tests | Required evidence |
| --- | --- | --- |
| REQ-01 | Expand unit/property tests for thresholds, rounding, and discount combinations; API test for total response | Independent expected values, responses, calculation data |
| REQ-02 | API integration tests via gateway and middleware with valid/invalid roles | Status codes, error contracts, no order created |
| REQ-03 | Unit tests for idempotency logic; integration tests with DB constraints and concurrent retries; contract test with provider if semantics apply | Payment records, idempotency keys, traces, final state |
| REQ-04 | Contract test for webhook schema; API integration tests for valid/invalid signatures; selective E2E for successful payment | Signature validation, events, order status, audit |
| REQ-05 | Messaging integration test for publisher/broker/consumer; E2E checking an ordering journey | Event IDs, reservation records, inventory counts |
| REQ-06 | UI component test for rendered status; retain happy-path E2E to verify journey | Order ID on UI and linked order record |

### 15.3. Proposed Suite

- Keep and expand pricing/domain unit tests for speed and diagnostic precision.
- Run API/component tests for auth, validation, and responses on pull requests.
- Add contract tests for payment adapter and webhook schemas.
- Add database integration tests for idempotency, transactions, and constraints.
- Add messaging integration tests for inventory events.
- Retain one happy-path E2E and one critical failure-path E2E; do not duplicate every data variant through the browser.
- Run concurrency and performance tests in suitable pipelines with controlled environments and data.
- Supplement with manual exploratory testing for checkout UX and under-specified error handling.

### 15.4. Reference Execution Order

1. Unit and static checks: fast feedback after changes.
2. Component/API/contract: verify logic across boundaries.
3. Database/broker integration: verify critical connections.
4. E2E smoke: verify essential journeys.
5. Concurrency, performance, and resilience: run on schedule or pre-release based on risk.
6. Manual exploratory/review: focus on changed areas and unautomated gaps.

This layering is a reference. Real pipelines must optimize around feedback time, infrastructure, and release policies.

## 16. Common Mistakes

- **Unit tests only:** mistaking locally correct logic for a properly integrated system.
- **E2E only:** using a few journeys to represent all branches and data combinations.
- **Mocking every dependency:** leaving zero evidence of real contracts, serialization, or wiring.
- **Using E2E to test every boundary value:** creates slow, hard-to-diagnose suites.
- **Using code coverage instead of requirement coverage:** executed lines do not prove correct behavior.
- **Adding more E2E tests to boost confidence:** high counts can increase flakiness without protecting additional claims.
- **Not specifying real vs. fake dependencies:** conclusions overreach actual test scope.
- **Ignoring side effects:** responses Pass while database, events, or reservations are wrong.
- **Not reproducing E2E defects with smaller tests:** the bug is found, yet regressions stay slow and hard to diagnose.
- **Treating pyramid ratios as rigid KPIs:** suites optimize for numbers rather than risk.
- **Skipping manual exploration:** misses emergent defects and confusing user experiences.
- **Collapsing all statuses into Pass/Fail:** loses visibility into blocked or inconclusive tests.

## 17. Checklist for Evaluating Test Suite Balance

### Local Logic

- [ ] Critical business rules have small tests with clear oracles.
- [ ] Boundary data, error branches, and required combinations are covered.
- [ ] Failures can be diagnosed quickly.
- [ ] Tests avoid unnecessary coupling to implementation details.

### Boundaries and Integration

- [ ] Important APIs, schemas, and contracts are tested.
- [ ] Database migrations, transactions, and constraints are tested.
- [ ] Brokers, events, and consumers have appropriate integration evidence.
- [ ] Authentication, authorization, and configuration are tested across boundaries.
- [ ] Real dependencies, sandboxes, and test doubles are clearly distinguished.

### Cross-System Journeys

- [ ] E2E covers critical business journeys.
- [ ] Key error paths are included according to risk.
- [ ] E2E includes assertions on necessary state and side effects.
- [ ] Traces, logs, and artifacts exist to investigate failures.
- [ ] E2E count fits acceptable runtime and maintenance cost.

### Balance and Governance

- [ ] Each test level has a distinct evidence objective.
- [ ] Gaps are evaluated by risk.
- [ ] Small tests, integration, and E2E complement rather than pointlessly duplicate one another.
- [ ] Flaky, blocked, and inconclusive tests are clearly surfaced.
- [ ] A process exists to turn E2E defects into lower-layer regression tests.
- [ ] Manual exploratory testing covers areas not fully specified.

## Summary

Relying solely on tiny tests creates blind spots in wiring, configuration, contracts, persistence, and real integration; relying solely on E2E creates blind spots in rare logic branches, boundary values, data combinations, and root-cause diagnosis. Small tests excel at local correctness, speed, and diagnostic precision. E2E tests excel at verifying journeys, end-to-end wiring, and confidence in production-like environments. Component, contract, API, and integration tests bridge both ends with focused checks at boundaries. A balanced suite allocates tests by claims and risks, uses the fastest layer capable of supplying appropriate evidence, and keeps selective E2E tests for critical journeys. The aim is complementary evidence at sustainable cost, so passing tests carry meaning and failures are found, understood, and fixed quickly.
