# Risk-Based Review of Requirements, Acceptance Criteria, and Designs

## Learning Objectives

After this lesson, learners will be able to:

- Explain the role of static testing in a testing strategy and distinguish it from dynamic testing.
- Review requirements to detect ambiguity, omissions, contradictions, inconsistencies, and low testability.
- Evaluate acceptance criteria by conditions, actions, observable results, and exception cases.
- Review designs at an appropriate level to uncover risks related to architecture, data, security, integration, and operability.
- Prioritize review activities based on risk rather than applying the same level of detail to every document.
- Document findings with evidence, classify severity, track resolution, and verify results after revisions.

## 1. Static Testing Helps Detect Issues Before Running Software

Within the scope of **VALIDATION_TESTING_STRATEGY**, static testing is the activity of evaluating work products without executing the software. Targets can include requirements, acceptance criteria, business models, architecture, detailed designs, API contracts, source code, configurations, test plans, or operational documentation.

Early review helps detect problems while the cost of fixing them is still low. If a requirement stating "the system must be fast" enters design without measurable thresholds, the team may build a solution that fails to meet expectations and only discover this during load testing. If acceptance criteria omit duplicate submissions, the team may write tests covering only the happy path and miss duplicate-transaction bugs. If a design fails to describe access permissions or sensitive data handling, the issue can spread across multiple components and become difficult to remediate.

Static testing is not merely proofreading documents for spelling errors. It is an activity with clear objectives, criteria, scope, and evidence aimed at evaluating the quality of work products.

### 1.1. Distinguishing Static Testing and Dynamic Testing

| Aspect | Static testing | Dynamic testing |
|---|---|---|
| Execution method | Analyzing or reviewing work products without executing the software. | Executing software with defined data and conditions. |
| Targets | Requirements, criteria, designs, source code, configurations, documentation. | Running applications, services, components, or systems. |
| Issues commonly detected | Ambiguity, contradictions, missing requirements, design flaws, convention violations, structural errors. | Incorrect results, runtime errors, integration failures, poor performance, improper behavior under execution conditions. |
| Timing | Can start during needs clarification and continue throughout the lifecycle. | When a component is executable in a suitable environment. |
| Evidence | Review comments, checklists, analysis reports, rule-check results. | Execution logs, test results, metrics, traces, screenshots, or data states. |

The two approaches complement each other. A well-reviewed design can still contain defects that only surface at runtime; a passing dynamic test suite does not prove that initial requirements were complete or aligned with user needs. Therefore, a testing strategy should employ both static and dynamic testing at appropriate stages.

### 1.2. Types of Static Testing

- **Informal review**: quick exchanges to clarify content, identify issues, and share understanding.
- **Walkthrough**: the author walks participants through a document or design along a specific flow to gather feedback.
- **Technical review**: a technical group evaluates technical correctness, feasibility, architecture, interfaces, and risks.
- **Inspection**: a structured review process with clear roles and criteria aimed at systematically finding and logging defects.
- **Automated static analysis**: tools checking source code, configurations, schemas, or documents against defined rules without running the application.

Names and organization may vary across teams. What matters is choosing a level of formality commensurate with risk, while clearly defining who reviews, what is reviewed, and how findings are handled.

## 2. Why Review Requirements, Acceptance Criteria, and Designs?

These three types of work products form the foundation for building and verifying software:

1. **Requirements** describe the needs, rules, behaviors, or attributes that the system must satisfy.
2. **Acceptance criteria** specify observable conditions to determine whether a requirement or journey has passed.
3. **Designs** describe how components, data, and interfaces collaborate to meet the requirements.

If requirements are wrong or ambiguous, acceptance criteria may verify the wrong thing. If criteria are incomplete, design and testing may overlook critical cases. If the design does not satisfy requirements or introduces new risks, implementing the design faithfully can still yield an unsuitable product.

Reviews must examine relationships across work products, not just the standalone quality of each document. For example, a requirement states that users may only view data belonging to their own organization, yet the design only filters data in the UI while the API performs no tenant check. Each document might look reasonable in isolation, but checking the link between them exposes an authorization vulnerability.

## 3. Reviewing Requirements Against Quality Characteristics

A good requirement must be clear enough for stakeholders to share a consistent understanding, specific enough to design from, and verifiable by an appropriate method. The characteristics below help reviewers ask systematic questions.

### 3.1. Clear and Unambiguous

Avoid subjective or unmeasured terms such as "fast," "easy to use," "secure," "friendly," "frequently," or "reasonable" unless defined. A sentence with multiple interpretations will cause business, development, and testing teams to assume different expected results.

Examples:

| Unclear requirement | Questions to clarify or better phrasing |
|---|---|
| The system responds quickly. | Measured from which point to which point? Which percentile and threshold are required? Under what load and environment? |
| Users can easily recover their password. | Who is allowed to request recovery? How long is the token valid? What are the reuse conditions and attempt limits? |
| Data is synchronized frequently. | Which data types, maximum latency, error conditions, and handling when sync fails? |
| The system displays only appropriate information. | Appropriate by role, tenant, state, or which rule? What rejection cases exist? |

### 3.2. Complete Within the Required Scope

Requirements must state enough information to understand expected behavior. Depending on the topic, consider:

- Relevant actors or user groups.
- Preconditions and initial states.
- Input data, value domains, units, and validation rules.
- Primary behavior and observable outcomes.
- Error conditions, exceptions, boundary cases, and invalid states.
- Access permissions, security, privacy, and audit logging when relevant.
- Performance limits, load, availability, and recovery if within scope.
- Retention rules, expiration, integrity, and data handling.

Not every requirement needs to describe every aspect. Reviewers must identify information that is meaningful to the behavior or risk of that requirement and ask for missing details to be clarified.

### 3.3. Consistent and Non-Contradictory

Check whether a requirement conflicts with other requirements, business rules, policies, or agreed interfaces. A common example is a requirement allowing order cancellation at any time while operational procedures state that orders already handed to the shipping carrier cannot be canceled directly.

When detecting a contradiction, do not pick one interpretation on your own and write tests for it. Record the conflicting statements, affected scope, and the person responsible for resolving it.

### 3.4. Feasible and Verifiable

Requirements must align with architecture, technology, data, resources, and legal or operational constraints. At the same time, there must be a way to determine whether the system passes or fails.

For instance, a requirement stating "never lose data under any circumstances" is absolute and hard to prove. Clarify the in-scope failure types, durability level, RPO, RTO, and verification method. A requirement without a verification method must be clarified before being treated as a completion criterion.

### 3.5. Traceable and Prioritized

Each critical requirement should have an identifier, origin, and links to related needs or regulations. It should be clear which requirements are mandatory, which are high priority, and who is responsible for confirmation. Traceability helps assess impact when requirements change and identify tests that need updating.

### 3.6. Example of Reviewing a Requirement

Initial requirement:

> Users can download reports quickly and only view their own data.

A reviewer can identify unclear points:

- Which roles does "users" include? Are there administrators or delegated users?
- Is "their own data" determined by account, group, organization, or granted permissions?
- Does the report contain personal data or sensitive information?
- What are the format, maximum size, and time range of the report?
- Is "quickly" measured from request submission to download start or until the file is ready? What are the threshold and load?
- What happens if the report is too large, no data exists, or the process fails?
- Does the download link expire, and can it be shared with others?

After clarification, the requirement can be split into smaller requirements: tenant-based authorization, data filtering, report generation, processing time limits, download link protection, and error handling. Decomposition helps design more specific acceptance criteria and risk-based tests.

## 4. Reviewing Acceptance Criteria

Acceptance criteria turn requirements into observable conditions. They need to be specific enough for testers, developers, and acceptors to understand the same outcome.

### 4.1. Checking the Condition–Action–Result Structure

The Given–When–Then structure is a useful approach:

- **Given**: context, initial state, and preconditions.
- **When**: triggering action or event.
- **Then**: observable outcome and target state.

Example:

```gherkin
Given user is logged in and belongs to organization A
And the requested report contains data from organization A
When the user requests to download the report
Then the report contains only records belonging to organization A
And the download link is valid only within the specified time window
```

This scenario still needs clarification on permissions per role, expiration conditions, and handling when a user from organization B attempts to access the link. However, the structure has helped identify the conditions, action, and results to verify.

### 4.2. Outcomes Must Be Observable or Measurable

Avoid criteria such as "the system handles appropriately" or "the UI displays properly." Specify concrete outcomes: status codes, data fields, record states, messages, access permissions, durations, counts, or emitted events.

For non-functional attributes, specify:

- Metrics and units of measurement.
- Measurement start and end points.
- Acceptable thresholds or ranges.
- Load, environment, device, and data conditions.
- Measurement window and calculation method.

### 4.3. Covering Success, Error, and Boundary Flows

Acceptance criteria should not describe only the ideal case. Reviewers need to consider:

- Missing, malformed, or out-of-bounds data.
- Minimum, maximum, empty, and boundary-adjacent values.
- Unauthorized users or expired login sessions.
- Duplicate submissions, concurrent actions, or conflicting updates.
- Dependent services being slow, unavailable, or returning invalid data.
- Transitional states, cancellations, rollbacks, and retries.
- Behavior under large data volumes, high load, or resource exhaustion.

There is no need to create a separate criterion for every possible combination. Prioritize by risk and select representative cases sufficient to clarify expected behavior.

### 4.4. Criteria Must Not Contradict Requirements

A criterion can be very specific yet still wrong if it misinterprets the requirement. Trace each criterion back to the related requirement and need. If a criterion adds a rule not present in the requirement, confirm it with the business owner before using it as a test basis.

### 4.5. Example of Reviewing Acceptance Criteria

Requirement: users may download reports for their own organization.

Initial criteria:

```gherkin
Given the user is logged in
When the user clicks the download report button
Then the report is downloaded successfully
```

This criterion lacks organization conditions, permissions, report contents, and rejection cases. A clearer set of criteria might include:

```gherkin
Given user U belongs to organization A and has permission to view reports
And test data includes records belonging to organization A and organization B
When U requests a report for organization A
Then the report contains only authorized data of organization A

Given user U belongs to organization A
When U requests a report for organization B without granted permission
Then the system rejects the request
And does not disclose data of organization B

Given the download link has expired
When the user accesses the link
Then the system denies access
And does not return report contents
```

The team needs to add link lifetime, permission types, administrator rules, and access logging policies. These details must be confirmed against actual business rules, not inferred from the example.

## 5. Reviewing Designs by Boundaries and Quality Attributes

Design review aims to determine whether the solution satisfies requirements, fits the architecture, and keeps risks under control. The level of detail depends on the design artifact: architecture diagrams, data flows, APIs, data models, UIs, security designs, or deployment designs.

### 5.1. Correctness and Requirement Fulfillment

Verify that every critical requirement has a corresponding component or mechanism in the design. Look for requirements without a solution, solutions that violate constraints, or components used outside their intended design scope.

For example, a requirement specifies handling duplicate requests, yet the design only saves state after processing finishes. If two requests arrive concurrently, both may pass the state check and create duplicate transactions. The design must clarify locking mechanisms, uniqueness constraints, idempotency keys, or ways to guarantee atomicity.

### 5.2. Component Boundaries and Contracts

Review:

- Are the responsibilities of each module or service clear?
- Do APIs or message schemas define fields, types, versions, and errors?
- Are transient errors, business errors, and non-retryable errors distinguished?
- Are timeouts, retries, idempotency, and event ordering designed?
- Is there a risk of circular dependencies or overly tight coupling?
- When a service is unavailable, does the system exhibit appropriate graceful degradation or fail-safe rejection?

### 5.3. Data and Integrity

Check data sources, ownership, models, constraints, transactions, consistency, migrations, backups, and data lifecycles. Clarify how the system handles duplicate data, missing data, stale data, and concurrent updates.

For sensitive data, review where data is collected, transmitted, stored, logged, exported, and deleted. Identify who has access and whether any data is shared beyond the necessary scope.

### 5.4. Security and Privacy

Review the design using these questions:

- Where is identity verified, and at which boundaries are permissions checked?
- Are permissions checked server-side for every sensitive operation?
- Under what requirements is data encrypted in transit and at rest?
- How are secrets, tokens, and keys managed, rotated, and revoked?
- Could logs inadvertently contain personal information or secrets?
- Does the system have input limits, anti-abuse measures, and appropriate access controls?
- Is there sufficient auditing to investigate critical actions?

Static review can detect designs lacking controls or suspicious data paths. Some issues still require dynamic security testing, specialized assessment, or sign-off from domain specialists.

### 5.5. Performance, Scalability, and Reliability

Review whether the design meets expected load and service targets. Check for bottlenecks such as unbounded queries, sequential calls to multiple services, unbounded queues, caches lacking expiration policies, lock contention, or long synchronous operations.

For reliability, examine timeouts, retries, circuit breakers, bulkheads, redundancy, recovery, duplicate message handling, and failure recovery. These mechanisms must align with business semantics; retrying a write operation without idempotency can cause duplicate transactions.

### 5.6. Testability and Observability

A good design should facilitate behavior verification. Reviewers can ask:

- Can components be tested independently or can dependencies be mocked?
- Can required data and states be created safely?
- Are there logs, metrics, traces, or correlation IDs for investigation?
- Can the final state of asynchronous flows be observed?
- Are environment configuration mechanisms and feature flags clear?
- Is there a way to test migrations, rollbacks, and recovery?

If a design lacks observability points or cannot isolate critical dependencies, testing and diagnostic costs can rise significantly.

## 6. Risk-Based Review Prioritization

Not all requirements and designs need the same level of review. Risk-based review focuses specialists' time on parts with high potential consequences or difficulty of runtime detection.

### 6.1. Identifying Risk Factors

The team can consider:

- **Impact** if content is wrong: financial loss, data exposure, incorrect business state, service outage, or compliance breach.
- **Likelihood**: complexity, degree of change, defect history, and number of dependencies.
- **Difficulty of detection**: are defects easily spotted in normal testing, or do they only surface under load or rare conditions?
- **Propagation scope**: can one defect affect multiple modules, tenants, or systems?
- **Uncertainty**: new technology, unclear requirements, unstable dependencies, or unproven design.
- **Recoverability**: can a defect be fixed quickly, or does it cause hard-to-reverse consequences?

### 6.2. Selecting the Review Level

| Risk level | How to organize the review | Examples |
|---|---|---|
| Low | Peer review or short checklist focusing on clarity and consistency. | Help text, UI label changes not affecting rules. |
| Medium | Structured review with business and technical understanding; check criteria, error flows, and traceability. | Changes to report filtering rules or profile update flows. |
| High | Cross-functional review with relevant specialists, risk checklist, and documented decisions. | Authorization, payments, sensitive data, migrations, or core integrations. |
| Very high or mandatory | Apply formal approval workflows, independent evaluation, or specialized checks per policy. | Changes affecting safety, critical security, or compliance obligations. |

This is a reference grouping. Organizations must use their actual thresholds and processes. Security, privacy, or compliance risks may require specialized reviewers regardless of composite score.

### 6.3. Assigning Appropriate Reviewers

Reviewers need knowledge matching the content:

- Business owners confirm rules and expected outcomes.
- Architects or senior engineers review boundaries, scalability, and feasibility.
- Security specialists evaluate authentication, authorization, data, and threats.
- Data engineers review schemas, quality, flows, and data lifecycles.
- Test engineers evaluate testability, acceptance criteria, and risk coverage.
- Operations or SREs review monitoring, alerting, deployment, and recovery.

Do not invite too many people just to increase the reviewer count. Clearly identify the required perspectives and assign specific review sections to each person.

## 7. Process for a Structured Review Session

An effective review must be prepared and facilitated so participants focus on finding issues, rather than turning the session into an inconclusive debate.

```mermaid
flowchart TD
    A[Select document and assess risk] --> B[Prepare objectives, criteria, and reviewers]
    B --> C[Independent reading and logging findings]
    C --> D[Discuss, classify, and align on issues]
    D --> E[Author revises and responds]
    E --> F[Verify revisions and close findings]
    F --> G[Update traceability and lessons learned]
```

### 7.1. Preparation

Before the review session, you should:

- Define the purpose, scope, document version, and out-of-scope content.
- Identify relevant requirements or risks so reviewers have context.
- Select appropriate participants and assign roles.
- Send the document early enough for independent reading.
- Prepare a checklist tailored to document type and risk level.
- Define how comments, decisions, and follow-up actions are recorded.

The document must have a clear version status. If content changes significantly between when reviewers read it and the meeting, notify them and identify which parts need re-review.

### 7.2. Independent Reading and Logging Findings

Reviewers should record issues before discussion to avoid being swayed by the first opinion voiced. Each finding must indicate location, issue description, rationale, and potential impact.

Distinguish between:

- **Defect/finding**: incorrect, missing, contradictory content, or substantiated risk.
- **Question**: point needing clarification from the author or business owner.
- **Suggestion**: improvement proposal that is not necessarily a defect or mandatory requirement.
- **Observation**: note on a trend or something to monitor.

Clear classification helps prevent turning every personal opinion into a mandatory fix.

### 7.3. Discussion and Classification

During the review session, the facilitator keeps the group focused on content and evidence. The author can explain intent or provide context, but findings still need to be evaluated against agreed criteria.

Do not argue to assign blame. The goal is to improve the work product and reduce system risk.

### 7.4. Rework and Verification

The author or assignee updates the document. The reviewer or responsible person re-checks to confirm the finding has been resolved. If changes affect other requirements, designs, or test cases, update traceability links and notify relevant parties.

Do not close a finding just because the author replied or marked it complete. Evidence or confirmation appropriate to the finding type is required.

## 8. Recording and Managing Findings

A useful finding record should contain the following fields:

| Field | Content |
|---|---|
| ID | Unique identifier. |
| Document and location | Name, version, section, or paragraph containing the issue. |
| Finding type | Defect, question, suggestion, or observation. |
| Description | What is incorrect, unclear, or missing. |
| Related criterion | Affected rule, requirement, or checklist item. |
| Impact / risk | Consequences if left unresolved. |
| Priority | Severity or resolution deadline per process. |
| Assignee | Author or person responsible for resolution. |
| Status | New, in progress, awaiting clarification, fixed, verified, or accepted per process. |
| Closure evidence | Link to revised content, verification result, or decision. |

### 8.1. Classifying Finding Severity

Severity must reflect the impact if the issue is not fixed. For example:

- **Critical**: may cause severe breaches, data exposure, critical data loss, or incorrect financial outcomes.
- **High**: major impact on core functionality, access control, or many users.
- **Medium**: limited impact, has a workaround, or narrow usage scope.
- **Low**: minor clarity, consistency, or maintainability issue with little direct impact.

Severity names and handling rules must follow organizational policy. Do not assign severity based solely on gut feel or comment length. A short requirement sentence can carry very high risk if it involves authorization or financial transactions.

### 8.2. Distinguishing Findings and Risk Acceptance Decisions

A finding can be fixed, confirmed as not a defect, converted into a clarification question, or routed into risk management. If risk is accepted, record the authorizing person, scope, rationale, and conditions per process. A finding's status must not automatically change to "fixed" or "Pass" just because an acceptance decision was made.

## 9. Review Checklists by Document Type

Checklists help reviewers not miss critical questions. They must be adapted to the project's architecture, business domain, and risk level.

### 9.1. Requirements Checklist

- Are the purpose and target users or stakeholders clear?
- Does the requirement have a single consistent interpretation?
- Are critical conditions, inputs, outputs, and exceptions described?
- Are there ambiguous terms or undefined thresholds?
- Is the requirement feasible and verifiable?
- Does it conflict with other requirements or policies?
- Have priority, origin, and owner been identified?
- Are there impacts on security, privacy, performance, accessibility, or operations?

### 9.2. Acceptance Criteria Checklist

- Are preconditions, actions, and observable outcomes present?
- Are outcomes measurable or verifiable?
- Are the success flow and critical error cases included?
- Are boundary data, duplicate submissions, concurrency, and transitional states considered?
- Do criteria trace back to requirements and needs?
- Are unconfirmed rules added without business owner approval?
- Do criteria contradict or duplicate each other?
- Can test cases be designed from criteria without guesswork?

### 9.3. Design Checklist

- Does every critical requirement have a corresponding solution?
- Are module responsibilities and service boundaries clear?
- Have contracts, schemas, errors, and version compatibility been defined?
- Are data, transactions, consistency, and migrations handled?
- Are authentication, authorization, data protection, and auditing appropriate?
- Are timeouts, retries, idempotency, and recovery designed where needed?
- Are performance and scalability targets substantiated?
- Are testability, observability, and issue diagnostics supported?
- Are there unidentified operational or dependency risks?

## 10. End-to-End Example: Reviewing a Password Reset Feature

Suppose the team is preparing to build a password reset feature via an emailed link. Because this feature involves access permissions, it requires a risk-based review.

### 10.1. Reviewing Requirements

Initial requirement: "Users can reset their password via email securely."

Questions to clarify:

- How does the system identify an account by email address?
- Does the response reveal whether that email exists in the system?
- How is the reset token generated, signed, stored, and expired?
- How many times can the token be used, and is it invalidated after password change?
- Are there request rate limits and anti-enumeration measures?
- When the password is changed, how are existing login sessions handled?
- How are failed or delayed email deliveries handled?

### 10.2. Reviewing Acceptance Criteria

Criteria should describe at least:

- Reset requests do not disclose whether an account exists, per policy.
- Links contain unpredictable tokens, a defined lifetime, and single-use restriction.
- Expired, used, or invalid tokens are rejected.
- After a successful password change, old tokens are no longer valid.
- The system enforces request rate limits and logs required events.
- Behavior for existing sessions follows the agreed security policy.

Example criterion:

```gherkin
Given a user requested a password reset and received a valid link
When the user opens the link within its validity window and sets a password meeting policy
Then the new password is stored using the designed protection mechanism
And the reset token is marked as used
And that token cannot be used to change the password again
```

### 10.3. Reviewing Design

Reviewers must check where tokens are generated and verified, how usage state is stored, rate limiting, endpoint protection, email contents, token expiration, and session invalidation. Also check whether logs expose tokens or account information.

### 10.4. Risk-Based Prioritization

Because the feature directly affects access control, the review should include security and testing perspectives. Findings regarding predictable tokens, token reuse, missing rate limits, or information disclosure should take high priority. Suggestions about email layout can take lower priority if they do not affect comprehension or safety.

This example shows static review can catch omissions before writing code. Once the design is updated, the team still needs dynamic testing to verify tokens, endpoints, emails, and login sessions behave properly at runtime.

## 11. Automated Static Analysis and Tool Limitations

Some rules can be checked automatically, especially for source code, configurations, schemas, and structured documents.

Examples:

- Linters check formatting, naming conventions, and code structure.
- Static analyzers find potential defects, dangerous data paths, or unsafe API usage.
- Type checkers detect some data type mismatches before runtime.
- Dependency or configuration checkers detect vulnerable versions, exposed secrets, or improper settings.
- Schema or API contract checkers verify structure and compatibility.
- Documentation tools can detect broken links, missing required fields, or invalid formats.

Tools enable repeatable checks and catch certain errors at low cost. However, results depend on rules, configuration, and analyzer capabilities. Tools can produce false positives, miss defects, or fail to grasp business meaning. The absence of warnings does not mean a document or design is correct.

### 11.1. Managing False Positives and False Negatives

- **False positive**: the tool reports an issue, but upon review, the issue does not exist or does not apply in the specific context.
- **False negative**: an actual issue exists, but the tool fails to detect it.

Teams should evaluate warnings in context, document suppression rationales, and tune rules as needed. Do not disable rules wholesale just because warnings are annoying; nor should a clean report be treated as complete proof of quality.

### 11.2. Combining Automation and Manual Review

Automation suits rules that can be clearly expressed and checked repeatedly. Human review is necessary when evaluating meaning, context, trade-offs, user experience, business impact, or cross-functional risks.

For example, a tool can confirm an API schema is valid, but cannot decide on its own whether the behavior when payment is declined aligns with the business workflow. People who understand business and integration must review it together.

## 12. Measuring Review Effectiveness

To improve the process, teams can track:

- **Detection timing**: whether issues were caught at requirements, design, code, or post-deployment stages.
- **Finding count and types**: categorized by document, severity, and root cause.
- **Confirmed finding rate**: confirmed findings divided by total findings reviewed.
- **Resolution time**: from logging to fix and verification.
- **Recurring finding rate**: issues with the same root cause reappearing across rounds or projects.
- **Defects escaping review**: issues caught only in dynamic testing or production that could have been identified earlier from work products.
- **Review cost**: time spent preparing, reading, meeting, revising, and verifying.

Do not use defect count found as the sole KPI for reviewers. High counts may indicate poor document quality or complex scope; low counts may reflect good documents or insufficiently thorough reviews. Consider severity, detection timing, finding quality, and improvement trends.

## 13. Common Mistakes in Static Review

- **Reviewing too late**: requirements and designs are already widely implemented, making changes costly. Review critical decisions as soon as a sufficiently clear draft exists.
- **Reading without criteria**: everyone focuses on their own interests and misses other risks. Define objectives and checklists by document type.
- **Only editing wording**: text looks clearer yet still lacks behaviors, exceptions, or verification methods. Evaluate meaning and testability.
- **Accepting ambiguous criteria**: test writers have to guess outcomes. Ask the business owner to clarify before implementation.
- **Reviewing design separately from requirements**: design looks reasonable yet fails to meet needs or omits rules. Perform bidirectional tracing.
- **Ignoring risk**: every section is reviewed at the same depth. Prioritize data, security, money, permissions, and core journeys.
- **Letting reviews turn into personal debates**: time is wasted without clear findings. Focus on criteria, evidence, and impact.
- **Not tracking revisions**: issues are raised without an assignee or verification. Record IDs, statuses, and closure evidence.
- **Trusting automated tools blindly**: zero warnings is mistaken for zero defects. Combine automated analysis with contextual review.
- **Equating risk acceptance with fixing defects**: findings are treated as closed even though the issue still exists. Keep finding status and governance decisions separate.

## 14. Process for Applying Reviews in a Development Cycle

Teams can follow this sequence:

1. **Identify work products**: select requirements, acceptance criteria, or designs to review and identify their versions.
2. **Define objectives and risks**: state what needs to be proven, impact if wrong, and required review rigor.
3. **Select reviewers and checklists**: invite the right expertise, assign roles, and prepare tailored criteria.
4. **Independent reading**: log defects, questions, suggestions, and observations with location and evidence.
5. **Discussion and classification**: agree on issues, severity, assignees, and deadlines.
6. **Update work products**: revise requirements, criteria, or designs and notify impacted parties.
7. **Verify findings**: check revised content, close or escalate remaining issues.
8. **Update traceability**: adjust links across requirements, designs, test cases, and related risks.
9. **Connect with dynamic testing**: convert clarified criteria into appropriate tests and verify runtime behavior.
10. **Retrospective**: examine causes of late or recurring findings to improve checklists and processes.

## 15. Self-Check

Before concluding a review activity, ask yourself:

- Have the scope and document version been clearly defined?
- Are requirements unambiguous, complete, consistent, feasible, and verifiable?
- Do acceptance criteria have observable conditions, actions, and outcomes?
- Have critical error cases, boundaries, and risks been considered?
- Does the design meet requirements and control critical boundaries?
- Is review rigor commensurate with impact and defect likelihood?
- Do participants have the right expertise and responsibilities?
- Does every finding have a clear location, impact, assignee, and status?
- Have revisions been verified and traceability links updated?
- Have remaining issues been routed to the appropriate risk management process?

## Conclusion

Reviewing requirements, acceptance criteria, and designs is a critical part of static testing in a testing strategy. Requirements must be clear and verifiable; acceptance criteria must describe observable conditions and outcomes; designs must satisfy requirements and control risks at critical boundaries. When review rigor is prioritized by risk, participants bring appropriate expertise, and findings are tracked through verification, the team can prevent many issues before software is executed while building a stronger foundation for dynamic testing.
