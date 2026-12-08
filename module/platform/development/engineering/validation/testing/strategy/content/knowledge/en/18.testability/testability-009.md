# Prioritizing Product Improvements When Testing Costs Stem from Unobservable Design

A team may invest heavily in frameworks, test data, and pipelines yet still spend excessive time verifying a simple behavior. Tests wait on long sleeps because they cannot tell if a task finished; testers query multiple database tables directly to infer state; a bug appears only in integration environments due to hardwired dependencies; or when E2E fails, the team cannot tell whether the request stopped at the API, queue, or worker. In such cases, testing costs stem from how the product is designed, not merely from test code quality.

Within **VALIDATION_TESTING_STRATEGY**, teams must recognize when to prioritize product design improvements to reduce testing costs. The goal is making critical behaviors observable, state verifiable, dependencies controllable, and failures traceable. Teams should weigh improvement benefits against change risk, investment effort, and user impact. Not every testing difficulty demands a product change; decisions must rest on evidence of root causes and long-term value.

## 1. Understanding Testability and Testing Costs

### Testability Is a Product Property

Testability is how easily a team can determine whether a product meets requirements under defined conditions. A product with good testability enables the team to:

- Put the system into the target state in a controlled manner.
- Supply required inputs and conditions without complex manual steps.
- Observe behavior and state through reliable signals.
- Distinguish valid, invalid, and undetermined outcomes.
- Reproduce failure scenarios and pinpoint involved components.
- Clean up or restore state after testing.

Testability is shaped by architecture, interfaces, state models, dependency boundaries, data, asynchronous mechanisms, observability, and operational documentation. It must be considered from requirements and design onward, not only after the product is built.

### Distinguishing Testability from Observability

Observability is how well internal system state and behavior can be inferred from outputs the system emits, such as logs, metrics, traces, events, and business state.

Testability is broader. Beyond observing, teams must control or create test conditions. For example:

- A system with detailed logs yet no way to trigger error states may be observable yet hard to test for recovery.
- An API that creates test data yet exposes no processing status offers input control yet makes outcome verification hard.
- A worker that can replay fixed data and emit correlation-ID-tagged statuses supports both control and observation.

These two properties are tightly linked. Improving observability typically cuts diagnosis costs; improving state controllability typically cuts setup and reproduction costs.

### Testing Costs Have Multiple Components

Do not measure only test execution time. Total testing cost includes:

| Cost Component | Examples |
|---|---|
| Preparation | Manually creating accounts, data, permissions, and initial state |
| Execution | Tests waiting long durations, running many steps, or spinning up numerous services |
| Verification | Querying multiple tables, calling several APIs, or manually reconciling outcomes |
| Diagnosis | Investigating timeouts, fragmented logs, or errors lacking cross-service IDs |
| Restoration | Cleaning data, resetting environments, or handling leftover side effects |
| Maintenance | Updating tests when internal structure changes while business behavior stays constant |
| Coordination | Waiting on environments, privileged personnel, or dependent services to run checks |

One design improvement can reduce several cost items simultaneously. For example, adding an identifiable job status and query API eliminates test sleeps, avoids direct database queries, and makes timeouts far easier to diagnose.

### Recognizing Signs That Costs Stem from Design

Recurring signs suggest the team should consider product improvements:

- Impossible to tell whether an async operation finished without arbitrary waits.
- No supported interface exists to create or read target test state.
- Logic depends directly on the clock, randomness, or external services with no control seam.
- Business state is scattered with no single authoritative source.
- Failures can be detected only by piecing together unlinked logs.
- Tests must tap brittle internal details because the product lacks a stable observation contract.
- A minor change forces rewriting many tests due to tightly coupled components.
- Impossible to isolate a single tenant, account, transaction, or flow in test environments.
- Teams frequently ask operations or developers to perform manual steps to prepare test state.

One difficult test run is not enough to conclude design is poor. Evaluate frequency, impact, root cause, and whether fixes belong at the test or environment layer.

## 2. Separating Design Issues from Test-Suite Issues

### Check Root Causes Before Proposing Product Changes

Not every flaky test indicates a product design flaw. A test might suffer from unstable locators, overly strict assertions, shared data, or bad timeouts. Before proposing product changes, determine which category owns the problem:

| Problem Source | Symptoms | Initial Action |
|---|---|---|
| Test code | Wrong assertions, duplicated setup, UI-structure-coupled selectors | Fix tests, helpers, and oracles |
| Test data | Duplicate data, nondeterministic fixtures, stale state | Improve factories, seeding, and data isolation |
| Environment | Scarce resources, config drift, unstable sandboxes | Standardize and manage environments |
| Pipeline | Wrong concurrency, bad timeouts, missing artifacts | Fix scheduling, settings, and evidence collection |
| External dependencies | Unstable provider or missing sandbox | Contract tests, simulators, or environment agreements |
| Product design | Missing observable status, uncontrollable boundaries, untraceable data | Propose architectural or product contract improvements |

A single test can combine multiple causes. For instance, a test sleeping 60 seconds might face a slow worker, yet also lack a status endpoint indicating completion. Measure actual processing times and inspect observation options before deciding.

### Using Evidence to Confirm Root Causes

Collect evidence such as:

- Number of manual interventions required for the same verification type.
- Average duration from test start to outcome determination.
- Count of test timeouts caused by unknown actual status.
- Rate of failures unclassifiable due to missing logs or correlation IDs.
- Number of tests reading internal data structures directly.
- Degree of sensitivity to execution order or leftover state.
- Frequency of test rewrites triggered by non-contract implementation changes.
- Frequency of assistance needed from service owners or operations.
- Product bugs previously missed because conditions could not be observed or created.

Tie evidence to a specific journey or verification category. Never request major design overhauls merely from a vague feeling that the system is "hard to test".

### Identifying What Cannot Be Solved Cleanly at the Test Layer

Before modifying the product, try less invasive measures where suitable:

- Use already-supported fixtures or setup APIs.
- Replace fixed sleeps with bounded-timeout polling.
- Use fake clocks or fixed random seeds in unit tests.
- Add contract tests at service boundaries.
- Improve correlation IDs inside the test harness if the system already emits matching signals.
- Create isolated test data namespaces.
- Use sandboxes or test doubles for out-of-scope providers.

If these measures still force brittle internal access, manual steps, or unreliable inference, that provides strong justification for product design improvements.

## 3. Design Characteristics That Inflate Testing Costs

### Hidden State or Missing Authoritative Source

When business state scatters across multiple tables or surfaces only in UI rendering, tests struggle to verify outcomes. For example, a report-export job might hold database rows, queue messages, and storage files without exposing unified status to callers.

Possible improvements:

- Define an explicit business state model.
- Establish an authoritative data source for each state.
- Expose status queries via controlled APIs or admin interfaces.
- Record state-transition timestamps and correlation IDs.
- Specify intermediate states, terminal states, and error conditions.

There is no need to expose every internal column. Providing a stable contract sufficient for users, operations, and testing to verify outcomes is enough.

### Hardwired Dependencies

A component calling the system clock, payment service, mailer, or broker directly blocks substituting dependencies and simulating controlled failures.

Possible improvements:

- Route dependencies through clear interfaces or adapters.
- Inject dependencies through appropriate configuration.
- Provide a clock abstraction for time logic.
- Separate business logic from provider SDK/clients.
- Support configurable sandbox endpoints and test doubles safely.
- Define error, timeout, and retry contracts.

The goal is verifying business logic without hitting real services in every test. When verifying real integration itself, matching contract or integration tests remain essential.

### Unisolatable Side Effects

If an action always sends real emails, publishes to shared systems, or executes irreversible transactions, testing becomes expensive and risks unintended fallout.

Possible improvements:

- Support sandboxes or sinks capturing emails and webhooks.
- Separate recording business intent from dispatching external side effects.
- Use idempotency keys and stable event IDs.
- Provide transaction-scoped tracing of side effects.
- Allow adapter configuration in test environments.
- Support compensation or cancellation workflows within allowed business rules.

Never drop arbitrary "skip side effects" flags into production paths. Test configurations must be bounded, authenticated, and unable to disable business or security controls accidentally.

### Uncontrollable Time and Randomness

Logic calling wall-clock time or random generators across scattered sites makes test outcomes vary by execution time. This commonly causes bugs around expirations, recurring schedules, allocations, or auto-generated codes.

Possible improvements:

- Inject `Clock` or a time source into components that need it.
- Separate random generators from business logic.
- Permit seeding in test environments.
- Define time zones and date/time handling rules.
- Record time source or seed in audit/diagnostic context when helpful.

Never expose arbitrary time-altering switches triggerable in production. Control over clocks and seeds must stay confined to configuration or dependency injection.

### Missing Boundaries and Status for Asynchronous Processing

An API returning "accepted" without returning a job ID, status, or query endpoint forces tests into arbitrary waits or raw database reads.

Possible improvements:

- Return a task identifier or correlation ID.
- Expose `accepted`, `processing`, `completed`, or `failed` statuses.
- Define status query methods and status retention duration.
- Record terminal errors and investigable details.
- Support idempotency so retried requests do not spawn duplicate jobs.
- Distinguish request acceptance from business completion.

Statuses must reflect the authoritative source and update per defined semantics. Never report completion before work truly satisfies completion criteria.

### Lack of Cross-Component Traceability

A request crossing APIs, queues, workers, and providers can emit scattered logs lacking linking IDs. When tests fail, the team cannot tell which logs belong to that transaction.

Possible improvements:

- Propagate correlation IDs or trace context across boundaries.
- Attach business IDs to events and logs.
- Log key milestones: request intake, commit, publish, consume, and completion.
- Define structured log fields.
- Link test reports to traces or logs under access controls.
- Mask sensitive data across logs and artifacts.

There is no need to log full payloads. Emit sufficient identifiers and events to reconstruct flows without leaking secrets.

## 4. Identifying High-Value Product Improvements

### Improving Observability

Prioritize when teams cannot determine state, root cause, or processing progress.

Common improvements:

- Meaningful business statuses and query APIs.
- Structured logs carrying correlation IDs.
- Metrics reflecting completion rates, latency, and errors.
- Cross-service traces.
- Audit events for critical transitions.
- Stable, coded, categorized error details.

Benefits extend beyond testing. Operations, customer support, and incident response leverage the exact same signals.

### Improving Controllability

Prioritize when input conditions or target test states are hard to set up.

Examples:

- Clock abstractions.
- Seedable randomness sources.
- Fixture builders or controlled data-creation APIs.
- Adapters for external dependencies.
- Mechanisms for producing error states in test environments.
- Configurable concurrency or retry settings in isolated environments.

Control points require clear boundaries and strict permissions. Never turn test hooks into privileged production backdoors.

### Improving Boundaries and Contracts

Prioritize when tests couple to brittle internal structures or components disagree on state semantics.

Examples:

- Separating domain logic from I/O.
- Defining clear API and event schemas.
- Standardizing error codes and timeout semantics.
- Separating side-effect commands from business processing.
- Applying transactional outbox or idempotency patterns where needed.
- Defining authoritative data sources and consistency rules.

Clean boundaries allow testing at the right level: unit tests for logic, contract tests for communication, integration tests for components, and E2E for journeys.

### Improving Recoverability and Reset

Prioritize when tests leave lingering state that blocks reuse or requires wiping entire environments.

Examples:

- Namespaced data with clear lifecycles.
- Run-ID-scoped cleanup.
- Protected admin APIs to reset test fixtures.
- Transaction rollbacks or isolated databases/schemas.
- Message and job purge mechanisms in test environments.
- Repeatable data seeding.

Resets require safe scopes and permissions. Never provide broad wipe operations capable of hitting shared data by mistake.

## 5. Evaluating Benefits and Costs of Improvements

### Estimating Current Costs

To establish value, estimate recurring costs over a time period:

- Monthly or weekly execution counts for affected tests.
- Setup and execution durations.
- Diagnosis time per failure.
- Manual assistance hours from other teams.
- Test maintenance costs caused by internal changes.
- Costs from late-detected or escaped defects.
- Environment wait times and side-effect cleanup overhead.

You do not need an exact financial model for every proposal. Consistent estimates suffice to compare options and state assumptions.

### Estimating Expected Benefits

An improvement creates value by:

- Cutting execution and wait durations.
- Reducing setup/cleanup steps.
- Lowering flaky test rates.
- Shortening root-cause identification time.
- Reducing reliance on specialists or privileged access.
- Enabling safe parallel execution.
- Raising evidence reliability.
- Reducing production escapes or incident resolution times.
- Being reusable across multiple tests, services, or teams.

Prioritize improvements with broad leverage that address root causes. A shared job-status model can benefit multiple E2E suites, operational monitoring, and customer support.

### Estimating Change Costs and Risks

Account for:

- API or schema changes and consumer impact.
- Implementation, review, and documentation effort.
- Regression risk introduced during modification.
- Security and access-control requirements.
- Performance impact or log storage overhead.
- Backward compatibility and migration plans.
- Ongoing maintenance cost of the new mechanism.

An improvement that simplifies testing yet complicates APIs, expands attack surface, or burdens operations may not justify priority.

### Using a Simple Comparison Model

Evaluate proposals qualitatively against these criteria:

| Criterion | Question |
|---|---|
| Risk impact | Does it help catch or prevent critical defects? |
| Reuse scope | How many tests, journeys, or teams benefit? |
| Recurring savings | How much time or manual effort is saved per run? |
| Evidence quality | Does it make results more trustworthy and verifiable? |
| Implementation cost | How much effort and dependency coordination are required? |
| Change risk | Are compatibility, security, or operations impacted? |
| Confidence level | How strong is the evidence supporting root cause and benefit? |

Rank proposals high when they deliver wide impact, broad reuse, moderate cost, and evidence-backed root causes. Avoid mechanically summing scores across unequally weighted criteria; use the matrix to guide discussion and document rationale.

## 6. Step-by-Step Process for Prioritizing Improvements

### Step 1: Select a High-Cost Journey or Test Group

Use pipeline telemetry, bug reports, and practitioner feedback to target a concrete area. Example: payment E2E tests take excessively long waiting on callbacks and querying multiple tables.

Avoid starting with vague goals like "make the system easier to test". Pick a measurable journey, check type, and cost component.

### Step 2: Map Observation and Control Points

Trace the flow from input to outcome:

- Where are inputs created?
- Who handles authentication and authorization?
- Where is state persisted?
- Which components process asynchronously?
- Where do side effects occur?
- Which states can tests observe?
- How can faults or boundary states be triggered?
- Which data sources must be queried for verification?

Mark places requiring manual steps, internal access, or signal-free waits.

### Step 3: Identify Root Causes

Separate tooling gaps from product capability gaps. For instance:

- Are traces missing because pipelines fail to collect them, or because applications drop trace context?
- Is job completion unknown because tests skip calling a status API, or because the product lacks job status?
- Is data creation blocked due to missing test factories, or because business rules offer no valid creation interface?
- Do tests mock too many layers because architecture lacks boundaries, or because tests target the wrong level?

Record hypotheses, supporting evidence, and verification steps.

### Step 4: Propose the Smallest Change Addressing the Cause

Each proposal should state:

- Observed problem.
- Proposed design change.
- Post-change behavior or contract.
- Benefiting teams and components.
- Compatibility, security, and operational risks.
- How value will be verified post-change.

Favor changes with clear boundaries that ship incrementally. Never redesign an entire system solely for one isolated test if a smaller fix exists.

### Step 5: Prioritize and Assign Owners

Weigh benefits, risks, costs, and uncertainty. Assign appropriate product or engineering owners. If changes cross services, identify a coordinator and involve consumers in review.

### Step 6: Verify Before and After Improvement

Record baselines before modifying:

- Setup, execution, verification, and diagnosis times.
- Timeout or flakiness rates.
- Number of manual steps.
- Number of data sources requiring reconciliation.
- Bug reproducibility.

After the change, run the same test suite under equivalent conditions. Re-measure and verify the product still satisfies functional, security, and operational requirements.

### Step 7: Standardize and Reuse

If the improvement solves a recurring problem, update helpers, test templates, architecture guidelines, or review criteria. Track adoption and exceptions so new mechanisms do not remain known to only one team.

## 7. Example: Cutting Verification Costs for Asynchronous Order Processing

Suppose a user places an order. The API saves the order to the database, emits a queue event, a worker checks inventory, and submits a payment request to a sandbox. The UI displays order status.

### Current State and Costs

The E2E team currently must:

1. Create accounts and products via a separate script.
2. Submit the order creation request.
3. Sleep 45 seconds because worker completion is unknown.
4. Query multiple tables to deduce whether payment succeeded.
5. Search API and worker logs by timestamp.
6. Manually clean orders, messages, and sandbox transactions on failure.

Recurring issues include unexplained timeouts, shared-data interference, and inability to separate slow callbacks from dead workers.

### Root-Cause Analysis

- The API returns only an acceptance code without a stable task ID.
- No order status API exposes sufficient verification details.
- Correlation IDs are not propagated through queue messages.
- Payment provider client logic sits directly inside the handler.
- Test data lacks run-scoped namespaces.

These problems stem partly from product boundary and state design.

### Improvement Proposals

| Proposal | Benefit | Costs or Risks to Weigh |
|---|---|---|
| Return explicit order ID and accepted status | Tests know which resource to track | Must keep API contract compatible |
| Expose authorized order status API | Eliminates multi-table inference | Must define authoritative source and prevent data leaks |
| Propagate correlation ID across outbox, queue, and worker | Connects logs/traces end-to-end | Requires standardizing propagation and retention rules |
| Extract payment adapter and sandbox config | Controls dependency responses | Must protect configs and secrets |
| Support idempotency keys | Enables safe request retries | Must define key scope and expiration window |
| Namespace data by run ID | Enables parallel runs and exact cleanup | Must restrict resource creation and deletion permissions |

### Measuring Post-Improvement Outcomes

The team reruns the same journey and compares:

- Fixed sleeps replaced by timeout-bounded status waits.
- Internal database queries reduced.
- Timeout and flaky rates reduced.
- Time from failure to pinpointing the failing component reduced.
- Two parallel runs no longer overwrite data.
- Payment side effects remain verified via sandbox.
- APIs and logs leak no out-of-scope data or privileges.

Do not assume every improvement must land simultaneously. Start with status and correlation IDs—since both aid testing and operations—then tackle adapters and data namespaces by priority.

## 8. Ensuring Improvements Do Not Degrade the Product

### Protecting Contracts and User Experience

A new status API must reflect real permissions and user needs. Never dump all internal fields or sensitive data merely to simplify test assertions. Provide stable business statuses, clear documentation, and consistent error handling.

When modifying existing contracts, assess consumers, versioning, backward compatibility, and migration paths. Never let testability break working integrations.

### Bounding Test Hooks and Special Configurations

Test hooks help trigger error states, simulate time, or verify side effects. Ensure they:

- Work only in authorized environments or roles.
- Never create authentication or authorization bypasses.
- Cannot activate accidentally in production.
- Emit logs/audits for sensitive admin actions.
- Enforce data caps and resource scopes.
- Pass security review with explicit owners.

Whenever possible, favor dependency injection and boundary adapters over adding privileged test-only endpoints.

### Evaluating Performance and Operational Impact

Extra logs, traces, and statuses can increase storage or latency. Pick appropriate granularity:

- Sample traces under heavy load.
- Keep metric cardinality bounded.
- Avoid placing unique IDs in unbounded metric labels.
- Set retention policies on logs and events.
- Never log sensitive payloads.
- Measure overhead before and after changes.

An improvement creates value when testing and operational gains outweigh maintenance costs while meeting security and performance targets.

## 9. Measuring Effectiveness of Testability Improvements

### Measuring Before and After Costs

Track comparable indicators:

| Metric | How Measured | Meaning |
|---|---|---|
| Setup time | From setup start to test readiness | Measures state-creation complexity |
| Verification time | From action to reliable oracle | Measures outcome observability |
| Diagnosis time | From test failure to root cause | Measures traceability |
| Flaky rate | Inconsistent runs over equivalent total runs | Measures suite reliability |
| Manual step count | Steps requiring human help outside pipeline | Measures self-service level |
| Reuse scope | Tests or teams adopting the new mechanism | Measures leverage |
| Maintenance cost | Time fixing tests due to non-contract changes | Measures boundary stability |

Define measurements consistently. For example, diagnosis time should run until an actionable cause classification, not merely until opening logs.

### Combining Metrics with Qualitative Feedback

Metrics miss nuances. Ask test authors, developers, and operators:

- Do we still need direct database access to verify outcomes?
- When tests fail, do we know which step and component failed?
- Can failure conditions be reproduced without asking others?
- Do tests run safely in parallel?
- Do observation contracts stay stable across internal refactors?
- Did the new mechanism add operational burden?

Tie qualitative feedback to concrete examples to drive next actions.

### Avoiding Gaming the Wrong Metrics

Never:

- Cut test duration by deleting critical assertions.
- Inflate logs endlessly to shorten debugging time.
- Expose unnecessary internal state or admin endpoints.
- Add test hooks serving only one brittle test.
- Count how many tests hit internal APIs as a testability score.
- Declare flakiness solved by skipping or quarantining tests indefinitely.

The goal is lowering the cost of producing trustworthy evidence while upholding product requirements.

## 10. Governing the Improvement Backlog

### Documenting Actionable Proposals

A proposal should specify:

1. Affected journey or test group.
2. Observed symptoms and recurring costs.
3. Evidence confirming design root cause.
4. Proposed product change and related contracts.
5. Benefits to testing, operations, and users.
6. Implementation cost, dependencies, and change risks.
7. Alternative options at the test or environment layer.
8. Before/after measurement plan and completion criteria.
9. Owner, reviewers, and target timeline.

This lets teams compare proposals by value rather than whichever test annoyed someone most recently.

### Prioritizing by Impact Scope

Prioritize an improvement when:

- Design root cause is confirmed.
- The issue recurs across multiple tests or journeys.
- Product risks can be detected earlier.
- Multiple teams or operations benefit.
- Incremental rollout carries controllable risk.
- Impact measurement is clear.

An issue confined to one single test may fit a test-level fix first. Missing job statuses or system-wide correlation IDs typically have far broader leverage.

### Tracking Exceptions and Testability Debt

When an improvement cannot ship immediately, record testability debt with:

- Limitation description.
- Affected tests or journeys.
- Recurring cost and risk.
- Temporary workaround.
- Owner.
- Re-evaluation date.

Temporary workarounds might be polling, test doubles, or controlled manual steps. Prevent workarounds from turning into permanent unreviewed processes.

## 11. Common Pitfalls

- **Blaming product design for every flaky test:** root causes may lie in assertions, data, or pipelines.
- **Adding unstructured logs:** grows volume without aiding traceability.
- **Using internal APIs as permanent oracles:** couples tests to volatile implementation details.
- **Adding uncontrolled privileged endpoints:** trades security risk for test convenience.
- **Treating every manual step as an architectural flaw:** some steps require intentional human control or approval.
- **Over-broad improvements:** raises cost and risk without fixing top-priority causes.
- **Skipping baselines:** cannot prove the change lowered costs.
- **Measuring execution time alone:** ignores setup, diagnosis, cleanup, and maintenance.
- **Mocking all dependencies:** speeds up tests while yielding zero evidence of real integration.
- **Ignoring backward compatibility:** contract changes break existing consumers.
- **Overlooking operational costs:** extra logs, traces, and states can add significant load.
- **Assigning no owner:** proposals get logged without turning into delivered improvements.

## 12. Deliverables Before Locking Improvement Priorities

An improvement prioritization decision should include:

1. **Journey or test area:** scope, users, components, and related risks.
2. **Cost evidence:** setup, execution, verification, diagnosis, cleanup, and maintenance times.
3. **Root-cause analysis:** breakdown across tests, data, environment, dependencies, and product design.
4. **Observation and control map:** states, data sources, dependencies, and fault-injection points.
5. **Proposed change:** contracts, boundaries, states, or signals to improve.
6. **Expected benefits:** cost reduction, reliability gain, reuse scope, and operational value.
7. **Costs and risks:** compatibility, security, performance, rollout, and maintenance.
8. **Priority order:** rationale, uncertainty, dependencies, and decision-maker.
9. **Verification plan:** baseline, post-change checks, and completion criteria.
10. **Ownership and tracking:** implementer, reviewers, timeline, and exception handling.

Before finalizing, review:

- Is testing cost recurring and backed by data?
- Does the root cause truly lie in product design?
- Have test-layer and environment-layer solutions been evaluated?
- Does the improvement make critical behavior easier to observe or control?
- Is the new contract stable, safe, and useful to users or operations?
- Does it avoid data leaks, privilege escalation, or dangerous test hooks?
- Do benefits outweigh change costs and risks?
- Are baselines and post-improvement metrics defined?
- Are ownership and maintenance plans assigned?

Prioritizing product improvements when testing costs stem from unobservable design addresses recurring causes instead of compensating endlessly with manual steps and brittle tests. Rely on evidence, choose changes with clear boundaries and benefits, and re-measure ability to set up, observe, and diagnose outcomes. Through this practice, testability becomes an engineered property sustained alongside product quality.
