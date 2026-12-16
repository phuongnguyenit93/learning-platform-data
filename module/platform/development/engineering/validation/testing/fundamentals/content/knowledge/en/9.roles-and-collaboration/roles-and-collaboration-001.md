# Testing Responsibilities of Developers, Testers, and Business Stakeholders

> **Chapter: Roles and Collaboration** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> Software quality is not created by a single individual or a testing team at the end of a project. Developers understand and verify the implementation; testers design independent testing activities and uncover risks; business stakeholders confirm rules and usage value; product owners decide priorities; operations, security, and other stakeholders contribute domain expertise. This lesson explains **who is responsible for what, when to collaborate, and how to hand over evidence** to avoid gaps or overlapping responsibilities.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why quality is a shared responsibility, yet each role still has **specific responsibilities and decision-making authority**.
2. Distinguish the testing responsibilities of **developers, testers/QA, product owners, business experts, user representatives, and operations**.
3. Select the right people to involve in clarifying requirements, designing tests, preparing data, analyzing defects, and accepting risks.
4. Collaborate from refinement to handover rather than waiting until the end of the project to pass software to testers.
5. Use examples, acceptance criteria, responsibility matrices, and defect workflows to clarify handover points.
6. Recognize anti-patterns such as "testers bear all quality", "developers self-confirm business logic", or "acceptance based solely on demos".

## 2. Quality Is a Shared Responsibility, Not Identical Responsibilities for Everyone

A product can fail even when each individual has completed their own part of the work:

- Developers write code that matches the assigned requirements, but those requirements omit common user scenarios.
- Testers execute all approved test cases, but there is no test for a critical unidentified risk.
- The product owner prioritizes an early release, but has not been given information about open defects and their impact.
- Operations staff receive the artifact without configurations, deployment instructions, or recovery procedures.

Therefore, **quality is the outcome of how roles collaborate**, not a single isolated checking step. However, "everyone shares responsibility" does not mean everyone can unilaterally decide everything. It is necessary to distinguish:

| Concept | Meaning |
| --- | --- |
| **Responsibility** | The work a role directly performs, prepares, or maintains |
| **Accountability** | The role with authority to make the final decision within the assigned scope and bear responsibility for that decision |
| **Consulted** | People with expertise or information who must be asked before a decision is made |
| **Informed** | People who need to know outcomes, changes, or decisions to coordinate their work |

For example, a tester may discover that a refund policy is unclear and raise risk scenarios. The **business owner** decides the refund rule; the **developer** analyzes implementation feasibility; the **tester** turns the agreed rule into tests. Testers should not decide policies on behalf of the business, nor should they stay silent when identifying gaps.

## 3. Core Roles in Testing Activities

Titles and organizational structures may vary across projects. One person may hold multiple roles, but **responsibilities must be defined by work and decision-making authority**, not just job titles.

### 3.1. Developer

Developers are responsible for the quality of the implementation they build and the components they change. A developer's testing work typically begins before a complete build exists:

- Read and provide feedback on requirements and designs; highlight unclear conditions, technical constraints, and risks in dependent components.
- Write **unit tests** for logic, rules, and critical branches; add tests for boundary data and previously occurring defects.
- Run static checks, code analysis, formatters/linters, and appropriate security checks.
- Verify integration at boundaries they own, handling errors when APIs, databases, or external services interact.
- Review code, inspect peers' tests, and assess regression impact before merging.
- Provide build details, configurations, migrations, feature flags, and technical limitations to testers.
- Investigate defects, identify root causes, fix code, and provide verification evidence after fixing.

Developers need to understand **which requirement an expected result comes from**. They should not write tests that merely mirror how they just coded the logic, because tests and code based on the same misunderstanding can fail together.

### 3.2. Tester / QA (Testing and Quality Assurance)

Testers focus on evaluating the product from the perspectives of requirements, risks, and usage, providing sufficiently clear evidence for the team to make decisions:

- Review requirements, acceptance criteria, and designs to find ambiguities, missing conditions, and contradictions.
- Analyze risks and build a test strategy aligned with scope, impact level, and resources.
- Design test cases, test data, test oracles, and environment conditions; link tests to requirements.
- Execute manual, exploratory, and appropriate automated testing; verify functional, integration, system, and relevant quality attributes.
- Record actual behavior, compare against justified expected results, and collect logs, screenshots, traces, and reproduction details.
- Triage and track defects; verify fixes and select regression tests based on impact.
- Report results, coverage limits, open defects, and unverified risks.
- Support validation/UAT by preparing scenarios and observing tasks, without substituting for the person authorized to approve business outcomes.

Testers are not the sole people "responsible for quality." This role is **independent in evaluating and raising risks**, yet must collaborate with developers, product owners, and users to obtain a sound test basis and appropriate evidence.

### 3.3. Product Owner (PO)

The PO or authorized product representative is responsible for **value, scope, and priority**:

- Define goals, target users, problems to solve, and feature priorities.
- Clarify business requirements and decide between options when multiple interpretations or conflicting rules exist.
- Approve acceptance criteria or ensure the authorized business stakeholder approves them.
- Weigh residual risks, cost of fixes, and benefits of releasing.
- Decide release scope and accept risks within delegated authority, while seeking specialist input when needed.
- Provide feedback when validation results show the solution does not meet needs.

The PO should not participate only in the final demo. When acceptance criteria are clarified alongside developers and testers from the start, the team reduces the chance of building the right solution to a misunderstood problem.

### 3.4. Subject Matter Expert (SME / Business Analyst)

Subject Matter Experts (SMEs) understand processes, terminology, regulations, and edge cases. A Business Analyst (BA), if present, supports analyzing and modeling requirements. Depending on the organization, PO, BA, and SME may be one person or multiple people:

- Explain business rules, units, thresholds, conditions, roles, and exceptions.
- Provide approved real-world data examples or representative synthetic data.
- Review workflows, state models, decision tables, and acceptance criteria.
- Confirm expected results for complex or disputed business scenarios.
- Participate in classifying the business impact of defects.
- Confirm when policy changes take effect and how they impact legacy data.

SMEs/BAs do not necessarily decide technical architecture or all release risks. It is essential to know the **scope of authority** of the person providing the answers.

### 3.5. User Representative / Acceptance Customer

User representatives help the team confirm that the solution is usable in a real-world context:

- Provide real-world scenarios, data, and workflows.
- Participate in prototype testing, usability testing, pilots, or UAT.
- Perform tasks according to scenarios and give feedback on confusing points, missing information, or redundant steps.
- Confirm whether outcomes meet business objectives within the scope of their role.

Users can evaluate **task completion capability**, but should not be asked to evaluate technical aspects such as transaction integrity, API security, or data recovery capability if they lack the expertise. UAT also requires clear scenarios, data, permissions, and criteria; a verbal "looks good" does not replace evidence.

### 3.6. Operations, SRE, and System Administration

Operations or Site Reliability Engineering (SRE) teams focus on deployability, monitoring, and service maintainability:

- Provision appropriate environments, configurations, access permissions, and test data.
- Define operational requirements: logging, monitoring, alerting, backup, restore, capacity, and rollback.
- Review infrastructure changes, migrations, secrets/configurations, and external dependencies.
- Verify readiness, observability, and handling procedures when services degrade.
- Support performance, load, recovery, and incident testing in permitted environments.
- Confirm that artifacts, configurations, and deployment procedures are operable.

A feature can pass in a test environment yet fail during deployment if permissions, configurations, or resources are missing. Operations must be involved early enough for these requirements to be factored into design and testing.

### 3.7. Security, Privacy, and Other Domain Specialists

When a product handles personal data, money, sensitive records, or critical systems, appropriate specialists must be involved:

- **Security:** threat modeling, authentication, authorization, secret management, vulnerability testing, and remediation of findings.
- **Privacy / Legal / Compliance:** data usage purposes, lawful basis for processing, retention, deletion, access rights, and regulatory requirements.
- **Performance / Accessibility Specialists:** measurement criteria, evaluation methods, and evidence aligned with applicable standards.
- **Vendors or Teams Owning Dependent Services:** integration contracts, API limits, sandbox environments, and error handling.

These specialists do not need to attend every meeting. They need to be brought in **when decisions or risks fall within their expertise**, especially before changes are finalized or released.

## 4. Responsibilities by Activity Across the Development Lifecycle

The following table describes a reference allocation. Organizations may adapt it, but must clearly define who executes, who decides, who is consulted, and who is informed.

| Activity | Developer | Tester / QA | PO / Business | User Representative | Operations / Specialists |
| --- | --- | --- | --- | --- | --- |
| Define goals and priorities | Consulted | Consulted on risks | **Decides** | Provides needs | Consulted if relevant |
| Clarify requirements and rules | Analyzes feasibility | Creates scenarios, spots gaps | **Approves business content** | Provides context | Consulted on constraints |
| Solution design | **Technical design** | Reviews testability | Approves scope/value | Reviews experience when appropriate | Reviews operations/security |
| Unit tests and code checks | **Primary executor** | Advises on risk/testability | Informed | — | Involved if needed |
| Integration/system testing | Supports, fixes defects | **Designs and coordinates** | Clarifies business outcomes | — | Provides environments/dependencies |
| Validation / UAT | Supports fixes | Prepares scenarios, evidence | Coordinates/approves within scope | **Executes tasks, gives feedback** | Involved if operational context |
| Defect triage | Analyzes root cause/estimates | **Describes, provides evidence, impact** | Prioritizes business impact | Provides usage impact | Assesses operational/specialist risk |
| Release decision | Provides technical status | Reports results and limitations | **Decides within authority** | May confirm UAT | Confirms readiness within scope |
| Post-release monitoring | Fixes defects | Monitors quality/regression tests | Evaluates value and feedback | Reports usage issues | **Operates and monitors** |

This table should not be treated as a rigid RACI contract. For example, in strictly regulated products, safety or compliance approval may belong to a dedicated role rather than the PO. **The decision-maker must match actual authority and organizational regulations.**

## 5. Early Collaboration: From Refinement to Test Basis

An effective workflow does not start with developers finishing code and then handing it over to testers. The team can conduct refinement together:

```mermaid
flowchart TD
    A["PO / Business: goals, requirements, examples"] --> B["Joint refinement"]
    C["Tester: questions, risks, testability"] --> B
    D["Developer: feasibility, data, dependencies"] --> B
    E["Ops / Security: constraints when needed"] --> B
    B --> F{"Requirements clear enough to start?"}
    F -->|"No"| G["Record questions, decision-maker, deadline"]
    G --> B
    F -->|"Sufficient within scope"| H["Acceptance criteria & test basis"]
    H --> I["Design, code, unit tests"]
    I --> J["Integration/system tests"]
    J --> K["Task-based UAT / validation"]
    K --> L["Triage, fixes, regression"]
    L --> M["Evidence & handover decision"]
```

### 5.1. Testers Participate in Refinement with Testing Questions

Example requirement:

> "Users can cancel an order before delivery."

A tester might ask:

- Does "before delivery" include the **packed** state, **handed over to carrier**, or only **unprocessed**?
- Who has permission to cancel: the buyer, support staff, or an administrator?
- If already paid, does the refund happen immediately or move to a pending state?
- If two cancel requests arrive simultaneously, does only one take effect or do both return success?
- After cancellation, how do inventory, notifications, fees, and order history change?

Developers may point out that the carrier gateway does not support recall once a parcel is handed over. SME/PO confirms the rule and exceptions. Operations specifies how sync status is monitored. Together, the team turns questions into verifiable criteria.

### 5.2. An Example of Acceptance Criteria Shared and Understood Consistently by the Team

After the business approves the illustrative rule:

```gherkin
Feature: Order cancellation

  Scenario: Buyer cancels a paid order not yet handed over for shipping
    Given the buyer is logged in and owns the order
    And the order is in PAID status
    And the order has not been handed over to the shipping carrier
    When the buyer submits a cancellation request
    Then the system records the cancellation request per policy
    And the order transitions to CANCELLED or REFUND_PENDING
    And payment status is updated according to approved refund rules
    And no new shipping request is created

  Scenario: Buyer cancels an order already handed over for shipping
    Given the buyer owns an order in HANDED_OVER status
    When the buyer submits a cancellation request
    Then the system rejects direct cancellation
    And displays instructions to contact support per procedure
```

This example still requires detailed specifications for refund states, notifications, and response codes. The value of refinement is that stakeholders identify **points requiring decisions before writing tests**, rather than trying to make a Gherkin snippet look complete by inventing policies.

## 6. Who Is Responsible for Tests at Each Level?

There is no rule stating "developers only write unit tests, testers only write end-to-end tests." The right split depends on architecture, skills, and process; however, typical responsibilities are as follows:

| Level / Activity | Developer | Tester / QA | Business / PO |
| --- | --- | --- | --- |
| **Static review / code analysis** | Writes, reviews, and fixes code; resolves warnings | Reviews testability, risks, requirements; analyzes artifacts | Clarifies rules and risk priorities |
| **Unit testing** | Proactively writes and maintains tests for owned logic | Suggests boundary values, exception conditions, test oracles | Provides business rules and examples |
| **Component / service testing** | Verifies component behavior and contracts | Designs independent cases, checks data and errors | Confirms expected behavior |
| **Integration testing** | Helps set up dependencies, mocks/stubs, integration error handling | Coordinates cross-boundary scenarios, checks postconditions | Clarifies cross-system rules |
| **System / end-to-end** | Assists with investigation and fixes | Designs flows, data, devices, observable outcomes | Provides usage workflows |
| **Acceptance / UAT** | Fixes defects and explains technical limits | Prepares scenarios, records evidence, provides support | Confirms business fit within authority; users perform tasks |
| **Performance / security / recovery** | Fixes component issues | Designs/coordinates tests or partners with specialists | Defines business risk tolerance |

An organization may have dedicated performance or security testing specialists. If not, the team must still **assign qualified personnel** and define the test scope; it must not assume that a unit test suite can replace specialized testing.

## 7. Collaborating on Test Data and Environment Preparation

Tests fail or pass unreliably if data, permissions, and environments are uncontrolled. Responsibilities are typically divided as follows:

- **Business/PO:** explains what data means, valid states, and business rules.
- **Developer:** provides scripts/factories/fixtures, migrations, seed APIs, and state-reset mechanisms in test environments.
- **Tester:** defines representative datasets, boundary values, invalid data, and postconditions to observe.
- **Operations:** provides environments, configurations, permissions, logs/monitoring, and dependency handling.
- **Security/Privacy:** defines what data may be used, anonymization methods, access controls, and evidence retention.

### 7.1. Example Test Dataset for Order Cancellation

| Data | Purpose | Roles Needed to Collaborate |
| --- | --- | --- |
| PAID order, not handed over | Verify valid cancellation path | Business confirms state; developer creates fixture; tester verifies |
| HANDED_OVER order | Verify rejection of direct cancellation | Business confirms policy; tester verifies messaging |
| Order belonging to another account | Verify ownership authorization | Security/business defines permissions; developer supports data; tester verifies |
| Order with pending refund | Verify intermediate state | Business/finance defines rules; developer simulates state; tester checks |
| Two concurrent cancel requests | Verify consistency | Developer and tester design concurrency setup; ops provides representative environment |

### 7.2. Sensitive Data and Protection Responsibilities

Real customer data must not be copied into test environments merely for convenience. The team must agree on:

- Using synthetic, anonymized, or policy-approved data.
- Granting only necessary permissions to people executing tests.
- Not logging tokens, passwords, payment details, or personal data in unprotected logs or screenshots.
- Having mechanisms to reset/delete test data and clear retention periods.
- Defining who is authorized to extract evidence and share defects.

Testers must spot and report data risks; developers build appropriate mechanisms; operations manages permissions/environments; privacy/security specialists confirm applicable requirements.

## 8. Collaborating on Defect Logging, Triage, and Resolution

A good defect is **an issue that can be understood, reproduced, evaluated, and resolved**, not a vague conclusion like "feature is broken."

### 8.1. Responsibilities When a Bug Is Found

1. **The discoverer (tester, developer, user, or operations)** records what was observed and under what conditions it occurred.
2. **Tester/QA** adds test ID, requirement ID, reproduction steps, justified expected/actual results, environment, build, and evidence.
3. **Developer** analyzes root cause, scope of affected code/data, proposes a fix, and provides an estimate.
4. **PO/Business** assesses business impact, priority, and accepts changes if policy needs adjustment.
5. **Security/Operations/Specialists** participate if the bug involves permissions, data, infrastructure, or risks within their domain.
6. **Tester** verifies the fix on the exact target build, runs impact-based regression tests, and updates status.
7. **Release decision-maker** reviews open defects, evidence, and residual risks before approving handover scope.

Not every defect requires a large meeting. The team should have classification rules, triage, and escalation paths based on impact level; severe incidents must be reported through the proper channels to the right authorized individuals.

### 8.2. Example of a Well-Documented Defect

**DEF-ORDER-042 — Order Already Handed Over to Shipping Can Still Be Cancelled Directly via API**

| Field | Content |
| --- | --- |
| Requirement | REQ-ORDER-CANCEL-03 |
| Test case | TC-CANCEL-07 |
| Environment/build | Staging, specific build, API version, and configuration |
| Preconditions | Buyer account owns the order; order is in HANDED_OVER status |
| Reproduction steps | Send cancellation request via contract endpoint |
| Expected | Reject direct cancellation; keep HANDED_OVER status; do not send cancel-delivery request |
| Actual | API returns success and transitions order to CANCELLED |
| Evidence | Sanitized request/response (secrets removed), state record, trace ID, and timestamp |
| Impact | Order status mismatches carrier state; may affect refunds and support |
| Assignee | Developer owning the API; business/operations assess downstream impact |

**Note:** these IDs and details are illustrative. A defect report in a real project must use the project's actual IDs, paths, builds, and data; never use hypothetical names to create real tickets.

### 8.3. Triage Is Not a Debate Contest Over Who Is Right

When a developer says "that's behavior by design" and a tester says "this is a bug," the team should return to:

- Which requirement and version are currently in effect?
- Does the scenario fall within the requirement's scope?
- Does the expected result have a documented source and approver?
- Is the actual result reproducible on the recorded build/environment?
- Is this a technical defect, a requirement gap, or a policy change?
- What is the impact level and what resolution is acceptable?

If a requirement is ambiguous, create a **clarification issue** instead of forcing a defect conclusion. If actual behavior contradicts a clear requirement, log a defect even if the developer thinks that behavior "makes sense." Disagreements should be resolved through **evidence and authorized decisions**, not job titles or personal opinions.

## 9. Release Decisions: Who Provides Evidence, Who Accepts Risk?

Testers provide test results and limitations; developers provide implementation status, fixes, and technical risks; PO/business weigh value and impact; operations confirms readiness; security/privacy enforce mandatory requirements within their expertise.

A release decision should examine:

| Evidence | Typical Provider | Decision Question |
| --- | --- | --- |
| Test pass/fail, coverage, untested scope | Tester/QA and developer | Which key requirements/risks have supporting evidence? |
| Defects and root causes, fixes, regression | Developer and tester | What is the impact of open bugs? Are fixes verified? |
| Business rules, UAT, user feedback | PO/SME/user representative | Does the product meet business goals and criteria? |
| Performance, availability, logs/monitoring, rollback | Operations/SRE | Can it be deployed, observed, and rolled back? |
| Access rights, data, security/compliance | Security/privacy/data owner | Are any mandatory risks or conditions unmet? |
| Scope and acceptable risk level | Organization-authorized decision-maker | Should we release within this scope, and under what conditions? |

**Testers do not unilaterally "authorize a release"** unless organizational processes explicitly grant that authority. Testers must report honestly without hiding failures or downgrading severity to meet schedules. Conversely, decision-makers should not ask testers to change a test result to pass while risks remain unresolved.

### 9.1. Example of a Conditional Decision

Suppose a release has:

- 120 in-scope tests executed: 117 pass, 3 fail.
- One failure in a rarely used reporting flow, two failures in the refund flow.
- Support staff UAT passed for core tasks.
- Load testing in a production-like configuration is incomplete.

One cannot look solely at **117/120 = 97.5%** to decide. It is necessary to know:

- Could the two refund failures cause financial loss or incorrect balances?
- Is there a workaround approved by business and operations?
- Is load testing mandatory before release, or can it be verified in a limited pilot?
- Do the three failures share a common root cause or overlapping impact?
- Who is authorized to accept the risk, and what are the monitoring/rollback conditions?

If the refund failures directly impact transactions, releasing may be unacceptable despite a high pass rate. This is a decision based on **impact and evidence**, not merely the count of green tests.

## 10. Reference RACI Matrix

RACI helps distinguish four types of participation:

- **R — Responsible:** the person who directly performs the work.
- **A — Accountable:** the person with final accountability/decision authority for the deliverable; each item should have one clear A.
- **C — Consulted:** people consulted in two-way communication.
- **I — Informed:** people kept informed.

The following table is a **reference template** for a product team with a PO, developers, testers, SME, and operations. Security/Privacy participates according to scope. Actual structures may differ:

| Deliverable / Activity | PO | SME / BA | Developer | Tester / QA | Ops / SRE | Security / Privacy |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Define goals and priorities | **A** | R/C | C | C | I | I/C |
| Approve business rules | **A** | R | C | C | I | C when relevant |
| Architecture design and implementation | C | C | **A/R** | C | C | C |
| Unit tests and code review | I | C | **A/R** | C | I | C |
| Test strategy and test plan | C | C | C | **A/R** | C | C |
| Test environment preparation | I | I | R | C | **A/R** | C |
| Business test data preparation | A/C | R | C | R | C | C |
| System / regression testing | I | C | R/C | **A/R** | C | C |
| UAT / business validation | **A** | R | C | R supporting | I/C | C when relevant |
| Defect triage and prioritization | **A** on product priority | C | R analysis | R provides evidence | C | C by risk |
| Operational readiness | I | I | R | C | **A/R** | C |
| Release decision | **A** per product authority | C | C | C/provides report | C or A for operational readiness | C or A for specialist approval |

RACI does not replace organizational governance. If a release has **multiple mandatory approval gates**, separate A's may exist for each decision (product, operations, security) across different deliverables. Do not collapse them into a single "A" when actual decision authority belongs to multiple bodies.

## 11. Coordinating Manual and Automated Testing

Automation is a tool to accelerate and repeat checks; it does not replace communication across roles.

### 11.1. Who Does What with Automation?

| Activity | Developer | Tester / QA | PO / Business |
| --- | --- | --- | --- |
| Select logic for unit tests | Identifies based on code and technical risk | Suggests boundary/exception cases | Provides rules |
| Design API/system tests | Provides endpoints, fixtures, contracts | Builds scenarios, oracles, data | Confirms business outcomes |
| Generate test data | Factories, seeds, migrations, cleanup | Defines representative sets and conditions | Confirms data validity/meaning |
| Maintain pipeline | Manages builds and code checks | Manages suites, results, and test failure triage | Tracks readiness via reports |
| Investigate flaky tests | Checks application/dependencies | Checks oracle, synchronization, data, environment | Helps confirm correct behavior |

An automated test can fail due to a defect, stale data, unavailable dependencies, or test instability itself. **Do not automatically assume every test failure is an application defect**, nor label an intermittent failure as "flaky" to ignore it without investigation.

### 11.2. Manual and Automated Testing Complement Each Other

- Use **automation** for calculations, API contracts, repetitive regression, stable permission scenarios, and postcondition checks.
- Use **manual/exploratory testing** to observe user experience, test new flows, uncover unmodeled interactions, and ask questions when unexpected behavior appears.
- Use **UAT/pilots** so user representatives can validate tasks in real work contexts; results must be recorded methodically.
- Use **reviews** to catch ambiguous requirements or design flaws before incurring execution costs.

The team should choose tools based on risk and maintenance cost. There is no need to automate a constantly changing scenario without a stable oracle; nor should hundreds of checks that can be reliably automated be repeated manually.

## 12. Communication and Handovers Between Roles

A good handover must contain **enough information for the next person to act**, not merely passing a file or saying "it's done."

### 12.1. Developer Handing Over a Build to Tester

Information to include:

- Build/commit/artifact and key changes.
- Implemented requirements/issues and relevant acceptance criteria.
- Migrations, feature flags, configurations, and dependencies.
- Instructions to initialize/reset data, test accounts, and permissions.
- Unit/integration tests executed, results, and known limitations.
- High-risk areas requiring tester focus.

### 12.2. Tester Handing Over Results to the Team

Information to include:

- Scope and version tested.
- Test cases/runs, environment, data, and outcomes.
- New defects, verified defects, and open defects.
- Coverage by requirement/risk and untested scenarios.
- Undecided requirement questions or blocked tests.
- Recommendations for further testing and impact if left unaddressed.

### 12.3. PO/Business Handing Over Decisions to the Technical Team

Information to include:

- Specific decision and applicable scenarios.
- Approver, effective date, and version.
- Exceptions and precedence when multiple rules apply together.
- Acceptance criteria and acceptable risk levels.
- Users or workflows affected by the change.

### 12.4. Operations Handing Over Readiness Status

Information to include:

- Deployment configurations and secrets/permissions following secure procedures.
- Health checks, logging, monitoring, and alerts.
- Backup/restore, rollback procedures, and on-call contacts.
- Load limits, dependencies, and known incidents.
- Support guidelines and indicators requiring incident escalation.

## 13. Collaboration Patterns That Erode Quality

| Anti-pattern | Consequence | How to Improve |
| --- | --- | --- |
| **"QA bears ultimate responsibility for quality"** | Developers and business engage less; defects are caught late | Define quality responsibilities at every step and decision role |
| **Testers only receive builds at the end of the project** | Insufficient time to clarify requirements, data, and risks | Involve testers early in refinement and reviews |
| **Developers only test according to the code they wrote** | Tests may repeat the same flawed implementation assumptions | Cross-check tests against independent requirements; peer review |
| **PO only watches a demo and says "looks good"** | Lacks measurable criteria or task evidence | Use acceptance criteria, UAT, and measurable goals |
| **BA/SME gives verbal answers without recording decisions** | Team members remember differently; tests lack traceability | Record decisions, versions, and approvers |
| **Failed tests are ignored to hit release dates** | Risks go unassessed | Triage, state impact, and require authorized risk acceptance |
| **Every bug is blamed on developers** | Overlooks missing requirements, data, environments, or oracles | Investigate root causes end-to-end |
| **Every test failure is treated as an application bug** | Wastes time fixing the wrong thing; flaky tests persist | Classify application, test, environment, and requirement defects |
| **UAT is a guided walkthrough demo** | Users only watch a happy path without performing real tasks | Assign tasks, let users operate, observe, and record outcomes |
| **No one takes ownership when multiple teams are involved** | Work falls through the cracks or decisions stall | Assign a clear owner/accountable person per deliverable |

## 14. End-to-End Collaboration Example: Changing Order Cancellation Rules

Suppose the product wants to allow buyers to cancel orders that are **paid but not yet handed over for shipping**. This change impacts business logic, payments, inventory, notifications, and shipping.

### 14.1. Refinement

- **PO** states the goal: reduce support calls when buyers order by mistake.
- **SME/Finance** clarifies refund timing, fees, and promotion handling.
- **Operations/Shipping Partner** defines which state counts as handed over and how to detect it.
- **Developer** analyzes APIs, transactions, shipping integration, and rollback capability.
- **Tester** raises scenarios: unpaid orders, paid orders, packing in progress, handed over, repeated cancellations, two concurrent requests, connection loss mid-flow.

The result is a set of acceptance criteria with clear decision sources and states.

### 14.2. Design and Implementation

- **Developer** designs state transitions, authorization checks, inventory updates, and transaction/exception handling; writes unit tests for the logic.
- **Tester** reviews testability, prepares a state matrix and test data, and defines postconditions to verify.
- **SME/PO** confirms expected results for refunds, fees, and notifications.
- **Operations** prepares the integration environment, logging, and carrier status monitoring.

### 14.3. Execution and Triage

The tester discovers that the API returns "cancellation successful," yet the shipping service retains the delivery request. The team collaborates:

1. Tester provides request/response, order state, trace ID, and reproduction steps.
2. Developer determines that the cancellation event was not synced to the shipping service when a callback arrived late.
3. Operations inspects queues, retries, and dependency logs.
4. SME confirms the business rule if the shipping transaction has passed the point of no return.
5. Developer fixes the mechanism and adds tests; tester runs the reproduction test and regressions on related states.

### 14.4. Handover Decision

The team provides:

- Test results on the release build.
- Closed and open defects with impact assessment.
- UAT evidence from support staff.
- Shipping integration status and observability/recovery capability.
- Limitations and handling procedures when cancellation cannot complete automatically.

**The PO or authorized delegate** decides product scope; **operations** confirms operational readiness; relevant specialists confirm domain risks. "Tester marked pass" must not substitute for all these approvals.

## 15. Practicing Collaboration in a Small Team

Even a team with only one PO, two developers, and one tester can apply clear responsibility practices:

1. Designate one accountable person for each product decision and each technical deliverable.
2. Invite both testers and developers to review requirements before starting; log unresolved questions.
3. Developers write unit tests alongside changes; testers design independent tests from acceptance criteria and risks.
4. Prepare data/environments with clear owners, reset instructions, and access permissions.
5. Use shared requirement/test/defect identifiers for traceability.
6. Triage defects by impact and evidence, not by who found them or who wrote the code.
7. Before release, summarize test runs, limitations, defects, UAT, and readiness; only authorized persons decide risk acceptance.

There is no need to add cumbersome meetings. Reviews can happen via pull requests, tickets, test reports, or brief discussions; what matters is that **decisions and evidence are stored where the whole team can access them**.

## 16. Practice Exercises and Reference Answers

### Exercise 1 — Who Needs to Decide?

Requirement: "Support staff can look up a customer's orders by phone number."

**Question:** Which roles need to participate, and who decides the different aspects?

**Suggested Answer:**

- PO/business owner decides the goal and search scope.
- Data owner/security/privacy confirms verification conditions, authorization, and visible data fields.
- Developer analyzes the API, data normalization, and access rate/scope limits.
- Tester raises scenarios: one phone number with multiple orders, shared numbers, unauthorized users, direct API requests, and logging.
- User representative confirms whether the workflow helps locate the right order during a call.

No single role should unilaterally decide every aspect.

### Exercise 2 — Dividing Testing Responsibilities

A shipping fee calculation function has a threshold of 500,000 VND after discounts.

**Question:** What do the developer, tester, and SME contribute?

**Suggested Answer:** The SME confirms the formula, currency/units, calculation timing, and whether the boundary is inclusive; the developer implements it and writes unit tests for below/at/above the threshold, discounts, and invalid data; the tester reviews requirements, designs independent tests, and verifies the API/persisted order and regression. The PO prioritizes scope if multiple rules need decisions.

### Exercise 3 — Defect Classification and Root Cause Sources

A tester logs that the API returns success, yet the order is not saved. The developer says "the database is occasionally slow." The PO asks whether it can be ignored.

**Question:** What should the team do before deciding?

**Suggested Answer:** The tester provides the build, data, timestamp, trace, and postconditions; the developer investigates transactions, timeouts, and write errors; operations checks DB/connections/monitoring; business assesses the impact. The team identifies the failure, root cause, and reproducibility before evaluating severity and resolution options. Do not ignore it merely because frequency is low.

### Exercise 4 — Who Accepts the Risk?

A critical security test has not run because the environment is not ready. The tester reports blocked, the developer says the code was reviewed, and the PO wants to release.

**Question:** Who needs to provide information, and who can accept the risk?

**Suggested Answer:** The tester states the untested scope and risks; the developer provides relevant review/unit/integration evidence; operations prepares the environment and assesses conditions; security evaluates mandatory status and impact. The organization-authorized release decision-maker decides, but cannot turn an unexecuted test into a pass. If the risk violates mandatory organizational or legal criteria, the corresponding approval gate must be followed.

### Exercise 5 — RACI for UAT

A team wants user representatives to conduct UAT for a reporting feature.

**Task:** Identify who prepares scenarios, who executes them, who approves business criteria, and who supports defect fixes.

**Suggested Answer:** Tester/QA collaborates with the BA to prepare scenarios, data, and guides; user representatives perform the tasks; PO/business owner approves criteria and results within their authority; developers assist with defect investigation/fixes; operations supports environments if needed. The team must clearly assign one A for the UAT deliverable according to its actual structure.

### Exercise 6 — Spotting Anti-Patterns

A project has a rule: "Testers are responsible for all quality. Developers just need to finish code. The PO will watch a demo before release."

**Question:** Name at least three risks and how to improve them.

**Suggested Answer:** Developers may skip unit tests and review accountability; testers join too late; the PO does not provide criteria/expected results; UAT is reduced to a demo; operations/security are left out. Improve through joint refinement, developer unit tests, QA test strategies, approved acceptance criteria, and risk-based readiness reviews.

## 17. Pre-Handover Collaboration Checklist

- [ ] Every key requirement has a clear **owner, source, and acceptance criteria**.
- [ ] Developers and testers reviewed requirements/testability before completing code.
- [ ] Developers ran unit tests and code checks matching their changes.
- [ ] Testers have test cases, data, oracles, environments, and requirement links.
- [ ] SME/PO confirmed critical business rules and exceptions.
- [ ] Test data and access permissions are safely prepared and resettable.
- [ ] Defects include reproduction steps, expected/actual, build, and evidence.
- [ ] Fixes are verified with impact-based regression tests.
- [ ] UAT/validation is performed when fitness for user work needs confirmation.
- [ ] Operations/security/privacy participated in readiness gates within their scope.
- [ ] Reports clearly state tests run, tests not run, open defects, and risks.
- [ ] An authorized decision-maker issued the release/risk-acceptance decision per process.

---

## Key Takeaways

**Developers** are responsible for implementation quality, unit tests, reviews, and bug fixes. **Testers/QA** design and execute tests based on requirements, risks, and independent evidence; uncover gaps, report defects, and verify fixes. **PO/SMEs** define goals, rules, acceptance criteria, and priorities; **user representatives** validate tasks in realistic contexts; **operations, security, and other specialists** ensure requirements in their domains are addressed. Quality is a shared responsibility, yet every decision needs **the right authority, sound evidence, and clear handover points**. Early collaboration reduces misunderstandings, uncovers risks before release, and supports reliable handover decisions.
