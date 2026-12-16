# Preparing Test Data, Procedures, Tools, and Environments

A test case can be written very clearly yet still fail to produce reliable conclusions if initial data is wrong, the environment lacks dependent services, configurations are on the wrong version, or the runner does not know how to restore state afterward. For example, ordering tests require an in-stock product, an authorized customer, accurate prices and taxes, a payment service in simulated mode, and a way to observe order status after the transaction. If data was modified by a previous run, a test may fail even when the feature works; if live payment is accidentally called, the test can cause unintended side effects.

Therefore, **preparing test data, procedures, tools, and environments** is an essential part of the test process. This work turns a test case into a test that can be executed, repeated, observed, and safely restored. Thorough preparation reduces false results, shortens investigation time, and keeps evidence traceable to specific builds, configurations, and data states.

This lesson belongs to the **Testing Process** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It connects fundamentals of error, defect, and failure; verification and validation; test conditions, test cases, and test procedures; test levels/types; manual/automated testing; defect logging; and risk-based coverage. The focus is answering four practical questions: **what data is needed, in what sequence will it run, which tools will be used, and how must the environment be ready?**

## Learning Objectives

After this lesson, you will be able to:

1. Identify needed test data from the test basis, test conditions, test cases, and risks; distinguish input data, fixtures, initial state, and observational data.
2. Choose appropriate ways to create, load, isolate, clean up, and reuse data; recognize risks around personal data, secrets, consistency, and cross-run interference.
3. Prepare execution procedures covering setup, readiness checks, run order, synchronization, evidence collection, teardown, and handling blockers.
4. Select test tools based on purpose, reliability, integration capability, maintenance cost, and security requirements.
5. Distinguish local, test, integration, staging, and production environments; control configurations, versions, dependencies, permissions, and data across them.
6. Design a complete preparation plan for a multi-service business flow, including fallback plans when environments or dependencies are unavailable.
7. Assess readiness before execution and explain why a `BLOCKED` or `INCONCLUSIVE` case cannot count as `PASS`.

## 1. Four Components to Prepare and Their Relationships

Before a test run, the team must specify:

- **Test data:** values and states needed to trigger behavior, including accounts, records, files, timestamps, permissions, related records, and expected reference data.
- **Test procedure:** how to prepare and run one or more cases, wait for completion conditions, gather evidence, and restore state.
- **Test tools:** means to generate data, send requests, automate, measure, log, analyze, and manage results.
- **Test environment:** hardware, software, configurations, networks, services, baseline data, and access permissions where tests run.

These components depend on one another. Test data may require a seeding tool; the tool needs environment endpoints and credentials; the procedure must know where data is created, how it is checked, and how it is cleaned up.

~~~mermaid
flowchart TD
    A["Test basis, test conditions, risks"] --> B["Design data"]
    A --> C["Design procedures"]
    B --> D["Tools to create / load / observe data"]
    C --> E["Setup - execute - teardown sequence"]
    D --> F["Environment and dependencies"]
    E --> F
    F --> G["Readiness check"]
    G --> H["Test execution"]
    H --> I["Actual, evidence, verdict"]
    I --> J["Cleanup and feedback"]
~~~

Do not treat these four components as a bureaucratic checklist. Every choice must serve a **specific verification objective and risk**. A tax-calculation unit test may only need numeric inputs and a fake clock; an end-to-end ordering test needs multiple services, permissions, inventory, simulated payments, and order traceability.

### 1.1. Start from the Test Case, Not the Tool

Before creating accounts or spinning up environments, read the test case and determine:

1. What object/behavior is being tested?
2. What are the preconditions and initial state?
3. What inputs trigger the behavior? Are there boundary values or negative inputs?
4. Where does the oracle reside: response, UI, records, logs, or metrics?
5. Which dependencies must be real, and which can be simulated?
6. After running, which state must be cleaned up or preserved as evidence?

If **expected results** are unknown or there is no authoritative data source to inspect actuals, clarify those first. Powerful tools cannot compensate for a vague oracle.

## 2. Designing Test Data from Requirements and Risks

**Test data** is not just a handful of form values. It encompasses all data and state influencing outcomes: accounts, roles, linked records, business configurations, file inputs, transaction states, clocks, and dependency data.

### 2.1. Categorizing Data to Prepare

| Data Type | Purpose | E-Commerce Example |
| --- | --- | --- |
| **Input data** | Values submitted directly | Product ID, quantity, shipping address |
| **Precondition / fixture data** | Establish state before testing | `ACTIVE` customer, cart with one item |
| **Reference / master data** | Baseline data for calculations/decisions | Catalog, price lists, taxes, shipping zones |
| **Identity and permission data** | Defines who acts and with what rights | Regular customer, staff, administrator |
| **State / transaction data** | Transaction state before and after action | `DRAFT` order, inventory, payment status |
| **Boundary / negative data** | Trigger boundaries and invalid cases | Quantity 0, exceeding stock, expired promo code |
| **Dependency data** | Serves external services or integrations | Simulated payment gateway responses, tracking IDs |
| **Expected / reference data** | Serves as comparison oracle | Independent total calculation, expected order status |
| **Observability data** | Helps trace an execution run | Request ID, order ID, timestamp, correlation ID |

One value can span categories depending on its role in the test case. For instance, a customer ID is an input, identifies the fixture, and serves as a trace key to find the order.

### 2.2. Building a Data Matrix from Key Dimensions

For checkout, don't test just one customer and one product. List dimensions that alter behavior:

| Data Dimension | Groups / Values to Consider | Risks Detectable |
| --- | --- | --- |
| Account | `ACTIVE`, locked, missing permissions, new customer | Wrong authorization or state handling |
| Product | In stock, out of stock, discontinued, price changed | Overselling or using stale prices |
| Quantity | 0, 1, last stock unit, exceeding stock, large value | Boundary errors and quantity validation |
| Price / money | 0, fractional amounts, large totals, max discount | Rounding bugs, overflow, or sum errors |
| Promo code | Valid, expired, ineligible, already redeemed | Misapplied discount rules |
| Payment | Success, declined, timeout, response lost after processing | Inconsistent orders, duplicate charges |
| Shipping | Supported zone, unsupported zone, changed fee | Wrong fees or accepting invalid addresses |
| Time | Before/after cutoff, end of day, different timezones | Timestamp boundary bugs |

You don't need every combination across every dimension. With 5 dimensions of 4 values each, full combinations grow fast. Use **equivalence partitioning, boundary values, decision tables, pairwise, or risk-based selection** to cut test count while keeping critical interactions. For severe risks like duplicate charges or unauthorized access, never drop key combinations just to reduce count.

### 2.3. Equivalence Partitioning and Boundary Values

Suppose a rule allows ordering integer quantities from 1 up to current stock, capped at 10 items per order. With stock at 5, input groups can be:

| Partition | Representative Value | Expectation Under Assumed Rule |
| --- | ---: | --- |
| Below minimum | 0 | Reject |
| At lower bound | 1 | Accept if in stock |
| Inside valid range | 3 | Accept if in stock |
| Exactly at stock | 5 | Accept, remaining stock hits 0 |
| Exceeds stock | 6 | Reject, stock never negative |
| Exceeds order limit | 11 | Reject even if stock is ample |

Numbers are illustrative. When the order limit differs from stock, test **two independent boundaries**: per-order quantity limit and available stock. Boundary data must align with actual stock at test time; entering 5 without verifying real stock fails to create reliable evidence.

### 2.4. Data for States and State Transitions

Many defects appear only when a record is already in a specific state. Examples:

- Unpaid orders can be canceled.
- Shipped orders cannot transition back to `DRAFT`.
- Used promo codes cannot be applied again if rules forbid it.
- Pending transactions must not display as paid.

When preparing fixtures, know the **current state**, the **triggering event**, and the **expected post-state**. Avoid seeding invalid states directly when testing normal state-transition flows. If testing recovery from corrupt legacy data, document that explicitly as a special test condition.

### 2.5. Time, Timezone, and Locale Data

Dates and times easily cause hard-to-reproduce bugs when components use differing clocks or timezones. You should:

- Use timezone-aware timestamps or clear UTC storage rules.
- Record timezones for business data, environments, and users where relevant.
- Use fake clocks / clock injection in time-logic tests if architecture permits.
- Avoid depending on the test runner's current wall-clock date; use deterministic timestamps.
- Test midnight rollovers, month-ends, leap years, and DST transitions if supported regions apply.
- Record number formats, decimal separators, currencies, and locales when they affect display or math.

A test case can PASS today and FAIL tomorrow if tied to a real clock. Deterministic time data makes results repeatable.

## 3. Data Sources: Authoring, Synthetic Data, Masking, and Live Environments

Not all production data belongs in testing. Pick sources based on representativeness, authorization, sensitivity, reproducibility, and maintenance cost.

### 3.1. Common Strategies

| Strategy | Usage | Advantages | Limitations / Risks |
| --- | --- | --- | --- |
| **Synthetic data** | Generate fake data matching schemas/rules | Safer, controls boundaries and repeatability | May miss real-world distributions/complexity |
| **Fixed fixtures / seeds** | Small datasets with known IDs and states | Easy to repeat, fast, suits unit/integration | Goes stale when schemas or rules change |
| **Factories / generators** | Create records via shared helpers or APIs | Flexible, avoids duplicated setup code | Generators may produce invalid or flaky data |
| **Masked data** | Replace/obscure sensitive fields in authorized copies | Preserves partial structure and realistic distributions | Masking may not prevent re-identification |
| **Anonymized / de-identified data** | Remove or transform identifiers via approved process | Supports analysis with lower risk | Never claim full anonymity without re-identification assessment |
| **Environment snapshot / clone** | Copy state for testing | Reproduces complex datasets | May carry secrets, personal data, or sensitive configs |
| **Production-like synthetic** | Fake data mimicking operational scale and distribution | More realistic load/integration testing | Higher creation, storage, and management cost |

Prefer fake or synthetic data whenever possible. If production data is needed to reproduce an incident, obtain **approved authorization and process**, minimize sensitive fields, and enforce access control, retention limits, and deletion procedures. Never copy personal data, payment details, tokens, or secrets onto personal machines or unauthorized logs.

### 3.2. Masking Does Not Mean Absolute Safety

Replacing a customer's name with "User 001" may be insufficient if address, purchase date, amount, and transaction history still identify that person. Data transformation must consider **linkability and re-identification**, not just hiding one column. Applicable procedures depend on organizational policy and legal obligations.

When verifying fee math, synthetic data is usually superior to live transaction copies. When investigating a complex production bug, request properly sanitized data through approved workflows rather than downloading copies yourself.

### 3.3. Data Quality Rules

A trustworthy test dataset should be:

- **Schema-valid:** data types, key relationships, constraints, and valid states.
- **Relationally complete:** parent/child records, references, ownership, and dependent data stay consistent.
- **Deterministic:** identical seeds and generator versions yield equivalent results for reproduction.
- **Scoped:** contains only data needed for the test goal; avoids bloat that slows or pollutes runs.
- **Labeled and traced:** clear which test case it serves, when created, and by which version.
- **Lifecycle-managed:** clear owner, refresh cadence, expiration, and deletion rules.
- **Free of out-of-scope secrets:** no hardcoded credentials, tokens, or unnecessary personal data.

## 4. Creating, Loading, Isolating, and Cleaning Up Data

### 4.1. Four Common Ways to Create Data

1. **Via UI:** fits E2E and validation testing, but slow and UI-coupled.
2. **Via admin / test APIs:** faster and checks data-creation flows against contracts.
3. **Via factories / fixtures or seed scripts:** efficient for unit/integration and automated pipelines when schemas and permissions are controlled.
4. **Loading authorized snapshots / backups:** helpful for complex relational graphs or scale, but requires security and version control.

Do not write directly to the database to create fixtures if the test aims to verify the write API flow itself. Conversely, if you just need fast background state outside the scope under test, seeding is appropriate. **Setup must avoid bypassing the behavior being verified.**

### 4.2. Seed Data and Fixtures Must Be Reproducible

Example fixture structure:

~~~yaml
# Example fake data description for checkout test; contains no credentials.
fixture: checkout-stock-boundary
version: 1
customer:
  id: test-customer-001
  status: ACTIVE
product:
  id: test-product-010
  price_minor_units: 125000
  available_quantity: 5
cart:
  items:
    - product_id: test-product-010
      quantity: 5
payment:
  mode: SANDBOX
~~~

This is an illustrative structure, not a project-specific schema. When schemas or pricing rules change, version fixtures or factories accordingly. Avoid reusing fixed IDs in shared environments where concurrent tests can overwrite each other.

### 4.3. Isolating Data Between Test Cases

An independent case should create its own or receive a dedicated managed fixture. Methods include:

- Unique namespaces, tenants, schemas, or IDs per test run.
- Separate accounts and records per case where feasible.
- Transaction rollbacks for single-database tests with no external side effects.
- Cleanup APIs or teardowns designed to delete test resources.
- Never sharing one cart or single-use promo code across concurrent runs.
- Timeouts and garbage-collection routines for orphaned resources when pipelines abort.

If a case depends on state from a prior case, document the dependency and order in the procedure. However, for critical tests needing independent investigation, use dedicated fixtures so you don't have to re-run the entire suite to reproduce a bug.

### 4.4. Teardown and State Restoration

Cleanup is not an afterthought. Tests can create orders, hold inventory, send notifications, create files, or kick off async jobs. Failing to clean up causes:

- Subsequent tests reading stale data and falsely failing.
- Inventory or quotas getting exhausted.
- Cloud resources racking up ongoing costs.
- Leftover queue messages disrupting processing order.
- Test records being mistaken for real transactions.

Procedures should specify **idempotent cleanup** if possible: running it multiple times causes no extra errors. For data kept as evidence, record IDs and retention windows; delete per policy once expired.

### 4.5. Avoiding Uncontrolled Real-Time Dependencies

Tests using "unexpired promo code," "recent order," "current stock," or "tomorrow" must define time sources and states. Prevent fixtures from expiring mid-run or being altered by others. You can:

- Set explicit timestamps and control clocks in test environments.
- Give codes generous lifetimes while still testing boundaries with fake clocks.
- Generate fresh data per run.
- Log timestamps, timezones, and before/after states.

## 5. Preparing Executable Test Procedures

A procedure must describe how to execute under specific conditions, not merely repeat the test case's expected results. A complete procedure typically includes **preflight, setup, execution, observation, verdict, and teardown**.

### 5.1. Preflight – Checks Before Starting

Verify:

- Build/commit/tag and configurations match scope.
- Environment and endpoints are right, never pointing at production by mistake.
- Executor has proper permissions; credentials come from approved secret mechanisms.
- Dependent services are in the expected mode (real, sandbox, mock/stub).
- Fixture data is created and verified; no stale records interfere.
- Tools/drivers/agents are compatible with the version under test.
- System clocks, timezones, and fake clocks (if any) are controlled.
- Logging, tracing, request IDs, and evidence storage work.
- Cleanup/recovery mechanisms are defined.

If a mandatory check fails, stop or mark `BLOCKED` per convention; do not continue and report a product `FAIL`.

### 5.2. Setup – Establishing Initial State

Setup can include creating users, products, carts, stock, promotion rules, permissions, reference data, and service states. After setup, **verify the fixture** before running:

~~~text
given customer.status == ACTIVE
and product.available_quantity == 5
and cart.quantity == 5
and payment.mode == SANDBOX
and no existing order for this test_run_id
~~~

This illustrates state verification. If any condition fails, the test cannot run validly. Do not just trust a seed script exit code; verify actual data via observable sources.

### 5.3. Execution – Sequence and Wait Conditions

A good procedure records:

1. Which action is performed, via which UI/API/script.
2. Relevant inputs and IDs.
3. Whether sequence matters; whether any steps must run concurrently.
4. Which completion condition to wait for.
5. How to record statuses on timeouts, retries, or dependency failures.

Avoid fixed sleeps like `sleep(5)` when you can wait for **business conditions**: order reaches `PAID`, message is processed, record exists, or upload completes. When timeouts are still required, set limits grounded in system specs/targets and log actual timings.

### 5.4. Observation – Collecting Evidence at the Right Points

The first response isn't always the final state. Pick suitable measurement points:

| Question | Observation Source |
| --- | --- |
| Did the API accept the request? | HTTP response, error code, request ID |
| Was the order created? | Order ID and record from authoritative data source |
| Was payment recorded? | Sandbox transaction, payment reference, order state |
| Did stock decrease accurately? | Before/after quantities and update logs |
| Was notification sent? | Queue/notification sandbox and delivery status |
| Did users understand the outcome? | Task observation, explanation clarity, and next actions |

Evidence should include timestamp, build, environment, test case ID, and correlation/request ID. Mask sensitive data; retain only what is needed to verify.

### 5.5. Verdict and Teardown

After comparing actual with expected:

- **PASS:** all mandatory criteria match under valid conditions.
- **FAIL:** verified discrepancy against the oracle.
- **BLOCKED:** unable to execute/finish due to missing conditions or dependencies.
- **INCONCLUSIVE:** data exists, but oracle/evidence is insufficient to decide.

After verdict, run cleanup per procedure; if cleanup fails, log it because it may taint later runs. Never mark `PASS` merely because steps finished without errors if expected and actual weren't compared.

## 6. Test Environments: Controlling Where Tests Run

A **test environment** covers infrastructure, OS, runtime, databases, services, networks, configs, accounts, certificates, devices, and baseline data. Results can only be interpreted within the **recorded environment**.

### 6.1. Common Environments

| Environment | Typical Purpose | What to Control |
| --- | --- | --- |
| **Local / developer** | Development, debugging, unit/component tests | Machine differences, mocks, runtime versions |
| **CI / ephemeral test** | Automated per-commit/PR runs, temporary environments | Fast startup, isolation, seeding, cleanup |
| **Integration / test** | Cross-service communication checks | Contracts, endpoints, shared data, dependencies |
| **Staging / pre-production** | Mirrors release config closely, UAT/smoke | Parity, security, fake data, permissions, rollout |
| **Production** | Live system serving real users | Only monitor/check per safety policy; never default to using as a test bed |

Environment names vary across organizations (QA, SIT, UAT, PREPROD). Record the **actual purpose and configuration** rather than relying solely on the label.

### 6.2. Parity with Production

The closer staging matches production in versions, architecture, configs, networking, and dependencies, the more valuable integration/performance evidence tends to be. However, staging doesn't always need production data or identical scale. Pick parity depth by risk:

- Logic tests: small, fast, isolated environments suffice.
- Integration tests: require representative contracts and dependency behaviors.
- Performance tests: load, resource, data, and network configs must closely match targets to be interpretable.
- Security tests: trust boundaries, permissions, and configs must mirror real architecture; testing only mocks misses gaps.
- User validation: devices, usage patterns, and contexts must fit the questions being asked.

Staging differing from production doesn't make results useless, provided you state **what was verified and what cannot yet be inferred**.

### 6.3. Configuration Must Be Managed Like Product Code

Values that commonly cause drift:

- Base URLs, endpoints, and accounts for dependent services.
- Timeouts, retries, payload limits, and concurrency caps.
- Feature flags, tenants, locales, timezones, and units.
- Database, storage bucket, queue, and service-account permissions.
- Sandbox vs. production modes for payments, email, SMS, or shipping.
- Schema, migration, and runtime library versions.

Manage configs via versioned sources, schema validation, and reviews; record config versions per test run. **Never put secrets directly into docs, source code, or logs**; use secret managers or environment variables per organizational policy. Grant only least-privilege access needed for the test.

Non-secret configuration example:

~~~yaml
environment: integration
services:
  order_api: https://order-api.test.invalid
  payment_mode: SANDBOX
  notification_mode: STUB
timeouts:
  request_seconds: 10
  async_completion_seconds: 60
features:
  new_checkout: true
~~~

`.invalid` endpoints are placeholder addresses for illustration, not real services. Never place internal URLs or credentials into shared documentation without authorization. Timeout settings must align with test objectives rather than being blindly copied across environments.

### 6.4. Version Control and Consistency

To reproduce a result, record:

- commit/build/image tag or release identifier;
- database schema and migration version;
- tool, browser/driver, or runtime versions where impactful;
- applied configs/feature flags (excluding secrets);
- data fixture/generator version;
- real vs. mock/stub dependencies and contract versions;
- execution timestamp and environment health.

If two nodes run differing configs, defects may appear on only a fraction of requests. Check for **configuration drift** and rollout status instead of inspecting only one node.

### 6.5. Environment Isolation and Unintended Side Effects

Shared environments are prone to interference from other tests or developers:

- Two tests modifying the same product's stock simultaneously.
- One test deleting an account another test is actively using.
- Queues holding stale messages.
- Background jobs continuing after a test finishes.
- Payment services accidentally pointing to live endpoints.

Solutions include dedicated namespaces, run-ID-scoped data, controlled resets, external-service sandboxes, quotas, and least-privilege permissions. When isolation isn't possible, procedures must define run order, time windows, and coordination with environment owners.

## 7. Selecting and Managing Test Tools

Tools are instruments for generating and collecting evidence, not ends in themselves. Choose tools based on **the test question, test object, integration fit, and operating cost**.

### 7.1. Tool Categories and Suitable Tasks

| Tool Category | Work Supported | Example Capabilities Needed |
| --- | --- | --- |
| **Test management** | Manage conditions, cases, runs, defects, traceability | Stable IDs, history, requirement/risk links |
| **API client / HTTP tool** | Send requests, inspect responses, auth, contracts | Versioned collections, env variables, evidence export |
| **UI automation** | Execute repetitive UI journeys | Stable locators, condition-based waits, screenshots/traces |
| **Unit / integration frameworks** | Fixtures, assertions, mocks, test lifecycle | Setup/teardown, parallelization, reporting |
| **Data generation / seeding tools** | Create valid, boundary, and complex relational data | Deterministic seeds, schema-aware, cleanup |
| **Database / queue inspectors** | Inspect states and messages | Proper read access, scoped queries, data masking |
| **Mock / service virtualization** | Simulate dependencies or hard-to-reproduce cases | Configurable responses, controlled errors/timeouts |
| **Performance / load tools** | Generate load, measure latency and throughput | Load profiles, percentiles, resource metrics |
| **Security tools** | Static analysis, dependency, dynamic/security checks | Actionable reports, clear scope |
| **CI/CD and observability** | Automated runs, artifact storage, logs, metrics, traces | Tie results to commits/builds and alerts |

Specific product names evolve. Prioritize capabilities, architectural fit, licensing, security, support, and team skills.

### 7.2. Tool Selection Criteria

1. **Goal fit:** can the tool measure what needs checking?
2. **Reliability:** are outputs stable, transparent, and reproducible?
3. **Integration:** does it plug into CI, test management, logging, and issue tracking?
4. **Security / permissions:** how are credentials, data, logs, and artifacts stored? Does it meet policy?
5. **Maintainability:** are scripts, selectors, fixtures, and reports easy to update when the product changes?
6. **Total cost:** licenses, infra, learning curve, maintenance, execution time, and flakiness overhead.
7. **Scalability and collaboration:** parallel execution, access controls, history, and evidence sharing.

Never pick a tool merely for popularity or feature count. A simple API client may suffice for manual contract checks; a heavy automation framework may not pay off for rare, fast-changing tasks.

### 7.3. Mocks, Stubs, and Service Virtualization

Simulating dependencies helps test hard-to-control cases:

- Payment gateway returning success, decline, timeout, or dropped response.
- Shipping service returning changed rates or unsupported zones.
- Emails/SMS routed to a fake sink instead of real users.
- Storage returning write failures mid-transaction.

Yet mocks have limits: they respond to scripted expectations while real services may have differing contracts, timeouts, or errors. Therefore:

- Use mocks for unit tests and deliberate fault injection.
- Use contract tests to verify component interfaces.
- Use integration tests with real/sandbox dependencies for critical risks.
- Clearly note in reports what was simulated versus genuinely integrated.

Never conclude "production payments work" based solely on tests running against a mock returning `SUCCESS`.

### 7.4. Versioning Tools and Scripts

Browser drivers, runtimes, assertion libraries, or plugins can alter behavior. You should:

- Pin dependency versions appropriately in CI environments.
- Review test script changes like production code.
- Assign owners for shared suites, fixtures, and tooling.
- Store reports/artifacts linked to commits/builds.
- Upgrade on schedule; avoid unannounced upgrades mid-regression when reproducibility matters.
- Monitor flaky tests and run durations to improve reliability.

## 8. Readiness: Verifying Everything Is Ready Before Running

A good procedure includes a **readiness check** to separate product issues from setup failures.

### 8.1. Readiness Checklist

| Category | Verification Question | If Unmet |
| --- | --- | --- |
| **Scope** | Do test item, build, and test cases match the objective? | Clarify scope/version |
| **Oracle** | Do expected results have a source, version, and approver? | `BLOCKED`/`INCONCLUSIVE`; clarify first |
| **Data** | Are fixtures valid, relationally complete, isolated from other tests? | Recreate or isolate |
| **Permissions** | Do accounts have proper rights without excessive scope? | Grant least-privilege rights per workflow |
| **Environment** | Are endpoints, DB, queues, storage, and dependencies right? | Fix readiness or halt |
| **Config** | Are feature flags, timezone, timeouts, and sandbox mode right? | Verify and record config |
| **Tools** | Are driver/framework versions compatible? | Restore pinned toolchain |
| **Observability** | Are request IDs, logs, traces, and evidence storage active? | Enable required mechanisms before running |
| **Safety** | No accidental live calls or unauthorized sensitive data? | Halt until controlled |
| **Cleanup** | Are fixture, message, file, and resource cleanups ready? | Add teardown or owner |

### 8.2. Separating Unready Environments from Product Defects

Suppose the login API returns 503 because the test database is stopped. If a test case checks discount math, it **has not run validly**; mark `BLOCKED` due to environment. If the database is healthy yet the API returns contract-violating data, that may be a `FAIL`.

However, if the test objective itself is **resilience when the database stops**, 503 may be the actual result to evaluate. Status does not hinge solely on status codes; it depends on **test objective, planned conditions, and the oracle**.

### 8.3. Conceptual Automated Preflight

~~~text
assert build.version == expected_build
assert environment.name == "integration"
assert payment.mode == "SANDBOX"
assert test_database.is_reachable()
assert test_storage.is_reachable()
assert fixture.customer.status == "ACTIVE"
assert fixture.product.available_quantity == 5
assert evidence_sink.is_ready()
assert cleanup_handler.is_configured()
~~~

This is pseudocode illustrating the concept, not an executable script. Preflight must never print secrets or query out-of-bounds data. When a setup assertion fails, report clearly **which condition is unready** so the owner can fix it.

## 9. End-to-End Example: Preparing Ordering and Sandbox Payment Tests

Suppose an e-commerce system has this flow:

1. Customer picks product and quantity.
2. System checks stock, price, and promotions.
3. Customer confirms the order.
4. Sandbox payment service processes the transaction.
5. System updates order status and inventory.

The team wants to mitigate risks: **overselling**, **wrong totals**, **marking orders paid without a transaction**, and **retries creating duplicate charges**.

### 9.1. Basis and Data to Prepare

Illustrative rules:

- Product `P-100` costs **125,000 VND** with stock **5**.
- Each order cannot request more than available stock.
- Flat shipping fee **20,000 VND** for the test delivery zone.
- `SAVE10` discounts 10% off item subtotal, capped at **50,000 VND**; shipping is not discounted.
- Orders transition to `PAID` only after sandbox confirms transaction success.
- Resending the same payment request with a valid idempotency key creates no second successful charge.

These rules serve the example. Real systems must confirm rounding rules, when stock is reserved/decremented, how stock releases on payment failure, and error codes before detailing expected results.

Basic fixtures:

| Entity | Data | State to Verify |
| --- | --- | --- |
| Customer | `C-TEST-01` | `ACTIVE`, authorized to order |
| Product | `P-100`, 125,000 VND | `ACTIVE`, `available_quantity = 5` |
| Promotion | `SAVE10` | `ACTIVE`, unexpired, valid zone |
| Address | `ADDR-TEST-01` | In test delivery zone, no real personal data |
| Payment | Sandbox account/reference | Calls simulated environment only |
| Order | None exists for run ID | No leftover orders causing noise |

### 9.2. Scenario Test Data Matrix

| Test ID | Data Condition | Objective |
| --- | --- | --- |
| `TC-ORD-01` | Qty 1, stock 5, no code | Basic order and total calculation |
| `TC-ORD-02` | Qty 5, stock 5 | Order exact remaining stock |
| `TC-ORD-03` | Qty 6, stock 5 | Reject exceeding stock; no negative stock |
| `TC-ORD-04` | Qty 2, valid `SAVE10` | Exact 10% item discount, shipping excluded |
| `TC-ORD-05` | Expired `SAVE10` | Promo not applied per rules |
| `TC-ORD-06` | Sandbox declines payment | Order does not transition to `PAID` |
| `TC-ORD-07` | Sandbox succeeds but response drops; client retries same key | No duplicate charge created |
| `TC-ORD-08` | Inventory service times out after order confirmation | Verify state and recovery per contract |

`TC-ORD-08` requires clarifying transaction design and stock reservation policy. Never assume stock must decrement or restore immediately if business rules haven't locked that behavior.

### 9.3. Independent Expected Calculation

For `TC-ORD-04`: quantity 2, price 125,000 VND each:

~~~text
goods_total = 2 × 125,000 = 250,000 VND
discount = min(10% × 250,000, 50,000) = 25,000 VND
shipping = 20,000 VND
expected_total = 250,000 - 25,000 + 20,000 = 245,000 VND
~~~

Compute expected values from approved rules rather than calling the product's own pricing function. If rounding applies, apply it independently and document it.

### 9.4. Environment and Tools

| Component | Preparation | Readiness Check |
| --- | --- | --- |
| Order API | Designated build, integration endpoint | Health/readiness and version |
| Inventory service | Test database, stock fixture | Query `P-100` and confirm stock equals 5 |
| Pricing / promotion | Price table and test codes | Accurate prices/codes, validity, and zones |
| Payment gateway | Sandbox, authorized credentials per workflow | Verify `SANDBOX` mode, never production |
| Shipping | Mock or test-zone sandbox | Returns flat 20,000 VND per fixture |
| Database / queue | Compatible schema/migrations | Connectivity, queue state, logs/traces |
| Test tools | API client/framework, data factory, reporting | Pinned versions, active evidence sink |

### 9.5. Illustrative Procedure for `TC-ORD-07`

**Objective:** verify retrying with the same key creates no second successful payment charge.

1. Create isolated namespace/test run; prepare customer `C-TEST-01`, valid cart, stock, and test address.
2. Verify payment is in sandbox mode, fresh idempotency key, no pre-existing order/payment record for run ID.
3. Submit order/payment request per contract; use sandbox mechanism simulating successful processing while dropping client response.
4. Resubmit identical request with **same idempotency key and payload** per contract.
5. Wait for terminal transaction state; inspect both responses, payment reference, order ID, count of successful charges, and order status.
6. Compare to oracle: same payment intent has exactly one successful charge; order and payment reference match contract.
7. Save evidence with request IDs, timestamps, build, and sandbox config; mask tokens/credentials.
8. Clean up order, sandbox payment, fixtures, and related records via authorized APIs/workflows.

If the sandbox cannot simulate "processed but response lost," the test is `BLOCKED` or `INCONCLUSIVE` depending on what ran and what evidence is missing. Never declare retry safe solely because two consecutive requests both returned success.

### 9.6. Investigating Wrong Results

If an order shows `PAID` without a payment reference, check:

- Were sandbox mode and endpoint right?
- Did the gateway response genuinely report success?
- Does the correlation ID link request, order, and payment?
- Was a transaction created while an observation query lagged due to eventual consistency?
- Did the test fixture accidentally reuse an old order?
- Did expected results accurately reflect the contract's status-update timing?

Never blame "payment service broken" from the UI alone. Collect evidence across boundaries and verify authoritative data sources.

## 10. Preparing for Different Test Types

Each test type demands distinct data, tools, and environments.

| Type / Level | Data | Tools | Environment |
| --- | --- | --- | --- |
| **Unit** | Small inputs, boundaries, fake values | Unit frameworks, assertions, clock mocks | Local/CI, isolated |
| **Component** | Schema-aligned component fixtures | Component harnesses, stubs | Lightweight environment with controlled dependencies |
| **API / contract** | Valid/invalid payloads, test tokens/roles | API clients, schema/contract checkers | Integration/test endpoints |
| **Integration** | Related records, cross-service state | Test frameworks, DB/queue inspectors, virtualization | Required real services or sandboxes |
| **System / E2E** | Accounts, business data, end-to-end flows | Browser/mobile automation, APIs, observability | Realistic staging/pre-production |
| **Performance** | Representative scale and distribution data | Load generators, profilers, monitoring | Infrastructure sized for meaningful load/config |
| **Security** | Roles, fake sensitive data, safe attack inputs | Static/dynamic scanners, proxies, manual tools | Authorized environments with clear boundaries |
| **Usability / validation** | Accounts and tasks close to user context | Prototypes, consented recording/observation | Labs, simulations, or controlled real contexts |
| **Recovery / resilience** | Pre-fault state, snapshots, recovery data | Fault injection, logs/traces, backup tools | Isolated environment with rollback capability |

Do not reuse one dataset or environment for every test. Use small deterministic data for unit tests; large realistic distributions for performance; dual-role accounts for security; and appropriate participants with realistic tasks for validation.

## 11. Handling Preparation Failures and Anomalies

### 11.1. Bad Fixture Data

**Symptom:** expected says stock 5 but query shows 4; tests flake inconsistently across runs.

**Handling:**

1. Stop judging the product for that case.
2. Verify fixture, seed source, record links, and run ID.
3. Rebuild state independently, logging actual setup.
4. Re-run per procedure; preserve the bad-setup event if it affected evaluations.

### 11.2. Unstable Environments

**Symptom:** intermittent API availability, delayed queues, database restarts, configuration mismatch on one node.

**Handling:** log timestamps, build, node, request IDs, and dependency health; verify readiness/health endpoints; separate infra errors from product failures per test objective. Never raise timeouts indefinitely just to turn tests green.

### 11.3. Broken Tools or Scripts

**Symptom:** assertion reads wrong field, incompatible browser driver, cleanup script deletes active fixtures, mock diverges from contract.

**Handling:** check toolchain versions, logs, actual inputs, independent expected results, and setup/teardown behavior. Test scripts are software that require review and maintenance.

### 11.4. External Services Unavailable

**Symptom:** payment sandbox or shipping API under maintenance.

**Handling:** if real dependency integration is the test target, mark `BLOCKED` and follow recovery plans; if testing internal logic, authorized service virtualization may be used while explicitly reporting evidence limits. Never convert an integration case into a unit test without updating reporting scope.

### 11.5. Exposed Sensitive Data or Configs

If logs, screenshots, or fixtures expose secrets or personal data:

- Halt sharing artifacts and trigger organizational data-incident protocols.
- Restrict access, retain audit trail, and notify designated owners.
- Rotate/revoke secrets per policy.
- Sanitize authorized copies and fix pipelines to prevent recurrence.

Never post sensitive content into public bug reports or unapproved channels.

## 12. Recording Evidence and Ensuring Reproducibility

A test result only holds value when others know **what ran, where, with what data, and what was observed**.

### 12.1. Minimum Test Run Metadata

| Field | Meaning |
| --- | --- |
| Test run ID / test case ID | Run and case identifiers |
| Build / commit / version | Tested product identifier |
| Environment / config version | Execution host and non-secret config |
| Test data fixture / seed version | Dataset and generation method |
| Tool / framework version | Impactful tool versions |
| Start / end timestamps and timezone | Execution timing |
| Actor / role | Test account/role (never passwords/tokens) |
| Request / correlation / order ID | Links across data/log layers |
| Expected / actual / verdict | Basis and outcome |
| Evidence reference | Protected logs, traces, responses, screenshots, or artifacts |
| Cleanup status | Whether data/resources were cleaned up |

### 12.2. Short Run Report Example

~~~text
Test run: RUN-2026-ORD-007
Case: TC-ORD-07 – payment retry with identical idempotency key
Build: B-2026.12.14
Environment: integration, payment SANDBOX
Fixture: checkout-stock-boundary v1, namespace RUN-2026-ORD-007
Tool: API test framework pinned in pipeline
Precondition: customer ACTIVE, valid cart, no existing order/payment
Action: send request; simulate dropped response; retry identical key/payload
Expected: one successful charge and one consistent order state
Actual: record response, payment reference, order ID, and terminal state
Verdict: PASS / FAIL / BLOCKED / INCONCLUSIVE
Evidence: request IDs, trace, sandbox records with sensitive data masked
Cleanup: complete / incomplete, owner, and reason
~~~

This does not replace a bug report. On `FAIL`, open an issue with reproduction steps, expected/actual, impact, and evidence; on `BLOCKED`, record missing prerequisites and recovery owner.

## 13. Connection to the Test Process and Risk Management

Preparation is not a one-off task. When requirements, builds, schemas, or risks shift, data, procedures, tools, and environments may need updates.

### 13.1. Preparation and Execution Cycle

~~~mermaid
flowchart TD
    A["Read test basis, cases, and risks"] --> B["Design fixtures / data"]
    B --> C["Select procedures and tools"]
    C --> D["Build and configure environment"]
    D --> E["Preflight and verify setup"]
    E --> F{"Ready?"}
    F -- "No" --> G["Remediate or mark BLOCKED"]
    G --> D
    F -- "Yes" --> H["Execute and observe"]
    H --> I["Compare actual vs. expected"]
    I --> J["Save evidence, log defects/risks"]
    J --> K["Teardown, reset, update fixtures"]
~~~

### 13.2. Prioritizing Preparation by Risk

| Risk | Priority Preparation | Evidence to Secure |
| --- | --- | --- |
| Duplicate charges | Idempotency keys, sandbox dropping responses, transaction states | Payment reference, successful charge count, order state |
| Overselling | Boundary stock fixtures, two concurrent requests, observable DB/transactions | Before/after stock, confirmed order count |
| Data leak | Two accounts with distinct owners, accurate tokens/roles, direct API calls | Responses exclude unauthorized data |
| Wrong totals | Prices, fees, taxes, promos, and independent oracle | Price breakdown components, stored order |
| Config bugs | Build/config version, endpoints, feature flags, and timezone | Effective config values, node, and timestamp |
| Unusable in real context | Representative devices, networks, users, and tasks | Task outcomes, feedback, sample limits |

For severe-impact risks, data and tool setup costs more effort but is necessary for strong evidence. Never degrade quality by skipping fixtures, using bad data, or running in unsuitable environments just to hit test counts.

### 13.3. When Requirements Change

For instance, if stock limits or fee formulas change:

- Identify affected fixtures, generators, and expected results.
- Locate test cases/procedures using old data.
- Version updates and record the new baseline.
- Re-run impacted risk cases; never edit historical run outcomes.
- Verify environment and schema match the new build.

Tracing requirements → conditions → cases → procedures → fixtures/tools/environments speeds up impact analysis when changes occur.

## 14. Practical Pre-Cycle Checklist

### Data

- [ ] Does data trace directly to test conditions, cases, and risks?
- [ ] Are required partitions, boundaries, negative cases, states, and relationships covered?
- [ ] Are fixtures reproducible, versioned, and verified before running?
- [ ] Is personal/sensitive data handled per authorization and policy?
- [ ] Are concurrent cases isolated without interfering shared resources?
- [ ] Are cleanup, reset, and aborted-run garbage collection defined?

### Procedures

- [ ] Are preflight, setup, execution, observation, verdict, and teardown present?
- [ ] Are ordering, synchronization points, timeouts, and completion rules clear?
- [ ] When setup/dependencies fail, is `BLOCKED` vs. `INCONCLUSIVE` clear?
- [ ] Does evidence include IDs, timestamps, and proper observation sources?

### Tools

- [ ] Do tools fit objectives with controlled versions?
- [ ] Are scripts/fixtures reviewed and assigned owners?
- [ ] Are mocks/stubs documented; do real-dependency risks have real integration tests?
- [ ] Are credentials and artifacts protected?

### Environment

- [ ] Are build, schema, endpoints, timezone, feature flags, and configs accurate?
- [ ] No accidental production pointers; payment/email/SMS pointed to sandboxes or sinks?
- [ ] Are dependencies, DB, queues, storage, and observability ready?
- [ ] Are differences from production documented to bound conclusions?
- [ ] Are isolation, rollback, and owners defined for environment anomalies?

### Results and Risks

- [ ] Were expected results derived from trustworthy oracles before execution?
- [ ] Are `PASS`/`FAIL`/`BLOCKED`/`INCONCLUSIVE` used accurately?
- [ ] Is evidence sufficient for reproduction and investigation?
- [ ] Are untested high-priority risks disclosed?
- [ ] Is teardown complete or assigned an owner?

## 15. Practice Exercise: Preparing Order Refund Tests

An e-commerce system supports refunding paid orders. Assumed business rules:

- Only `PAID` orders qualify for refunds.
- Total refunded amount cannot exceed net paid amount minus prior refunds.
- Each refund request has its own refund ID.
- When the payment provider confirms completion, the system updates refunded total; when declined, refunded total must not increase.
- Resending the same request with a valid idempotency key creates no duplicate refund.

The team must test risks: over-refunding, duplicate refunds after timeout, refunding unpaid orders, and UI state diverging from stored data.

### Tasks

1. List data and states to prepare for a successful refund case and a provider-declined case.
2. Propose at least four test conditions.
3. Choose a data generation strategy and explain why raw production data should not be used directly.
4. Specify tools and environments suited for testing post-timeout retries.
5. Write preflight/setup/execute/observe/teardown steps for one case.
6. If the sandbox cannot simulate "refunded but response lost," what should be concluded?

### Guided Solution

**1. Data:**

- Order `O-TEST-01` in `PAID` status, 500,000 VND paid, 0 refunded.
- Order `O-TEST-02` in `PAID` status, 200,000 VND previously refunded out of 500,000 VND paid.
- Order `O-TEST-03` in `CREATED`/`UNPAID` status.
- Authorized staff account and unauthorized account.
- Payment sandbox able to return `SUCCESS`, `DECLINED`, `TIMEOUT`; needs dropped-response simulation for retry tests.
- Dedicated fixture IDs/seeds per run, containing no real customer data.

**2. Test Conditions:**

| ID | Condition |
| --- | --- |
| `CT-REF-01` | Only `PAID` orders are eligible for refunds |
| `CT-REF-02` | Cumulative refunded amount never exceeds paid amount |
| `CT-REF-03` | Provider decline leaves refunded amount unchanged |
| `CT-REF-04` | Retry with identical idempotency key creates no duplicate refund |
| `CT-REF-05` | UI/API state matches confirmed refund records |

**3. Data strategy:** prefer synthetic fixtures to craft exact boundary amounts and states without bringing real financial/personal info into test environments. If reproducing production incidents is required, use data sanitized via approved workflows with re-identification assessment.

**4. Tools / environment:** API test framework, payment sandbox with fault simulation, authorized read-only DB/transaction inspector, logs/traces, and test management. Integration environment must verify sandbox mode, proper idempotency config, and isolated data.

**5. Suggested procedure:**

1. **Preflight:** verify build, endpoints, sandbox mode, credentials via secret manager, DB/queues, and evidence sink.
2. **Setup:** create 500,000 VND `PAID` order, verify zero existing refunds; generate unique idempotency key and run ID.
3. **Execute:** send 200,000 VND refund request; configure sandbox to succeed while dropping response; resend identical key/payload.
4. **Observe:** wait for terminal state; inspect responses, refund ID, payment reference, and total refunded from authoritative source; confirm exactly one refund.
5. **Verdict:** compare expected vs. actual; `FAIL` if two refunds or total exceeds paid; `BLOCKED` if setup fails; `INCONCLUSIVE` if terminal state cannot be verified.
6. **Teardown:** delete fixtures/sandbox refunds via authorized mechanisms, store masked evidence, confirm zero lingering test resources.

**6. If the sandbox cannot simulate dropped responses:** retry testing lacks required evidence; mark `BLOCKED` if unrunnable or `INCONCLUSIVE` if partially run without observation. Approved service virtualization can test client/API logic, while explicitly documenting that it **does not replace** real/sandbox provider integration proof. Never conclude retry safety solely from standard decline or success tests.

## 16. Common Preparation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Sharing one dataset across all tests | Interference, collisions, hard to reproduce | Dedicated fixtures, namespaces/run IDs, lifecycle control |
| Only checking seed script exit success | Actual data may be wrong or miss relations | Verify fixture state before running |
| Pulling raw production data casually | Privacy, secret, and compliance exposure | Synthetic/masked data per approved process |
| Using mocks for all integrations | Misses contract drift or live service errors | Pair contract tests with real/sandbox integration per risk |
| Omitting build/config metadata | Cannot reproduce defects by version | Attach metadata to every test run |
| Fixed multi-second sleeps | Flakiness or reading state prematurely | Wait on business conditions; grounded timeouts |
| Skipping cleanup | Stale data triggers false fails and resource leaks | Idempotent teardown, tracked cleanup |
| Sharing accounts across parallel tests | Cross-test permission/state mutations | Dedicated accounts/namespaces |
| Pointing at real endpoints by mistake | Unintended real-world impact | Preflight sandbox check, allowlists, least privilege |
| Assuming staging mirrors production identically | Conclusions outrun evidence | State differences and inference limits |
| Raising timeouts to turn tests green | Masks performance or dependency bugs | Compare against agreed thresholds; investigate |
| Logging full payloads/secrets | Sensitive data exposure | Redaction, access control, controlled retention |

**Takeaway:** data preparation crafts the right scenario; procedures keep execution ordered and repeatable; tools drive control and evidence capture; environments provide execution context. A test is trustworthy only when **fixtures are right, oracles clear, configs controlled, dependencies understood, observability strong, and cleanup safe**. Whenever readiness falls short, record `BLOCKED` or `INCONCLUSIVE` rather than manufacturing false `PASS`/`FAIL` verdicts.
