# Why a Fixed Ratio of Unit, Integration, and E2E Tests Does Not Fit Every System

> **Learning Objectives:** After this lesson, learners can (1) distinguish the objectives and evidence scope of unit tests, integration tests, and end-to-end tests; (2) explain why a fixed test count ratio does not fit every architecture and business domain; (3) analyze how failure modes, risk, dependency boundaries, data, state, and observability influence test-level selection; (4) balance feedback latency, execution cost, maintenance effort, and defect-detection value; (5) propose test portfolios for monoliths, microservices/event-driven systems, fintech, IoT/embedded, data/ML, and frontend applications; (6) allocate tests by behavior and risk rather than chasing a percentage target; (7) use risk and evidence matrices to detect gaps or duplication; and (8) re-evaluate allocation as architecture, load, product scope, or operational costs evolve.

This lesson belongs to the **Scope Balance** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, test levels, and test types to test case design, data and environment preparation, manual vs. automated test selection, defect reporting, and risk-based coverage evaluation. This lesson focuses on deciding allocation across **unit**, **integration**, and **end-to-end (E2E)** tests: no single universal percentage fits every system because architectures differ in boundaries, failure modes, data, costs, and risk profiles.

## 1. Test Ratios Are Not a Quality Target

Many popular guides illustrate a test portfolio as a pyramid: many unit tests, fewer integration tests, and very few E2E tests. That image is helpful for reminding teams to favor fast, isolated, easily diagnosable tests. However, it is not an arithmetic formula forcing every project to hit a ratio like 70/20/10 or 80/15/5.

When two systems have different architectures, business domains, and failure modes, enforcing the same ratio can produce an unbalanced portfolio:
- a transaction-processing system may need many integration tests to verify transactions, constraints, and consistency;
- a pure computation library may be protected primarily by unit tests with extensive property and boundary cases;
- a microservices platform may need contract tests and integration tests at service boundaries;
- an IoT device may require testing on real hardware or hardware-in-the-loop;
- an application with critical user flows may need a small, carefully chosen E2E suite.

**The goal is not achieving an attractive ratio. The goal is obtaining credible evidence for critical failure modes with sustainable feedback times and costs.**

### 1.1. Clarify What the Ratio Actually Measures

The phrase "unit/integration/E2E ratio" can mean several things:
- ratio by number of test cases;
- ratio by lines of code or modules tested;
- ratio by execution runtime;
- ratio by engineering hours spent designing and maintaining tests;
- ratio by number of risks or behaviors covered;
- ratio by execution frequency in CI and before release.

These denominators are not interchangeable. One E2E test may run for 4 minutes, while one unit test runs in a few milliseconds. One database integration test may take significant setup effort yet guard a vital invariant. Thus, 10% E2E test cases can account for the vast majority of suite runtime.

When reporting distribution, specify whether you are counting test cases, runtime, effort, or risk coverage. Never cite a percentage without its denominator and context.

### 1.2. Test Levels Describe Inspection Scope, Not Value

Unit, integration, and E2E are common testing scopes. By themselves, they do not tell you:
- whether expected results are accurate;
- whether critical risks are checked;
- whether assertions are strong enough;
- whether data is representative;
- whether tests are stable.

A suite of 1,000 unit tests checking only getters or implementation details may provide less evidence than a small suite verifying business invariants, transactions, and critical journeys.

## 2. Understanding Unit, Integration, and E2E Properly

Before allocating tests, the team must agree on what each type verifies. Naming conventions vary across organizations, so define them by actual boundaries and dependencies.

### 2.1. Unit Tests

A unit test checks a unit of logic in isolation—typically a function, class, or small module. External dependencies may be replaced by fakes, stubs, or mocks when the objective is verifying the unit's logic.

Usually well suited for checking:
- business rules;
- calculations;
- validation;
- state transitions;
- decision tables;
- boundary conditions;
- deterministic error handling;
- invariants verifiable from inputs and outputs.

Strengths:
- runs fast;
- defects are usually easy to localize;
- input data is easy to control;
- easy to run frequently;
- low environment cost.

Limitations:
- does not prove a real database executes queries properly;
- does not prove a message broker delivers messages properly;
- does not prove HTTP serialization or deployment configuration is correct;
- test doubles can drift from real dependency behavior;
- tests coupled tightly to private implementation can impede refactoring.

Example: testing a shipping fee function with inputs `499,999`, `500,000`, and `500,001` VND. The unit test verifies the rule at the boundary; it does not verify the transaction writing the order and payment to the database.

### 2.2. Integration Tests

An integration test verifies collaboration between two or more components, or tests one component with real technology/dependencies at a chosen boundary.

Examples:
- repository with a real database;
- producer and consumer with a broker;
- HTTP adapter with a contract-compliant mock server;
- service with a cache;
- serialization/deserialization;
- transactions and rollbacks;
- provider error mapping;
- authentication middleware with a test identity provider.

Integration tests may use some real components while substituting others. State clearly which dependencies are real and which are test doubles.

Strengths:
- catches boundary defects;
- exercises semantics of databases, protocols, queues, or frameworks;
- verifies actual transactions, mappings, and serialization;
- detects failure modes invisible to unit tests.

Limitations:
- slower and more resource-intensive than unit tests;
- requires setup, fixtures, and cleanup;
- more sensitive to environment issues;
- failures can involve multiple components;
- diagnosis can become difficult if too many real dependencies are included at once.

Example: testing a repository with real PostgreSQL to verify a unique constraint prevents two bookings from claiming the same slot. Mocking the repository in a unit test cannot prove the database constraint works.

### 2.3. End-to-End Tests (E2E)

An E2E test verifies a user journey or business flow spanning multiple components from an entry point close to the user or caller through to final outcomes. Depending on architecture, it may traverse UI, API gateway, services, databases, and integrated dependencies.

Usually well suited for checking:
- critical user flows;
- components deployed together;
- wiring, routing, and configuration;
- cross-boundary behavior;
- final outcomes and side effects of a workflow.

Strengths:
- evidence close to real-world usage;
- detects wiring and configuration defects;
- verifies the end-to-end business journey;
- aligns naturally with acceptance criteria.

Limitations:
- typically slowest;
- multiple dependencies and states introduce noise;
- failures are harder to localize;
- requires data and account lifecycle management;
- prone to flakiness from timing, UI, or networking;
- high maintenance cost if overly detailed.

Example: creating an order from the UI, paying via sandbox, receiving confirmation, and verifying the order reaches `paid` status. E2E proves the integrated journey in that environment; it does not replace unit tests for every discount formula.

### 2.4. Contract Tests as Boundary Evidence

Contract tests verify compliance of providers and consumers against an agreed contract. They complement unit, integration, and E2E tests by checking:
- what requests/responses the consumer expects;
- what schemas and semantics the provider supports;
- what fields, versions, and compatibility guarantees events hold.

In independently deployed services, contract tests catch incompatibilities faster than broad E2E tests. However, contract tests do not prove full deployment or end-to-end workflows.

## 3. Why No Fixed Ratio Fits Every Architecture

The right distribution depends on where behavior is decided, where failures can arise, and how credible evidence is produced.

### 3.1. Architecture and Component Boundaries

A monolith may contain domain modules calling each other in-process. A microservices system has numerous network boundaries, schemas, retries, timeouts, and independent versions. An embedded application has boundaries among firmware, sensors, and hardware.

Applying the same fixed ratio indiscriminately:
- a monolith might create excessive E2E tests across a single deployment when domain rules could be tested quickly as units;
- microservices might lack contract and integration tests if teams only chase unit test counts;
- embedded systems might miss hardware defects if code is only tested on developer workstations.

Identify real architectural boundaries rather than merely counting packages or repositories.

### 3.2. Different Failure Modes

A failure mode is a way a system can fail or violate requirements. Examples:
- wrong condition at a threshold;
- transaction failing to roll back;
- incompatible schema;
- message processed twice;
- request timeout after commit;
- cache returning stale data;
- race condition under two concurrent requests;
- device reading a sensor inaccurately;
- prediction model drifting for a data subgroup.

Each failure mode requires suitable evidence. Unit tests excel at conditions and algorithms; integration tests excel at transactions and protocols; E2E excels at workflows and wiring. One failure mode may require multiple complementary layers.

### 3.3. Feedback Latency and When Results Are Needed

The farther a test runs from the developer feedback loop, the higher the cost of detection and repair can grow:
- unit tests typically run on every change;
- integration tests may run per component or pull request;
- broad E2E suites may run on staging or on a schedule;
- performance, resilience, and hardware tests may require specialized environments.

Not every test has to run on every commit. Yet tests for severe failure modes must execute before the relevant release decision point.

### 3.4. Execution and Maintenance Costs

Cost is more than runtime. Factor in:
- environment provisioning;
- data seeding/reset;
- licenses and runners;
- secret management;
- failure triage;
- flaky tests;
- browser/driver upgrades;
- updating tests when UI/APIs change;
- ownership and operational capacity.

Adding E2E tests solely to match a target ratio can cause runtime and maintenance to surge without a proportional gain in new evidence.

### 3.5. Data and State

Different test levels differ in how easily they construct and isolate state:
- unit tests usually build inputs in memory;
- integration tests require databases, queues, or filesystems;
- E2E tests may create users, orders, payments, and notifications.

If test data is hard to reproduce, uses shared state, or lacks safe cleanup, integration/E2E suites can turn flaky. Conversely, if failures lie in transaction or constraint semantics, fake unit-test data will not suffice.

### 3.6. Dependency Boundaries and Control

A dependency may be:
- in the same process;
- a team-owned database;
- an internal service owned by another team;
- an external provider;
- a device or piece of hardware;
- an unchangeable legacy system.

Level of control shapes testing approach:
- stable boundary with a contract: contract tests;
- critical technology semantics: integration with real dependency;
- hard-to-control or costly dependency: test doubles for logic plus targeted real integration checks;
- physical behavior: hardware-in-the-loop or controlled field testing.

### 3.7. Risk and Consequence

A minor display defect differs drastically from a defect causing:
- financial loss;
- unauthorized access;
- data corruption;
- missed safety alerts;
- lost events;
- service outages;
- regulatory violations.

Test allocation should reflect likelihood, impact, exposure, and detectability. This is relative prioritization, not an exact probability formula.

## 4. Choosing Test Levels by Failure Mode

Instead of starting with "What percentage of unit tests do we need?", start with "How can the system fail and which tests detect it?"

| Failure mode | Unit test | Integration/contract test | E2E/system test |
|---|---|---|---|
| Wrong formula or boundary condition | Very well suited | Supplement when mapping needs verification | Only a few journeys if rule affects workflow |
| Wrong validation/schema | Check rules | Check serialization and contracts | Check a few realistic requests |
| Non-atomic transaction | Check policy at unit level | Very well suited with real database | Can verify critical transaction journey |
| Duplicate/lost message | Check handler logic | Check broker, ack, retry, idempotency | Check final workflow if needed |
| Service incompatibility | Check internal mapping | Contract test well suited | Supplementary E2E if wiring needs check |
| Incorrect access permissions | Check policy | Check middleware/identity integration | Check critical user flows |
| Race condition | Check simple sync logic | Concurrency test with real dependency | May need system/load test |
| Wrong deployment configuration | Unlikely to detect | Check component/config | Very well suited for E2E smoke |
| Wrong sensor/driver behavior | Check algorithm with simulated input | Hardware-in-the-loop | Check device journey |
| Model/data drift | Unit for transforms/rules | Data pipeline and schema integration | End-to-end data product plus model evaluation |

One failure mode may be checked at multiple layers, provided each test contributes distinct evidence. Avoid creating three identical tests across three layers without distinct objectives.

## 5. Allocation Examples by System Type

None of the examples below represent a standard ratio. They illustrate how architecture and failure modes shift portfolio emphasis.

### 5.1. Order Management Monolith

<badge color="info">Architecture Example</badge>

<text color="secondary" size="sm">A single deployed application with domain modules, a relational database, and a few external adapters.</text>

Focus:
- many unit tests for pricing, discounts, permissions, and state transitions;
- integration tests with a real database for transactions, constraints, and repositories;
- contract tests for payment/email adapters;
- a small E2E suite for order creation, payment, cancellation, and refund.

Rationale:
- domain rules can be checked rapidly in-process;
- database semantics require real technology;
- some failures emerge only when modules are wired together;
- no need to repeat every discount variant through a browser.

If a monolith packs heavy business logic around a central database, integration tests may take a larger share of effort than expected because transactions and persistence carry primary risk. That does not diminish the role of unit tests.

### 5.2. Microservices and Event-Driven Systems

<text color="secondary" size="sm">Multiple independently deployed services communicating via HTTP and message brokers.</text>

Focus:
- unit tests for domain logic in each service;
- contract tests between consumers/providers and for event schemas;
- integration tests for brokers, serialization, retries, dead-letter queues, and idempotency;
- selective E2E tests for cross-service workflows such as ordering through delivery.

Rationale:
- versions and deployments can skew across services;
- network timeouts and retries are critical failure modes;
- messages can arrive duplicated or late;
- broad E2E suites are often slow and make pinpointing the broken service hard.

A microservices system does not necessarily need a high E2E ratio. Contract and integration tests at boundaries give faster feedback and identify incompatible services more clearly.

### 5.3. Fintech, E-Wallets, or Ledgers

<text color="secondary" size="sm">Systems handling transactions, balances, reconciliation, idempotency, and audit requirements.</text>

Focus:
- dense unit tests for monetary rules, rounding, fees, limits, and state transitions;
- integration tests with a real database for transactions, isolation, unique constraints, and rollbacks;
- integration tests for payment providers, webhooks, retries, and reconciliation;
- concurrency tests to verify invariants;
- E2E tests for selected deposit, transfer, payment, and refund journeys.

Rationale:
- monetary errors or duplicate side effects carry huge impact;
- mocks cannot prove transactions and constraints;
- tests must verify ledger invariants and audit trails;
- E2E is necessary for workflows but cannot serve as the sole evidence.

Here, the volume of integration tests can be substantial due to persistence and provider semantics. Reliability and reconcilability take priority over matching a CRUD app's ratio.

### 5.4. IoT, Firmware, and Embedded Systems

<text color="secondary" size="sm">Software interacting with sensors, actuators, firmware, protocols, and physical conditions.</text>

Focus:
- unit tests for signal filtering algorithms, unit conversions, and state machines;
- integration tests with drivers, protocol stacks, and hardware simulators;
- hardware-in-the-loop to test timing, electrical behavior, or sensor interaction;
- system/field tests for selected real-world environmental scenarios.

Rationale:
- certain defects do not reproduce in simulators;
- timing, noise, resource constraints, and firmware versions affect outcomes;
- server-only E2E cannot prove physical behavior.

A three-label unit/integration/E2E ratio may fail to capture the portfolio adequately because hardware-in-the-loop and field validation are distinct evidence layers.

### 5.5. Data Platforms and Analytics Pipelines

<text color="secondary" size="sm">Data flowing through ingestion, transformation, storage, warehouses, and downstream consumers.</text>

Focus:
- unit tests for transformations, parsing, and business calculations;
- integration tests for schemas, databases, object storage, orchestration, and messaging;
- data quality tests for freshness, uniqueness, completeness, distribution, and referential integrity;
- E2E tests for selected pipelines from source to dashboard or API consumer.

Rationale:
- failures include schema drift, duplicates, missing partitions, late-arriving data, or wrong aggregations;
- a unit test on a transformation does not prove the pipeline runs properly on real data;
- running full-pipeline E2E tests for everything is expensive, requiring stage-level tests plus selected end-to-end flows.

For data platforms, coverage may be expressed across datasets, quality rules, partitions, and lineage rather than just unit/integration/E2E counts.

### 5.6. Interactive Frontend or SaaS Applications

<text color="secondary" size="sm">Frontends with complex state, numerous forms, permissions, browsers, and APIs.</text>

Focus:
- unit/component tests for validation, reducers, state transitions, and formatting;
- integration tests for components with routers, stores, API clients, and accessibility behavior;
- contract/API tests for the backend;
- selective E2E for login, onboarding, billing, and key data creation/editing;
- exploratory and usability testing for real user experience.

Rationale:
- extensive UI E2E suites are vulnerable to selector, timing, and browser issues;
- component integration checks UI interactions much faster;
- certain behaviors can only be confirmed in a real browser;
- usability cannot be fully replaced by automated assertions.

### 5.7. Legacy Systems Undergoing Gradual Replacement

<text color="secondary" size="sm">Portions of functionality running on older platforms with unclear interfaces and difficult test seams.</text>

Focus:
- characterization tests capturing current behavior;
- integration tests at adapters and legacy boundaries;
- contract tests before swapping providers;
- E2E tests for high-risk business flows;
- unit tests for newly extracted logic.

Rationale:
- not every module can be assumed easy to unit test;
- boundary tests build a safety net before refactoring;
- testability investments must be paced gradually;
- E2E may provide initial evidence where seams do not yet exist, tapering off as boundaries clarify.

## 6. Feedback Latency: Which Layer Runs When?

A strong portfolio not only picks the right test levels, it places them at the right execution cadence.

### 6.1. Fast Feedback Loop

Fast, deterministic tests with high diagnostic value generally fit:
- on save or commit;
- in pull requests;
- before merging.

Examples:
- unit tests for domain rules;
- static analysis;
- component tests;
- selective contract tests.

### 6.2. Integration Feedback Loop

Tests requiring services, databases, brokers, or containers can run:
- in component CI;
- after artifact build;
- on pull requests touching boundaries;
- on a schedule if costly yet requiring regular feedback.

Examples:
- repository integration;
- broker integration;
- database migrations;
- provider contract verification.

### 6.3. System Feedback Loop

Broad tests or those needing specialized environments can run:
- on staging;
- nightly;
- pre-release;
- post-deploy;
- on load or hardware schedules.

Examples:
- E2E critical journeys;
- resilience;
- load/performance;
- hardware-in-the-loop;
- end-to-end data pipelines.

Do not defer a critical test until after release merely because it is slow. Optimize it, create smaller boundary checks, or adjust execution timing so risks are caught before the release decision.

### 6.4. Pipeline Layering

~~~mermaid
flowchart TD
  A["Code change"] --> B["Fast feedback: unit and component"]
  B --> C["Boundary feedback: contract and integration"]
  C --> D["System feedback: selected E2E"]
  D --> E["Specialized evidence: performance, resilience, hardware, data"]
  B --> F["Failure? Diagnose near the changed boundary"]
  C --> F
  D --> F
  E --> F
~~~

The diagram illustrates a common structure. Not every test must march sequentially through this pipeline; specialized checks often have separate triggers and schedules.

## 7. How Data and State Affect Allocation

### 7.1. Unit Tests Easily Construct Inputs

With unit tests:
- construct objects or values directly;
- check boundaries and combinations;
- use fake clocks/RNGs when suitable;
- no database reset needed.

However, unit tests do not verify data persistence, transactions, or real schemas.

### 7.2. Integration Tests Need Clear Data Ownership

With databases, brokers, or filesystems:
- fixtures must be namespaced;
- tests must be parallelizable;
- cleanup deletes only that test's data;
- migration/schema versions must be explicit;
- transaction rollbacks must not mask actual commit behavior.

An integration test hitting a real database yet sharing records with other tests can be no more trustworthy than a unit test.

### 7.3. E2E Requires Data Lifecycle Management

E2E tests may create:
- accounts;
- orders;
- payments;
- bookings;
- notifications;
- files;
- events.

Determine:
- whether data is pre-seeded or created during the test;
- who owns the data;
- how resets happen;
- whether external side effects could actually be triggered;
- whether data can be safely reused;
- whether tests can run in parallel.

If cleanup is difficult or side effects are irreversible, E2E tests must use sandboxes, test accounts, and strict limits.

### 7.4. Asynchronous State

With queues and events:
- tests must await conditions up to a deadline;
- never rely on fixed sleeps;
- correlation IDs must link producers and consumers;
- check final state and duplicate side effects;
- define consistency windows per contract.

These constraints often elevate the importance of integration and contract tests, while keeping selected E2E tests to verify overall workflows.

## 8. Cost and Stability Across Test Levels

| Criterion | Unit | Integration | E2E |
|---|---|---|---|
| Scope | One unit of logic | One or more boundaries | Cross-system workflow |
| Typical speed | Fast | Moderate | Slower |
| Real dependencies | Few | Selective | Usually many |
| Data setup | Usually lightweight | Moderate to high | Usually high |
| Failure localization | Usually good | Depends on boundary count | Can be difficult |
| Flake risk | Timing/random/shared state | Environment/dependency/data | Timing, environment, state, and many dependencies |
| Maintenance cost | Low if behavior-focused | Moderate | Can be high |
| Strong evidence | Local logic | Boundary semantics | Overall workflow |
| What it cannot prove | Real integration | Full production-like journey | All logic combinations and failure modes |

These are typical tendencies, not immutable laws. A unit test depending on global state can be flaky; a well-isolated API E2E test can be rock solid. Test and environment design quality matters more than labels.

## 9. A Practical Method to Allocate a Test Portfolio

Use the following workflow rather than picking a ratio upfront and forcing counts to fit.

### Step 1: List Critical Capabilities and Behaviors

Break the system into capabilities or workflows:
- login and authorization;
- creating/updating data;
- fee calculation;
- transactions;
- event synchronization;
- reporting;
- device integration;
- recovery when dependencies fail.

Each capability needs expected results and appropriate business/technical owners.

### Step 2: Identify Failure Modes

For each behavior, ask:
- what conditions could make it wrong?
- what are the consequences?
- does it occur in logic, database, network, queue, UI, or hardware?
- could it cause data loss, duplicates, security issues, or downtime?
- could failures emerge under concurrency or load?

Record concrete failure modes instead of generic labels like "regression."

### Step 3: Assess Risk

A qualitative prioritization approach:
- **Impact:** consequences if failure occurs;
- **Likelihood/exposure:** probability or exposure to triggering conditions;
- **Detectability:** ability to detect before users are impacted.

A low/medium/high scale can be used for prioritization. If numerical scores are used, document scoring criteria and do not treat scores as exact probabilities.

Examples:
- financial loss or data leak: high impact;
- wrong fee at a frequent threshold: high exposure;
- bug appearing only under rare concurrency with no telemetry: low detectability.

### Step 4: Choose the Lowest Layer That Detects the Failure Mode

A useful rule of thumb:
- logic expressible via inputs/outputs: prefer unit;
- semantics of databases, brokers, protocols, or adapters: integration;
- compatibility between consumers/providers: contract;
- cross-system wiring and workflows: E2E;
- physical behavior or special loads: specialized system tests.

"Lowest layer" does not mean always forcing unit tests. If the failure mode sits in database transactions, unit tests with mocks cannot supply the needed evidence.

### Step 5: Add Evidence for Boundaries and Side Effects

Verify:
- requests/responses;
- schemas/versions;
- transactions;
- event publish/consume;
- retries/idempotency;
- persistence;
- authorization;
- external side effects.

Use test doubles to test isolated logic, but retain integration tests with real dependencies wherever dependency semantics are part of the risk.

### Step 6: Select E2E for High-Value Journeys

Pick selected workflows that:
- represent critical user behavior;
- cross boundaries needing verification;
- allow safe data creation and cleanup;
- have observable end results;
- run fast and reliably enough for release decisions.

Do not duplicate every unit/API combination up into UI E2E.

### Step 7: Place Tests in Appropriate Feedback Loops

Group into:
- fast: every commit/PR;
- boundary: component CI or PRs with related changes;
- system: staging/nightly/pre-release;
- specialized: dedicated schedules or triggers.

Set timeouts, parallelism, and runner budgets according to goals. Critical tests must run before release approval.

### Step 8: Check for Gaps and Duplication

Use a failure mode × test level matrix to look for:
- critical failure modes with no detecting test;
- tests at multiple layers sharing the exact same oracle and blind spot;
- E2E tests checking only status codes without verifying side effects;
- unit tests mocking every boundary with zero integration tests;
- integration tests faking the exact semantics needing verification.

### Step 9: Measure and Adjust

Track:
- first-attempt failures and flake rates;
- defects caught at each layer;
- escaped defects;
- feedback latency;
- runtime;
- setup/maintenance hours;
- triage time;
- risk coverage;
- environment costs.

Adjust as architecture, deployment frequency, failure history, or costs evolve. Test allocation is a living decision, not a one-time ratio.

## 10. Illustrative Allocation Matrix for a Checkout Flow

Suppose an e-commerce system includes:
- pricing policy;
- inventory database;
- payment provider;
- event broker;
- web frontend.

| Failure mode | Primary evidence | Supplementary evidence | Rationale |
|---|---|---|---|
| Wrong discount at threshold | Unit | API integration | Many boundary cases, clear expected results |
| Negative inventory | Unit for policy | Database integration with transactions/constraints | Must check invariants in persistence |
| Payment timeout after commit | Unit for retry policy | Provider adapter/integration and selective E2E | Must verify idempotency and side effects |
| Duplicate event | Unit for handler | Broker integration | Must check ack, redelivery, and deduplication |
| Frontend sends wrong payload | Component/API contract | One checkout E2E | Verify mapping and workflow |
| Gateway routes incorrectly | Deployment smoke/E2E | Inter-service contracts | Must check deployment configuration |
| Two users buy the last item simultaneously | Unit for rule | Concurrency integration | Races and transactions need a real environment |
| Confirmation email delayed | Unit for policy | Integration/async test | Check queue, deadline, and provider behavior |

This portfolio may include many unit tests for rule variations, many integration tests for the database/broker/provider, and only a few E2E tests for checkout. That distribution emerges from failure modes and boundaries, not a percentage quota.

## 11. Reading Illustrative Ratios Without Turning Them into Standards

Suppose a team reports:
- 120 unit tests;
- 35 integration tests;
- 8 E2E tests.

The count ratio is roughly 73.6% / 21.5% / 4.9%. Yet if:
- the unit suite runs in 20 seconds;
- the integration suite runs in 6 minutes;
- the E2E suite runs in 18 minutes;

the runtime ratio is dramatically different. If one E2E test triggers 5 side effects and takes 20 minutes to investigate when failing, the effort ratio shifts again.

Another team with:
- 80 unit;
- 80 integration;
- 20 E2E;

is not automatically worse. If their system involves heavy transactions, queues, and contract boundaries, that portfolio may be entirely sensible.

When reviewing ratios, ask:
1. What is the denominator?
2. Which tests verify critical failure modes?
3. Are there blind spots at dependency boundaries?
4. Are runtime and feedback latency acceptable?
5. How high are flakiness and triage costs?
6. Are there duplicate tests or weak assertions?
7. Did the ratio shift because the product changed or because of a quota target?

Never use test counts to rank quality across systems with different architectures and scopes.

## 12. Anti-Patterns When Enforcing Fixed Ratios

### 12.1. Chasing the Pyramid as a Quota

A team tries to hit 80% unit tests by writing tests for getters, setters, or low-risk internals. Meanwhile, transactions and event integrations remain untested.

Fix: use a risk map to prioritize behaviors and boundaries; treat test counts purely as descriptive metrics.

### 12.2. Banning E2E Because E2E Is Slow

Some teams cut E2E down to zero to keep pipelines fast. They risk missing routing, authentication, configuration, or cross-service workflow bugs.

Fix: keep a small, purposeful E2E suite with clear owners; optimize test setup, data, and observability.

### 12.3. Adding E2E to Compensate for Missing Unit Tests

Running every rule variant through a browser makes suites slow and difficult to diagnose.

Fix: move isolatable logic down to unit/component tests; reserve E2E for integrated journeys.

### 12.4. Mocking All Dependencies

Tests can pass even when SQL, transactions, serialization, or broker behavior is broken.

Fix: maintain integration tests with real dependencies for critical semantics; use doubles for components outside the test's scope.

### 12.5. Adding Integration Tests Without Data Isolation

Tests sharing database records, queues, or accounts fail intermittently and cannot run in parallel.

Fix: namespace by run/worker, use independent fixtures, clean up by owner, and ensure tests can run standalone.

### 12.6. Measuring Coverage by Test Count

One test may check a single weak assertion while another verifies several vital invariants. Counting them equally misrepresents value.

Fix: link tests to behaviors, failure modes, expected results, and evidence.

### 12.7. Treating E2E Pass as Proof Every Layer Works

A successful workflow does not prove every boundary and every logic variant is sound. One test may traverse a single data path while numerous boundary cases remain untested.

Fix: combine layers for complementary evidence rather than substituting one for another.

## 13. Metrics for Evaluating a Test Portfolio

Combine multiple metrics to evaluate allocation.

| Metric | Question answered | Caveat |
|---|---|---|
| Risk coverage | Which critical risks have evidence? | Requires a defined risk inventory |
| Defect detection by level | Which layer catches which defect types? | Do not use to blame a layer |
| Escaped defects | Which defects slipped past tests? | Analyze failure modes and blind spots |
| Feedback latency | How long to learn a change has issues? | Measure by pipeline stage |
| Suite duration | How long does a suite take? | Track percentiles and variance |
| Flake rate | Are tests stable? | Separate product defects properly |
| Triage time | How long to identify the cause? | Tied to observability |
| Maintenance effort | Periodic maintenance cost? | Compare against evidence value |
| Data/environment cost | Cost to create and sustain test state? | Especially critical for integration/E2E |
| Boundary coverage | Which dependency boundaries are verified? | Contracts and integration complement each other |

### 13.1. Risk Coverage Is Not a Test-Count Percentage

Build a table tracking:
- risk ID;
- impact/likelihood;
- failure mode;
- test level;
- test ID;
- expected/invariant;
- evidence;
- owner;
- status.

A critical risk counts as covered only when a test can genuinely detect that failure mode, runs at the right cadence, and yields diagnosable outcomes. Linking a generic test is insufficient.

### 13.2. Tracking Escaped Defects

When a defect escapes to production:
- was the failure mode in the risk inventory?
- at which layers did existing tests sit?
- why did tests miss it?
- was an input, boundary, real dependency, or E2E journey missing?
- was the expected result wrong?
- was the test disabled or omitted from the pipeline?
- at which layer should a new test be added for fast, reliable detection?

Not every escaped defect calls for another E2E test. Many bugs are best prevented with specific unit or integration tests.

## 14. Practice Exercise: Allocating a Portfolio for a Booking Platform

### Context

A booking platform includes:
- web frontend;
- Booking API;
- PostgreSQL;
- payment provider;
- message broker;
- notification worker;
- appointment schedules with timezones;
- two users potentially competing for the same slot;
- providers potentially timing out after processing payment.

The team enforces a rigid target: 80% unit, 15% integration, 5% E2E. Outcomes:
- the unit suite runs fast;
- the integration suite mocks both the database and broker;
- E2E tests check only that the booking page displays success;
- production suffered double bookings on the same slot and duplicate payments after retries.

### 14.1. Tasks

1. Explain why the current ratio fails to guarantee risk coverage.
2. List failure modes for booking, payment, timezones, and notifications.
3. Choose the primary test level for each failure mode.
4. Identify which boundaries require real dependencies.
5. Select E2E journeys to retain.
6. Propose strategies for test data isolation and async handling.
7. Propose pipeline stages for each test group.
8. Identify metrics for reviewing the portfolio after several releases.

### 14.2. Suggested Answers

| Failure mode | Recommended test level | Required evidence |
|---|---|---|
| Wrong booking policy at boundary time | Unit | Fake clock, before/at/after expiry |
| Two users book the same slot | Integration/concurrency | Real PostgreSQL, transactions, and unique constraints |
| Payment timeout after commit | Unit + provider integration | Retry policy, same idempotency key, single logical charge |
| Broker redelivery | Broker integration | Duplicate messages, ack, idempotent consumer |
| Wrong timezone conversion | Unit + integration | Zone database, DST if supported, storage/serialization |
| Wrong frontend payload | Component/contract | Request schema and validation |
| Complete booking flow | E2E | One journey covering create, pay, and confirm |
| Delayed notification | Async integration | Correlation ID, deadline, and final status |

The new ratio should not be predetermined. Once necessary tests are identified, counts, runtimes, and effort follow. Integration tests may grow substantially because database, broker, and provider boundaries hold key risks.

### 14.3. Proposed Pipeline

- Pull request: fast unit/domain, component, and contract tests.
- Integration CI: PostgreSQL, broker, and provider adapter integration.
- Staging/nightly: E2E critical journeys, async workflows, and selective concurrency suites.
- Pre-release: review risk inventory, quarantined tests, defect history, and pipeline results.
- Scheduled: performance/resilience and dependency environment testing.

### Self-Check Questions

1. Why does no single unit/integration/E2E ratio fit every system?
2. How does a test-count ratio differ from a runtime ratio?
3. What do unit tests prove and what do they not prove?
4. When are integration tests with a real database or broker needed?
5. Which failure modes should E2E tests focus on?
6. Why do microservices need contract tests?
7. Why does fintech often require transaction and idempotency evidence?
8. What test layers exist in IoT/embedded systems beyond unit and E2E?
9. What additional checks do data platforms require?
10. Why shouldn't every dependency be mocked?
11. How do data and state affect stability?
12. How do you select the lowest test level that still detects a failure mode?
13. How does feedback latency affect scheduling?
14. How does risk coverage differ from test count?
15. When a defect escapes to production, how do you decide which layer gets a new test?

**Answer Guidance:** (1) Because architectures, failure modes, dependencies, risks, and costs differ. (2) Runtime weights by duration; test count weights every test equally. (3) Unit tests verify isolated logic, not real dependency semantics. (4) When transactions, constraints, serialization, brokers, or protocols are part of the risk. (5) Cross-boundary workflows, wiring, and critical configuration. (6) Independently deployed services can drift in schemas/versions. (7) Because duplicates, lost updates, and commit/rollback errors carry severe consequences. (8) Simulators, hardware-in-the-loop, protocol, and field tests. (9) Data quality, schemas, freshness, completeness, distribution, and lineage. (10) Because mocks do not verify real semantics. (11) Shared state and poor cleanup cause flakiness; real data may be needed to test constraints. (12) Pick the cheapest layer capable of observing the target failure mode; supplement at other layers if needed. (13) Fast tests run frequently; specialized tests run at suitable pipeline stages before key release decisions. (14) Risk coverage measures failure modes backed by evidence, not script counts. (15) Trace the failure mode, boundary, and root cause to select unit, integration, contract, E2E, or specialized tests.

## 15. Checklist for Building and Reviewing Allocation

**Understanding System and Risks**
- [ ] Have critical capabilities and workflows been listed?
- [ ] Have architectural and dependency boundaries been mapped?
- [ ] Are key failure modes and invariants clear?
- [ ] Have impact, likelihood/exposure, and detectability been considered?
- [ ] Are data, state, and side effects identified?

**Selecting Test Levels**
- [ ] Do unit tests verify logic and boundary cases with clear expected results?
- [ ] Do integration tests use real dependencies where semantics matter?
- [ ] Do contract tests guard interfaces between independent components?
- [ ] Do E2E tests focus on critical workflows and wiring?
- [ ] Have specialized tests such as concurrency, performance, hardware, or data quality been considered?
- [ ] Does each test have a distinct objective and evidence role, avoiding duplication?

**Operations and Feedback**
- [ ] Are tests placed in suitable pipeline stages?
- [ ] Are feedback latency and suite duration acceptable?
- [ ] Are fixtures, namespaces, cleanup, and parallel execution safe?
- [ ] Do failures include logs, traces, and owners for diagnosis?
- [ ] Are flaky tests and quarantines tracked?
- [ ] Are runner, environment, and maintenance costs measured?

**Evaluating Allocation**
- [ ] Are ratios reported with clear denominators?
- [ ] Is risk coverage reviewed alongside test counts?
- [ ] Are escaped production defects traced back to failure modes?
- [ ] Do critical tests execute before release decisions?
- [ ] Is allocation reviewed as architecture, risk, or deploy frequency changes?
- [ ] Is a fixed ratio avoided as a blanket quota across all teams?

---

**Key Takeaway:** Unit, integration, and E2E tests provide different types of evidence. No fixed ratio fits every system because architectures, failure modes, dependency boundaries, data, state, risks, feedback latency, and lifecycle costs differ. Start from critical behaviors and failure modes, choose the lowest layer capable of detecting them, add integration/contract checks at boundaries needing real semantics, and keep E2E for high-value workflows. Measure risk coverage, defect detection, runtime, flake rate, triage time, and maintenance instead of chasing counts. **A balanced portfolio is one that detects critical risks with sufficiently fast feedback, clear evidence, and sustainable cost within that system's specific architecture.**
