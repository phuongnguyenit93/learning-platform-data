# Presenting the Allocation of Test Levels, Test Types, and Key Techniques

A test strategy document needs to show readers where the product will be validated, with which types of testing, and using what techniques to generate evidence. If the document only lists test names or writes "has unit, integration, and E2E", the team does not yet know which behaviors are verified at each level, which risks lack evidence, or why a check sits in one pipeline rather than another. Conversely, setting fixed percentages per level without linking to architecture and risks may let the team hit numeric targets while still missing critical journeys.

Within **VALIDATION_TESTING_STRATEGY**, presenting the allocation of test levels, test types, and key techniques is a structured way to describe relationships among requirements, risks, system boundaries, test levels, test types, and verification techniques. The document must help the team decide what is verified early and close to components, what requires integration or full-system checks, which techniques yield suitable evidence, and when to expand scope. Allocation is a risk- and cost-based decision, not a fixed ratio applied to every product.

## 1. Purpose of the Allocation in a Strategy Document

### Answering three core questions

A good allocation must answer:

1. **Which level?** Verify logic in a unit, a component, contracts between two parts, integration across services, full system, or business acceptance?
2. **Which test type?** Functional, regression, security, performance, reliability, compatibility, usability, or another quality attribute?
3. **Which technique?** Equivalence partitioning, boundary values, decision tables, state transitions, contract testing, property-based testing, fault injection, exploratory testing, or another technique?

These three dimensions are related but distinct. Test level defines the scope and boundary under test; test type defines the goal or attribute to verify; technique defines how checks are designed and executed.

For example, security testing can be done at the unit level to verify permission-check functions, at the API level to verify authentication and authorization, or at the system level to verify cross-service access flows. Do not lock one test type to only one level.

### Presenting choices and rationale

The document should not merely present a matrix of checkmarks. For each major risk area, explain:

- Behavior or attribute to verify.
- Reason for choosing the test level.
- Test types to perform.
- Techniques for generating data and oracles.
- Required environment and dependencies.
- Evidence to collect.
- Conditions for expanding to deeper levels.
- Owner and execution frequency.

Even a decision "not to test at E2E" should have a rationale if readers might mistake it for a gap. For instance, tax calculation rules are thoroughly verified via unit and component tests, while E2E only confirms the total amount is displayed and passed correctly through the checkout journey.

### Supporting multiple document audiences

The allocation is typically used by:

- Architects and engineers to understand validation boundaries.
- QA / test engineers to design suites and techniques.
- Developers to know which checks belong close to code.
- CI/CD teams to configure stages, gates, and schedules.
- Product owners to see which risks are protected.
- Operations / SRE to know which checks need environments or production observability.

Therefore, the document needs an easy-to-read overview and detailed tables traceable to actual test cases, pipelines, or artifacts.

## 2. Distinguishing Test Levels, Test Types, and Techniques

### Test levels

Test level defines the subject and boundary of verification. A commonly used model includes:

| Level | Primary Subject | Typical Question |
|---|---|---|
| Unit | Function, class, or small unit of logic | Is the rule correct for given inputs and states? |
| Component | One component or service in isolation | Does the component handle its data, state, and dependencies properly? |
| Contract / API | Contract between provider and consumer | Are schema, error codes, semantics, and compatibility preserved? |
| Integration | Interactions among multiple components or infrastructure | Do database, queue, API, and worker coordinate properly? |
| System | Integrated system as a whole | Do cross-component flows meet system requirements? |
| End-to-end | Business journey from entry point to outcome | Can users complete their goals under realistic conditions? |
| Acceptance | Acceptance criteria and business goals | Does the product fit user needs and acceptance conditions? |

Level names vary across organizations. Some teams merge system and E2E; some view contract tests as boundary checks rather than a separate level. The document must define terminology usage so teams do not interpret terms differently.

### Test types

Test type defines the goal or attribute evaluated. They can be grouped into:

- **Functional:** behavior, business rules, inputs/outputs, and processing flows.
- **Regression:** ensuring changes do not break existing working behavior.
- **Smoke / sanity:** quick verification of essential functions and dependencies.
- **Security:** authentication, authorization, data protection, vulnerabilities, and configuration.
- **Performance:** latency, throughput, capacity, and resource utilization.
- **Reliability / resilience:** timeouts, retries, failover, recovery, and error handling.
- **Compatibility:** browsers, devices, runtimes, API versions, and legacy data.
- **Usability / accessibility:** task completion and accessibility compliance.
- **Data quality / integrity:** correctness, consistency, completeness, and data preservation.
- **Installation / upgrade:** installation, configuration, upgrades, and migrations.
- **Exploratory:** exploring unmodeled behaviors, risks, and situations.

A single test can carry multiple labels. For example, an order-creation E2E test is functional regression; if it also verifies tenant permissions and data, those assertions can carry security or data integrity labels.

### Test techniques

Test technique describes how to choose conditions, data, and verification steps. Common techniques:

| Technique | Suitable When | Example |
|---|---|---|
| Equivalence partitioning | Inputs fall into groups processed similarly | Valid, expired, non-existent promo codes |
| Boundary value analysis | Faults tend to occur at limits | Minimum, maximum, and out-of-range quantities |
| Decision tables | Outcomes depend on combining multiple conditions | Role, order status, and payment method |
| State transition | Behavior depends on state and event order | Order from PENDING to PAID or CANCELLED |
| Use-case / scenario | Need to verify a user goal | Create, pay, and cancel an order |
| Pairwise / combinatorial | Multiple parameters combine to cause explosion of cases | Browser, role, region, and payment method |
| Error guessing | Familiarity with common mistakes | Sending duplicate requests, payload missing fields |
| Property-based | General invariants must hold across many inputs | Sum of allocations does not exceed initial quantity |
| Fuzz testing | Need to test abnormal or untrusted inputs | Parser receiving bounded randomized data |
| Mutation testing | Want to assess fault-detection power of tests | Mutating operators or conditions and checking if tests fail |
| Fault injection | Need to verify behavior when dependencies fail | Slowing queues or making APIs return controlled errors |
| Exploratory testing | Need to discover risks beyond scripted scenarios | Trying unusual usage flows and recording observations |

There is no need to list every technique in every module. Select techniques based on risk structure and the ability to construct reliable oracles.

## 3. Allocation Principles

### Place checks at the earliest level that yields reliable evidence

Pure business rules should generally be verified near logic via unit or component tests because they run fast, isolate easily, and pinpoint causes readily. Behaviors depending on communication, transactions, serialization, or brokers require tests at integration boundaries. User journeys and realistic configurations require representative E2E tests.

"Earliest level" does not mean everything must be mocked. If the risk lies in how two services actually communicate, mocking one side fails to produce sufficient evidence. Place tests at the boundary where the behavior to verify actually occurs.

### Allocate by risk, not by test count

Consider:

- Severity if behavior is wrong.
- Likelihood and usage frequency.
- Number of affected users, tenants, or services.
- Likelihood of catching faults in production.
- Cost of late fixes and recovery.
- Complexity of logic and integration.
- Defect history and recent changes.
- Security, data, or compliance obligations.

A payment flow may require more verification layers than a static content page. A shared authorization library may need unit, contract, integration, and security regression due to its wide impact.

### Use multiple complementary layers of evidence

No single level replaces all others:

- Unit tests verify rules and logic branches.
- Component tests verify how a component coordinates with controlled dependencies.
- Contract tests verify communication and compatibility.
- Integration tests verify real interactions with infrastructure or scoped services.
- E2E verifies representative journeys.
- Acceptance tests confirm business criteria.
- Monitoring / synthetic checks provide post-deployment signals.

The document should avoid repeating the exact same assertion across levels without added value. However, critical invariants may be checked across multiple layers to guard against faults at different boundaries.

### Balance speed, reliability, and cost

Allocation must consider:

- Desired pull request feedback time.
- Runner and environment costs.
- Flakiness rate and parallelizability.
- Data setup and cleanup time.
- Difficulty of diagnosis.
- Scope of risk covered.

Do not drop E2E tests merely because they are slow if they protect high-risk journeys. You can cut redundant E2E tests, optimize data, shard runs, or push detailed checks down to more suitable levels while keeping representative journeys.

## 4. Designing Allocation by Test Level

### Unit tests

Prioritize unit tests for:

- Pure business rules.
- Calculations, normalization, and validation.
- Decision-table logic.
- Internal state transitions.
- Error handling and boundary branches.
- Data transformation functions with clear invariants.

Common techniques: equivalence partitioning, boundary values, decision tables, state-based tests, property-based tests, and mutation testing.

Unit tests should not depend on network, real clocks, or shared data when dependencies can be abstracted. Tests must verify meaningful behavior rather than locking tightly to unstable implementation details.

### Component tests

Component tests verify a component within a defined boundary, potentially using real databases or adapters while substituting some out-of-scope dependencies.

Use when verifying:

- Data mapping and validation.
- Transaction and repository behavior.
- Message processing inside a worker.
- Configuration and dependency injection.
- Behavior when an adapter returns errors.
- Component-level consistency.

Techniques include state-based fixtures, internal contracts, invariant checks, fault simulation, and resource lifecycle checks.

### Contract / API tests

Contract tests fit when multiple providers and consumers must coordinate independently. They verify:

- Request/response or event schemas.
- Required and optional fields.
- Error codes and semantics.
- Versioning rules.
- Backward compatibility.
- Idempotency, pagination, or ordering if specified by the contract.

Both providers and consumers should be verified according to organizational practices. Contract tests do not prove overall business logic or availability of all services.

### Integration tests

Integration tests must verify real interactions at critical boundaries:

- Application with database.
- Producer with broker and consumer.
- API with external service sandboxes.
- Transactions, outbox, and retries.
- Cache invalidation and read models.
- Cross-service authentication.

Common techniques: relational data, pre/post state checks, controlled fault injection, event reconciliation, and eventual consistency checks.

### System, E2E, and acceptance

Use system/E2E for a selective set of high-value representative journeys:

- Login and authorization.
- Creating, updating, and completing transactions.
- Critical error or recovery flows.
- Cross-service interactions.
- Compatibility with realistic deployment configurations.

Acceptance tests tie to user or business acceptance criteria. Concrete examples, BDD, or user scenarios can be used. Do not push every logic detail into E2E, as cost and instability will rise.

## 5. Designing Allocation by Test Type

### Functional and regression

Functional tests must be distributed across multiple levels. Unit checks rules; integration checks interactions; E2E verifies journeys. Regression is the purpose of re-running evidence after changes and can encompass all levels above.

The document should indicate:

- Fast test suite run on every change.
- Impact-selected tests.
- Core journeys run before release.
- Full regression on schedule or by risk.
- Expansion rules when impact analysis is unreliable.

Do not equate regression with E2E. Unit and contract tests are also key components of regression.

### Security

Allocate security testing by boundary and risk type:

- Unit: verify policies, validation, and authorization rules.
- Component / API: verify authentication, authorization, and input handling.
- Integration: verify cross-service permissions, secrets, and trust boundaries.
- System: verify data flows, sessions, tenant isolation, and configuration.
- Dynamic / security assessment: test running applications within authorized scope.
- Static review: analyze code, dependencies, secrets, and configuration.

Techniques can include negative testing, role/permission matrices, fuzzing, threat-based scenarios, and sensitive data checks. Scope and environments need appropriate approval.

### Performance and scalability

Do not pile all performance testing onto E2E. Allocate:

- Unit / component: measure local algorithms or data processing where meaningful.
- Integration: measure queries, serialization, brokers, and service communication.
- System / load: measure throughput, latency, and system saturation.
- Stress / soak: test limits, degradation, and stability over time.
- Capacity: verify scaling capability and resources.

Techniques include load profiles, workload models, percentile analysis, baseline comparison, and bottleneck analysis. The document must record datasets, environment specs, warm-up duration, and stop criteria.

### Reliability, resilience, and recovery

Allocate checks for failure modes:

- Unit / component: timeouts, retries, backoff, and state transitions.
- Integration: lost connections, duplicate messages, slow queues, or unavailable dependencies.
- System: failover, restarts, recovery, and degraded modes.
- Operational exercises: runbooks, alerts, backup restores, and disaster recovery.

Techniques include fault injection, controlled chaos experiments, idempotency tests, and recovery from checkpoints. Safety conditions, blast radius limits, and recovery criteria are required.

### Compatibility, accessibility, and usability

These types can span multiple levels:

- Unit / component: formatting, keyboard behavior, and responsive logic.
- System / UI: browsers, devices, viewports, locales, and time zones.
- Acceptance / usability: task completion, message clarity, and error handling.
- Accessibility: keyboard navigation, semantic structure, contrast, and screen reader behavior.

Use pairwise testing to reduce platform combinations where suitable, while retaining mandatory combinations based on usage and risk.

## 6. Selecting Techniques by Requirement Characteristics

### Input- and rule-based requirements

If requirements have clear input domains, use equivalence partitioning and boundary values. If outcomes depend on multiple conditions, use decision tables. If behavior depends on state and sequence, use state transitions.

For example, report download authorization rules may depend on role, account status, tenant, and data type. A decision table helps list valid and rejected combinations.

### Requirements with many combined parameters

When many parameters exist—such as browser, role, language, region, and payment method—testing the full Cartesian product can be prohibitively expensive. Pairwise or combinatorial testing can select a representative set.

However, pairwise only guarantees coverage up to the chosen combination strength. If risk stems from interactions of three or more factors, add targeted cases per risk analysis.

### Requirements with invariants or general properties

Property-based testing suits properties that hold across many inputs. Examples:

- Total quantity after allocation does not exceed initial quantity.
- Normalizing the same value multiple times yields the same result.
- Encrypting then decrypting restores valid data.
- An idempotent operation creates no extra side effects when repeated.

Record seeds and failing inputs for reproducibility. Once a counterexample is found, convert it into a stable regression test if appropriate.

### Error handling and recovery requirements

Fault injection suits proving the system handles failure scenarios. Choose injection points based on the dependency graph and risks: API timeouts, message delays, consumer restarts, database connection losses, or sandbox provider errors.

Expected states, stop conditions, and environment recovery procedures must be defined upfront. Never run fault injection on live user environments without proper scope and approval.

### Exploratory techniques

Exploratory testing adds value when requirements are ambiguous, flows are complex, or emergent behaviors occur. Record charters, goals, scope, data, observations, and discovered issues. Findings should be triaged into defects, requirement questions, risks, or automated tests to add.

## 7. Linking Requirements, Risks, Levels, Types, and Techniques

### Using a traceability matrix

An allocation matrix can use these columns:

| Field | Meaning |
|---|---|
| Requirement / behavior | Behavior or attribute to verify |
| Risk ID | Controlled risk |
| Component / boundary | Relevant component or boundary |
| Test level | Execution level |
| Test type | Type of testing |
| Technique | Primary technique |
| Data / environment | Data and environment |
| Oracle / evidence | How pass/fail is determined and evidence |
| Pipeline stage | When it runs |
| Owner | Responsible person or team |
| Status / gap | Status and remaining gaps |

The matrix can link to test cases, test suites, or pipelines rather than copying step-by-step details into the strategy document.

### Example matrix for a payment flow

| Behavior / Risk | Level | Type | Primary Technique | Evidence |
|---|---|---|---|---|
| Incorrect total, tax, and discount calculation | Unit / component | Functional / regression | Decision table, boundary values, property-based | Expected/actual and test report |
| API receives wrong currency field | Contract / API | Contract / compatibility | Schema validation, negative cases | Contract verification |
| Duplicate callback creates repeated transactions | Integration | Reliability / data integrity | Idempotency scenario, message replay | Transaction and event IDs |
| Payment does not update order status | System / E2E | Functional / reliability | State transition, end-to-end scenario | Order/payment state and trace |
| User from another tenant views transactions | API / system | Security | Role/tenant matrix, negative testing | Access decision and audit evidence |
| System slows down under higher load | System / load | Performance | Load profile, percentile analysis | Latency, throughput, resource metrics |

This matrix is an example only. Adjust it to match actual architecture, payment providers, data boundaries, and requirements.

### Recording gaps and risk acceptance decisions

If a risk lacks suitable tests, record:

- Reason evidence is missing.
- Residual risk level.
- Compensating controls.
- Risk acceptor.
- Review deadline or conditions.
- Plan to add tests.

Do not let blank cells in a matrix be mistaken for zero risk. Distinguish "not applicable", "not yet implemented", "verified elsewhere", and "risk accepted".

## 8. Representing Proportions and Allocation Across Levels

### Do not apply rigid percentages to every product

Models like the test pyramid or test trophy guide structure and cost, not mandatory quotas. A product rich in pure logic might have a high unit test ratio. A multi-service integration platform may require many contract and integration tests. A hardware or UI-heavy product may need a higher share of system/acceptance tests.

If using ratios, explicitly state the denominator. Measurement bases include:

- Number of test cases.
- Execution time.
- Compute cost.
- Maintenance effort.
- Requirements/risks covered.
- Run frequency per stage.

Ratio by test count does not equate to ratio by time or protection level.

### Using allocation models as a starting point

Illustrative guidance:

- Unit / component: many small, fast checks focused on logic and state.
- Contract / integration: checking key boundaries and interactions.
- System / E2E: selective count representing real journeys and configurations.
- Acceptance / exploratory: focused on business criteria and unmodeled areas.
- Non-functional: allocated by risk, load, data, and operational requirements.

This is a qualitative description. If the team sets percentage targets, use historical data as a baseline and assess impact before changing.

### Measuring balance with multiple metrics

Do not just ask "how many unit tests exist?" Examine:

- Do key risks have tests at appropriate boundaries?
- Defect detection rate per level.
- Feedback time and cost of each layer.
- Flakiness and retry rate by level.
- Degree of assertion duplication.
- Diagnosability upon failure.
- Scope of skipped or quarantined tests.
- Proportion of tests linked to requirements/risks.

A suite with a high unit share that lacks integration tests for messages or transactions can still harbor serious gaps.

## 9. Tying Allocation to Pipelines and Release Cadence

### Allocation by feedback loop

A typical setup:

| Timing | Typical Scope Run | Objective |
|---|---|---|
| Local / pre-commit | Unit, lint, static checks, and fast component tests | Instant feedback |
| Pull request | Unit/component, contract, and impact-based tests | Catch faults early before review/merge |
| Post-integration | Integration and critical E2E | Verify combined boundaries |
| Nightly / scheduled | Broad regression, compatibility, and selected non-functional | Catch unexpected impacts |
| Pre-release | Risk-based full regression, acceptance, security, and needed performance | Release evidence |
| Post-deploy | Smoke, synthetic, and monitoring | Verify behavior in deployed environment |

Not every test must run at every stage. The document needs to stipulate selection rules, valid skip conditions, and fallbacks when impact analysis is unreliable.

### Defining gates and expansion conditions

For each stage, record:

- Mandatory tests.
- Pass/fail criteria.
- Severity level that blocks the pipeline.
- Rules for handling flaky tests.
- Conditions to expand tests based on changes.
- Behavior when environments or impact analysis fail.
- Who is authorized to grant exceptions.

Do not let automated test selection tools skip mandatory security or data checks without a fallback policy.

### Connecting tests to artifacts and release decisions

Reports need to show:

- Which tests ran and at which level.
- Which types and techniques were used.
- Version, data, and environment.
- Which tests were skipped, blocked, or quarantined.
- Which risks lack evidence.
- Which gates passed or failed.
- Which exceptions were accepted and by whom.

This allows decision makers to understand actual protection rather than just looking at green/red pipeline statuses.

## 10. Example: Test Allocation for an E-Commerce System

Suppose the system includes catalog, cart, order, payment, inventory, and notification. Key risks are miscalculated prices, negative inventory, duplicate payments, cross-tenant data leaks, and emails sent to wrong recipients.

### Allocation by behavior

| Behavior / Risk | Priority Level | Test Type | Technique |
|---|---|---|---|
| Calculate price, tax, and promo codes | Unit / component | Functional / regression | Decision table, boundary, property-based |
| Non-negative inventory under concurrent orders | Component / integration | Concurrency / data integrity | Invariant, concurrent scenario |
| Order and payment API compatibility | Contract / API | Contract / compatibility | Schema and consumer contracts |
| Duplicate payment callbacks | Integration | Reliability / regression | Idempotency and message replay |
| Order placement and cancellation journey | System / E2E | Functional / acceptance | Use-case and state transitions |
| Tenants cannot access other tenants' data | API / system | Security | Role/tenant matrix, negative tests |
| Email sent exactly once to recipient | Integration / E2E | Functional / reliability | Event assertions and side-effect verification |
| System handles peak-hour traffic | System | Performance | Load, stress, and percentile analysis |

### Allocation by timing

- Pull request: unit/component for pricing and inventory, contracts for order/payment, static security checks.
- Post-integration: database/queue integration, idempotency, and notification contracts.
- Nightly: E2E order/cancel journeys, concurrency, and broad regression.
- Pre-release: security assessment, representative profile performance, migration, and acceptance.
- Post-deploy: smoke and synthetic checks for login, catalog browsing, and controlled test order creation.

### Ensuring the matrix reflects architecture

If the payment provider is replaced, contract and integration tests need updating. If only the UI display of totals changes, deep concurrency tests do not necessarily need re-running, though totals and data flowing through the journey still need verification. Allocation must shift with actual boundaries and risks.

## 11. Governing and Maintaining the Allocation Document

### Assigning owners for each section

Assignments can be:

- Module owner responsible for risks and business behavior.
- QA / test architect maintains the level and technique model.
- Development team maintains unit/component and contract tests.
- Platform team maintains pipelines, runners, and test environments.
- Security / SRE handle specialized test types.
- Product owner confirms acceptance criteria and risk levels.

A matrix without an owner quickly becomes obsolete when architecture or test suites change.

### Updating when changes occur

Review the allocation when:

- Adding or removing modules, services, or APIs.
- Changing schemas, events, or dependencies.
- Adding journeys or business rules.
- Experiencing severe defects or incidents.
- Significant changes to flakiness, runtime, or cost.
- Changing platforms, browsers, or environments.
- A test is quarantined or removed.
- Changing gates or release processes.

No need to rewrite the entire document for every commit. Impact-based triggers and update processes are needed.

### Managing versions and decisions

The document should record:

- Version and update date.
- Product scope.
- Owner and approver.
- Major changes from the previous version.
- Allocation decisions and rationale.
- Open risks or exceptions.
- Links to test catalog, pipelines, and traceability.

Keep decision history so the team understands why a test layer was added, moved, or removed.

## 12. Measuring Allocation Effectiveness

### Scope and risk metrics

Track:

- Percentage of critical requirements/risks with linked tests.
- Risks lacking evidence or having only compensating controls.
- Defects caught per level.
- Defects escaping across levels to staging or production.
- Percentage of tests with owners and recent updates.
- Number of skipped, blocked, or quarantined tests.

Do not interpret line-of-code coverage as sufficient proof of business coverage. Use traceability and risk coverage to complement it.

### Speed and stability metrics

Track:

- Feedback time by stage.
- p50/p95 execution duration per level.
- First-pass success rate.
- Flakiness and retry rates.
- Failure investigation time.
- Runner and environment costs.
- Percentage of tests running safely in parallel.

A layer that is too slow or flaky leads teams to ignore it, making reliability an integral part of allocation quality.

### Reviewing gaps and overlaps

Periodically look for:

- Critical risks checked only via a fragile E2E test.
- Multiple tests repeating assertions without adding evidence.
- API or event boundaries lacking contracts.
- Complex logic lacking nearby-level tests.
- Critical journeys lacking E2E or acceptance evidence.
- Non-functional test types left unallocated.
- Old tests no longer tied to current requirements.

Adjust levels and techniques to raise evidence value, not just test count.

## 13. Common Mistakes

- **Equating test levels with test types:** assuming security or regression belongs to only one level.
- **Using rigid percentages:** chasing quotas instead of basing on risk.
- **Listing only suite names:** failing to convey behavior, techniques, and oracles.
- **Pushing all checks to E2E:** making suites slow, flaky, and hard to diagnose.
- **Having only unit tests:** missing contracts, transactions, and real integrations.
- **Mocking all dependencies:** failing to produce evidence for critical boundaries.
- **Repeating identical assertions across levels:** increasing cost without raising detection power.
- **Skipping non-functional types:** neglecting security, performance, resilience, or compatibility.
- **Measuring only test counts:** unknown which risks are protected.
- **Omitting allocation rationale:** hard to change when architecture or risks evolve.
- **No fallback for TIA or missing metadata:** risking skipping mandatory tests.
- **Not managing quarantined tests:** risk areas lose protection over long periods.
- **Failing to update after incidents:** repeating the gaps that caused failures.
- **No assigned owner:** matrix goes stale quickly.

## 14. Required Outputs Before Finalizing Test Allocation

A sufficient allocation should contain:

1. **Glossary:** defining levels, types, and techniques as used by the organization.
2. **Requirements and risk register:** behaviors, attributes, and impact levels.
3. **Architecture map:** modules, services, APIs, events, data, and boundaries.
4. **Allocation matrix:** requirements/risks × levels × types × techniques.
5. **Selection rationale:** why test at that level and why not repeat at others.
6. **Techniques and oracles:** data generation, conditions, and pass/fail criteria.
7. **Environments and dependencies:** execution targets, sandboxes, data, and permissions.
8. **Pipeline plan:** stages, frequency, gates, and expansion conditions.
9. **Evidence:** reports, traces, artifacts, and test links.
10. **Gaps and exceptions:** untested risks, compensating controls, and acceptors.
11. **Owners and governance:** update, review, and approval responsibilities.
12. **Evaluation metrics:** risk coverage, escaped defects, duration, flakiness, and cost.

Before finalizing, review:

- Are levels, types, and techniques clearly distinguished?
- Does each critical risk have at least one suitable way to generate evidence?
- Are tests placed near the boundary producing the behavior to verify?
- Do key integrations have contract or integration evidence?
- Do core business journeys have system/E2E or acceptance evidence?
- Have security, performance, reliability, compatibility, and data integrity been considered?
- Do selected techniques match input domains, states, and condition combinations?
- Does the matrix specify oracles, data, environments, stages, and owners?
- Are proportions based on risk and real data rather than arbitrary quotas?
- Do gaps and exceptions have owners, deadlines, and risk decisions?
- Do pipelines have gates and fallbacks when impact analysis is unreliable?
- Does the document have an update schedule for architectural, defect, and cost changes?

Presenting the allocation of test levels, test types, and key techniques shifts the test strategy from a list of activities to an executable, governable evidence model. When each risk is linked to the right level, test type, technique, oracle, and execution timing, the team can detect faults early, reduce duplicate checks, and clearly explain residual risks. Treat the allocation as a living document, updated alongside architecture, defect history, pipeline capacity, and product requirements.
