# Shifting Feedback Early (Shift Left) and What Can Be Done Before Running Code

> **Testing in the SDLC** — A lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. Shifting feedback early (*shift left*) brings quality thinking and testing activities to earlier points in the software development lifecycle. Teams can examine requirements, analyze risks, inspect designs, craft acceptance criteria, and prepare data and environments even before executable code exists. The goal is to catch ambiguities and issues early, reduce rework costs, and prepare effectively for dynamic testing later.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of **shift left** in the software development life cycle (SDLC) and why early feedback is valuable.
2. Distinguish static testing, dynamic testing, and quality assurance activities that can occur before executing code.
3. Identify actions achievable from ideation, requirements, and design through pre-build preparation.
4. Perform requirements reviews, risk analysis, testability clarification, and acceptance criteria authoring.
5. Transform requirements into test conditions, preliminary test cases, data, environments, and test strategies.
6. Collaborate across product, development, testing, UX, operations, and security to address issues early.
7. Recognize the limits of shift left and avoid mistakenly assuming pre-code checks replace dynamic testing.
8. Establish an early-feedback plan suited to project scale, risk, and development model.

## 1. Opening Scenario: Catching a Requirement Error Before Coding

An e-commerce team receives a requirement:

> "Orders of 1,000,000 VND and above qualify for free shipping."

Developers prepare to implement it using a total-amount comparison. A tester joins the refinement session and asks:

- Is the amount calculated before or after discounts?
- Is shipping evaluated against item subtotal or total payable amount?
- Does an order of exactly 1,000,000 VND get free shipping?
- Does the rule apply to all delivery regions?
- When the user changes quantities or promo codes at checkout, is shipping recalculated?

Because of these questions, the team realizes the document never defined which total determines the threshold. The product owner confirms: item subtotal after discounts, before shipping fees; values equal to or greater than 1,000,000 VND get free shipping in eligible regions.

The team adds acceptance criteria and data examples before writing code. Testers can immediately design cases below, at, and above the threshold. Developers understand the rule precisely, and the team has a clear basis for checking once a build exists.

Had they waited until UI and backend were finished to ask these questions, changes might have cascaded through logic, APIs, data, UI, and test cases. **Early feedback resolves problems while they are small and have fewer dependencies.**

## 2. What Is Shift Left?

**Shift left** is the approach of moving testing activities, quality evaluation, and feedback to earlier stages in the SDLC instead of concentrating testing only after development completes.

In lifecycle diagrams typically drawn left to right, activities may run:

`Ideation → Requirements → Design → Development → Integration → System Testing → Release`

"Shifting left" means starting to ask quality questions during initial steps while preparing to verify effectively in later steps.

### 2.1. Shift Left Is More Than Running Tests Early

A narrow interpretation is writing unit tests during coding. While useful, shift left is much broader:

- Reviewing requirements before finalizing them.
- Analyzing risks before selecting a solution.
- Evaluating testability of architecture and designs.
- Writing acceptance criteria and examples before coding.
- Reviewing documents, diagrams, data models, and API contracts.
- Preparing test cases, data, environments, and tooling.
- Automating appropriate checks within continuous integration.
- Involving testers, security, operations, and user representatives early.

These activities uncover flaws in requirements, designs, assumptions, and plans before they turn into runtime failures.

### 2.2. Why Is It Called "Shifting"?

Traditionally, some teams started testing only after receiving a build. By then, flaws in requirements or designs could have spread across multiple parts of the product.

Shift left moves evaluation earlier along the timeline:

~~~mermaid
flowchart LR
    A["Ideation"] --> B["Requirements"] --> C["Design"] --> D["Development"] --> E["Integration"] --> F["Release"]
    A1["Evaluate goals<br/>and needs"] -.-> A
    B1["Review requirements<br/>and acceptance criteria"] -.-> B
    C1["Review design<br/>and risks"] -.-> C
    D1["Static analysis<br/>unit tests"] -.-> D
    E1["Integration tests<br/>regression"] -.-> E
    F1["System / acceptance<br/>and monitoring"] -.-> F
~~~

The diagram illustrates activities introduced at each point. In practice, they repeat and run concurrently; an activity does not occur only once in one phase.

### 2.3. Shift Left Does Not Mean Skipping Later Testing

Some issues surface only when software executes or multiple components interact:

- Race conditions and concurrency handling.
- Integrations with external services.
- Performance under realistic load.
- Differences across browsers, devices, and environments.
- Behaviors dependent on configuration, data, or timing.
- Real user experience.

Requirements reviews cannot prove an API works; unit tests cannot prove full-system integration works. Shift left **adds early feedback**—it does not replace dynamic testing, system testing, acceptance testing, or post-release monitoring.

## 3. Benefits of Early Feedback

### 3.1. Catching Ambiguity Before It Becomes Code

A requirement sentence can be interpreted in multiple ways. When multiple people read and review before implementation, the team aligns on definitions, data, boundary conditions, and exceptions.

For instance, "users can cancel an order" needs clarification:

- In which states is cancellation allowed?
- Is there a time limit?
- What if the order is already paid or handed to shipping?
- How is the refund processed?
- What notification does the user receive?

The earlier these are clarified, the less likely components will implement incompatible assumptions.

### 3.2. Reducing Rework Cost

When an issue is caught in requirements, the team edits wording, examples, or acceptance criteria. If caught after coding, building APIs, updating databases, writing tests, and integrating, fixes can ripple widely.

Fix cost depends on project, architecture, process, and timing; no single fixed ratio holds across every organization. However, **early detection typically limits how many components and work products require rework**.

### 3.3. Improving Testability

Early tester involvement spots untestable requirements:

- "The app must be fast" without specifying latency thresholds.
- "Data must be secure" without specifying roles, data items, or protection conditions.
- "The system supports many users" without target load numbers.
- "Notifications must be timely" without defining timeframes or conditions.

The team can add observable/measurable criteria, environment conditions, and necessary data sources.

### 3.4. Aligning Across Roles

Product, UX, developers, testers, security, and operations view the same requirement from different angles. Early discussion surfaces unaligned assumptions:

- Product understands business rules.
- UX understands user journeys and friction points.
- Developers understand technical limits and dependencies.
- Testers understand verifiability and failure scenarios.
- Security examines abuse, permissions, and data.
- Operations examines deployment, monitoring, and recovery.

As a result, the team shares a common foundation before building.

### 3.5. Preparing Continuous Testing

When test cases, data, environments, and tools are prepared alongside development, teams can execute early as components become ready. This cuts end-of-cycle wait times and supports CI/CD.

## 4. Activities Possible Before Running Code

Not every pre-execution activity is testing in the exact same sense. Some are **static testing**; others are analysis, design, preparation, or quality assurance activities that make later testing more effective.

### 4.1. Clarifying Goals, Users, and Needs

Before discussing test cases, the team must know what problem the product solves.

Possible actions:

- Identify target users and stakeholders.
- Write user journeys or use cases.
- Observe current workflows and pain points.
- Define business goals and success criteria.
- Document assumptions, constraints, and unanswered questions.
- Check whether requirements address real needs or merely prescribe a chosen solution.

**Possible outputs:** problem statements, personas or user segments, journey maps, use cases, assumption lists, and measurable goals.

### 4.2. Reviewing Requirements and User Stories

Requirements review is a crucial static testing activity. Participants read and evaluate documents without executing software.

A good requirement should be checked against these criteria:

- **Correct:** reflects validated needs or business rules.
- **Clear:** avoids vague words like "fast", "friendly", "easy" without clear interpretation.
- **Complete:** covers important conditions, exceptions, states, and roles.
- **Consistent:** does not contradict other requirements.
- **Verifiable:** allows defining evidence and expected outcomes.
- **Traceable:** links to goals, design, and tests.
- **Feasible:** achievable within known technical and organizational constraints.

Initial requirement example:

> The system must send a confirmation email quickly after payment.

Review questions:

- What does "quickly" mean and under what conditions?
- At which transaction state is the email triggered?
- What if the email service is temporarily unavailable?
- Is it retried, and up to how many times?
- Can the user view confirmation in the app before the email arrives?
- What information does the email contain, and is any of it sensitive?

After clarification, a criterion might read:

> When the transaction transitions to "Paid", the system queues a confirmation email request within 60 seconds under normal email-service operation. If sending fails, the event is logged for retry per agreed policy.

The 60-second figure is illustrative; real projects require confirmation from the product owner and stakeholders.

### 4.3. Reviewing Acceptance Criteria and Business Examples

Acceptance criteria align the team on when a user story is satisfied.

Examples can use Given–When–Then syntax:

~~~gherkin
Feature: Free shipping

  Scenario: Order meets exact threshold
    Given the delivery region is eligible for the policy
    And the item subtotal after discount is 1000000 VND
    When the customer views the payment total
    Then the shipping fee is 0 VND

  Scenario: Order is below threshold
    Given the delivery region is eligible for the policy
    And the item subtotal after discount is 999999 VND
    When the customer views the payment total
    Then the shipping fee is 30000 VND
~~~

This example clarifies both cases before coding. It also helps developers and testers notice if they interpret total or threshold differently.

**Note:** Gherkin expresses criteria/scenarios, not proof that the system runs properly. Scenarios still require execution once a suitable test object exists.

### 4.4. Early Product Risk Analysis

Before building, the team asks what could go wrong and what the consequences are:

- Incorrect payment amounts or transaction states.
- Unauthorized access to data.
- Data loss during updates.
- System failing to handle expected load.
- Users unable to complete tasks.
- External dependencies not responding.
- Misconfigurations during deployment.

For each risk, record likelihood, impact, priority, mitigation, and needed evidence. This guides design, testing, and resource allocation.

### 4.5. Reviewing Design and Architecture

Once diagrams or designs exist, the team can evaluate:

- Component boundaries and responsibilities.
- Data flows and state transitions.
- Interfaces between services.
- Timeout, retry, error, and recovery handling.
- Access controls and trust boundaries.
- Logging, observability, and traceability capabilities.
- Configurability, deployability, and rollback readiness.
- Independent testability of individual components.

For instance, in a payment design, lacking a unique transaction key or idempotency mechanism makes preventing duplicate charges difficult. Early architectural review lets the team weigh solutions before many components depend on it.

### 4.6. Reviewing Data Models and API Contracts

Before APIs are implemented, the team can inspect schemas and contracts:

- Required vs. optional fields.
- Data types, formats, limits, and validation rules.
- Success and error response codes.
- Authentication and authorization mechanisms.
- Version compatibility rules.
- Handling of duplicate requests, timeouts, and invalid payloads.

A clear API contract lets frontend/backend teams work in parallel and write contract tests once implementations arrive. However, a sound contract on paper does not prove the live service obeys it; dynamic testing remains necessary.

### 4.7. Reviewing UI and Prototypes

Prototypes can test user flows before frontend implementation is finalized:

- Do users understand labels, messages, and statuses?
- Do they know what the next step is?
- Does the flow have too many steps or ask for unnecessary data?
- Can users operate it via keyboard or assistive technologies?
- On small screens, is key information still visible?
- When errors happen, do messages help users recover?

Prototype trials gather UX and validation evidence. They do not replace testing the real UI across actual browsers, devices, and live data.

### 4.8. Preparing Test Strategy and Preliminary Test Cases

As soon as requirements are clear enough, testers can:

- Define the test object and scope.
- Select test levels and test types.
- Define conditions, data, and expected results.
- Apply equivalence partitioning, boundary values, decision tables, or state transitions.
- Identify candidates for test automation.
- Link tests to requirements and risks.
- Identify needed testware and entry/exit criteria.

Test cases can be updated as design and implementation evolve. Never treat an initial test draft as immutable if the underlying basis shifts.

### 4.9. Preparing Data and Environments

Even without code, teams can define upfront:

- Required account types and roles.
- Valid, boundary, anomalous, and large-volume data sets.
- Synthetic vs. anonymized data needs.
- External services needing sandboxes/mocks.
- Environment configs and versions to test.
- Reset, seed, and cleanup procedures.
- Access rights, secrets, and data protection methods.
- Logging, tracing, and monitoring tools to enable.

Early preparation does not mean generating static data prematurely while requirements are still shifting. Define schemas and generation rules upfront, then seed data when builds and environments are ready.

### 4.10. Preparing Automation and Pipelines

Before features complete, teams can:

- Select the test framework and project structure.
- Build test skeletons or shared helpers.
- Define naming, tagging, and test-management conventions.
- Prepare runner environments and permissions.
- Decide which checks run on commit, merge, and release.
- Configure result reporting, log collection, and artifact storage.
- Design policies for handling flaky tests.

Avoid writing brittle automation scripts against unstable UI or APIs without factoring in maintenance cost. Start with contracts, test data, and structure, then flesh them out as implementation stabilizes.

## 5. Static Testing and Pre-Execution Activities

**Static testing** evaluates work products without executing the software under test. Common techniques include reviews and static analysis.

### 5.1. Reviews

A review involves one or more people examining a work product to find issues, improve quality, or confirm suitability.

Reviewable work products:

- Requirements and user stories.
- Acceptance criteria.
- Architectural designs, flow diagrams, and data models.
- API contracts.
- Test plans and test cases.
- Source code and configurations.
- User guides and operational procedures.

Reviews may be formal or informal. Formality depends on risk, compliance requirements, and organizational policy.

### 5.2. Static Analysis

Static analysis uses tools to inspect source code or work products without running the program normally. Examples:

- Linting and coding-standard checks.
- Detecting unused variables or suspicious constructs.
- Data-flow analysis and potential bug patterns.
- Checking dependencies or configurations against policies.
- Detecting certain security issues in code.

Tools can emit false positives or miss issues. Results must be interpreted with context and confidence levels.

### 5.3. How Do Reviews and Static Analysis Differ?

| Activity | Execution Method | Example |
|---|---|---|
| Review | Humans read, discuss, or check against checklists | Reviewing "fast payment" requirement to clarify timing thresholds |
| Static analysis | Tools analyze structure or rules of a work product | Linter detects unused variables or coding-style violations |
| Dynamic testing | Running software and observing behavior | Submitting a sandbox payment and verifying transaction state |

All three complement each other. Requirements reviews catch missing criteria; static analysis catches code issues; dynamic testing observes runtime behavior.

## 6. Shifting Feedback Across Each SDLC Phase

### 6.1. Ideation and Discovery Phase

Core question: **Are we solving the right problem?**

Possible actions:

- Identify user groups and goals.
- Observe existing journeys.
- Interview and gather feedback.
- Test need assumptions.
- Identify product, safety, privacy, and operational risks.
- Test prototypes or process models.

Outputs: problem statement, hypotheses, user journeys, initial risks, and success goals.

### 6.2. Requirements and Analysis Phase

Core question: **Are requirements clear, accurate, consistent, and verifiable?**

Possible actions:

- Review requirements/user stories.
- Clarify conditions, exceptions, roles, and states.
- Write acceptance criteria and examples.
- Define test conditions and traceability.
- Analyze and prioritize risks.
- Clarify non-functional requirements.

Outputs: agreed requirements, acceptance criteria, test conditions, risk list, and resolved questions.

### 6.3. Design Phase

Core question: **Does the design support goals and enable testability?**

Possible actions:

- Review architecture and component boundaries.
- Check data flows, states, and error handling.
- Review API contracts, schemas, and data models.
- Assess permissions, security, observability, and recovery.
- Prepare test cases, data, and environments.
- Test prototypes for usability.

Outputs: reviewed design, questions/risks, test designs, contracts, and integration plans.

### 6.4. Development Phase

Core question: **Is every change checked immediately at the right level?**

Possible actions:

- Code reviews.
- Static analysis and linting.
- Unit tests.
- Component tests.
- Contract tests once implemented.
- Automated checks in CI.
- Preparing regression suites and test data.

Outputs: component check results, pipeline logs, defects, and early integration evidence.

### 6.5. Integration and System Testing Phase

Core question: **Do components coordinate properly in end-to-end behavior?**

Possible actions:

- Integration tests and system tests.
- Functional and non-functional testing.
- Testing on representative devices, browsers, and environments.
- Testing errors, timeouts, retries, concurrency, and recovery.
- Regression testing.
- Acceptance testing with stakeholders.

Outputs: execution results, defect reports, coverage, risk assessments, and test reports.

### 6.6. Release and Operations Phase

Core question: **Does the live deployment work properly and support observation/recovery?**

Possible actions:

- Verify deployment configs and migrations.
- Post-deploy smoke tests.
- Check health checks, logs, metrics, and alerts.
- Monitor real errors, feedback, and user behavior.
- Test planned rollbacks or recovery.
- Update test basis and regression from real incidents.

Outputs: deployment verification, operational metrics, incidents, lessons learned, and test updates.

~~~mermaid
flowchart TD
    A["Discovery<br/>Goals, users, hypotheses"] --> B["Requirements<br/>Reviews, criteria, risks"]
    B --> C["Design<br/>Architecture, APIs, prototypes"]
    C --> D["Development<br/>Code review, static analysis, unit tests"]
    D --> E["Integration / System<br/>Integration, system, regression"]
    E --> F["Release / Operations<br/>Smoke, monitoring, feedback"]
    F -. "Incidents and feedback" .-> A
    E -. "Failures or changes" .-> B
    D -. "Test results" .-> C
~~~

The diagram shows feedback returning to multiple earlier stages. A production failure can trigger changes to requirements, designs, test cases, and workflows—not just a code patch.

## 7. Running Example: Preparing Testing for an Online Payment Feature

### 7.1. Context

An e-commerce website adds online payment. Initial requirements:

- Customers can pay for orders by card.
- When payment succeeds, the order is marked paid.
- When payment fails, the order is not marked paid.

Waiting for a build lets the team check those three basic cases. Shift left encourages clarifying critical conditions upfront.

### 7.2. Requirements Review

The team asks:

- Is there a "processing" state?
- If the payment gateway times out, what is the order state?
- If the gateway captures funds yet the response is lost, how does the system handle it?
- Can retrying a request create a second transaction?
- Who is authorized to view transaction details?
- Is the transaction reference ID stored?

After alignment, the team adds rules: each payment intention carries a unique identifier; retrying with the same ID must not trigger another charge; timeouts enter an undetermined state pending reconciliation.

Specific rules require approval from product and engineering; this is an illustrative example, not a mandatory rule for all systems.

### 7.3. Risk Analysis Before Coding

| Risk | Consequence | Early Feedback |
| --- | --- | --- |
| Retries create duplicate transactions | Customer double-charged | Review idempotency design; define retry test cases |
| Timeout after transaction succeeded | Inconsistent order and payment state | Clarify intermediate state, callbacks, and reconciliation |
| User views another user's transaction | Data leak | Review permissions and access boundaries; prepare role tests |
| Amount sent to gateway differs from order total | Wrong charge amount | Align single source of truth for pricing and verify contract |
| Forged callback | Fraudulent payment confirmation | Review callback authentication and signature verification |

### 7.4. Test Design Before Implementation

Conditions that can be prepared:

1. Successful payment with valid data.
2. Declined payment.
3. Timeout with unknown transaction outcome.
4. Late arrival of success callback.
5. Resubmitting the same request key.
6. Resubmitting the same request key with altered payload.
7. Unauthorized user accessing a transaction.
8. Request amount differing from order total.

Preliminary test cases can state preconditions, data, steps, and expected results based on approved rules. Parts tied to contract/API specifics can be finalized once the design is locked.

### 7.5. Environment and Data Preparation

Before a build arrives, the team can identify:

- Test accounts and roles.
- Order data, currencies, boundary amounts.
- Sandboxes and mechanisms to simulate timeouts/responses.
- Callback URLs, test secrets, and protection methods.
- Logs, trace IDs, and correlation IDs.
- Order and transaction state reset procedures.
- Automated test suites for stable flows.

When the build arrives, the team simply verifies the environment and completes implementation-dependent tests instead of starting preparation from scratch.

## 8. Cross-Role Collaboration When Shifting Left

Shift left succeeds when testing is not treated as one department's isolated job.

| Role | Contribution Before Code Exists | Contribution Once Code Exists |
| --- | --- | --- |
| Product owner / business | Clarifies needs, rules, and priorities | Confirms behavior and acceptance criteria |
| Business analyst | Analyzes flows, states, and exceptions | Clarifies changes, aids traceability |
| UX / designer | Prototypes, reviews journeys and usability | Checks implemented UI against design and users |
| Developer / architect | Reviews feasibility, architecture, contracts, testability | Code reviews, unit/integration tests, debugging, bug fixes |
| Tester / QA | Reviews requirements, analyzes risks, designs tests, prepares | Execution, exploratory testing, reporting, regression |
| Security specialist | Threat modeling, reviews permissions and data | Technical security and configuration checks |
| Operations / DevOps | Reviews deployment, monitoring, recovery, environments | Pipelines, deployment, health checks, monitoring |

Not every project requires separate individuals for every role. One person can cover multiple responsibilities, provided all essential perspectives and decisions are addressed.

### 8.1. Three Useful Collaboration Practices

**Three Amigos:** business, development, and testing representatives discuss a user story together to align on behavior, examples, and acceptance criteria before implementation.

**Example Mapping:** using cards or tables to separate rules, examples, questions, and assumptions. When major questions remain, the team clarifies them before marking a story ready.

**Cross-review:** having someone else read requirements, designs, test cases, or code to expose hidden assumptions and contradictions. This can be informal within the team or formal depending on risk.

## 9. Shift Left and Automation

Automation can accelerate feedback, provided the right layers and timing are chosen.

### 9.1. Items Preparable Early

- Test framework and project structure.
- Naming, tagging, and grouping conventions.
- Runner and pipeline configurations.
- Test data factories or seed scripts.
- Dependency mocks/stubs.
- Contract verification suites.
- Reporting and artifact storage.
- Secret, token, and permission management.
- Retry, timeout, and flaky-test policies.

### 9.2. Selecting Suitable Tests to Automate

Prioritize:

- Unit tests for small, stable logic.
- Contract tests for APIs and schemas.
- Integration tests for key interactions.
- Frequently rerun regression tests.
- Post-build/deploy smoke tests.

Tasks requiring human judgment—UX exploration, requirement reviews, copy evaluation, user observation, and risk analysis—cannot be fully replaced by scripts.

### 9.3. Early Checking in CI

An illustrative pipeline:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Lint and static analysis"]
    B --> C["Unit tests"]
    C --> D["Build artifact"]
    D --> E["Contract / integration tests"]
    E --> F["Test environment smoke test"]
    F --> G["Review results and decide next step"]
~~~

Real pipelines may run jobs in parallel or add security, dependency, container, and migration checks. Never treat a green pipeline as sole proof of overall system quality; test scope, environments, and residual risks still require review.

## 10. Limitations and Misconceptions About Shift Left

### 10.1. "If We Test Early, We Don't Need Late Testing"

False. Requirements reviews cannot catch race conditions that occur only under concurrency. Unit tests do not prove multi-service integrations work. Prototypes do not prove the real UI works across browsers.

Appropriate testing is needed at multiple stages and levels.

### 10.2. "More Review Documents Are Always Better"

Not necessarily. Heavy formal reviews can slow projects down and produce unused paperwork. Tailor review rigor to risk and purpose. A short conversation with concrete examples often beats a lengthy form.

### 10.3. "Testers Must Attend Every Meeting From Day One"

Testers should attend discussions relevant to risk, testability, and product behavior. Attending every meeting without a clear contribution is unnecessary. What matters is timely information sharing and giving testers opportunities to clarify the test basis.

### 10.4. "Writing Test Cases Before Code Is Enough"

Preliminary test cases can change as designs and requirements are refined. Writing detailed scripts too early against an unstable basis creates testware that must be reworked. Record assumptions, baseline versions, and unconfirmed statuses.

### 10.5. "Shift Left Is Only QA's Responsibility"

Every role contributes:

- Product clarifies value and rules.
- Developers check feasibility and test at the unit level.
- Testers ask questions and design evaluations.
- UX checks user journeys.
- Security examines abuse risks.
- Operations examines deployability and recovery.

Quality emerges from many decisions, not just the test execution phase.

### 10.6. "Finding No Issues Before Code Means the Design Is Safe"

No. Reviews have limits and depend on skills, information, and time. Static findings should be corroborated through dynamic testing where possible, alongside operational monitoring.

## 11. How to Roll Out Shift Left in a Team

A team does not need to overhaul its entire process at once. Start with a few high-impact practices.

### Step 1. Pick a Current Pain Point

Look at which defects are found late, which requirements frequently change mid-sprint, which tests are often blocked, or which integrations regularly fail.

Example: many bugs stem from acceptance criteria missing boundary cases.

### Step 2. Choose One Early Activity to Improve

Start with pre-sprint story reviews, Three Amigos, or a testability checklist. Avoid introducing every technique simultaneously.

### Step 3. Set Clear Criteria

For example, a story is considered ready only when:

- User and goal are stated.
- Business rules and core conditions exist.
- Verifiable acceptance criteria exist.
- High-risk questions have assigned owners.
- Technical dependencies are identified.

This is an example Definition of Ready; each team should tailor it to their workflow rather than turning it into rigid bureaucracy causing pointless delays.

### Step 4. Prepare Tests in Parallel

While developers design or build, testers refine test conditions, test data, test environments, and test procedures. Developers add unit and contract tests.

### Step 5. Measure Effectiveness With Multiple Signals

Track:

- Requirement/design issues found before coding.
- Share of stories needing clarification or changes after development starts.
- Time from detection to resolution.
- Defects escaping to later environments.
- Rate of tests blocked by environment/data issues.
- Pipeline feedback duration.
- Risk coverage and evidence quality.

Do not use a single metric like bugs caught early to judge individuals or declare the entire process superior. Higher bug counts could simply reflect better reviews or broader scope.

### Step 6. Improve Continuously

After each iteration or release, review which activities caught issues early, which consumed effort for little value, and which risks still slipped through. Refine checklists, criteria, testware, and collaboration habits.

## 12. Practice Exercise: Shifting Feedback Left for Password Reset

### Context

A product adds a password reset feature using an email verification code. Initial requirements:

- Users enter their registered email address.
- The system sends a 6-digit verification code.
- The code expires after 10 minutes.
- Only a valid code allows setting a new password.

The team is about to start development.

### Tasks

1. List at least six questions to clarify before coding.
2. Propose static reviews or activities that can be run.
3. Write three verifiable acceptance criteria.
4. Identify five test conditions and preliminary data.
5. List data/environments to prepare before the build arrives.
6. Choose which tests to automate and which need human evaluation.
7. Explain dynamic checks still needed once code is written.

### Suggested Analysis

**1. Questions to clarify**

- Can a code be used once or multiple times?
- Does a new code invalidate previous codes?
- When does the 10-minute window start and according to which clock?
- How does the system respond when an email does not exist?
- Is there a rate limit on requests or failed attempts?
- What password policy must the new password meet?
- What if the email arrives late or the mail provider fails?
- Is the code bound to the specific account and reset session?

Rules missing from the prompt must be confirmed by authorized owners; do not invent expected results.

**2. Static reviews**

- Review requirements to resolve ambiguities around expiration, reuse counts, and password policy.
- Review the reset flow and code state model.
- Review API design, permissions, and how codes bind to accounts.
- Review the threat model for brute-force guessing, email abuse, and account takeover.
- Review response messaging to avoid disclosing email existence if anti-enumeration policy applies.

**3. Illustrative acceptance criteria**

- Exactly 6 numeric digits are issued for valid requests per policy.
- A valid, unexpired code bound to the right account allows the user to set a new password.
- Incorrect or expired codes are rejected without changing the password.

Align on exact behavior at the 10-minute boundary, code reuse handling, and other policies before writing detailed tests.

**4. Test conditions**

- Valid and unexpired code.
- Incorrect code.
- Code shorter or longer than 6 digits.
- Expired code.
- Code belonging to another request/account.
- Two consecutive reset requests triggered.
- Concurrent submission or replay of the same code.

**5. Data and environment**

- Test accounts with controlled email addresses.
- Sandbox mailbox or mail catcher.
- Safely seedable/resettable verification code records.
- Controllable clock/time in the test environment.
- APIs and logs to inspect codes, timestamps, and associated accounts.
- Cleanup mechanisms and email-sending caps.

**6. Automation vs. manual evaluation**

Automate checks for code format, expiration, account binding, invalid-code rejection, and API regression. Humans should review messaging clarity, flow comprehension, cross-device experience, and unresolved business questions.

**7. Dynamic testing after code arrives**

Run API/system tests, email integration tests, real-time expiry checks, concurrency tests, security verification, and resilience checks when the mail service is down. Prior static reviews cannot prove these runtime behaviors.

## 13. Knowledge Self-Check

**Question 1.** What is shift left?

**Answer:** Moving testing, quality evaluation, and feedback activities to earlier points in the SDLC to catch issues before they spread.

**Question 2.** Is reviewing requirements before code exists considered testing?

**Answer:** It can be considered static testing because the team evaluates a work product without executing software. It also supports quality assurance and prepares for later testing.

**Question 3.** If a team thoroughly reviews the design, are integration tests still needed?

**Answer:** Yes. Design reviews do not prove real components interact properly at runtime. Integration tests remain necessary based on scope and risk.

**Question 4.** Does writing Gherkin before coding prove the feature works?

**Answer:** No. Gherkin expresses scenarios and expected behavior. Execution on the software or appropriate target object is still needed for evidence.

**Question 5.** Why should testers participate in refinement?

**Answer:** To ask questions about testability, boundary cases, risks, and data; helping clarify criteria prior to implementation.

**Question 6.** Does shift left mean all testing must happen at the requirements phase?

**Answer:** No. Some activities can occur early, yet many behaviors can only be verified once code, integrations, or realistic environments exist.

**Question 7.** A team reviews extensively yet still hits a production failure. Does that mean shift left is useless?

**Answer:** No. Reviews have limitations; examine the failure type, basis, scope, and evidence. Combine early feedback with dynamic testing, monitoring, and post-incident improvements.

## 14. Summary

**Shift left** brings testing and quality thinking earlier into the development lifecycle so teams uncover ambiguities, risks, and design issues before they grow costly.

Activities achievable before running code include:

- Identifying users, needs, and goals.
- Reviewing requirements, user stories, and acceptance criteria.
- Clarifying rules, exceptions, and boundary conditions.
- Analyzing risks and testability.
- Reviewing architecture, designs, data models, and API contracts.
- Evaluating prototypes, user journeys, and usability.
- Designing test conditions, preliminary test cases, data, and environments.
- Preparing tools, frameworks, pipelines, and automation.
- Collaborating early across product, development, testing, UX, security, and operations.

These activities cut rework, improve testability, and set up fast feedback. Still, reviews and static analysis do not replace dynamic testing; issues involving integration, concurrency, performance, environments, and live behavior still require checking once a runnable system exists.

**Practical principle:** ask quality questions as early as possible, turn answers into verifiable test bases and criteria, and continue validating through tests at appropriate levels. Shift left works when it delivers early, trustworthy feedback—not when it merely inflates paperwork or meeting counts.
