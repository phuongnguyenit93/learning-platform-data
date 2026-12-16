# System Testing for Complete Product Behavior

A ticketing application may have every individual component working well: the search service returns accurate lists, the inventory service reserves seats, the payment service records transactions, and the notification service sends emails. However, when a customer goes through the full journey from searching for trips to receiving a ticket, the system can still fail: an expired seat hold gets confirmed, payment succeeds without updating the order, the email shows the wrong departure time, or a customer can view another account's ticket.

These discrepancies must be evaluated at the **system level (system testing)**. System testing checks an integrated system as a whole, within a defined environment, to evaluate whether the system satisfies functional and non-functional requirements. The focus is on the behavior and attributes of the complete product within the defined scope, including cross-component interactions and critical usage flows.

This lesson belongs to the **Levels and Scope** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Learners will distinguish system testing from other levels, define scope and test basis, design risk-based scenarios, prepare environments and data, test functional and non-functional aspects, record evidence, and assess system readiness.

## 1. Learning Outcomes

After this lesson, you can:

1. Define system testing and explain the objective of testing an integrated product as a whole.
2. Distinguish system testing from component/unit testing, integration testing, and acceptance testing.
3. Identify test basis, in-scope, out-of-scope, assumptions, dependencies, and environments for system testing.
4. Select test conditions and test scenarios based on requirements, user journeys, and risks.
5. Design test cases including preconditions, data, steps, expected results, and evidence.
6. Plan functional and non-functional testing at the system level.
7. Prepare data, configurations, and environments sufficiently representative of the test objective.
8. Classify results, report defects, evaluate coverage, and present residual risks prior to release decisions.

## 2. What Is System Testing?

**System testing** is the test level that evaluates a completely integrated system against specified system requirements. Depending on product scope, the system may encompass applications, services, databases, user interfaces, configurations, queues, external service integrations, and necessary operational components.

System testing answers questions such as:

- Can users complete the primary functional flows?
- Are business rules enforced consistently across the system?
- Is data transmitted, stored, displayed, and updated properly across components?
- Does the system meet performance, security, usability, compatibility, and recovery requirements?
- Under network errors, timeouts, abnormal data, or repeated actions, how does the system respond?
- Does the product have enough evidence to move to acceptance evaluation or the next release step?

System testing is typically performed after required components have been integrated and a deployable build is available. It can be repeated across multiple development cycles rather than happening only once at the end of a project.

### 2.1. Test Objects at the System Level

Depending on architecture and scope, test objects may include:

- Web, mobile, desktop applications, or embedded devices.
- Backends, API gateways, business services, and databases.
- Integrations with payment gateways, email, SMS, maps, or partner systems.
- Queues, schedulers, caches, file storage, and synchronization mechanisms.
- Configurations, authorization, feature flags, and deployment procedures.
- Business flows spanning multiple components from start to final outcome.

Not every external dependency needs to be included in every system test run. Sandboxes or simulated services can be used to control conditions, but limits must be documented: testing with stubs does not prove partner production integration works.

### 2.2. Key Objectives

System testing aims to evaluate:

1. **Functional completeness:** the system performs functions per requirements.
2. **End-to-end correctness:** data and state remain consistent across components.
3. **Interface suitability:** users and external systems exchange data per contract.
4. **Quality attributes:** performance, security, usability, compatibility, reliability, and recovery per requirements.
5. **Behavior under error conditions:** system handling of exceptions, timeouts, retries, load, and unexpected states.
6. **Readiness level:** providing evidence for decisions to advance to acceptance testing, release, or next steps.

System testing does not prove the system is defect-free. It tells what was checked within the recorded scope, data, and environment.

## 3. Distinguishing System Testing from Other Levels

Test levels differ in test object, objectives, and types of issues typically detected. They complement one another.

| Level | Target | Typical Objective | Example |
|---|---|---|---|
| **Component/Unit testing** | Function, class, or individual component | Check internal logic within a small scope | Calculate a 10% discount |
| **Integration testing** | Communication between two or more components | Check contracts, data, states, and interactions | Booking calls inventory and payment |
| **System testing** | Complete integrated system within defined scope | Evaluate behavior and attributes of the whole system against system requirements | Customer searches trips, selects seat, pays, and receives ticket |
| **Acceptance testing** | Product/solution against acceptance criteria and stakeholder needs | Evaluate fitness for purpose or acceptance conditions | Business staff and representative customers confirm ticketing workflow |

### 3.1. System Testing vs. Integration Testing

Integration testing focuses on interactions between components or systems. For example, checking that the booking service sends the right request to inventory, handles responses, and updates status.

System testing takes a broader view: whether a complete journey operates properly from the whole-system perspective. It may involve checking integrations, yet the central question is which requirements the overall system satisfies.

A defect can appear at both levels. For example, a payment callback failing to update a booking can be caught by integration testing between payment and booking; system testing of the ticket purchase flow can also detect the discrepancy when the customer receives no ticket. Recording the level of detection helps analyze defect location and impact scope.

### 3.2. System Testing vs. End-to-End Testing

End-to-end (E2E) describes testing a flow across components from start point to final result. E2E is often a design approach/technique used in system testing, though the two terms do not always share the exact same scope.

- A system test may check a system attribute at one interface or partial feature without running an entire journey.
- An E2E test typically focuses on a user journey or transaction spanning multiple components.
- An E2E test crossing external systems may belong to system testing or acceptance testing depending on objectives, test basis, and evaluators.

What matters is describing **system scope and test boundaries**, rather than merely attaching the label E2E.

### 3.3. System Testing vs. Acceptance Testing

System testing is typically executed by the development/testing team against system requirements. Acceptance testing evaluates the product against acceptance criteria, business needs, or contractual terms; users, product owners, or subject matter experts may participate.

A system can pass system testing yet still fail acceptance if the experience is unsuitable or business criteria are unmet. Conversely, a successful UAT session does not replace technical checks on load, security, integration errors, and data state.

## 4. Defining System Testing Scope

Scope must state **what is tested, what is not tested, where, under what conditions, and based on what basis**. If scope is unclear, test conclusions are easily over-interpreted beyond actual evidence.

### 4.1. Test Basis

Test basis may include:

- Approved system requirements and non-functional requirements.
- Acceptance criteria and business rules.
- Use cases, user journeys, and state diagrams.
- API contracts, protocols, and integration docs.
- Architecture, data models, and configurations.
- Threat models, permission matrices, and security policies.
- Risks, historical defects, incidents, and operational requirements.

Each source should carry an ID/version for traceability. When documents conflict, identify the authoritative source and record the decision before locking expected results.

### 4.2. In Scope and Out of Scope

Example system test scope for a ticketing platform:

**In scope**

- Searching trips, selecting seats, holding seats, and paying.
- Booking, inventory, payment, and ticket issuance states.
- Access permissions for tickets and passenger info.
- Confirmation notifications and local-time display.
- Trip search performance under agreed load.
- Behavior during timeouts, retries, and dependent service failures.

**Out of scope or tested separately**

- Detailed internal testing of individual third-party libraries.
- Load testing entire partner infrastructure outside our control.
- Business operations evaluation outside the defined ticketing workflow.
- Destructive or penetration testing against production without approval.

Out of scope does not mean the risk disappears. Document the exclusion reason, impact, and who is responsible for evidence in another scope.

### 4.3. System Boundaries and Dependencies

A simple boundary diagram:

~~~mermaid
flowchart LR
    U["Customer / Web / Mobile"] --> G["API Gateway"]
    G --> S["Ticketing System"]
    S --> B["Booking"]
    S --> I["Inventory"]
    S --> P["Payment Adapter"]
    S --> N["Notification"]
    P --> X["External Payment Gateway"]
    N --> M["Email/SMS provider"]
    S --> D[("Database")]
~~~

In system testing, the team must decide:

- Do the payment gateway and email provider use sandboxes, mocks, or authorized real environments?
- Which data belong to the system, and which come from partners?
- When a partner fails to respond, what is the expected result?
- Can logs/traces correlate the same booking across services?
- Can tests reset data and avoid generating real transactions?

Clear boundaries clarify which conclusions belong to the system under test and which depend on external components.

## 5. Risk Analysis to Prioritize System Tests

System tests typically have larger scope and higher execution cost than lower-level tests. It is impossible to check every possible combination in every environment. Prioritize by impact, likelihood, exposure, and detectability.

### 5.1. Identifying Risks

Common risk categories:

- **Business:** wrong monetary calculations, wrong permissions, wrong states, wrong refund/cancellation conditions.
- **Data:** loss, duplication, bad formatting, wrong timezones, or inconsistency.
- **Integration:** timeouts, duplicate callbacks, out-of-order messages, incompatible schemas.
- **Security:** unauthorized access, information leakage, API abuse.
- **Performance:** latency, throughput, resource bottlenecks, and degradation under increasing load.
- **Usability:** users unable to complete tasks or misinterpreting outcomes.
- **Operational:** failed deployments, non-working rollbacks, missing logs/alerts, or unrecoverable backups.

### 5.2. Prioritization Example

An Impact and Likelihood scale from 1 to 5 can guide discussion. Product scores are only relative rankings, not statistical probabilities without proper data.

| Risk | Impact | Likelihood | Illustrative Score | Testing Direction |
|---|---:|---:|---:|---|
| Two customers successfully buy the same seat | 5 | 4 | 20 | System flow and concurrency/integration |
| Payment retry causes double charge | 5 | 3 | 15 | E2E, timeout, idempotency, reconciliation |
| Customer views another account's ticket | 5 | 3 | 15 | System security/authorization |
| Wrong departure time displayed | 4 | 3 | 12 | Multi-timezone system testing, notifications |
| Trip search slow at peak hours | 3 | 3 | 9 | Performance testing |
| Decorative icon slightly misaligned | 1 | 2 | 2 | UI review/testing per appropriate scope |

These scores are purely illustrative. Real projects must rely on incident data, architecture, user segments, contractual obligations, and authorized judgment. High-impact risks may require mandatory testing even when likelihood is low.

### 5.3. From Risks to Test Conditions

Example:

| Risk ID | Potentially Harmful Situation | System-Level Test Condition |
|---|---|---|
| R-01 | Seat hold expires yet payment/confirmation still succeeds | Payment journey before, right at, and after hold deadline |
| R-02 | Double-selling a seat | Two users simultaneously confirm the same seat |
| R-03 | Double charge on retry | Lose response after payment then resend with same key |
| R-04 | Ticket information leak | User A accesses User B's ticket ID |
| R-05 | Wrong departure time | Create ticket and notification for user in another timezone |
| R-06 | Trip search too slow | Expected load sustained for agreed duration |

One risk may require multiple test conditions and test cases across multiple levels. System tests should pick scenarios proving overall behavior, while unit/integration tests verify internal conditions and interactions deeply.

## 6. Planning System Testing

The plan must describe objectives, scope, test basis, strategy, environment, data, staffing, schedule, criteria, and reporting.

### 6.1. Test Objectives

Objectives should be concrete, for example:

- Verify customers can complete the ticket booking journey from search to ticket receipt.
- Verify a single seat cannot be successfully sold to two bookings.
- Verify payment retries do not create duplicate transactions/tickets.
- Verify users cannot view another account's tickets.
- Evaluate trip search response time against approved thresholds and load.

Avoid vague goals like "test the entire system" without measurable criteria, scope, and evidence.

### 6.2. Strategy and Scope

Select:

- Main functional flows and exception branches.
- Non-functional requirements to evaluate at the system level.
- Participating components/dependencies and simulation approaches.
- Environments, devices, browsers, regions, and configurations.
- Test techniques: use case, state transition, decision table, exploratory, performance, security, etc.
- Automated checks in pipelines vs. manual test sessions.
- Regression scope upon changes.

### 6.3. Resources and Schedule

Estimates must consider flow counts, integration complexity, environment stability, data setup time, external dependencies, and defect investigation time. If the payment sandbox operates only during certain hours, that schedule constraint must go into the plan.

### 6.4. Risks of the Testing Activity Itself

System testing also carries risks:

- Shared data mutated between test cases.
- Unrepresentative environments or unstable external services.
- Flaky automated tests undermining confidence.
- Load tests impacting other systems.
- Unintended real transactions occurring.
- Logs containing personal info or secrets.

Define isolation, load limits, resets, data protection, incident handling, and blocked classification rules.

## 7. Designing System-Level Test Scenarios and Test Cases

System testing typically starts from user journeys, system requirements, states, and risks. A scenario outlines a usage goal; a test case specifies data, preconditions, steps, and expected results.

### 7.1. Train Ticketing System Example

Suppose these illustrative requirements are approved by the owner for this lesson:

| ID | Illustrative Requirement |
|---|---|
| SYS-01 | Customers can search trips by valid origin station, destination station, and travel date |
| SYS-02 | System does not confirm selling the same seat/trip to more than one booking |
| SYS-03 | Seats are held for 10 minutes; at or after expiration, unpaid bookings cannot be confirmed |
| SYS-04 | Retries with the same idempotency key do not create a second charge or ticket |
| SYS-05 | Customers can view only tickets belonging to their own account |
| SYS-06 | Tickets and notifications display times in the specified local timezone |
| SYS-07 | Trip search achieves p95 ≤ 2 seconds at 100 requests/second for 10 minutes in the agreed performance environment |

These are illustrative data, not universal industry standards. Real projects must confirm hold-timeout policies, target loads, timezones, and contracts with stakeholders.

### 7.2. Scenario: Customer Purchases a Ticket Successfully

**Objective:** verify the journey from searching trips to receiving a ticket.

**Preconditions:**

- System test build and environment are specified.
- Test customer account and valid permissions exist.
- Train trip with available seats, schedule, and prices are seeded.
- Payment gateway is in sandbox mode with test payment method.
- Notification service is routed to a sandbox/test mailbox.

**Steps:**

1. Log in with the customer account.
2. Search trips by valid origin, destination, and date.
3. Select a trip and an available seat.
4. Hold the seat and verify hold expiration time.
5. Apply a promo code if included in the scenario.
6. Submit sandbox payment.
7. Wait for payment/callback outcome per defined flow.
8. Open the ticket page and inspect details.
9. Check confirmation email/notification.

**Expected result:**

- Selected trip and seat match input data.
- Booking transitions to paid status per rules.
- Exactly one valid payment transaction exists.
- Ticket is issued once and linked to the right booking/customer.
- Time, stations, seat, price, and reference code match across UI, API, ticket, and notification.
- No data from another account appears.

### 7.3. Sample System Test Cases

| Test ID | Scenario/Condition | Core Expected Result | Risk |
|---|---|---|---|
| SYS-T01 | Customer buys ticket for available trip and payment succeeds | One PAID booking, one valid transaction, one issued ticket | R-03 |
| SYS-T02 | Hold seat then confirm right at the 10-minute mark | Expired booking must not be confirmed | R-01 |
| SYS-T03 | Two customers confirm the same seat nearly simultaneously | At most one booking succeeds; inventory state consistent | R-02 |
| SYS-T04 | Payment succeeds but client times out, then retries with same key | No second charge/ticket; status returned per contract | R-03 |
| SYS-T05 | Customer A accesses Customer B's ticket ID | Rejected per policy, no ticket data leaked | R-04 |
| SYS-T06 | Customer in another timezone opens ticket and receives notification | Displayed time follows approved local timezone rule | R-05 |
| SYS-T07 | Search trips under target load | p95 and error rate meet agreed thresholds | R-06 |

Not every system test case must go through the UI. Some can use APIs or data-driving tools to verify system behavior. However, ensure the chosen path still represents the target and boundaries under evaluation.

### 7.4. Checking Expiration Time

If a seat is held at 10:00:00 UTC and expires at 10:10:00 UTC, boundary test conditions are:

| Test ID | Confirmation Time | Expected |
|---|---|---|
| SYS-HOLD-01 | 10:09:59 UTC | Can confirm if other conditions are valid |
| SYS-HOLD-02 | 10:10:00 UTC | Must not confirm |
| SYS-HOLD-03 | 10:10:01 UTC | Must not confirm |

At system testing, check end-to-end outcomes: booking, inventory, and payment are not in conflicting states. Low-level tests can use fake clocks to test time logic; system testing needs ways to control time or create reproducible states without actually waiting 10 minutes on every run.

### 7.5. Testing Seat Contention

A concurrency test case requires:

- Two independent accounts or sessions.
- Same trip and same seat.
- Synchronization mechanism for sending requests together.
- Verified initial data and state.
- Checking responses for both requests.
- Checking final state in booking, inventory, and issued tickets.

Expected is not merely "one request returns an error." Verify **two valid bookings/tickets do not exist for the same seat/trip**. Controlled repeated runs increase chances of catching race conditions, though several passing runs do not prove zero defects under all conditions.

## 8. Functional Testing at the System Level

Functional system testing verifies functions and business rules when the whole system operates under defined conditions.

### 8.1. Main and Alternative Flows

For a journey, consider:

- Typical happy path.
- Valid data at boundaries.
- Users lacking permissions or in invalid states.
- Invalid data or unavailable resources.
- Repeated actions, refresh, back/forward, or multiple open tabs.
- Timeouts, network drops, and slow responses.
- Cancellations, rollbacks, retries, and recovery.

Do not turn every combination into a separate E2E test. Deep logic can be tested in unit/integration, choosing representative system scenarios for cross-system risks.

### 8.2. Checking Data Consistency

When the same info appears in multiple places, compare:

- Request and response values.
- States in UI and API.
- Booking/inventory/payment records.
- Emitted messages and recipient data.
- Ticket contents, emails, and transaction history.

For example, the API reporting payment success while the ticket remains pending is a system discrepancy even if the payment service passed its own tests.

### 8.3. Checking Permissions and Role-Based Behavior

System tests can verify behavior across roles:

- Customers view only resources belonging to their own account.
- Support staff perform only granted actions.
- Administrators hold management rights per policy.
- Expired or revoked tokens are no longer accepted.

Use independent accounts/roles and distinct data. Checking only that a button is hidden in the UI does not prove the backend rejects unauthorized requests.

## 9. Non-Functional Testing at the System Level

System testing is not purely functional. Many quality attributes are meaningful only when evaluating the integrated product in a reasonably representative environment.

### 9.1. Performance Testing

Evaluates response times, throughput, resource usage, and error rates under defined load conditions.

Common types:

- **Load testing:** expected or target operational load.
- **Stress testing:** beyond expected levels to find limits and how the system degrades.
- **Spike testing:** sudden increases/decreases in load.
- **Endurance/soak testing:** sustained load to detect resource leaks or degradation.
- **Scalability testing:** evaluating capacity growth when adding resources.

A measurement plan must state endpoints/tasks, load profiles, ramp-up/sustain durations, data, configs, percentiles, error rates, and resources. Do not compare two results if environments or load generation methods differ significantly without explanation.

### 9.2. Security Testing

Checks behaviors related to authentication, authorization, data protection, sessions, inputs, auditing, and security configurations within permitted scope.

Examples:

- Account A cannot access B's ticket by changing the ID.
- Requests with missing or expired tokens are rejected.
- Regular users cannot perform admin actions.
- Sensitive data does not appear in unnecessary logs/responses.
- Rate limiting and error controls work per requirements.

System security testing must obey scope, permissions, and safety procedures. Deep penetration testing may be a separate activity with corresponding plans and approvals.

### 9.3. Usability and Accessibility

Evaluates whether target users can understand and complete tasks, whether messages aid error recovery, and whether interfaces support committed accessibility methods.

Examples:

- Customers distinguish "seat held" from "ticket purchased."
- When payment is pending, UI does not prematurely report success.
- Users accurately understand departure times and timezones.
- Primary flows work via keyboard and assistive technologies per agreed criteria.

Usability testing needs representative participants and tasks; an automated script clicking through UI screens cannot replace observing how users comprehend the product.

### 9.4. Compatibility and Localization

Checks supported matrices of devices, browsers, operating systems, resolutions, languages, date/time formats, currencies, and timezones.

Every combination does not need to run. Choose representative and high-risk configurations; clearly document the tested matrix and uncovered portions.

### 9.5. Reliability, Resilience, and Recovery

Evaluates the ability to keep operating or recover when a component fails:

- Payment service times out.
- Notification provider is unavailable.
- Messages are delivered repeatedly or late.
- An instance restarts.
- Database connection drops.
- A new deployment needs rollback.

Expected results must define safe states, preserved data, notifications, and continuation capability. Do not merely check that the system "does not crash"; verify final state and consistency.

## 10. Preparing System Test Environments and Data

### 10.1. Environments Must Be Sufficiently Representative

Specify:

1. Build/commit, version, and feature flags.
2. Application, service, and database configurations.
3. Dependent service versions, sandbox/mock/real endpoints.
4. Infrastructure, resources, instance counts, and network.
5. Devices, browsers, operating systems, locales, and timezones.
6. System clocks and time-control mechanisms if tests involve deadlines.
7. Logging, metrics, tracing, and evidence access permissions.

Staging may resemble production yet still differ in data, load, permissions, network, or configs. Conclusions must be bounded to the tested environment.

### 10.2. Preparing Test Data

Test data should include:

- Accounts with different roles/permissions.
- Valid and invalid business data.
- Before/after states for bookings, payments, and inventory.
- Data close to time, amount, quantity, and limit boundaries.
- Data capable of creating concurrent contention.
- Sufficiently large and realistically distributed data for performance testing.

Every case needs clarity on where data comes from, who owns it, how to reset it, and how to avoid affecting other cases. Prefer synthetic/anonymized data; do not use real payment data or real personal information outside permitted policies.

### 10.3. State Management and Cleanup

System tests often create many linked objects. Ensure:

- Unique IDs per test run.
- Recording initial state.
- Data isolation between tests.
- Cleaning up simulated bookings, payments, and notifications post-run.
- Environment recovery mechanisms if tests abort mid-run.
- Ensuring cleanup does not wipe another team's data.

If tests cannot self-reset, document the procedure and responsible owner. Leftover data can cause false failures or mask defects in later tests.

## 11. Entry Criteria and Exit Criteria

### 11.1. Entry Criteria

Examples of conditions to check:

- Test basis, scope, and acceptance criteria have clear versions.
- Deployable build matches the delivered version.
- In-scope components are integrated to the required level.
- Environment and dependent services are ready.
- Data, accounts, permissions, and observability tools are prepared.
- Test cases, expected results, and test procedures are reviewed.
- Blockers preventing result interpretation are resolved or have decisions.

If some conditions are unmet, the team can run independent tests that remain meaningful and mark the rest BLOCKED. Do not turn entry criteria into an excuse to delay all feedback.

### 11.2. Exit Criteria

Examples:

- High-priority tests are executed or have handling decisions.
- PASS/FAIL/BLOCKED/NOT RUN results are summarized.
- Severe defects are fixed, verified, or have risk-acceptance decisions.
- Critical requirements have traceability evidence.
- Key non-functional attributes are measured under approved conditions.
- Untested risks, environment limits, and assumptions are reported.
- Monitoring, rollback, or post-release plans exist where appropriate.

Do not declare "zero defects" as an absolute guarantee. Exit criteria support decisions grounded in evidence and residual risks.

### 11.3. Release Decision Criteria Example

For a ticketing system, an organization might require:

- Zero unresolved severe defects involving double-selling seats, double charging, or unauthorized access without approved mitigation.
- Search, seat hold, payment, and ticket issuance flows pass system criteria.
- Performance test results meet agreed thresholds.
- Post-deployment smoke tests pass.
- Monitoring and alerts for failed transactions, latency, and booking states are ready.

These are illustrative examples. Thresholds, severity levels, and risk-acceptance authorities must be set by the organization.

## 12. Execution, Defect Logging, and Reporting

### 12.1. Classifying Results

- **PASS:** actual matches expected under recorded conditions and required evidence is confirmed.
- **FAIL:** actual differs from expected; confirmed discrepancy.
- **BLOCKED:** unable to execute/conclude due to environment, data, permissions, dependencies, or test basis.
- **NOT RUN:** not yet executed.
- **SKIPPED/NOT APPLICABLE:** skipped with documented rationale per process.

A failing test does not automatically prove an application defect. Check build, data, scripts, oracles, and environment before concluding.

### 12.2. System-Level Bug Report Contents

| Field | Example |
|---|---|
| Title | Booking does not transition to PAID after successful payment callback |
| Requirement/Risk | SYS-04 / R-03 |
| Environment/build | System test staging, recorded build |
| Preconditions | Valid booking, payment sandbox ready |
| Steps | Create booking, submit payment, receive success callback, read booking status |
| Expected | Booking transitions to PAID; one transaction and one valid ticket |
| Actual | Payment succeeded yet booking remains PENDING |
| Evidence | Requests/responses, correlation ID, logs/traces, sanitized data states |
| Impact | Customer charged yet receives no ticket |
| Severity/Priority | Assigned per project criteria and consequence |

Bug reports must separate observations from root-cause hypotheses. For instance, "payment callback was not processed" should be noted only as a hypothesis until traces prove it.

### 12.3. System Test Report

Reports should state:

- Scope, build, environment, data, and execution timeframe.
- Test basis and focus requirements/risks.
- Test counts by status, without folding blocked/not run into pass.
- Defects by severity, status, and impact.
- Non-functional results alongside measurement conditions.
- Traceability evidence and limitations.
- Residual risks, recommendations, and decision-makers.

Do not report merely "95% tests passed" without stating what risks the remaining 5% cover, which tests did not run, and whether the environment was representative.

## 13. System Test Coverage by Requirements and Risks

### 13.1. Traceability Matrix

| Requirement/Risk | Test ID | Check Type | Illustrative Status |
|---|---|---|---|
| SYS-01: trip search | SYS-T01 | Functional/system | Not run |
| SYS-02: no double selling | SYS-T03 | Concurrency/system | Not run |
| SYS-03: hold expiration | SYS-T02 | State/time boundary | Not run |
| SYS-04: retry no double charge | SYS-T04 | E2E/integration | Not run |
| SYS-05: ticket access permissions | SYS-T05 | Security/system | Not run |
| SYS-06: local timezone | SYS-T06 | Compatibility/localization | Not run |
| SYS-07: search p95 | SYS-T07 | Performance/system | Not run |

Forward traceability shows which tests cover each requirement; backward traceability shows which requirement/risk a test supports. Statuses in the table are illustrative planning placeholders, not execution results.

### 13.2. Coverage Perspectives

- **Requirement coverage:** which requirements have tests and valid evidence?
- **Scenario coverage:** which main flows, alternative flows, and exceptions were tested?
- **State/transition coverage:** which states and transitions were exercised?
- **Environment coverage:** which devices, browsers, configs, and regions were tested?
- **Risk coverage:** which high-priority risks have mitigation evidence?
- **Non-functional coverage:** which quality attributes were measured and under what conditions?

No single metric captures overall system quality. Code coverage does not prove the system meets business needs; a high E2E test count does not guarantee concurrency/security were checked.

### 13.3. Prioritizing Uncovered Areas

When time is constrained, consider:

1. Consequence if a failure occurs.
2. Likelihood and frequency of triggering conditions.
3. Exposure to users or data.
4. Detectability after release.
5. Evidence already gathered at lower levels.
6. Cost and reliability of additional checks.

If unit tests cover pricing formulas well, system tests can focus on total consistency across UI, API, orders, and payment gateway. If concurrency is a major risk, run appropriate integration/system tests rather than simply adding UI tests.

## 14. System-Level Regression

Changing one component can affect cross-system behavior. Regression testing selects relevant tests to detect unintended side effects.

For example, changing pricing logic can affect:

- Quote and cart pages.
- Order totals.
- Requests to payment providers.
- Receipts and transaction histories.
- Refunds/order cancellations.
- Revenue reports.

Not every system test must run after every commit. Select tests via impact analysis, run fast smoke suites in CI, and run broader regression before release. High-priority tests must rerun whenever changes touch risk areas.

Confirmation testing verifies a specific defect is fixed; regression testing checks that changes did not break related areas. The two activities serve different purposes though often run in the same cycle.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Confusing system tests with oversized unit tests | Fails to check integrated system behavior | Identify whole-system test object and boundaries |
| Running only happy paths | Misses states, retries, dependency errors, and permissions | Select branches by requirements and risks |
| Treating E2E as all of system testing | Skips system attributes outside a UI journey | Combine API/system, non-functional, and other observation points |
| Checking only the UI | Misses persisted states and transactions | Cross-check responses, data, and relevant side effects |
| Using unrepresentative environments without stating limits | Conclusions get over-interpreted | Record build, config, data, load, and dependencies |
| Testing with shared data | Results depend on order and stale state | Isolate, seed, and reset data |
| Looking only at pass rates | Masks high risks not yet executed | Report by requirement/risk and status |
| Assuming staging pass guarantees production safety | Ignores real load, data, and configs | Combine canary, monitoring, and recovery plans |
| Ignoring side effects | Response looks right yet data/state is wrong | Check final states and related transactions |

## 16. Practice Exercises

### Exercise 1 – Distinguishing Levels

Classify these activities:

1. Check a discount calculation function with one input.
2. Check that booking calls inventory per contract.
3. Check a customer searching trips, holding a seat, paying, and receiving a ticket.
4. Business staff confirm the ticketing workflow aligns with operational policy.

**Hint:** (1) component/unit; (2) integration; (3) system/E2E; (4) acceptance/UAT. Some tests may overlap in scope; classify by objective and test basis.

### Exercise 2 – Defining Scope

A system test checks ticket purchasing via web, payment sandbox, and email sandbox. Name three items to include in scope and two limitations you cannot conclude from this test.

**Hint:** Record build, environment, components, and sandboxes; record payment flow, data, and expected outcomes. Cannot conclude production payment gateway or real email provider behave identically to sandboxes; cannot extrapolate production performance if load/environment are unrepresentative.

### Exercise 3 – Designing Expiration Test Cases

A seat is held at 10:00:00 UTC, expires after 10 minutes, and must not confirm right at expiration. Write three test cases before, at, and after the boundary.

**Answer:** 10:09:59 confirmed if other conditions hold; 10:10:00 rejected; 10:10:01 rejected. At the system level, also check booking, inventory, and payment states.

### Exercise 4 – Concurrency Risk

Two customers both select seat A12. Is checking only that the second request's response returns an error enough? Why?

**Answer:** Not enough. Check final states of booking, inventory, and tickets; ensure at most one valid booking/ticket exists for A12 on that trip and no invalid side transactions occurred.

### Exercise 5 – Evaluating Performance Results

A team reports p95=1.8 seconds without recording load, data, or environment. Can we conclude SYS-07 passed?

**Answer:** Not yet. Load conditions of 100 requests/second for 10 minutes, agreed environment, endpoints, data, sample size, error rate, and measurement method are needed. A p95 number lacking context is insufficient evidence.

### Exercise 6 – Analyzing Residual Risk

All functional tests passed, yet concurrency tests were blocked because the environment cannot send concurrent requests. Should the team report that system testing is complete?

**Hint:** Clearly report executed functional tests and blocked concurrency tests; state the unverified double-selling risk, environment/alternative options, and authorized decision-maker. Do not count blocked as pass.

## 17. System Testing Checklist

- [ ] System, version, boundaries, and dependencies are identified.
- [ ] Test basis and system requirements have clear versions.
- [ ] In scope, out of scope, assumptions, and limitations are documented.
- [ ] High-priority risks are translated into test conditions/scenarios.
- [ ] Appropriate main flows, alternative branches, errors, states, and exceptions exist.
- [ ] Expected results have reliable, verifiable oracles.
- [ ] Environment, data, accounts, permissions, and configs are sufficiently representative.
- [ ] Functional and non-functional tests exist per requirements.
- [ ] External integrations using sandbox/mock/real services are explicitly stated.
- [ ] Final data/states and key side effects are verified.
- [ ] Entry criteria and exit criteria are agreed upon.
- [ ] PASS/FAIL/BLOCKED/NOT RUN are accurately classified.
- [ ] Defects include steps, expected, actual, evidence, impact, and traceability.
- [ ] Requirement/risk/test matrix shows what ran and what did not.
- [ ] Residual risks, environment limits, and release recommendations are reported.
- [ ] Appropriate regression, smoke, monitoring, and rollback plans exist.

## 18. Key Takeaways

**System testing evaluates a completely integrated system as a whole** against system requirements. It verifies cross-component behavior and quality attributes within defined scope, environment, and data. System testing differs from component/unit and integration testing in focus, and from acceptance testing in objective and evaluation criteria, though the activities complement each other.

A valuable system test starts with a clear test basis and boundaries, prioritizes by risk, uses scenarios/test cases with reliable expected results, reproducible environments and data, and evidence of final state. Beyond functional flows, consider performance, security, usability, compatibility, and recovery when those attributes are in requirements.

System testing conclusions must state **what was tested, on which build and environment, what evidence was gathered, which tests were blocked/not run, and what residual risks remain**. That provides a transparent basis for deciding next steps instead of relying solely on test counts or a pass percentage.
