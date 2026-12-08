# Performing Early Checks on Requirements, Design, and Source Code

**Chapter:** Development Lifecycle  
**Module scope:** `VALIDATION_TESTING_STRATEGY`

The later a defect is discovered, the more effort it usually takes to find the root cause, fix it, and assess its impact. An ambiguous requirement can lead to flawed design, flawed code, flawed test suites, and ultimately a product that fails to meet needs. If the team only begins checking when the software is already integrated or near release, many false assumptions have already spread across multiple components.

Early checking means bringing review and verification activities in right as requirements, design, and source code are taking shape. The team can detect issues through stakeholder discussions, document reviews, architectural analysis, unit testing, static analysis, and continuous integration. Each activity provides a different kind of evidence; no single technique can replace all the others.

This lesson explains how to organize early checks in the software development lifecycle, from requirements to source code, and how to turn feedback into trackable actions.

After this lesson, learners can:

- Explain the benefits and limitations of early checking.
- Select appropriate checking activities for requirements, design, and source code.
- Write verifiable criteria and prepare evidence from the start.
- Organize reviews, static analysis, unit testing, and contract testing at appropriate times.
- Integrate checks into the development workflow and act on feedback quickly.
- Evaluate effectiveness using detection quality, feedback time, and defect-fixing cost.

## 1. What Is Early Checking in the Development Lifecycle?

Early testing (early checking) is performing quality assessment activities before the software is complete or before defects have a chance to spread. Activities can begin as soon as the team receives requirements and continue through design, coding, integration, and deployment.

This concept is often called *shift-left testing*: moving part of testing activities earlier in the development timeline. The goal is to get early feedback and reduce costs caused by late discovery. That does not mean all system tests or acceptance tests must be executed at the very beginning. Each stage still needs checks suited to its targets and risks.

The workflow can be pictured as follows:

```mermaid
flowchart LR
    A[ Requirements ] --> B[ Design ]
    B --> C[ Source Code ]
    C --> D[ Integration ]
    D --> E[ System ]
    E --> F[ Release ]
    A -. review and clarification .-> A
    B -. analysis and modeling .-> B
    C -. code checks and unit tests .-> C
    D -. contract and integration tests .-> D
    E -. end-to-end and non-functional tests .-> E
```

Checking activities do not sit only at the end of the pipeline. When requirements are written, the team can already assess clarity and testability. When design is proposed, the team can examine architectural risks and observability. When source code is created, the team can review changes and run automated checks.

### 1.1. Early Checking Differs from Just Running Tests Early

Running an automated test suite early is useful, but early checking is broader than running tests. An ambiguous requirement can be caught in a business clarification session before code exists. An architectural flaw can be caught via design review. A data type error can be caught by a compiler or static analysis.

These activities share the goal of detecting deviations as close as possible to when they are created. They differ in target, execution method, and type of evidence:

| Target | Early Checking Activity | Typical Evidence |
|---|---|---|
| Requirements | Review, consistency analysis, writing examples and acceptance criteria | Decision logs, clarified requirements, verifiable criteria |
| Design | Architecture review, data modeling, interaction flows, and threat modeling | Diagrams, architectural decisions, risk and issue lists |
| Source code | Code review, type checking, static analysis, unit testing | Review outcomes, tool reports, logs, and test results |
| Integration | Contract testing, API testing, and early integration testing | Compatibility reports, inter-component exchange results |

### 1.2. Early Detection Does Not Replace Later-Stage Testing

A requirements review can catch a contradictory business rule, but it does not prove the application implements that rule correctly. A unit test can verify a function, but it does not prove the entire system works properly when connected to live services. Therefore, multiple layers of checks are needed across the lifecycle.

Early checking reduces the number of defects passing to later stages and provides better input for subsequent testing activities. Integration, system, acceptance, and non-functional testing remain necessary to evaluate behavior in realistic contexts.

## 2. Why Early Defect Detection Is Valuable

### 2.1. Reducing Investigation and Repair Scope

When a defect is found directly in requirements or design, the team often only needs to clarify a decision or adjust a model. If the defect has already been implemented across multiple components, the team may have to fix code, update data, change APIs, adjust documentation, rewrite tests, and evaluate compatibility.

For example, a requirement states "an order is confirmed after payment succeeds" without defining what constitutes success. If the ambiguity is caught during review, the team can agree that only authenticated responses from the payment gateway update the status. If found after release, the system might have already marked orders as paid based on untrusted responses.

### 2.2. Preventing Deviations from Spreading Across Components

A wrong assumption in the UI can be replicated into APIs, databases, reporting services, and test suites. When components all rely on the same flawed assumption, the defect can be hard to spot because they are consistent with one another yet wrong relative to real needs.

Early reviews help stakeholders align on terminology, data, states, and component contracts before multiple teams implement independently.

### 2.3. Improving Predictability and Planning

When risks are identified from the outset, the team can estimate work, prepare environments, allocate specialists, and choose suitable architectural options. Early findings also help test plans accurately reflect the importance of each requirement.

### 2.4. Giving Fast Feedback to Developers

A defect caught right after coding is easy to connect to the change just made. If feedback arrives days later or after multiple code branches have integrated, developers spend extra effort reconstructing context.

Continuous integration, automated tests, and change reviews shorten the gap between introducing a defect and noticing it.

### 2.5. Increasing Verifiability and Traceability

When test criteria are built alongside requirements, the team can link goals, code changes, test cases, and results. This helps answer: which requirements were tested, how, on which version, and where the evidence lives.

## 3. Early Checking at the Requirements Stage

Requirements are the input to design, development, and testing. A good requirement must express the real need, have clear scope, and be verifiable. The testing team should participate while requirements can still change at low cost.

### 3.1. Reviewing Requirement Quality

When reading a requirement, examine:

- **Clarity:** do readers interpret the same meaning? Are terms defined?
- **Completeness:** are preconditions, alternate flows, errors, and outcomes sufficiently described?
- **Consistency:** does the requirement conflict with other requirements or existing rules?
- **Feasibility:** can technology, data, time, and resources satisfy it?
- **Verifiability:** can it be observed or measured to determine pass or fail?
- **Traceability:** does the requirement have an identifier and link to business goals or rules?
- **Priority:** are importance and consequences of not meeting it clear?

These criteria help catch problems before requirements become implementation work.

### 3.2. Turning Vague Statements into Verifiable Criteria

Example initial requirement:

> The system must send order confirmation emails quickly.

This requirement does not define how long "quickly" is, which event triggers sending, behavior when the email service fails, or how to prevent duplicate sends. It can be clarified as:

> When an order transitions to confirmed status, the system creates an email notification to the verified address within 60 seconds. If the email sending service is temporarily unavailable, the notification is queued for retry per defined policy; one order does not generate multiple identical confirmation notifications.

From the clarified requirement, the team can construct acceptance criteria:

1. For a valid confirmed order, a notification is created and sent within the agreed time threshold.
2. If the email service is unavailable, the notification is retained for reprocessing and its status is logged.
3. When the confirmation event is processed more than once, the system does not send multiple identical confirmation emails.
4. Logs contain the order ID or correlation ID for investigation without exposing sensitive information.

Criteria must be agreed upon by business and engineering. Numbers in the example are illustrative assumptions, not universal thresholds for all systems.

### 3.3. Using Examples, Decision Tables, and State Models

A paragraph can struggle to express all conditions clearly. Teams can use concrete examples, decision tables, or state models to clarify behavior.

Example of coupon application rules:

| Customer | Coupon Valid | Order Value Meets Minimum | Expected Result |
|---|---|---|---|
| Logged in | Yes | Yes | Apply discount code |
| Logged in | Yes | No | Reject and explain minimum condition |
| Logged in | No | Yes | Reject because code is expired or invalid |
| Not logged in | Yes | Yes | Require login if campaign is members-only |

This table lets requirement authors and testers see condition combinations together. It also provides direct input for designing test cases later.

### 3.4. Reviewing Non-Functional Requirements Early

Performance, security, reliability, usability, and compatibility requirements are often overlooked when focusing solely on functional flows. Identify scenarios and metrics early:

- Performance: expected load, response time percentiles, throughput, and error rate.
- Security: sensitive data, roles, access permissions, authentication requirements, and primary threats.
- Reliability: behavior when dependencies fail, recovery targets, and acceptable data loss levels.
- Usability: user tasks to complete, user groups, and how completion is evaluated.
- Compatibility: supported operating systems, browsers, devices, versions, or protocols.

Non-functional requirements must be defined within operational context. A performance target without load levels and measurement methods is hard to verify.

### 3.5. Organizing a Requirements Review Session

A review session can include the product owner, domain expert, architect, developer, tester, and operations. Participants read documents beforehand, note questions, and focus on high-risk or high-impact areas.

Outputs should include:

- Questions and ambiguities needing clarification.
- Conflicts or dependencies among requirements.
- Agreed acceptance criteria.
- Risks and assumptions needing verification.
- Owners and deadlines for resolving each issue.

Reviews should not end with generic remarks like "requirements look good." Record decisions or next steps so the same questions are not debated repeatedly.

## 4. Early Checking at the Design Stage

Design determines system structure, component boundaries, data flows, error handling, and control mechanisms. Flaws at this stage can affect large portions of code. Design reviews help evaluate decisions before they become costly to reverse.

### 4.1. Reviewing Architecture and Component Boundaries

The team can ask:

- Is each component's responsibility clear?
- Through which interfaces or contracts do components exchange data?
- Are there circular or unnecessary dependencies?
- When a service fails, how does the system handle it and recover?
- Are there bottlenecks or single points of failure?
- Do scaling and deployment approaches meet expected capacity?
- Do decisions support the defined quality goals?

Architecture reviews should focus on risks and hard-to-reverse decisions. There is no need to debate every implementation detail before the design is mature enough.

### 4.2. Reviewing Data Models and States

Many defects stem from unclear state representations or data relationships. For a payment flow, the team must agree on:

- Which transaction states exist and how transitions occur between them?
- Which events are allowed to update state?
- How does the system handle duplicate or out-of-order callbacks?
- Can reconciliation occur when responses are lost?
- Which identifiers link orders, requests, and transactions?
- Which sensitive data is stored, encrypted, masked, or discarded?

State modeling can reveal invalid transitions before writing code:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Authorized: Valid confirmation
    Pending --> Failed: Declined or failed
    Pending --> Expired: Timed out
    Authorized --> Captured: Capture succeeded
    Authorized --> Reversed: Valid reversal
    Captured --> Refunded: Refunded
    Failed --> [*]
    Expired --> [*]
    Refunded --> [*]
    Reversed --> [*]
```

The diagram illustrates part of a lifecycle; actual states and transitions must follow business rules and integration contracts. Modeling helps the team spot missing states, invalid transitions, and cases requiring testing.

### 4.3. Reviewing Security and Privacy

Threat modeling can be performed once architecture and data flows are clear enough. The team identifies assets to protect, trust boundaries, actors, entry points, threats, and controls.

Example with a payment API:

- Assets: account details, transaction IDs, and payment data.
- Entry points: payment creation API, provider callbacks, and admin UI.
- Trust boundaries: browser, store service, payment provider, and storage systems.
- Threats: accessing other users' transactions, spoofing callbacks, replaying requests, or logging sensitive data.
- Controls to consider: callback signature verification, server-side authorization, anti-replay, secrets management, and log data filtering.

This analysis brings security scenarios into requirements, design, and test plans early. It does not replace specialized security assessments or penetration testing when the system and risks require them.

### 4.4. Evaluating Design Testability

A testable design helps the team observe state, isolate components, and control dependencies. When reviewing design, consider:

- Do components have clear interfaces and can they be tested independently?
- Can external services be replaced by stubs, fakes, or sandboxes during testing?
- Are logs and monitoring metrics sufficient to understand behavior without leaking sensitive data?
- Can test data be generated and state restored safely?
- Are errors and timeouts clearly represented for testing?
- Is there a way to test contracts between components?

Testability should be treated as a design requirement. If the system is hard to observe or failure conditions cannot be reproduced, verification and investigation later will be much costlier.

### 4.5. Recording Architectural Decisions

For high-impact decisions, record context, options considered, the decision, consequences, and verification methods. For instance, if the team chooses asynchronous payment processing to improve fault tolerance, record how state consistency, retries, duplicate prevention, and reconciliation are ensured.

Architectural decisions can be validated via modeling, prototypes, performance tests, or small integration tests before broad implementation.

## 5. Early Checking at the Source Code Stage

When source code is created or modified, the team can detect defects through multiple automated and manual mechanisms. Mechanisms should be placed close to where changes are made so developers receive timely feedback.

### 5.1. Code Review

Code review is the activity where one or more people inspect code changes before merging. The goal is not just finding syntax errors, but also evaluating correctness, maintainability, security, performance, and alignment with design.

Reviewers can check:

- Does the change meet requirements and acceptance criteria?
- Are boundary cases, invalid data, and dependency errors handled?
- Are there issues with authorization, authentication, encryption, or sensitive data handling?
- Is the code readable, with clear responsibilities and without unnecessary logic duplication?
- Do new tests cover important behavior with clear expected outcomes?
- Does the change affect APIs, data, configuration, or compatibility?

Reviews should focus on the change and related risks. A small change in a payment flow may warrant deeper review than a large change in a low-criticality component.

### 5.2. Static Analysis and Automated Checks

Static analysis inspects code without executing the application. Depending on the tool and language, it can detect type errors, unused variables, potential null paths, formatting issues, code rule violations, certain vulnerability patterns, or abnormal complexity.

Common tools in development workflows include:

- Compilers and type checkers.
- Linters and code formatters.
- Static application security testing (SAST).
- Dependency analysis tools detecting packages with known vulnerabilities.
- Checks for secrets accidentally committed into source code.
- Code quality and complexity analyzers.

Tool results require interpretation. There can be false positives, undetected issues (false negatives), or warnings outside the change scope. Teams need rules for triaging, handling exceptions, and tracking critical alerts.

Static analysis does not prove a program works correctly in all situations. It complements code reviews and dynamic testing.

### 5.3. Unit Testing

Unit testing verifies the behavior of a small unit of code, typically a function, method, or class within an isolatable scope. Unit tests generally run fast and detect defects close to the change.

A good unit test typically:

- Has a clear goal focused on a single behavior.
- Prepares deterministic inputs and initial states.
- Checks meaningful outcomes or side effects.
- Does not depend on networks, real-time clocks, or unstable external services.
- Is repeatable and yields consistent results.
- Has a name describing the tested behavior.

Example test for a discount calculation rule:

```java
@Test
void appliesTenPercentDiscountWhenOrderMeetsThreshold() {
    Order order = new Order(1_000_000);

    Money total = pricing.calculateTotal(order, DiscountRate.of(10));

    assertEquals(Money.of(900_000), total);
}
```

The snippet illustrates the idea; types and APIs depend on the actual application. Tests need additional cases below the threshold, at the threshold, boundary values, and invalid data per business rules.

### 5.4. Property-Based and Data-Driven Testing

For some rules, the team can check properties that must hold across many inputs rather than just one specific example. For instance, total price after discount must never be negative; sorting a list neither drops nor duplicates elements; normalizing an identifier twice yields the same result.

Property-based testing generates many input values according to generation rules and checks general properties. This technique can uncover edge cases hard to predict manually, though it requires defining accurate properties and reasonable input domains.

### 5.5. Contract Testing and Early Integration Testing

When components are developed independently, API contract changes can break consumers. Contract testing verifies that parties adhere to agreed communication structures and rules.

For example, a store sends a payment request with order ID, amount, and currency. The contract may define required fields, data types, response codes, and error representations. Contract testing catches one party renaming a field or changing a data type before full integration.

Early integration testing verifies components work together properly. Sandboxes, stubs, or fakes can be used to test specific scenarios, while adding tests against real services or near-production environments when needed.

## 6. Integrating Early Checks into Development Workflows

Early checks become effective when tied into daily workflows. Teams should define which checks run automatically, which require human review, and which conditions permit merging changes.

### 6.1. Continuous Integration (CI)

In continuous integration, code changes are automatically checked when creating or updating branches, pull requests, or commits per team conventions. A basic pipeline can include:

```mermaid
flowchart TD
    A[ Create code change ] --> B[ Compile and type check ]
    B --> C[ Lint and static analysis ]
    C --> D[ Unit testing ]
    D --> E[ Appropriate contract / integration tests ]
    E --> F{ Mandatory conditions passed? }
    F -- Yes --> G[ Review and merge ]
    F -- No --> H[ Report failure to change author ]
    H --> I[ Fix and re-run checks ]
    I --> B
```

Not every pipeline must run all checks on every commit. Layers can be split into faster and slower feedback loops, provided mandatory checks execute before corresponding decision points.

### 6.2. Tiering Feedback Times

A practical organization:

| Timing | Appropriate Checks | Goal |
|---|---|---|
| During local coding | Compile, lint, small unit tests | Near-instant feedback |
| On pull request creation | Type checking, static analysis, unit tests, contract tests, and review | Prevent problematic changes from merging |
| After merge | Integration tests and tests in shared environments | Detect inter-component coordination defects |
| Scheduled or pre-release | Broad regression, performance, security, and end-to-end tests | Evaluate the system under near-realistic scope and conditions |

Milestones can vary by architecture and risk level. What matters is providing fast enough feedback for developers to fix defects without skipping necessary checks.

### 6.3. Defining Blocking Conditions and Exceptions

Teams must define which checks must pass before merging or releasing. For example, compile errors, critical unit test failures, or detected secrets can be blocking conditions. A low-severity static analysis warning might be logged and addressed within a deadline.

Exceptions must have a rationale, approver, scope, and review date. Never disable an entire check just because one specific warning is noisy. If an exemption is needed, scope the exception narrowly and preserve traceability.

### 6.4. Keeping the Pipeline Reliable

Automated checks only add value when results are trustworthy. A pipeline that frequently fails due to unstable environments or data causes developers to ignore alerts.

To improve reliability:

- Keep unit tests independent of external services.
- Prepare and clean up test data explicitly.
- Avoid dependencies on execution order or uncontrolled shared state.
- Track flaky tests and investigate root causes.
- Distinguish product defects from test infrastructure failures.
- Log enough information to reproduce and investigate failures.
- Measure pipeline duration and remove duplicate checks that add no extra value.

## 7. End-to-End Example: Early Checking a Payment Flow

Suppose a team develops a payment feature for an online store. The goal is ensuring transactions process accurately, do not create duplicates, and can recover when external services fail.

### 7.1. At the Requirements Stage

The team clarifies:

- Which statuses count as successful payment?
- How must payment responses be verified?
- When a request times out, can the user retry?
- How are duplicate transactions prevented on retry?
- When is the order updated and based on which event?
- What thresholds must response time and recovery capability meet?

Outputs are clear requirements, acceptance criteria, and agreed risks. The team can produce examples for success, failure, timeout, duplicate callbacks, and out-of-order callbacks.

### 7.2. At the Design Stage

The team defines the boundary between the store and the payment gateway, transaction state model, callback verification method, idempotency mechanism, bounded retries, and reconciliation. These decisions are reviewed by developers, testers, and operations.

The team also defines flow observability: correlation IDs, status logs, and metrics on failed or duplicate callbacks. Testability is reviewed so slow responses, dropped connections, and out-of-order events can be simulated.

### 7.3. At the Source Code Stage

- Unit tests for state transition rules and idempotency.
- Static analysis and code review for callback validation, secret handling, and permission checks.
- Contract tests for request and response structures.
- Integration tests with a sandbox for success, failure, timeout, and duplicate callbacks.
- Regression tests for related order creation, cancellation, and refund flows.

### 7.4. In CI and Before Release

The pipeline runs fast checks on every change. After merge, integration tests run in the appropriate environment. Before release, the team runs additional load tests, recovery tests, and high-priority end-to-end scenarios.

Results are linked to requirements and versions. If defects or blocked checks exist, the team records the impact, owner, and proceed/stop decision. This creates an evidence chain from initial need to check results.

## 8. Coordinating Roles and Responsibilities

Early checking is a shared responsibility. Testers have expertise in risk and test design, while developers, product owners, architects, and operations also need to participate in relevant activities.

| Role | Typical Contribution |
|---|---|
| Product owner / domain expert | Clarifying goals, rules, and acceptance criteria |
| Tester | Identifying ambiguities, analyzing risks, proposing checks and evidence |
| Developer | Designing testable code, writing unit tests, fixing tool issues, and reviewing changes |
| Architect | Reviewing structure, dependencies, quality attributes, and hard-to-reverse decisions |
| Operations / platform | Evaluating deployability, observability, recovery, and test environments |
| Security | Threat modeling, verifying controls, and guiding security risk mitigation |

Specific roles depend on the organization. One person may hold multiple roles, but responsibilities and decision authority must be clear, especially when exceptions or remaining risks arise.

## 9. Measuring the Effectiveness of Early Checking

Effectiveness should not be evaluated solely by test counts or number of bugs found. Many detected bugs may reflect strong checking, or it may indicate poor input or code quality. Results must be viewed in context.

Metrics to track include:

- **Feedback time:** duration from when a change is created until the author receives check results.
- **Defect detection phase:** proportion of defects found in requirements, design, code, integration, and system stages.
- **Relative cost to fix:** time to investigate, fix, retest, and assess impact per stage.
- **Defect escape rate:** defects found in later stages or production relative to total relevant defects.
- **Test stability:** rate of automated test failures caused by environment or flakiness.
- **Risk coverage:** whether high-priority risks are linked to checking activities and evidence.
- **Rate of requirement issues clarified before implementation:** helps evaluate input review quality.

Metrics must be used to improve the work system, not individually to judge personal performance. For example, a rising early-detection rate can be a positive sign if defects are caught before spreading, while also checking severe defects escaping to production.

### 9.1. Using Data to Improve Checkpoints

Periodically review late-detected defects and trace back where they could have been recognized earlier. If many defects stem from unclear requirements, improve requirement templates and review activities. If many stem from inconsistent API contracts, add contract tests. If defects often occur during dependency failures, improve failure models and fault-tolerance testing.

Do not add checklists or gates for every isolated defect without investigating root causes. A new checkpoint only adds value when it reduces miss probability or helps detect defects earlier at reasonable cost.

## 10. Limitations and Common Pitfalls

### 10.1. Equating Early Checking with Testing Everything Upfront

Not every test can be executed before the system exists. Performance, usability, or realistic integration tests require suitable environments and components. Shift appropriate activities early while keeping later-stage tests where needed.

### 10.2. Checking Only Code While Skipping Requirements and Design

A strong unit test suite can still verify the wrong requirement. If acceptance criteria are wrong or missing, code can pass all tests yet fail users. Check inputs before checking outputs.

### 10.3. Over-Reliance on Automated Tools

Compilers, linters, and SAST catch certain classes of problems. They do not fully understand business goals, architectural risks, or user experience. Reviews and expert discussions remain essential.

### 10.4. Adding Too Many Checks That Slow Feedback

If checks running on every change are too slow, developers may delay or bypass them. Tier checks by feedback time and risk, and remove redundant steps.

### 10.5. Measuring Only Code Coverage

Code coverage shows which code lines ran during tests, not whether expected outcomes were properly verified. Code can be executed without meaningful assertions. Evaluate scenario and assertion quality alongside coverage.

### 10.6. Ignoring Warnings and Flaky Tests

Backlogged warnings and flaky tests erode trust in the pipeline. Triage them, assign owners, set deadlines, and track trends. Exceptions must be documented rather than silently ignored.

### 10.7. Failing to Feed Back to Requirements and Design

When testing reveals missing requirements or design risks, update the source decisions. Fixing code merely to pass a test without addressing the root cause can allow the issue to resurface in another component.

## 11. Early Checking Review Checklist

Before starting or improving an early-checking process, review:

- [ ] The testing team participates while requirements can still be clarified.
- [ ] Requirements have clear scope, terminology, and verifiable acceptance criteria.
- [ ] Non-functional requirements and significant risks are considered.
- [ ] Design has clear component boundaries, state models, and error handling.
- [ ] Security, data, and observability risks are considered in design.
- [ ] Source code has reviews and appropriate automated checks.
- [ ] Unit tests focus on meaningful behavior and boundary cases.
- [ ] Contracts and inter-component interactions are verified early.
- [ ] Pipelines provide fast feedback, reliable results, and exception rules.
- [ ] Check results link back to requirements, changes, and versions.
- [ ] Late-detected defects are analyzed to improve earlier checkpoints.

## 12. Conclusion

Early checking embeds quality assessment right as requirements, design, and source code take shape. Requirements reviews clarify needs and acceptance criteria; design reviews surface architectural, data, and security risks; code reviews, static analysis, unit tests, and contract tests catch defects close to changes.

To be effective, teams must select techniques suited to each target, establish fast feedback, store traceable evidence, and fix root causes rather than symptoms. Early checking complements integration, system, and acceptance testing in later phases, keeping quality continuously addressed across the entire development lifecycle.
