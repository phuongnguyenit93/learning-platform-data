# Product Acceptance: Distinguishing User Acceptance from Technical Verification Completion

## 1. Why Must These Two Decisions Be Distinguished?

A build may pass all automated tests yet still fail to properly solve the user's work. Conversely, a group of users may rate a flow as useful in a trial session while the product still contains serious defects in security, data, performance, or recoverability. These two outcomes answer two different questions:

- **Technical verification completion:** has the system met the technical requirements and test criteria defined within the confirmed scope, environment, and version?
- **User or business acceptance:** does the product meet the goals, workflows, and acceptance criteria needed by users or the business owner?

In **VALIDATION_TESTING_STRATEGY**, these two types of evidence must be kept separate yet linked together. Technical verification provides evidence on system behavior and attributes. Product acceptance evaluates usability value and fitness for needs in real-world contexts. The release decision must consider both alongside residual risks.

If the two concepts are conflated, the team may encounter problems:

- A report stating "all tests pass" is misunderstood as users having accepted the product.
- A successful demo is used in place of evidence for security, data, or reliability.
- Users are asked to sign off on acceptance even though serious technical defects remain unresolved.
- Critical business criteria go unconfirmed because the team only watches pipeline status.
- Decision accountability becomes blurred: QA, development, product owners, and user representatives do not know who has authority to accept what.

## 2. The Two Concepts and Their Scope

### 2.1. Technical Verification Completion

Technical verification completion is a conclusion based on planned verification and testing activities. It confirms that a specific software version meets defined technical criteria within the tested scope.

Activities may include:

- Reviews of requirements, design, source code, and configuration.
- Unit, component, contract, integration, system, and E2E testing.
- Security, performance, resilience, compatibility, and accessibility testing based on risk.
- Checking migrations, data, permissions, deployment configuration, and rollback.
- Checking artifact quality, dependencies, pipelines, and observability.

Technical results must clearly state the version, environment, scope, criteria, results, exceptions, and unconfirmed risks. "Complete" only means the defined checks were executed and evaluated per agreed rules; it does not prove there are no remaining defects.

### 2.2. User or Business Acceptance

Product acceptance (or user acceptance) is a deliberate evaluation of whether the product meets needs and acceptance criteria in the context of use. Participants may be user representatives, business experts, product owners, or delegated decision-makers.

Acceptance activities typically examine:

- Can users complete primary tasks?
- Does the workflow fit policies and business rules?
- Are results accurate, understandable, and usable in real-world situations?
- Are common exceptions handled in a way users accept?
- Does the product meet relevant experience, accessibility, and operational requirements?
- Are remaining limitations and risks understood and accepted by authorized personnel?

Acceptance does not have to be just a manual UAT session. It can combine user trials, business workflow checks, representative data, structured feedback, and evidence from pilot phases. However, criteria and decision-makers must be defined beforehand.

### 2.3. Direct Comparison

| Aspect | Technical Verification Completion | User/Business Acceptance |
| --- | --- | --- |
| Primary question | Does the system meet defined technical specifications and criteria? | Does the product meet actual needs and ways of working? |
| Focus | Correctness, integration, security, performance, reliability, and technical attributes | Usability value, workflows, business outcomes, and fitness for purpose |
| Executors | QA, test engineers, development, security, operations | User representatives, product owner, business experts, or authorized delegates |
| Basis | Test plan, test oracle, technical requirements, standards, and quality gates | User goals, acceptance criteria, workflows, and business policies |
| Evidence | Test reports, logs, traces, scans, measurements, and build records | UAT scenarios, task results, feedback, business decisions, and sign-off |
| Outcome | Pass, fail, insufficient evidence, or with exceptions | Accepted, conditionally accepted, rejected, or needs further evaluation |
| Accountable owner of conclusion | Technical quality owner per process | Person with product or business acceptance authority |

The two activities may run in parallel or at different milestones. They must use the same product version and traceable criteria, yet do not replace each other's decisions.

## 3. Verification, Validation, and Product Acceptance

These three concepts are closely related:

- **Verification:** checking whether the product is built in conformance with defined requirements and specifications.
- **Validation:** evaluating whether the product meets needs and intended use in the expected context.
- **Product acceptance:** an authoritative decision that the product outcome is accepted per agreed criteria and conditions.

Verification typically provides substantial evidence for technical quality. Validation focuses on fitness for users and the business. Product acceptance is the decision based on this evidence together with the level of risk the organization is willing to accept.

For example, a report export feature may:

1. Pass API tests, file format checks, and access permission tests (verification).
2. Be used by business staff to generate end-of-day reports and confirm columns, calculations, and exception-handling workflows meet their work (validation).
3. Be accepted by the business owner after reviewing results, remaining defects, and known limitations (product acceptance).

A product may pass verification yet fail validation if the initial specification did not reflect actual needs. A product may be positively rated by users yet still fail release eligibility if mandatory technical quality gates have not passed.

## 4. Defining Acceptance Criteria Before Execution

### 4.1. Start from User Goals and Tasks

Acceptance criteria must describe outcomes users need to achieve, usage conditions, and required quality levels. Before designing UAT, clarify:

1. Which user groups will use the product?
2. Which tasks do they need to complete and in what context?
3. What results prove the task is complete?
4. What business rules, policies, and limits apply?
5. What exceptions commonly occur in the work?
6. What would cause users to reject the product?
7. Who has authority to confirm results and who is accountable for residual risks?

Avoid using only feature descriptions like "has a report creation screen." What reports users need to create, with what data, within how much time, how discrepancies can be handled, and what decisions the output informs are the things that must be confirmed.

### 4.2. Write Observable Criteria

Good acceptance criteria must:

- Describe behavior or outcomes meaningful to users.
- Specify relevant roles, conditions, and data.
- Have an observable way to conclude pass or fail.
- Include important error or exception cases.
- Use language understood jointly by users, business, and the technical team.
- Avoid vague words like "fast," "easy to use," or "accurate" without a measurement method or concrete examples.

Given–When–Then can be used:

~~~gherkin
Feature: View End-of-Day Revenue Report

  Scenario: Accountant exports report within granted permission scope
    Given the accountant is logged in
      And the day's revenue data has been finalized
    When the accountant selects the date and requests report export
    Then the report contains transactions for the selected date
      And total revenue matches agreed calculation rules
      And the accountant can download and use the report
~~~

This criterion can be verified by data and API tests, yet still requires business users to review whether the report suits their work and how numbers are interpreted.

### 4.3. Distinguish Technical Criteria and Acceptance Criteria

| Technical Criteria | User/Business Criteria |
| --- | --- |
| API returns exact schema and status codes | User receives understandable and usable results |
| p95 latency stays within agreed threshold | Task completes within a time suitable for the workflow |
| No unresolved critical vulnerabilities | Users can only access data within their permission scope |
| Migration loses no data and preserves integrity | Users find needed historical data after upgrade |
| Deployment and rollback pipeline passes checks | Operations team can support the workflow and recover when needed |

One criterion may have both sides. For instance, "users complete booking within target time" requires evaluating experience and workflow, while latency measurements, error rates, and load conditions provide supplementary technical evidence.

## 5. Designing and Organizing User Acceptance Testing (UAT)

### 5.1. Objective of UAT

UAT is the activity of confirming whether the product meets needs and acceptance criteria from the user or business perspective. UAT is not a demo to see if a feature runs, nor an opportunity for users to hunt for basic technical bugs the development team failed to test.

UAT should focus on:

- Real-world tasks and journeys.
- Roles and permissions of user groups.
- Business rules, data, and outcomes.
- Exceptions affecting the work.
- Understandability, usability, and ability to continue the workflow.
- Points dependent on policy or business decisions.

Technical testing still must be performed by the appropriate team before and during UAT. If a technical defect blocks business evaluation, log the defect and decide whether the UAT scenario must pause.

### 5.2. Selecting Participants

Participants must represent key usage groups and workflows. They may include:

- Direct users performing daily tasks.
- Users with different roles or permissions.
- Business experts who understand policies and exceptions.
- Product owner or person delegated acceptance authority.
- Support/operations representatives if the product affects support workflows.

Do not choose only product designers or development team members to represent all users. They may understand how the system was built, yet not fully reflect how users carry out their work.

### 5.3. Preparing UAT Environment and Data

The UAT environment should be close enough to expected usage conditions for participants to evaluate behavior properly, while remaining safely controlled. Record:

- Artifact version and configuration under test.
- Significant differences between UAT and production.
- Participant accounts, roles, and permissions.
- Representative data, data sources, and sanitization/de-identification methods.
- Whether external systems are mocked, sandboxed, or connected live.
- How data is initialized and reset between sessions.
- Channels for recording feedback and reporting defects.

Do not use sensitive production data just to make UAT look realistic. Use synthetic or de-identified data with least-privilege access.

### 5.4. Designing UAT Scenarios

Each scenario should include:

1. Business goal.
2. User role.
3. Preconditions and required data.
4. Execution steps following real workflows.
5. Expected outcomes and observation criteria.
6. How to record results and evidence.
7. How to handle failed results.

Scenarios should use work terminology and avoid forcing users to execute technical operations outside their job. Brief instructions may be provided, but do not prescribe every click to the point where participants blindly follow steps without evaluating results.

## 6. Evidence and Acceptance Authority

### 6.1. Types of Evidence to Combine

An acceptance decision may draw from multiple sources:

| Evidence Source | What It Supports Evaluating |
| --- | --- |
| Technical test report | Technical criteria executed, results, scope, and remaining defects |
| UAT results | Users executing tasks and evaluating outcomes against criteria |
| Output data | Accuracy and completeness of business results |
| User feedback | Difficulties, suitability, and unmet needs |
| Defect and exception log | Impact, severity, resolution status, and mitigation measures |
| Operational evidence | Ability to monitor, support, recover, and handle workflows |
| Compliance or security review | Fulfillment of relevant mandatory requirements |

Evidence must be tied to a specific version and environment. A UAT result on an old build does not automatically apply to a modified build. If changes occur after UAT, perform impact analysis and decide what must be re-verified.

### 6.2. Roles and Decision Authority

| Role | Responsibility |
| --- | --- |
| UAT participant users | Execute tasks, record results, and provide feedback based on real experience |
| Business experts | Confirm rules, data, and exceptions meet policy |
| QA / Test Lead | Provide technical evidence, manage scenarios, defects, and test scope |
| Development team | Analyze and fix product defects, provide technical information |
| Operations / SRE | Confirm deployability, monitoring, support, and recovery within scope of responsibility |
| Product owner / authorized delegate | Make business acceptance decisions per authority and presented risks |
| Release decision-maker | Combine technical status, product acceptance, and release conditions |

UAT participants may confirm a specific task yet do not necessarily hold authority to accept the entire product. Acceptance signing authority must be defined upfront by the organization to prevent informal positive feedback from being interpreted as release approval.

### 6.3. Distinguishing Sign-off from Release Decision

Business sign-off confirms the product meets acceptance criteria within the signatory's scope. The release decision may also need to consider technical quality gates, security, operations, compliance, deployment schedule, and overall risk.

Therefore:

- Business sign-off does not waive mandatory technical controls.
- A passing technical test report does not replace business sign-off when required by the process.
- The release decision-maker must see both results and exceptions.
- If one party has not yet accepted, clearly record the reason, impact, and next decision.

## 7. Possible Acceptance Outcomes

Do not rely on only two statuses ("pass" and "fail") for the entire activity. The following outcomes can be used:

| Outcome | Meaning | Conditions and Actions |
| --- | --- | --- |
| Accepted | Acceptance criteria in scope are met | Store evidence, approver, and accepted version |
| Conditionally accepted | Limitations or remaining defects exist, yet the authority accepts with clear conditions | Record risks, mitigations, owners, and resolution deadlines |
| Rejected | One or more critical criteria are unmet or risks are unacceptable | Record reason, remediation requirements, and scope needing re-verification |
| Pending / Inconclusive | Unable to conclude due to missing data, participants, environment, or results | Supplement evidence and schedule re-evaluation |

Conditional acceptance must not be used to legitimize serious defects or unmet mandatory requirements. Legal, security, safety, or organizational policy constraints may prohibit waivers.

### 7.1. Managing Defects in UAT

When users report an issue, categorize it:

- Product defect: behavior fails to meet criteria or causes inaccuracies.
- Unclear requirement: expectations were not agreed upon or criteria are missing.
- Change request: new need outside agreed scope.
- Data or environment issue: incorrect test conditions.
- Usability issue: users do not understand or struggle to complete the workflow.

Do not automatically treat all feedback as defects, nor dismiss feedback merely because automated tests passed. Examine evidence, goals, and context of use to decide whether it is a defect, requirement gap, or scope change.

### 7.2. Evaluating Residual Defects by Impact

A defect list must show:

- Description and reproduction steps.
- Affected user groups or journeys.
- Severity and expected frequency.
- Related acceptance criteria.
- Workaround or mitigation option.
- Remediation owner and deadline.
- Person authorized to accept the risk if proceeding.

Do not use closed defect counts as a substitute for impact assessment. A single defect in a payment or authorization flow can be more severe than many minor UI glitches.

## 8. Example: Business Acceptance and Technical Completion for a Booking Workflow

Suppose a product allows users to pick time slots, pay, and receive booking confirmation.

### 8.1. Technical Evidence

The technical team confirms:

- API validates permissions and input data accurately.
- Rules preventing two people from booking the same slot work.
- Duplicate payment callbacks do not create duplicate transactions.
- Timeouts and indeterminate states are handled per contract.
- Appointments and transactions are properly linked in final state.
- Critical failure, performance, and security scenarios meet thresholds.
- Logs, traces, and alerts are sufficient for operations investigation.

This result indicates the version passed technical checks within the executed scope.

### 8.2. User/Business Acceptance Evidence

User representatives and business experts perform tasks:

- Search for services and select suitable time slots.
- Understand when a time slot is held.
- Complete payment or receive guidance when payment lacks a final result.
- Look up booked appointments and understand statuses.
- Cancel or reschedule per policy.
- Handle the case where a slot was just booked by someone else.

They evaluate whether results fit the workflow, whether information is clear enough for decisions, and whether exceptions are manageable.

### 8.3. Decision Table

| Technical Result | UAT Result | Interpretation |
| --- | --- | --- |
| Pass | Pass | Both technical and business evidence exist; proceed to review remaining release conditions |
| Pass | Fail | System may match specifications, yet specifications or experience fail to meet needs; clarify and adjust |
| Fail | Pass | Users may like the experience, yet technical gaps remain; resolve mandatory gates before release decision |
| Fail | Fail | No basis for acceptance; remediate and re-verify |
| Insufficient evidence | Any | Cannot conclude relevant scope; add necessary checks or UAT sessions |

### 8.4. Conditional Acceptance Example

Suppose UAT confirms the booking flow meets the workflow, yet an auxiliary report has a margin alignment bug that does not affect figures or usability. The business owner may conditionally accept if:

- The defect does not violate mandatory criteria or regulations.
- Affected user scope and impact are defined.
- A workaround exists if needed.
- An owner and fix deadline are assigned.
- The authorized person has recorded the decision.

If the defect miscalculates amounts, allows access to others' bookings, or loses paid bookings, it cannot be treated as a minor presentation bug to accept the same way. Impact severity and mandatory policies determine acceptability.

## 9. Managing Changes After Acceptance

Acceptance is tied to a specific version, configuration, scope, and set of criteria. If changes occur after sign-off, the team needs to re-evaluate:

1. Did source code, configuration, or dependencies change?
2. Does the change affect accepted journeys or criteria?
3. Which technical evidence must be re-run?
4. Do users need to re-confirm part of UAT?
5. Are conditional acceptance terms still valid?
6. Are there new risks or altered risk levels?

Not every minor bug fix requires re-running full UAT. Impact analysis can identify what needs re-verification, yet changes affecting user behavior, business rules, or data must be reviewed by their respective owners.

### 9.1. Maintaining Decision Traceability

Acceptance records should document:

- Product name, version, and artifact.
- UAT environment, configuration, and data.
- Evaluated criteria and result per criterion.
- Participants, roles, and authorized signatory.
- Defects, exceptions, and residual risks.
- Acceptance conditions, mitigation measures, and deadlines.
- Decision date and conditions requiring re-evaluation.

This record helps the team understand why a version was accepted and the scope within which the decision is valid.

## 10. Product Acceptance Plan and Decision Record Templates

### 10.1. UAT Plan Template

~~~text
Product / Feature:
Version / Artifact:
Acceptance Objective:
User Representative Groups:
Decision Authority:

Workflow Scope:
Out of Scope:
Acceptance Criteria:
Main Scenarios and Exceptions:

Environment and Configuration:
Data and Accounts:
Dependencies / Sandbox:
Entry Criteria:

UAT Scenarios:
Evidence Sources:
Defect and Feedback Logging Method:
Exit Criteria:
Schedule and Support Staff:
~~~

### 10.2. Decision Record Template

~~~text
Product / Feature:
Version Evaluated:
Evaluation Date:
Executed Scope:

Technical Verification Results:
- Scope and criteria:
- Results:
- Remaining defects / exceptions:

UAT / Business Results:
- Participating user groups:
- Tasks executed:
- Criteria passed / failed:
- Key feedback:

Residual Risks:
Mitigation Measures:
Owner and Deadline:

Decision:
  [ ] Accepted
  [ ] Conditionally accepted
  [ ] Rejected
  [ ] Pending / Inconclusive

Authorized Person:
Conditions or Rationale:
Re-evaluation Conditions:
~~~

Templates should be tailored to organizational processes. Do not record signatures or decisions on behalf of the authorized person.

## 11. Checklist for Distinguishing Product Acceptance and Technical Completion

- [ ] Technical criteria and user/business criteria are defined separately.
- [ ] Each criterion has an appropriate observation method and evidence.
- [ ] Scope, version, and environment are recorded for both technical testing and UAT.
- [ ] UAT participants represent key user groups and workflows.
- [ ] Acceptance decision authority is identified upfront.
- [ ] UAT evaluates tasks and business outcomes, not just watching a demo.
- [ ] Defects and feedback are categorized by root cause and impact.
- [ ] Critical defects and mandatory controls are handled per quality gates.
- [ ] Conditional acceptance includes rationale, mitigations, owner, and deadline.
- [ ] Business sign-off and release decisions are recorded separately.
- [ ] Changes after sign-off undergo impact assessment to define re-test scope.
- [ ] Decision records are traceable to specific versions and evidence.

Technical verification completion indicates the system met defined checks; user acceptance indicates the product fits needs and workflows evaluated by representatives. When both outcomes are recorded separately, linked to evidence, and placed with the right accountable owners, the organization can make more transparent and well-founded release decisions.
