# End-to-End (E2E) Testing Along a Complete Journey

**Chapter:** Levels and Scope  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain end-to-end testing (E2E) and identify a business journey across involved components.
2. Select valuable E2E journeys based on user needs, risks, and release objectives.
3. Identify start points, end points, participating systems, dependencies, states, and invariants to protect.
4. Design E2E scenarios with preconditions, data, action steps, expected results, observation points, and data cleanup.
5. Prepare integrated environments, accounts, and isolated data; handle external dependencies, asynchronous tasks, and ambiguous outcomes.
6. Organize E2E tests to be stable, diagnosable, and suited to CI, release testing, and operational monitoring.
7. Distinguish E2E evidence from unit, component, contract, and integration test evidence; accurately evaluate result limitations.

## 1. Why Test an End-to-End Journey?

A customer may add products to a cart successfully, apply a discount code successfully, and open the checkout page. However, upon confirming payment, the system might create a transaction at the payment gateway yet fail to save the order status. The UI keeps showing "Processing," no confirmation email is sent, and purchase history has no new order.

Each individual component may already have passed unit or component tests. The issue lies in how components coordinate across a complete business flow.

**End-to-end (E2E) testing** evaluates the behavior of a journey from start point to final business outcome, across the required components and boundaries of the integrated system. An E2E test typically verifies how a user or external system initiates an action, how the product coordinates components, and the final outcome observable by the consuming party.

Example purchase journey:

1. Buyer logs in.
2. Searches for a product and adds it to cart.
3. Applies a discount code.
4. Selects address and shipping method.
5. Confirms payment in a test environment.
6. Receives confirmed order status.
7. Opens purchase history and sees the right order, amount, and status.

This journey traverses the UI, API, cart service, promotions, orders, inventory, payments, storage, and potentially notifications. E2E detects discrepancies that appear only when the entire chain collaborates.

**E2E does not mean testing every feature, every combination, and every dependent system in a single test.** Scope must be chosen around a meaningful journey, with clear start/end points and business invariants to verify.

## 2. E2E Scope: From Initial Action to Business Outcome

### 2.1. Defining Start and End Points

A journey must have concrete boundaries. Saying merely "test payment" leaves scope vague.

| Scope Component | Questions to Answer | Purchase Example |
|---|---|---|
| Initiating actor | Who or which system starts the journey? | Logged-in buyer |
| Start point | Which event marks the start of the journey? | Buyer opens product page or creates cart |
| Preconditions | What initial data, permissions, and states are needed? | Valid account, product in stock |
| Business steps | Which actions compose the journey? | Add to cart, apply code, choose shipping, pay |
| Participating systems | Which components process or store data? | Web, Order, Inventory, Promotion, Payment |
| End point | What outcome proves the objective was achieved? | Order confirmed with right total and status |
| Evidence | Where do we observe the outcome? | UI, API, order record, sandbox transaction, events |
| Cleanup | How is test data handled afterward? | Cancel test order or flag test data |

The end point must reflect the business outcome, not merely the last UI step. For example, clicking "Pay" does not prove payment succeeded; final state must be verified per the system's contract.

### 2.2. User Journey vs. System Journey

Two perspectives are related yet not identical:

- **User journey:** steps, decisions, and feedback experienced by the user. For example, a buyer finds a product, adds it to cart, and receives order confirmation.
- **System journey:** requests, events, states, and data exchanges across components that produce that experience. For example, Order Service reserves inventory, calls Payment Adapter, receives callbacks, and emits events.

Good E2E tests link both perspectives. A UI flow may look right while the system saves wrong data; a backend flow may complete while the UI fails to inform the user. Define criteria for both business outcomes and user experience within test commitments.

### 2.3. Do Not Drag the Entire Ecosystem into Every E2E Test

A journey may cross many external systems such as banks, shipping carriers, email, SMS, or map services. Connecting all of them on every run makes tests slow, unstable, and costly.

Distinguish:

- Components mandatory to prove the journey.
- Components that can use sandboxes or controlled simulation.
- Components needing only separate contract/integration tests.
- Components outside the scope of the journey under evaluation.

If replacing a real gateway with a sandbox, clearly document that the test verified sandbox integration. Never frame that result as evidence that every production provider behavior has been checked.

## 3. Distinguishing E2E from Other Test Levels

Levels complement each other. Exact naming varies by organization, so teams should agree on scope definitions within a project.

| Level | Primary Scope | Example | Key Value |
|---|---|---|---|
| Unit | A function or small unit | Calculate 10% discount | Fast feedback, logic isolation |
| Component | A module/component with controlled dependencies | Order Service processes order states | Checks component responsibility |
| Integration | Interactions between several components | Order Service writes DB and emits event | Detects contract, mapping, communication bugs |
| System | Integrated system per system requirements | Functional and performance checks of shopping app | Evaluates product behavior at system scope |
| End-to-end | A complete journey across relevant boundaries | From product selection to confirmed order | Verifies end-to-end business outcome |
| Acceptance | Fitness for stakeholder needs and acceptance criteria | Buyer completes ordering flow per business rules | Supports product acceptance decisions |

E2E typically spans a broader scope than integration tests and may partially overlap system/acceptance tests. However, **E2E emphasizes completeness of the journey and final outcome**, while integration focuses on interactions between specific components.

### 3.1. Why E2E Alone Is Not Enough

E2E tests typically:

- Run slower than unit/component tests.
- Require integrated environments and data.
- Involve many dependencies and failure points.
- Are hard to pinpoint failing components without logs/traces.
- Flake easily if dependent on timing, shared state, or unstable providers.
- Cost more to maintain when UI or flows change.

If every rule is tested through E2E, the team ends up with a slow, hard-to-diagnose suite that still misses boundary values. Test detailed logic at lower levels, contracts at integration levels, and reserve E2E for a small set of high-risk/high-value journeys.

## 4. Choosing Valuable E2E Journeys to Test

Not all user flows hold equal value. Prioritize journeys directly affecting product objectives, data integrity, or user rights.

### 4.1. Selection Criteria

| Criterion | Question | Priority Example |
|---|---|---|
| Business value | Does the journey produce a core outcome? | Ordering, money transfer, course enrollment |
| Usage frequency | Do many users execute it? | Login, search, checkout |
| Failure impact | Is there loss of money, data, access, or opportunity? | Payment, enrollment confirmation |
| Dependencies | Does it cross multiple systems or error-prone boundaries? | Payment gateway, inventory, webhooks |
| Defect history | Has the flow caused incidents or regressions? | Payment retry, applying promo codes |
| Detectability | Would a failure be noticed easily before harming users? | Order created without sending confirmation |
| Recoverability | Can data be rolled back or fixed easily? | Hard-to-reverse financial transactions |

A simple ranking scores likelihood and impact, then adds usage frequency, complexity, and recovery cost. Scores aid ordering discussions, not replace product owners' decisions.

### 4.2. Pick a Small Yet Meaningful Set of Journeys

For instance, an online store might choose:

1. **Successful purchase:** buyer places order and receives confirmation.
2. **Payment declined:** order is not marked PAID; buyer receives suitable notice.
3. **Out of stock during checkout:** no order created exceeding inventory.
4. **Promotion applied:** total and code rules are accurate.
5. **Order cancellation:** status, inventory, and refund handled per rules.

Do not cram all five journeys into one test. Each journey should have its own objective and end point so failures are easy to understand.

### 4.3. Distinguishing Main Flows and Exception Flows

The happy path is a good starting point, yet insufficient to evaluate an entire journey. For each critical journey, ask:

- For which business conditions is the user rejected?
- What if a dependency times out or returns an ambiguous outcome?
- Does resending a request create duplicate side effects?
- What happens to state if the user leaves mid-flow?
- Can callbacks or events arrive late or out of order?
- Can the journey be resumed or recovered after an error?

No need to automate every variant at E2E. Pick high-risk exceptions and verify the rest at lower levels.

## 5. Basis, Invariants, and Success Criteria of a Journey

Before writing tests, identify what basis defines correct behavior:

- Business requirements and acceptance criteria.
- User journeys, use cases, and state rules.
- API/event contracts and component diagrams.
- Data models and constraints.
- Security, privacy, and authorization rules.
- SLAs/SLOs, performance, and recovery requirements.

### 5.1. Identifying Business Invariants

An **invariant** is something that must always remain true within agreed rules, even as the flow traverses multiple components.

Purchasing examples:

- Order total equals item subtotal minus discount plus fees and taxes per rules.
- No two successful charge transactions exist for the same payment attempt.
- Orders transition to PAID only upon valid confirmation.
- Reserved quantity never exceeds sellable stock.
- Users access only data within their permissions.
- The OrderPaid event is emitted only after transition conditions are met.

Invariants are often more valuable than checking a single message because they protect outcomes across multiple components.

### 5.2. Defining Observable Success Criteria

Avoid vague criteria like "order succeeds." Be specific:

| Criterion | How to Observe |
|---|---|
| Order created | Valid order ID appears in response and purchase history |
| Total accurate | Compare UI, API, and order record against approved formula |
| Payment accurate | Sandbox transaction holds matching final status |
| No double charge | Single successful transaction for the same idempotency key |
| Inventory consistent | Reserved/deducted quantities follow rules |
| Notification appropriate | Test email or event created per contract |
| Permissions accurate | Another account cannot view the order |

Not every criterion requires querying the database directly in a black-box E2E test. Public APIs, UI, test reports, or authorized observability tools may suffice. If inspecting internal state to verify invariants, state clearly that it is an extra observation point using proper permissions.

### 5.3. Clarify Expected Results Before Automating

If docs say "payment completes" without defining which status counts as final, do not guess that HTTP 200 equals success. Clarify transaction statuses, callbacks, reconciliation, and order transition conditions. Vague expected results turn E2E tests into click scripts lacking reliable oracles.

## 6. Designing E2E Scenarios

A good scenario contains enough detail for others to rerun and interpret outcomes.

### 6.1. Basic Structure

| Component | Content |
|---|---|
| ID / name | Unique identifier and journey to test |
| Objective | Risk or business value to protect |
| Basis | Requirement/AC/contract and version |
| Actor | User role or initiating system |
| Preconditions | Accounts, states, permissions, and baseline data |
| Journey | Main steps in sequence |
| Dependencies | Real services, sandboxes, or test doubles |
| Expected | Final outcome and invariants |
| Observation points | UI, API, events, DB, logs, metrics, or traces |
| Evidence | Screenshots, responses, transaction IDs, trace IDs |
| Cleanup | How to cancel, roll back, or clean test data |

### 6.2. Dividing Journeys into Verifiable Checkpoints

Long journeys should have checkpoints at key business milestones:

1. Cart created with right items and quantities.
2. Prices and promos calculated accurately.
3. Order created in awaiting-payment status.
4. Payment confirmed per contract.
5. Order transitions to right final status.
6. Purchase history and notifications reflect the same result.

Checkpoints aid isolation when failures occur. However, do not turn every checkpoint into an assertion coupled to uncontracted internal details.

### 6.3. Modeling Flows with Diagrams

~~~mermaid
flowchart TD
    A["Buyer logs in"] --> B["Selects product"]
    B --> C["Adds to cart"]
    C --> D["Applies code and computes total"]
    D --> E["Selects shipping"]
    E --> F["Creates order in pending status"]
    F --> G["Initiates sandbox payment"]
    G --> H{"Gateway outcome"}
    H -->|APPROVED| I["Confirms payment"]
    H -->|PENDING| J["Keeps pending status"]
    H -->|DECLINED| K["Displays decline notice"]
    I --> L["Order PAID / order confirmed"]
    L --> M["Purchase history and notifications"]
~~~

The diagram illustrates key branches. An E2E suite should split success, pending, and declined journeys into independent tests if they have different ending criteria.

## 7. Preparing the E2E Environment

E2E requires an integrated environment containing sufficient components for the journey to run. The environment need not mirror production completely, yet differences must be known and evaluated.

### 7.1. Typically Needed Components

- Frontend or client under test.
- API gateway and relevant internal services.
- Databases, caches, and message brokers per architecture.
- External dependencies in sandboxes or permitted test environments.
- Test data and test accounts.
- Logging, metrics, tracing systems, and artifact collectors.
- Environment-accurate feature flags, endpoints, and credentials.

### 7.2. Environment Matrix

| Environment | Objective | Limits to Record |
|---|---|---|
| Local / developer | Development and checking shortened journeys | Often uses many fakes/mocks; unrepresentative of real integration |
| Integration | Testing coordinating internal services | Data and load may be smaller than production |
| Staging | Testing journeys close to release configs | May differ in quotas, data, and provider latency |
| External sandbox | Verifying protocols and provider-simulated flows | Does not prove all production behaviors |
| Production | Approved safe observation and checks | Avoid generating transactions, data, or load causing real impact |

### 7.3. Configurations Must Be Controlled

Record:

- Build versions of each involved component.
- API/schema versions.
- Endpoints and sandbox/production modes.
- Timeouts, retries, feature flags.
- Test accounts and permissions.
- Timezone, locale, and clocks.
- Initial data and cleanup mechanisms.

An E2E test can fail because services run incompatible versions. When investigating, identify builds across the entire chain, not just the UI build.

## 8. Data and Isolation Between Runs

### 8.1. E2E Data Needs a Lifecycle

Data used in a journey must be created, tracked, used, and cleaned up in a controlled way.

One approach:

1. Create a test account or select one in an isolated namespace.
2. Create test products/orders/promos with a unique ID per run.
3. Record initial IDs and states.
4. Execute the journey.
5. Collect evidence.
6. Cancel orders, release reservations, or flag test data per procedure.

Do not share one account or cart across parallel tests if they can mutate the same state.

### 8.2. Preparing Goal-Specific Data

| Scenario | Data to Prepare |
|---|---|
| Successful purchase | Valid account, in-stock product, test address, sandbox payment method |
| Valid discount code | Active code, meets minimum order subtotal, usage limit unexhausted |
| Payment declined | Sandbox token/method yielding DECLINED per test docs |
| Pending order | Sandbox gateway returns PENDING or controlled callbacks |
| Out of stock | Product with 0 stock or fully reserved |
| Unauthorized user | Account other than order owner, insufficient permissions |

Data must match the test basis and environment. Never assume a test code or mock card works identically across all providers.

### 8.3. Safe Parallel Execution

To avoid data contention among tests:

- Use a unique ID per run.
- Use isolated namespaces, tenants, or accounts if supported.
- Never reuse paid orders or terminal-state records.
- Avoid test order dependencies.
- Ensure cleanup does not delete another test's data.
- When testing concurrency contention, create a dedicated test with explicit conditions and expectations.

### 8.4. Do Not Let Cleanup Hide Failures

Cleanup should run even when a test fails, yet preserve evidence before cleaning up. For financial transactions or external side effects, clean up only via sandbox/permitted mechanisms; never trigger real refunds or delete production data casually.

## 9. Interacting with Dependencies and Asynchronous Tasks

An E2E journey often involves steps that do not finish immediately:

- Gateway processes payment and sends a webhook.
- Message broker delivers events to consumers.
- Email provider receives send requests.
- Background jobs update statuses or release reservations.

### 9.1. Wait on Conditions, Not Fixed Delays

Do not use a fixed 10-second wait as proof an event has definitely been processed. Instead:

- Wait on a meaningful condition such as order status reaching PAID.
- Set a maximum deadline per requirements or test timeout.
- Upon expiration, record final state and traces for diagnosis.
- Use polling with reasonable intervals or event-waiting mechanisms.

Pseudocode example:

~~~text
deadline = now + 30 seconds
while now < deadline:
    order = read_order(order_id)
    if order.status == "PAID":
        assert order.payment_id is present
        PASS
    wait_for_short_interval()

FAIL: order did not reach PAID before deadline
record order state, event IDs and trace
~~~

30 seconds is illustrative; actual deadlines must rely on SLAs/SLOs and environment characteristics.

### 9.2. Timeout Does Not Prove Transaction Failed

If the gateway processed the charge yet the response was lost, resending a new request may cause a duplicate charge. E2E must verify that the system queries/reconciles or retries using the same idempotency key per contract.

A safe test should use a sandbox and observe:

- Count of successful transactions.
- Idempotency key.
- Order and transaction statuses.
- Received callbacks.
- Emitted events and side effects.

### 9.3. External Dependencies

Select handling by objective:

- Use sandboxes when verifying protocols and provider-simulated real flows.
- Use test doubles when triggering rare errors or controlling exact sequences.
- Use contract tests to verify both parties adhere to contracts.
- Explicitly record unverified areas if the sandbox cannot simulate a scenario.

Never use production E2E to try real charges, send real messages, or inject dependency faults without approval and impact controls.

## 10. Automating E2E

### 10.1. When Should You Automate?

Automation fits when:

- Journeys are critical, stable, and have clear expected results.
- Tests need repeated execution on each release or in CI.
- Data and environments can be prepared/isolated.
- Outcomes are observable via UI, API, or business state.
- Maintenance cost is justified relative to failure detection value.

Do not immediately automate an unstable journey lacking test oracles or relying on hard-to-control production data. Explore manually first, then automate stable portions.

### 10.2. Principles for Maintainable E2E Tests

- Use stable locators based on roles, labels, or deliberate test IDs.
- Avoid selectors deeply coupled to DOM structure or layout positions.
- Avoid long sleeps; wait for conditions with deadlines.
- Keep tests independent with isolated data.
- Use helpers/page objects when they clarify business actions without hiding logic.
- Capture artifacts on failure: screenshots, videos where helpful, console/network logs, traces.
- Never hard-code credentials or secrets in source code.
- Separate test setup via API when appropriate, while still executing the user journey under test.

### 10.3. E2E Pseudocode Example

The example illustrates a Playwright-style scenario. Locator names and APIs are illustrative; real projects must use application-specific selectors, contracts, and fixtures.

~~~typescript
test("buyer completes an order with a valid discount", async ({ page, request }) => {
  const runId = createUniqueRunId();
  const buyer = await createTestBuyer(request, runId);
  const product = await createAvailableProduct(request, runId);

  await page.goto("/login");
  await page.getByLabel("Email").fill(buyer.email);
  await page.getByLabel("Password").fill(buyer.password);
  await page.getByRole("button", { name: "Sign in" }).click();

  await page.goto("/products/" + product.id);
  await page.getByRole("button", { name: "Add to cart" }).click();
  await page.goto("/cart");
  await page.getByLabel("Discount code").fill("GIAM10");
  await page.getByRole("button", { name: "Apply" }).click();

  await expect(page.getByTestId("discount-amount")).toHaveText("20,000");
  await page.getByRole("button", { name: "Checkout" }).click();
  await completeCheckoutWithSandboxPayment(page);

  await expect(page.getByTestId("order-status")).toHaveText("Paid");
  const orderId = await page.getByTestId("order-id").textContent();
  const order = await readOrder(request, orderId);
  expect(order.status).toBe("PAID");

  await cleanupTestRun(request, runId);
});
~~~

In real tests, cleanup should live inside `finally`/fixture teardown so it still runs when assertions fail; this condensed example shows only the flow concept. If sandbox payments create transactions needing separate closing or cancellation, fixtures must do so via documented sandbox APIs.

### 10.4. Do Not Turn E2E into a Blind Action Script

A script merely clicking through pages and checking one final banner can miss discrepancies in earlier steps. Add assertions at key business checkpoints: prices, permissions, order statuses, transactions, and final outcomes. At the same time, avoid inspecting excessive internal details that couple tests to implementation.

## 11. E2E for Success and Failure Flows

A balanced E2E suite covers primary journeys alongside key failure branches.

### 11.1. Purchase Scenario Table

| ID | Journey | Key Condition | Expected Final Outcome |
|---|---|---|---|
| E2E-ORDER-01 | Successful purchase | In-stock product, valid code, gateway APPROVED | Order PAID, right total, inventory updated |
| E2E-ORDER-02 | Payment declined | Gateway DECLINED | Order not PAID, buyer sees appropriate notice |
| E2E-ORDER-03 | Payment PENDING | Gateway lacks final outcome yet | Order stays pending, no PAID confirmation emitted |
| E2E-ORDER-04 | Out of stock before confirmation | Stock changed during checkout | No oversold order created; accurate notice |
| E2E-ORDER-05 | Ineligible discount code | Subtotal below threshold | No discount applied; accurate total |
| E2E-ORDER-06 | Retry after timeout | Gateway may have processed first attempt | No double charge; state reconciled |
| E2E-ORDER-07 | Unauthorized user views order | Account other than order owner | Access denied, data not leaked |
| E2E-ORDER-08 | Order cancellation per rules | Order eligible for cancellation | Status, inventory, and refund consistent |

### 11.2. Split Tests by Business Outcome

Avoid building one giant test with multiple `if` branches to check every outcome. Journeys with distinct final states should usually be separate tests. This helps:

- Pinpoint clearly which test failed.
- Keep data and expected results readable.
- Rerun exact cases.
- Avoid dependence on previous branch order.
- Make CI reports more meaningful.

### 11.3. Invariants Must Hold Throughout

Even when the outcome is declined or pending, certain invariants must hold:

- No successful charge transaction if the gateway declined.
- No PAID order while the transaction remains PENDING.
- No double stock deduction due to duplicate callbacks or retries.
- Unauthorized users cannot view order data.
- Totals do not drift outside approved rules.

These assertions are valuable because they verify end-to-end impact rather than message text alone.

## 12. Diagnosing Failures in a Long Journey

When an E2E test FAILS, do not immediately guess which component broke. The journey crosses multiple boundaries, so linked evidence is essential.

### 12.1. Using Correlation IDs and Traces

If every request carries a correlation ID/trace ID, you can follow:

1. Request from UI to API.
2. API calling Order Service.
3. Order Service calling Inventory and Payment Adapter.
4. Payment Adapter communicating with sandbox gateway.
5. Returning callbacks or events.
6. Order Service updating status and emitting events.
7. Notification Service processing notifications.

Record timestamps, builds, service versions, event IDs, and test transaction IDs. Never include tokens, secrets, or personal info in logs.

### 12.2. Isolating by Checkpoint

| Checkpoint | Observation | If Wrong, Where to Check |
|---|---|---|
| Cart | Products and quantities | UI, cart API, catalog data |
| Pricing | Subtotal, discount, fees | Promotion/Pricing service, rules, mapping |
| Order creation | Order ID, initial status | Order API, DB, validation |
| Payment | Request, transaction state | Payment Adapter, sandbox gateway |
| Callback | Signature, event ID, status | Webhook endpoint, retries, idempotency |
| Order update | Final status | Order Service, transactions, event consumer |
| History/notifications | Content user receives | Query API, cache, notification service |

Checkpoints narrow scope yet do not replace root-cause analysis. A component may receive bad data from an earlier step or detect a discrepancy caused by a dependency.

### 12.3. Distinguishing Product Defects from Environment/Test Issues

Check:

- Are builds and configs accurate?
- Are sandboxes/dependencies available?
- Was data mutated by a prior test?
- Do accounts hold right permissions?
- Did the test wait on the wrong condition or use unstable selectors?
- Are rate limits or shared resources involved?

Without sufficient evidence, record INCONCLUSIVE or BLOCKED as appropriate; do not force a product FAIL conclusion when environment conditions fail, nor mark PASS.

## 13. Making E2E Reliable

### 13.1. Flaky Tests

Flaky tests yield changing results across runs even when product changes and conditions seem identical. Common causes:

- Fixed sleeps instead of state waits.
- Shared data across tests.
- Execution order dependencies.
- Race conditions or async events.
- Unstable sandboxes/networks.
- Locators tied to fragile UI structure.
- Cleanup unfinished before the next run starts.

Do not auto-retry multiple times and record only the final PASS. Retries can mask real defects. Preserve every run, condition, and trace to identify root causes.

### 13.2. Isolation and Reproducibility

- Create isolated data per run.
- Reset state via permitted mechanisms.
- Use fixtures with clear setup/teardown.
- Avoid depending on previously executed tests.
- Control clocks and timezones when testing deadlines/expirations.
- Use appropriate sandboxes/test doubles for simulated errors.
- Run in parallel only once data and resources are isolated.

### 13.3. Condition-Based Waiting

Instead of sleeping 10 seconds assuming an event arrived, wait for a meaningful state or event with a clear deadline. Upon timeout, capture final state and evidence. Deadlines must align with system requirements—neither too short causing false failures nor too long slowing feedback.

### 13.4. Managing UI Changes

UIs may change layout without changing behavior. Prefer locators by role, label, or stable test IDs. If a test fails solely due to a selector, update the test after confirming product behavior remains correct; never drop business assertions.

### 13.5. Bounding E2E Suite Size

Keep the E2E suite focused on critical journeys. When a test checks only pure rules like discount math, move it down to unit/component. When the goal is a contract between two APIs, consider contract/integration tests. E2E should retain evidence for end-to-end journeys and critical invariants.

## 14. Integrating E2E into CI and Release Workflows

### 14.1. Tiered Execution

An illustrative pipeline:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build + static checks"]
    B --> C["Unit / component"]
    C --> D["Contract / integration"]
    D --> E["E2E smoke: critical journeys"]
    E --> F{"Required checks pass?"}
    F -- "No" --> G["Report failure and investigate"]
    F -- "Yes" --> H["Deploy staging / pre-production"]
    H --> I["Selective E2E regression"]
    I --> J["Risk assessment and release decision"]
~~~

Not every E2E test must run on every commit. A short smoke journey can run on pull requests, with broader E2E running on staging or schedules. However, high-risk tests must not be skipped merely to keep the pipeline fast.

### 14.2. Release Criteria

E2E results are one piece of evidence, not the sole release decider. Decision-makers need to know:

- Which critical journeys ran and their outcomes.
- Component versions.
- Real vs. sandbox dependencies.
- Blocked or inconclusive tests.
- Open defects and impacts.
- Untested risks.
- Post-deployment monitoring, rollback, and response plans.

A PASSing journey on staging does not prove all production behaviors will hold. Account for differences in data, load, configs, permissions, providers, and operational processes.

### 14.3. Post-Deployment Smoke Tests

After release, a safe suite can confirm the service operates:

- Home page or health API responds.
- Test user can log in.
- A synthetic journey creating no real side effects completes.
- Critical metrics and alerts operate.

If a journey triggers real transactions, emails, or side effects, use approved test mechanisms, test accounts, and explicit cleanup. Never run real transactions just to get a PASS line.

## 15. Anti-Patterns in E2E Testing

| Poor Practice | Consequence | Improvement |
|---|---|---|
| One test covering the entire product | Slow, hard to diagnose, many dependencies | Split into journeys with dedicated objectives and end points |
| Checking only the final banner | Misses corrupted intermediate data or states | Check checkpoints and key business invariants |
| Using E2E for every small rule | Heavy suite and costly maintenance | Push detailed logic down to unit/component |
| Mocking the whole chain and calling it real E2E | Fails to verify real integration | Note simulation scope; add contract/sandbox checks |
| Using shared data | Tests contend and flake | Isolate by run, account, or namespace |
| Long fixed sleeps | Slow tests that can still race | Wait on conditions with deadlines |
| Retrying failures until PASS | Hides unstable defects | Log all runs and investigate root cause |
| Fragile selectors | UI refactors cause false breakages | Use stable role/label/test-ID locators |
| Uncontrolled E2E on production | Triggers real transactions, notifications, or data mutations | Use sandboxes and approved safe production checks |
| Not saving traces/logs | Hard to isolate failures | Capture artifacts and correlation IDs |

## 16. Evaluating E2E Suite Effectiveness

Do not judge E2E solely by test counts or PASS percentages. You can track:

| Metric | Meaning | Limitation |
|---|---|---|
| Critical journey coverage rate | Degree to which key flows have evidence | Having a test does not mean depth is sufficient |
| E2E pass rate | Proportion of passing tests per run | Must separate product, environment, and flaky failures |
| Flaky rate | Degree of unstable outcomes | Needs root-cause categorization |
| Suite runtime | Cost of feedback | Fast does not guarantee quality |
| Failure diagnosis time | Ability to locate fault quickly | Depends on logs, traces, and test design |
| Defect leakage | Cross-journey failures escaping to later stages | Must identify detection source and scope |
| Maintenance cost | Effort updating tests when product changes | Must weigh against risk value protected |

A useful E2E suite can be small yet protect high-value journeys, run reliably, and give good diagnostic info. If a large suite frequently flakes, nobody trusts results, or failures cannot be traced, revisit its design.

## 17. Practice Exercises

### Exercise 1 — Defining Journey Scope

**Scenario:** A learner enrolls in an online course. The journey crosses the web app, Enrollment Service, tuition payment service, and email service. Identify start point, end point, participating systems, three invariants, and evidence to collect.

**Suggested answer:**

- Start: logged-in learner selects an open course.
- End: enrollment is confirmed per payment policy; learner sees accurate status in history.
- Systems: Web, Enrollment API/Service, database, Payment Adapter/Sandbox Gateway, event broker, Notification Service.
- Invariants: no Confirmed enrollment when tuition conditions are unmet; no double charge for the same action; capacity never exceeds limit.
- Evidence: enrollment ID, sandbox payment status, enrollment status, event ID, trace ID, and test notification.

### Exercise 2 — Choosing Which Tests Should Be E2E

**Scenario:** The team has requirements:

1. 10% discount calculation formula.
2. Order API calls Inventory Service matching schema.
3. Buyer completes purchase and sees the order in history.
4. Authorization function rejects invalid roles.

Classify appropriate test levels and explain.

**Suggested answer:**

- (1) Unit tests for calculation logic, plus boundary cases.
- (2) Contract/integration tests between Order and Inventory.
- (3) E2E because end-to-end verification from buyer to order outcome is needed.
- (4) Unit/component tests for permission logic, supplemented by system/E2E for sensitive access journeys if risk requires.

### Exercise 3 — Investigating an E2E Failure

**Scenario:** An E2E test creates an order, sandbox gateway returns APPROVED, yet the test times out while the order remains PENDING. Logs show the webhook was sent, but there is no trace of updating the order.

State at least four investigation steps and the interim result status to record.

**Suggested answer:**

1. Verify whether the webhook endpoint received the request and how it responded.
2. Check signature, timestamp, event ID, and schema.
3. Check whether consumer/broker received and processed the event; check dead-letter or retries.
4. Cross-check correlation ID, transaction ID, service builds, and configs.
5. Inspect order data and before/after states.

If the test executed yet evidence is insufficient to confirm product vs. environment defect, record INCONCLUSIVE or BLOCKED per cause; do not mark PASS. Once confirmed that a valid webhook was mishandled, log a defect with evidence and traces.

## 18. Self-Check Questions

**Question 1.** What is the core characteristic of E2E testing?  
**Answer:** Evaluating a business journey from start point to final outcome across required components and boundaries of the integrated system.

**Question 2.** Why shouldn't E2E be used to test every boundary value of a pricing function?  
**Answer:** Unit/component tests are faster and isolate pure logic better; E2E should focus on journeys and end-to-end invariants.

**Question 3.** What does a passing E2E test using a payment sandbox prove?  
**Answer:** The journey passed within the tested sandbox environment and behaviors; it does not prove all production gateway conditions.

**Question 4.** Why check both order status and payment transaction?  
**Answer:** UI or responses can report success while stored states and transactions disagree; business invariants must be verified across the system.

**Question 5.** What is a reliable way to wait for an asynchronous event?  
**Answer:** Wait on a meaningful condition with an appropriate deadline, recording final state and traces on timeout; avoid fixed sleeps as evidence.

**Question 6.** When an E2E test FAILS, can we immediately blame the last component in the journey?  
**Answer:** No. Use checkpoints, logs, traces, and data to isolate; the fault may originate from inputs or earlier dependencies.

## Key Takeaways

E2E testing verifies a **complete business journey** from initiating action to the outcome users or systems must receive. Choose journeys by value and risk, define start/end points, basis, invariants, participating components, and observation points.

E2E needs integrated environments, isolated data, and controlled handling of dependencies and async tasks. Keep the suite focused on key journeys; use unit/component tests for detailed logic, contract/integration tests for boundaries, and E2E to verify end-to-end coordination. When tests fail, save checkpoints, correlation IDs, and evidence to isolate; when tests pass, draw conclusions strictly within the conditions actually tested.
