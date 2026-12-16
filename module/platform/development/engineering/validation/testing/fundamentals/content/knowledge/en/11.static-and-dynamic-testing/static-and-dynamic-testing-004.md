# Informal Review, Walkthrough, Technical Review, and Inspection

> **Static and Dynamic Testing** — A lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. Review is a group of static testing techniques that evaluates work products without executing the software. This lesson distinguishes four common types — informal review, walkthrough, technical review, and inspection — while presenting their objectives, roles, processes, outputs, and how to select formality commensurate with risk.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why reviews are considered a form of static testing and distinguish reviews from dynamic testing.
2. Describe the characteristics, objectives, and formality levels of **informal reviews, walkthroughs, technical reviews, and inspections**.
3. Distinguish the roles of author, moderator/facilitator, reviewer, scribe/recorder, and decision-making manager.
4. Prepare work products, bases, checklists, and conditions for an effective review session.
5. Execute steps from planning, individual preparation, reviewing, and finding logging to fixing and follow-up.
6. Write clear, evidenced comments and defect logs focused on the product rather than blaming individuals.
7. Select a review type based on objective, risk, size, complexity, and control requirements.
8. Recognize the limitations of reviews and know when to combine them with static analysis or dynamic testing.

## 1. Opening Scenario: Finding a Bug Before the Program Runs

A team is developing a shipping fee calculation feature. In the requirements document, a rule states:

> Orders of 1,000,000 VND or more receive free shipping.

A reviewer reads the document and asks: "Is the total amount evaluated before or after discounts? Does exactly 1,000,000 VND get free shipping? Are there any excluded regions?"

After discussion, the team realizes two documents describe it differently: one says "greater than 1,000,000 VND," while another says "1,000,000 VND or more." The contradiction was caught simply by reading documentation, without needing to run the program.

This is an example of a **review**. The team examines work products, detects issues, and clarifies the basis before problems propagate into design, source code, APIs, and test cases.

Imagine instead if a review were just a meeting where the author skimmed the document, everyone nodded, and nothing was recorded. Activities sharing the name "review" can vary drastically in quality. Thus, it is essential to understand review types, roles, and organization to choose the right approach.

## 2. What Is a Review in Static Testing?

**Review** is an activity in which one or more people examine a work product to assess quality, detect issues, confirm fitness, or propose improvements. The product under examination can be requirements, designs, source code, test cases, plans, configurations, or operational documentation.

Review is a **static testing** technique because participants evaluate the work product without needing to execute the software under examination.

### 2.1. Work Products That Can Be Reviewed

| Work Product | Examples of What to Examine |
| --- | --- |
| Business requirements / user stories | Correctness, clarity, completeness, consistency, and verifiability |
| Acceptance criteria | Whether criteria are observable and cover key exceptions |
| Architectural design | Component boundaries, data flows, dependencies, resilience |
| UI design | User journeys, labels, states, accessibility |
| Data model | Types, constraints, relationships, integrity, and conversion rules |
| API contract | Schemas, authentication, response codes, versioning, timeouts, and retries |
| Source code | Logic, structure, conventions, latent defects, and maintainability |
| Test plan / test cases | Scope, basis, data, expected results, and traceability |
| Configurations / deployment scripts | Default values, permissions, secrets, environmental conditions |
| Operational documentation | Deployment guides, monitoring, recovery, and incident handling |

Not every review shares the same goal. A requirements review may focus on clarity and verifiability; a code review may emphasize logic, safety, and maintainability; a test case review checks completeness and correctness of checks.

### 2.2. Reviews Differ from Dynamic Testing

| Aspect | Review / Static Testing | Dynamic Testing |
| --- | --- | --- |
| Subject | Work products such as documents, models, code, configurations | Executed component or system |
| How performed | Reading, analyzing, discussing, using checklists or static analysis tools | Supplying inputs, running software, and observing outputs |
| Timing | Can start before runnable code exists | Requires an appropriate executable object |
| Typical detections | Contradictory requirements, missing conditions, logic errors in code, missing test cases | Runtime failures, integration bugs, wrong outputs, timeouts |
| Evidence | Comments, finding locations, decisions, review reports | Actual results, logs, traces, screenshots, videos, and test statuses |
| Limitations | Does not confirm all runtime behaviors or environmental conditions | Cannot test every possible path and input combination |

Both approaches complement each other. Requirements review can catch omitted boundary conditions; dynamic testing then confirms the implementation handles agreed conditions properly.

### 2.3. Reviews and Automated Static Analysis

Reviews typically involve human participation, whereas **static analysis** can use tools to inspect code or work products against rules. Examples:

- Linters check conventions and code structure.
- Static analyzers find potential data-flow bugs.
- Dependency checkers detect versions with security advisories.
- Schema checkers detect invalid API contracts.

Tools expand detection capacity but do not fully understand business goals in all cases. Subject-matter experts still need to evaluate outputs, identify false positives, and inspect issues tools miss.

## 3. Why Perform Reviews?

### 3.1. Detect Issues Early

Reviews can catch mistakes while work products are still easy to fix. A contradictory requirement statement can be clarified before multiple components implement conflicting interpretations.

For example, an API spec defines an amount field as an integer, while the frontend design sends a string with thousand separators. Reviewing contracts before integration clarifies format before conversion errors occur.

### 3.2. Improve Work Product Quality

Reviews do not just find defects. They can also improve:

- Readability and comprehensibility.
- Consistency across documents.
- Maintainability and extensibility.
- Testability.
- Compliance with standards or conventions.
- Usability and operability.

### 3.3. Share Knowledge

When multiple people inspect a product together, they share domain knowledge, architecture, workflows, and troubleshooting experience. Code reviews help team members understand modules beyond what they directly write; test case reviews share test design techniques.

### 3.4. Build Alignment

Reviews align roles on requirements, design, risks, and acceptance criteria. This is especially crucial when multiple teams build interfacing components.

### 3.5. Increase Defect Detection Without Running the System

Certain issues can be spotted directly in documents or code:

- Requirements lacking clear expected results.
- Conditions missing boundary cases.
- Code containing unreachable branches.
- Test cases checking the wrong rule.
- Operational docs missing rollback steps.
- Configurations containing insecure default values.

Reviews do not guarantee finding all issues, yet create additional opportunities to detect them before execution.

## 4. Four Common Review Types

The following types differ in objectives, organization, roles, and formality. Names may be tailored within organizations; what matters is understanding the characteristics and quality controls of the activity.

### 4.1. Informal Review

An **informal review** is a low-ceremony review, typically conducted quickly between the author and one or a few colleagues. It can take place via direct discussion, pull requests, document comments, or a brief check-in.

**Common objectives:**

- Find obvious issues before continuing work.
- Solicit perspectives or feedback from colleagues.
- Share knowledge.
- Quickly check a minor change.
- Clarify assumptions or phrasing.

**How it works:**

1. The author shares the product and questions needing feedback.
2. Reviewers read or view the changes.
3. Reviewers record comments and suggestions.
4. The author responds, fixes, or explains decisions.
5. The team confirms follow-up items.

A dedicated moderator, formal meeting, or detailed minutes are not strictly required. However, if a finding relates to high risk, sufficient details must be recorded and tracked to resolution.

**Example:** A developer asks a teammate to check a pull request modifying the shipping fee function. The reviewer spots a condition using greater-than instead of greater-than-or-equal. Both discuss and fix it before merging.

**Strengths:**

- Fast, flexible, and low cost.
- Suits continuous feedback.
- Encourages knowledge sharing.
- Integrates naturally into daily work.

**Limitations:**

- Quality depends on the reviewer's skill and attention.
- Can miss issues without clear objectives or checklists.
- Findings may go unrecorded.
- Hard to prove what was reviewed without an audit trail.

**When suitable:** small changes, frequent reviews, low-risk products, or initial checks. For critical products, informal reviews can supplement but do not necessarily replace required formal reviews.

### 4.2. Walkthrough (Author-Led Review)

A **walkthrough** is a review type in which **the author leads participants through the work product**, explaining content, intent, decisions, and key areas to examine. Participants ask questions, provide feedback, and may uncover issues.

**Common objectives:**

- Share knowledge and understand the product.
- Gather feedback from multiple perspectives.
- Evaluate logic or completeness.
- Clarify requirements, designs, or test cases.
- Find issues in usage scenarios.

**Organizational characteristics:**

- The author typically prepares and presents the material.
- A moderator/facilitator may assist with coordination.
- Participants can be developers, testers, product, UX, or domain experts.
- Formality is flexible; scenarios, examples, or illustrative data can be used.
- Findings and questions should be recorded if tracking is needed.

**Example:** A business analyst walks the team through the "cancel order" use case. At the payment-succeeded step, a tester asks: "What if the customer cancels after the gateway captured funds but before the system receives the callback?" The question exposes an undocumented intermediate state.

**Strengths:**

- The author conveys context and design rationale directly.
- Participants can immediately ask questions when something is unclear.
- Great for knowledge sharing and spotting business omissions.
- Useful for onboarding new members.

**Limitations:**

- Participants may be anchored by how the author presents.
- If they only listen, reviewers have less time for independent analysis.
- Meetings can ramble without objectives and timeboxing.
- Findings can be missed without systematic recording.

**When suitable:** complex requirements, use cases, designs, documentation needing knowledge sharing, or when the team wants to discuss concrete flows and examples.

### 4.3. Technical Review

A **technical review** involves participants with relevant technical expertise evaluating a work product for technical correctness and fitness against standards, designs, requirements, and defined objectives.

Common objectives:

- Evaluate technical correctness and quality.
- Confirm the solution satisfies requirements and conventions.
- Uncover architectural, performance, security, integration, or maintainability risks.
- Compare options and clarify trade-offs.
- Produce technical recommendations or conclusions.

**Organizational characteristics:**

- Reviewers understand the relevant domain/technology.
- A moderator may facilitate while the author explains.
- Uses a basis, criteria, or checklists.
- May include individual preparation prior to the session.
- Findings, decisions, and actions are typically logged more clearly than in informal reviews.
- Does not necessarily require every element of a formal inspection.

**Example:** An architect, developer, integration tester, and security specialist review the design for handling payment callbacks. They assess callback verification, idempotency, timeouts, retries, state persistence, and reconciliation capability.

**Strengths:**

- Deep specialist scrutiny.
- Capable of evaluating complex technical trade-offs.
- Establishes a sound basis for architectural decisions.
- Spots risks across multiple components.

**Limitations:**

- Requires qualified specialists and preparation time.
- Can focus too narrowly on technicalities and lose sight of user needs.
- Disagreements on technical choices require a decision mechanism.
- Without clear criteria, reviews easily devolve into preference debates.

**When suitable:** architecture, APIs, data models, security, performance, integration, migrations, or changes with wide impact.

### 4.4. Inspection (Formal Review)

**Inspection** is a highly formal review type with well-defined processes and roles, aimed at detecting defects and evaluating work products against criteria. Inspections typically involve planning, individual preparation, a review meeting, finding logging, and resolution tracking.

**Common objectives:**

- Systematically detect defects.
- Evaluate products against an agreed basis and criteria.
- Create traceable review records.
- Measure work product quality and improve processes.
- Meet control or audit-evidence needs where applicable.

**Characteristics:**

- A designated moderator manages the process.
- Participants have explicit roles.
- Product, scope, and criteria are defined upfront.
- Reviewers prepare individually before the meeting.
- Findings are logged, classified, and tracked.
- The author fixes defects; fix verification can follow a defined procedure.
- Formal metrics and outcomes may be recorded.

An inspection is not an adversarial meeting to prove the author right or wrong. The objective is finding problems in the work product and improving quality.

**Example:** Before releasing a payroll calculation system, the team holds an inspection on the payroll calculation rules specification and test cases. Reviewers check formulas, boundary conditions, rounding, roles, data, and traceability. Findings are logged with location, description, and severity for the author to address.

**Strengths:**

- Clear, traceable process.
- Individual preparation promotes deep analysis.
- Findings are recorded consistently.
- Fits high-risk products or heavily controlled contexts.

**Limitations:**

- Time-consuming to prepare, facilitate, and follow up.
- Requires skilled participants who understand criteria.
- Becomes overly heavy if applied to every minor change.
- Unsuitable when the product is unstable or scope is too large for one review.

**When suitable:** critical requirements, regulated products, high-risk changes, foundational documents, or whenever formal review evidence is needed.

### 4.5. Comparing the Four Types

| Criterion | Informal Review | Walkthrough | Technical Review | Inspection |
| --- | --- | --- | --- | --- |
| Formality | Low | Low to medium | Medium | High |
| Facilitator | May not be needed | Usually the author | Moderator or specialist | Designated moderator |
| Individual preparation | Optional, not mandatory | Author prepares presentation; others vary by setup | Usually present | Yes, per process |
| Primary goal | Fast feedback | Understanding and knowledge sharing | Specialist evaluation | Systematic defect detection |
| Criteria/checklists | Optional | Optional | Usually used | Usually predefined |
| Finding logging | As needed | Recommended if tracking is needed | Usually logged | Systematic |
| Explicit roles | Flexible | More flexible | Clearer | Very explicit |
| Suitable for | Small changes, daily feedback | Requirements, use cases, knowledge sharing | Architecture, deep technical topics | High-risk products, audit trails needed |

This table is a guiding overview. Organizations may define details differently. A walkthrough can be organized quite formally; a technical review can use a lighter workflow. Describe the actual activities performed rather than relying solely on the meeting label.

## 5. Roles in a Review Activity

Specific roles depend on review type and team size. One person may carry multiple roles in less formal reviews; in inspections, separation is typically sharper.

### 5.1. Author

The author is the creator of the work product under review.

Typical responsibilities:

- Select the product version to review.
- Provide objectives, context, and basis.
- Identify changed parts or key questions needing attention.
- Prepare readable, sufficiently detailed materials.
- Answer questions about intent and design.
- Examine and address findings.
- Update statuses and report fix results.

Authors should not take findings as personal criticism. Reviewers evaluate a work product at a point in time against a defined basis.

### 5.2. Moderator / Facilitator

The moderator coordinates the review activity, especially when multiple participants or formal processes are involved.

Responsibilities may include:

- Defining objectives, scope, and schedule.
- Selecting appropriate participants.
- Distributing materials and preparation instructions.
- Facilitating the meeting and keeping discussions focused.
- Preventing personal blame.
- Ensuring findings are recorded.
- Tracking next steps and completion status.

In informal reviews, this role may not be explicitly assigned. In inspections, the moderator usually has clear authority and the author should not run the entire review themselves.

### 5.3. Reviewer

A reviewer examines the work product to find issues or evaluate it against objectives.

Reviewers should:

- Have knowledge suited to the content.
- Read materials beforehand when required.
- Use the basis and checklists rather than personal preference.
- Look for issues in content, logic, consistency, and risk.
- Log specific locations and evidence.
- Ask questions when information is insufficient.
- Distinguish defects from improvement suggestions or open questions.

Reviewers do not need to force defects at all costs. A quality review may confirm a product meets criteria within scope while clearly stating limitations.

### 5.4. Scribe / Recorder

The recorder logs findings, questions, decisions, and action items.

Details may include:

- Finding ID or location.
- Concise description.
- Finding type and basis.
- Assignee.
- Decision and due date.
- Tracking status.

The recorder should not paraphrase comments in ways that alter meaning. If unclear, ask to confirm.

### 5.5. Manager / Work Product Owner

A manager or accountable owner may:

- Decide whether the product is ready to advance.
- Prioritize finding resolution.
- Allocate resources and time.
- Accept or escalate residual risks within authority.
- Ensure post-review actions are completed.

Reviewers can recommend; decision-making authority depends on organizational governance.

## 6. General Review Process

A review process can consist of the following activities. Detail varies by type, but the core questions remain valuable.

~~~mermaid
flowchart TD
    A["Planning<br/>Objectives, scope, participants"] --> B["Initiation<br/>Materials, basis, instructions"]
    B --> C["Individual preparation<br/>Read, check, log findings"]
    C --> D["Review / discussion<br/>Clarify and classify"]
    D --> E["Rework<br/>Author resolves findings"]
    E --> F["Follow-up and closure<br/>Verify, store results"]
    D -. "Further clarification needed" .-> B
~~~

### 6.1. Planning

Define:

- Product and version to review.
- Objective and review type.
- Scope, exclusions, and basis.
- Participants and roles.
- Criteria/checklists.
- Schedule, format, and tools.
- Expected outputs and finding-tracking approach.

Do not review a long document without knowing whether the goal is checking business correctness, testability, or format compliance. Clear goals keep reviewers focused.

### 6.2. Initiation and Material Preparation

The author or moderator provides:

- Exact version and location of the product.
- Objectives, scope, and context.
- Basis such as requirements, designs, or standards.
- Checklists and logging guidelines.
- Changes compared to the previous version.
- Deadlines and feedback channels.

Materials must be stable enough to review. If changing continuously, pinpoint a snapshot or commit so reviewers do not examine different versions.

### 6.3. Individual Preparation

Reviewers read the product independently, compare against the basis, and log findings.

Useful practices:

- Read through once to grasp structure.
- Inspect changed or high-risk parts closely.
- Apply suitable checklists.
- Walk through examples or business flows yourself.
- Check consistency across sections.
- Log location, condition, and rationale.

Individual preparation is especially critical in technical reviews and inspections. If reviewers see the material for the first time in the meeting, time is spent reading rather than analyzing.

### 6.4. Review and Discussion

Depending on the type, the team can:

- Exchange informally via comments.
- Have the author present a walkthrough.
- Hold specialist discussions in a technical review.
- Conduct an inspection following agreed roles and rules.

Every finding should be clearly described. When disagreements arise, return to the basis, location, and concrete conditions. Do not let the meeting become a personal debate.

### 6.5. Classifying and Logging Findings

Findings can be classified into:

- **Defect:** incorrect content or failure to meet the basis.
- **Question / clarification needed:** insufficient information to evaluate.
- **Improvement suggestion:** can improve readability, maintainability, or usability without necessarily being a defect.
- **Risk:** potential to cause issues needing further evaluation.
- **Strength / confirmed decision:** useful confirmation to avoid reworking settled points.

Not every comment is a defect. Clear classification tells the author what must be fixed, what needs a decision, and what is merely a suggestion.

### 6.6. Rework and Follow-Up

The author reviews findings, fixes the product, or explains decisions. The person responsible for follow-up verifies:

- Whether findings have been resolved.
- Whether changes impact other parts.
- Whether fixes need re-reviewing.
- Whether dynamic or regression testing is needed.
- Whether any risks are accepted or routed to other actions.

A finding should not be closed merely because a reply comment exists. An explicit decision and appropriate evidence are needed.

### 6.7. Closing the Review

Close when review objectives and conditions are satisfied per policy. Records may include:

- Product and version reviewed.
- Participants and roles.
- Basis, checklists, and scope.
- List of findings and decisions.
- Actions, assignees, and statuses.
- Conclusions or limitations.
- Lessons for future reviews.

For lightweight reviews, an approved pull request with addressed comments can be sufficient audit trail. For formal inspections, records are typically more comprehensive.

## 7. Checklists for Quality Reviews

Checklists should be tailored to the work product and risk. Do not use one generic list for every document type.

### 7.1. Reviewing Requirements

- Do requirements reflect confirmed user needs and rules?
- Is there ambiguous or multi-interpretable wording?
- Are preconditions, postconditions, exceptions, and states included?
- Are relevant roles and permissions defined?
- Any conflicts with other requirements?
- Are observable acceptance criteria present?
- Can they trace back to goals or authoritative sources?
- Are non-functional requirements and major risks covered?

### 7.2. Reviewing Designs

- Are components and responsibilities clear?
- Are data flows consistent?
- Are states and state transitions defined?
- Are timeouts, retries, errors, and recovery addressed?
- Are there single points of failure or uncontrolled dependencies?
- Are access permissions and trust boundaries appropriate?
- Is logging, tracing, and diagnostic capability supported?
- Is the design testable at appropriate levels?

### 7.3. Reviewing Source Code

- Does logic match requirements and design?
- Are boundary conditions, nulls, errors, and exceptions unhandled?
- Are there risks of race conditions or duplicate processing?
- Are input validation and permission checks on the authoritative side?
- Are secrets or sensitive data exposed in logs?
- Is error handling explicit without swallowing exceptions?
- Are appropriate tests included for changes?
- Is the code readable, maintainable, and compliant with conventions?

### 7.4. Reviewing Test Cases

- Are test cases linked to requirements/conditions?
- Are preconditions and data clear?
- Are execution steps repeatable?
- Are expected results justified and concrete?
- Are boundary cases, exceptions, and states covered?
- Is there risk of duplicate or missing tests?
- Is required evidence to collect specified?
- Can they be automated or reused?

### 7.5. Reviewing Operational Documentation

- Are deployment and rollback conditions clear?
- Are post-deployment verification steps included?
- Are logs, metrics, alerts, and health checks stated?
- Are error handling and escalation guides provided?
- Are owners and contact channels specified?
- Are backup, restore, or data protection requirements covered?

Checklists should evolve from real bugs and project lessons. If a checklist grows too long, reviewers may check boxes mechanically without genuine analysis.

## 8. How to Log Findings

A good finding helps the author identify the issue and the next action.

### 8.1. Finding Structure

Record:

| Field | Meaning |
| --- | --- |
| ID | Finding identifier |
| Product / version | Document, code, or design examined |
| Location | Specific page, line, section, function, or block |
| Type | Defect, question, suggestion, risk |
| Description | What is observed |
| Basis | Requirement, standard, rule, or rationale |
| Impact | Consequence if left unaddressed |
| Recommendation | Proposed direction if any |
| Assignee | Who needs to examine or fix |
| Status | Open, needs clarification, fixed, verified, accepted |

### 8.2. Example of a Well-Written Finding

> **ID:** REV-PAY-04  
> **Location:** Payment specification, "Timeout handling" section.  
> **Type:** Missing rule / needs clarification.  
> **Observation:** The document describes timeouts as failed payments, yet does not specify handling when the gateway captured funds and the success response was lost.  
> **Basis:** Transaction consistency requirement and reconciliation rules.  
> **Impact:** Orders may stay unpaid while customers were charged, or retries may create duplicate transactions.  
> **Question:** Does the system have an "Indeterminate/Reconciling" state? What is the transaction re-query mechanism?  
> **Action:** Product owner and architect align on rules; update specification and related test cases.

This finding clearly pinpoints location, gap, risk, and questions without blaming an individual.

### 8.3. Examples of Weak Comments and Better Alternatives

| Weak Comment | Problem | Better Phrasing |
| --- | --- | --- |
| "This part is wrong." | Does not state where or against what basis | "The condition in section 3 uses 'greater than,' whereas REQ-PAY-01 specifies 'greater than or equal'; boundary needs alignment." |
| "Bad code." | Subjective, no criteria | "This function handles both authorization and total calculation; suggest separating responsibilities for testability and maintainability." |
| "Must be faster." | No threshold or conditions | "PERF-02 sets a target p95 response under 2 seconds at defined load; the design lacks measurement methods and monitored components." |
| "Testers don't understand the business." | Personal attack | "Expected result currently lacks basis for timeout state; business owner confirmation needed before concluding." |

### 8.4. Distinguishing Defects from Improvement Suggestions

Not everything a reviewer dislikes is a defect.

- If content violates a defined requirement or standard, it may be a defect.
- If requirements are unclear, it is a question or gap needing clarification.
- If phrasing could be improved while still meeting criteria, it may be a suggestion.
- If there is potential harm without sufficient evidence yet, it may be a risk needing investigation.

Classification prevents turning personal taste into mandatory gates.

## 9. When to Choose Which Review Type?

There is no single best review type for every situation. Start from objectives and risks.

| Situation | Potentially Suitable Type | Reason |
| --- | --- | --- |
| Small change in a pull request | Informal review | Fast feedback integrated into workflow |
| New requirements with multiple business flows | Walkthrough | Author walks through examples; team clarifies together |
| API design or architecture with many dependencies | Technical review | Requires specialists to assess trade-offs and risks |
| Payroll specification or highly controlled product | Inspection | Needs formal process, roles, records, and tracking |
| Test cases for critical payment flow | Technical review or inspection depending on risk | Needs evaluation of basis, boundaries, and completeness |
| Simple internal operational guide | Informal review or walkthrough | Can prioritize clarity and quick feedback |

### 9.1. Factors to Consider

- **Risk level:** what consequences could a failure cause?
- **Complexity:** does the product have many rules, states, or dependencies?
- **Formality needs:** are evidence, sign-off, or audit trails required?
- **Expertise:** what reviewer knowledge is needed?
- **Time:** is rapid feedback needed or is thorough preparation feasible?
- **Product size:** a small change or a large specification?
- **Objective:** defect detection, knowledge sharing, technical evaluation, or compliance confirmation?

### 9.2. Risk-Based Selection Examples

**Changing a button color:** an informal review may suffice if it does not affect accessibility or behavior.

**A billing API:** a technical review may be necessary to examine data types, rounding, boundaries, security, and consistency.

**Payroll rules:** a formal inspection may fit because errors have direct impact and decision traceability is required.

Formality must match value and risk. Overly heavy reviews for small edits slow the team down; overly light reviews for critical products risk missing problems.

## 10. Measuring and Improving Review Activities

Review metrics help teams improve processes, but must never become quotas creating pressure or encouraging bogus findings.

### 10.1. Indicators to Track

- Number of work products reviewed within scope.
- Proportion of findings resolved or needing clarification.
- Time from finding discovery to decision.
- Common issue categories: missing requirements, contradictions, logic, security, testability.
- Number of issues caught prior to implementation or test execution.
- Recurrence rate of similar issues across cycles.
- Preparation and review effort/time.
- Usefulness of checklists and participant feedback.

### 10.2. Interpreting Metrics Carefully

Many defects found during an inspection do not necessarily mean a worse product; it may mean the review was well-organized with broader scope.

Few defects found do not prove a great product; reviewers may have lacked time, expertise, or suitable checklists.

Do not compare reviewer productivity by defects-per-person without considering complexity, artifact type, time spent, and finding quality. The goal is improving detection and prevention, not maximizing comment volume.

## 11. Common Mistakes When Organizing Reviews

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Failing to state review objective | Reviewers focus on different things | Define questions and criteria beforehand |
| Sending materials too late | Insufficient preparation time | Provide review version and realistic deadline |
| Reviewers do not understand the basis | Subjective or inaccurate comments | Supply requirements, standards, and context |
| Author presents everything; others don't read beforehand | Easy to overlook issues | Require individual preparation when appropriate |
| Meeting turns into personal arguments | Wastes time, hurts collaboration | Focus on location, basis, and impact |
| Failing to log findings | Issues forgotten or untracked | Use an appropriate logging template |
| Turning every comment into a defect | Creates excessive noise and false bugs | Separate defects, questions, and suggestions |
| No assignee for resolution | Findings linger unresolved | Assign owners and due dates |
| Inspecting every small change | Unnecessary overhead | Match formality to risk |
| Relying blindly on checklists | Reviewers check items mechanically | Combine checklists with domain understanding and analysis |
| Treating reviews as a replacement for dynamic testing | Runtime failures slip through | Combine reviews with test execution and suitable checks |

## 12. Practice Exercise: Reviewing Refund Feature Requirements

### Context

An online store states a requirement:

> "Customers can request a refund when an order is cancelled. The system will process refunds promptly and send a notification to the customer."

The team is preparing to develop the feature. You are invited to review the requirement.

### Tasks

1. Identify at least six ambiguities or gaps in the requirement.
2. Choose an appropriate review type if the goal is sharing business understanding across multiple stakeholders.
3. Choose an appropriate review type if the goal is technical evaluation of the refund and reconciliation flow.
4. Write two findings structured with location, observation, basis, impact, and questions.
5. Propose a short checklist to re-review the revised requirement.
6. List dynamic tests still needed after the feature is implemented.

### Analysis Hints

**1. Points needing clarification**

- Which order statuses permit cancellation?
- Who is authorized to request a refund?
- Full or partial refund?
- Refunded to the original payment method or another method?
- How fast is "promptly" and from when is it measured?
- What if the payment gateway times out or rejects the refund?
- How are partially delivered orders handled?
- Is the notification sent when the refund is requested or when funds are actually refunded?
- What if refund requests are submitted repeatedly?
- Are there limits on attempt counts or time windows?

**2. Walkthrough suits sharing business understanding**

A business representative walks the team through scenarios: unpaid, paid, partially delivered, cancelled orders, and refund requests. Participants ask questions and align on flows together.

**3. Technical review suits evaluating the design**

Payment specialists, architects, developers, testers, and operations examine transaction states, idempotency, timeouts, callbacks, reconciliation, and audit trails. If formal records are needed or compliance/risk is high, formality can be increased.

**4. Example findings**

> **REV-REF-01 — Missing refund SLA definition.**  
> Location: Requirement, phrase "process refunds promptly."  
> Observation: No time threshold, start condition, or stop condition.  
> Basis: User experience goals and operational requirements need verifiable criteria.  
> Impact: The team cannot design expected results or evaluate SLAs.  
> Question: Is time measured from request acceptance or gateway confirmation? Does it vary by payment method?

> **REV-REF-02 — Missing handling for duplicate refund requests.**  
> Location: Refund processing flow.  
> Observation: No rule when a customer clicks submit multiple times or a callback is redelivered.  
> Basis: Must ensure a single transaction is not refunded multiple times.  
> Impact: Could issue multiple refunds or leave order states inconsistent.  
> Question: What unique request ID and idempotency mechanism does the system use?

**5. Re-review checklist**

- Are order statuses and cancellation conditions clear?
- Are requester roles and permissions defined?
- Are full/partial refund rules clear?
- Are refund deadlines and statuses verifiable?
- Are timeouts, retries, callbacks, and duplicate prevention described?
- Do notifications accurately reflect real status?
- Are transaction traceability and audit logs present?
- Are criteria linked to test conditions?

**6. Post-implementation dynamic tests**

- Successful and failed refunds.
- Partial/full refunds per rules.
- Timeouts and delayed callbacks.
- Repeated requests and concurrency handling.
- Permission and transaction data checks.
- State reconciliation across orders, payment gateway, and internal systems.
- Email/notification verification and user behavior checks.
- Regression on payment, cancellation, and reporting flows.

Reviews clarify bases and risks, yet do not prove the real system executes every flow correctly.

## 13. Knowledge Self-Check

**Question 1.** Does a review require running the software?

**Answer:** No. Reviews evaluate work products without executing the software under examination; it is a form of static testing.

**Question 2.** Who usually leads a walkthrough?

**Answer:** The author typically presents and guides participants through the product. A moderator may assist with facilitation.

**Question 3.** What does a technical review focus on?

**Answer:** Specialist evaluation of technical correctness, design, standards, risks, and solution options against objectives.

**Question 4.** What are the distinguishing features of an inspection?

**Answer:** A formal process, explicit roles, individual preparation, systematic finding logging, and tracked resolution.

**Question 5.** A reviewer dislikes a variable naming style, though the code meets conventions and is not confusing. Is this definitely a defect?

**Answer:** No. It may be an improvement suggestion. A basis or criterion is needed to classify something as a defect.

**Question 6.** How should disagreement between author and a finding be handled?

**Answer:** Check the basis, location, and evidence; clarify the disagreement; record the decision and authorized decision-maker. Do not close a finding simply because a disagreement remains unresolved.

**Question 7.** Is inspection always better than informal review?

**Answer:** No. Inspection fits when formal process and evidence are needed; informal reviews can be more effective for small changes and quick feedback. Choose based on risk and objective.

**Question 8.** Does reviewing test cases replace executing test cases?

**Answer:** No. Reviews can detect missing or poorly designed tests; execution is still needed to observe software behavior.

## 14. Summary

Review is an important static testing technique that catches issues and improves work products before or during development:

- **Informal review** is flexible, fast, and suited to frequent feedback.
- **Walkthrough** is author-led, useful for explaining, sharing knowledge, and clarifying flows.
- **Technical review** leverages expertise to assess technical correctness, designs, standards, and risks.
- **Inspection** has high formality, explicit roles and processes, with systematic finding logging and tracking.
- Roles typically include author, moderator/facilitator, reviewer, scribe/recorder, and decision-making manager; assignments vary by review type.
- An effective review process needs clear objectives, scope, basis, adequate individual preparation, clear logging, and resolution tracking.
- Findings must distinguish defects, questions, risks, and suggestions; descriptions rely on location, basis, and impact rather than blaming individuals.
- Choose review rigor based on risk, complexity, expertise, and traceability needs. Reviews complement dynamic testing and do not replace running software when runtime behavior needs confirmation.

**Practical principle:** a good review is not a meeting with many people or many comments. It is an activity with clear goals, qualified participants, evidence-based comments, and resolved findings. Combining static reviews with dynamic testing gives the team stronger evidence for holistic software quality evaluation.
