# Preparing, Independent Reading, Discussing, and Tracking Review Results

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the purpose of reviews in static testing and distinguish reviews from dynamic testing and automated static analysis.
2. Prepare work products, scope, criteria, and participants before a review activity.
3. Read documents independently to find issues, log evidenced findings, and avoid turning personal opinions into defects.
4. Discuss findings clearly, respectfully, and constructively toward improving the product.
5. Track resolution, verify changes, and close reviews using appropriate exit criteria.
6. Use checklists, traceability, and review metrics to improve the quality of subsequent cycles.

## 1. What Is a Review and Why Does It Need a Process?

**Review** is the activity of inspecting a work product through human examination of its content to detect issues, assess quality, and propose improvements. Work products can be requirements, user stories, acceptance criteria, designs, source code, test cases, test plans, operational guides, or user documentation.

Reviews belong to **static testing** because participants evaluate the product without needing to execute the program under examination. For instance, reading a requirement to spot ambiguous conditions, checking a design for missing states, or inspecting source code to catch issues before running the application.

Reviews are valuable because flaws in requirements or design can propagate into source code, data, test cases, and documentation. Early detection lets the team fix problems where the root cause originated, reducing rework costs and preventing multiple components from relying on a wrong interpretation.

However, a review session is only effective with clear objectives, scope, and finding handling. If participants merely skim, argue without criteria, or fail to track outcomes after the meeting, the team wastes time while the problems remain intact.

### 1.1. Distinguishing Reviews, Dynamic Testing, and Automated Static Analysis

| Activity | How It Is Performed | Example | Evidence Produced |
| --- | --- | --- | --- |
| **Review** | Participants read, analyze, and discuss the work product. | BA, developer, and tester read acceptance criteria to find missing conditions. | Findings, questions, decisions, actions, and tracking results. |
| **Automated static analysis** | Tools analyze code or artifacts without executing the program along business flows. | Linter flags unused variables; type checker spots incompatible data types. | Warnings, code locations, severities, and tool reports. |
| **Dynamic testing** | Running software or components with input data and observing behavior. | Sending a booking request and verifying responses and saved data. | Test results, logs, screenshots, requests/responses, and actual state. |

The three activities complement each other. A tool can point out suspicious code, yet a specialist must evaluate whether the warning holds in the business context. A review can uncover missing criteria in requirements, yet cannot replace running software to verify actual behavior.

### 1.2. Types of Work Products That Can Be Reviewed

- **Requirements:** need descriptions, business rules, user stories, acceptance criteria.
- **Design:** architecture, data flows, state models, UIs, and API contracts.
- **Source code:** pull request changes, business logic, configurations, and scripts.
- **Test assets:** test plans, test cases, data, automation scripts, and reports.
- **Operational documentation:** runbooks, deployment guides, recovery procedures, and alerts.
- **User documentation:** help content, notifications, and feature descriptions.

Each product type needs appropriate review criteria. When reading requirements, the team focuses on clarity, completeness, and verifiability. When reading code, the team focuses on correctness, maintainability, security, and alignment with design.

## 2. Overall Review Process

A typical process has five main activities. Names and formality may vary across organizations; teams should adapt to size, risk, and product type.

~~~mermaid
flowchart TD
    A["1. Plan the review"] --> B["2. Initiate and distribute product"]
    B --> C["3. Read independently, log findings"]
    C --> D["4. Discuss and analyze findings"]
    D --> E["5. Fix, track, and verify"]
    E --> F{"Exit criteria met?"}
    F -->|"No"| C
    F -->|"Yes"| G["Close review and archive results"]
~~~

**Planning** sets objectives, scope, product, participants, schedule, and exit criteria. **Initiation** ensures everyone has the same document version and understands how to review. **Independent reading** lets each person form their own judgment before being influenced by others' opinions. **Discussion** classifies and clarifies findings. **Fixing and tracking** ensures issues are resolved or given explicit decisions.

In agile teams, these activities can happen quickly and iteratively inside pull requests or refinement sessions. The process does not require a formal meeting for every change. What matters is not losing sight of objectives, accountability, and resolution trails.

## 3. Step 1 — Planning the Review

Before inviting participants, answer: which product is being reviewed, for what objective, to what scope, and who needs to contribute?

### 3.1. Defining Objectives and Scope

For example, the team prepares to review acceptance criteria for a study-room booking feature. Objectives might be:

- Verify whether rules on duration, time slots, and capacity are clear.
- Find boundary cases and exceptions before coding.
- Ensure testers can write test cases with independent expected results.
- Identify data and states to observe after booking or cancellation.

Scope must explicitly state what is examined and what is excluded this time. If the review focuses solely on booking rules, the team can note that UI design and accessibility copy will be reviewed separately. Documenting scope prevents concluding that an entire feature was reviewed when only part of it was examined.

### 3.2. Selecting the Product and Version

The moderator needs to specify:

- Name and type of work product.
- Author or content owner.
- Exact version, branch, commit, or update milestone to review.
- Links to related requirements, rules, or decisions.
- Product status: draft, ready for review, or updated after feedback.

Participants should never open different versions and discuss as if looking at the same content. If the document changes significantly between reading and the meeting, the moderator must decide whether parts of the review need to restart.

### 3.3. Selecting Participants and Responsibilities

Roles may be combined depending on team size:

| Role | Primary Responsibilities |
| --- | --- |
| **Author** | Prepares the product, explains context, receives findings, and performs agreed fixes. |
| **Moderator / facilitator** | Prepares the activity, maintains focus, facilitates discussion, and handles conflicts during the session. |
| **Reviewer** | Reads independently, finds issues within their domain of expertise, and logs evidenced findings. |
| **Scribe / recorder** | Records findings, decisions, open questions, assignees, and due dates. |
| **Review leader** | Accountable for scope, composition, progress, and outcome; in small teams may also act as moderator. |

One person can cover multiple roles, but avoid letting authors evaluate their entire work product without independent perspectives. High-risk products may require participants with domain, security, operations, or architecture expertise.

### 3.4. Estimating Time and Workload

Review workload depends on length, complexity, risk level, and participant experience. If a document is too long, split it into smaller sections with clear boundaries. If each person must read too many pages in too little time, defect detection quality drops.

Some teams apply reading-rate or session-duration limits to preserve focus. These are workload-management guidelines, not universal quality standards. Moderators should use actual team data and adjust by product type.

### 3.5. Defining Entry and Exit Criteria

**Entry criteria** may include:

- The product has a stable version with sufficient content to inspect.
- Objectives, scope, and review criteria are stated.
- Required reference materials are accessible.
- Participants have time and relevant expertise.
- Finding-logging guidelines and storage location are agreed upon.

**Exit criteria** may include:

- In-scope sections were read per the chosen method.
- Major findings were classified and assigned owners.
- Open questions have owners and deadlines, or are accepted as residual risks.
- The product was fixed and re-verified within required scope, or explicit decisions exist for unfixed items.
- Results and lessons learned are archived.

Exit criteria do not necessarily require accepting every suggestion. A suggestion can be rejected if misaligned with goals or if cost outweighs benefit, provided the decision has a rationale and an accountable owner.

## 4. Step 2 — Initiation and Preparing Participants

Review initiation gets everyone starting from the same context.

### 4.1. Distributing the Right Product and Reference Materials

The moderator provides:

- Link to the exact product version to inspect.
- Objectives, scope, and review criteria.
- Relevant glossary or business rules.
- Instructions on how to log findings.
- Independent reading window, discussion time, and feedback deadline.
- Communication channels and result archive location.

If multiple requirement sources exist, specify which source takes precedence in conflicts. For instance, an old mockup does not automatically override approved business rules.

### 4.2. Guiding How to Review

Participants need to know:

- What types of issues to look for.
- Where to log findings and how to anchor them to sections.
- How to distinguish defects, questions, suggestions, and out-of-scope items.
- When to hold a direct discussion instead of continuing comment threads.
- Code of conduct: focus on the product and evidence, never attack individuals.

For less experienced reviewers, an example of a good finding and a short checklist noticeably raise contribution quality.

### 4.3. When Is a Product Not Ready?

If the document is missing large sections, lacks objectives, or changes constantly, the review can be postponed. The moderator records missing conditions and asks the author to prepare again. If reviewing a draft still has value, the team can hold an exploratory review aimed at surfacing questions, explicitly noting it is not a formal review.

## 5. Step 3 — Independent Reading and Logging Findings

Individual review is when each reviewer inspects the product before group discussion. This stage brings diverse viewpoints and reduces the risk of everyone echoing the first speaker's opinion.

### 5.1. Read by Objective, Not Merely Start to Finish

Reviewers should:

1. Read objectives and scope first.
2. Understand target users and business context.
3. Identify the structure and primary flows of the product.
4. Read areas tied to their expertise or assigned risks carefully.
5. Use checklists to verify completeness, consistency, testability, and exceptions.
6. Log findings with location, evidence, impact, and clarification questions.

Independent reading does not mean forbidding questions. If key context is missing, reviewers can log a question or request reference docs. Avoid filling gaps with assumptions and then declaring the product wrong.

### 5.2. Reading Techniques

**Role-based reading:** each person focuses on one perspective. For example, testers look for untestable conditions; developers check feasibility and states; security reviewers check access permissions and data; UX checks flows and user messaging.

**Checklist-based reading:** using structured questions to avoid missing common problem types.

**Scenario-based reading:** following a user's journey, including error branches and state changes.

**Adversarial reading:** trying to see how invalid data, repeated actions, unauthorized roles, or boundary timestamps could break requirements or design. This technique must remain aimed at improving the product, not faulting the author.

### 5.3. Checklist for Reviewing Requirements and Acceptance Criteria

| Dimension | Guiding Questions |
| --- | --- |
| Goal alignment | Does the requirement solve the stated user need? |
| Clarity | Do terms, timestamps, units, and states have a single unambiguous meaning? |
| Completeness | Are necessary actors, conditions, inputs, outputs, and error branches present? |
| Consistency | Do sections contradict each other on limits, states, or rules? |
| Testability | Can expected results and observation points be determined? |
| Traceability | Is the requirement linked to goals, rules, designs, and test cases? |
| Feasibility | Are there unexamined technical dependencies or constraints? |
| Safety and privacy | Are access permissions, data handling, and sensitive-info rules defined? |
| Usability | Will users understand states, messages, and next steps? |
| Maintainability | Can rules and docs be updated without creating conflicting interpretations? |

Checklists are prompts to direct attention, not proof that every issue has been found. Choose questions suited to the product type and risk.

### 5.4. Example of Independent Requirements Reading

Suppose a document states:

> Users can book a group study room for 2 hours. If the room has no availability, the system displays an error.

A reviewer can identify:

- Is "2 hours" the maximum duration or a fixed default duration?
- Are 30-minute or 90-minute bookings allowed?
- Is end time calculated from start time or tied to preset time slots?
- If two users book the last spot simultaneously, who gets confirmed?
- Can a user book multiple rooms or consecutive slots?
- Does "no availability" mean out of rooms, capacity full, or conflict with an existing reservation?
- Does the system return the next available time slot?

These questions are not automatically defects. They are findings about ambiguities needing business owner decisions. If the rule already exists elsewhere in the document, the reviewer should link to that source before concluding an omission.

### 5.5. Writing Useful Findings

A finding should contain:

- **Location:** page, section, line, paragraph, file, or code block.
- **Type:** defect, question, improvement suggestion, or out-of-scope issue.
- **Description:** what is wrong, unclear, or risky.
- **Basis:** rule, criterion, or reference example.
- **Impact:** what could go wrong if unaddressed.
- **Suggestion or question:** what the author/team needs to clarify, if applicable.

Example finding:

> **Location:** Criterion AC-03, "Room Booking" section.  
> **Type:** Clarification question.  
> **Finding:** Criterion states "room is confirmed if available," yet does not define when capacity is checked.  
> **Basis:** Two users can submit requests simultaneously when only one room remains.  
> **Impact:** Risk of overbooking capacity if check and booking persistence are not handled consistently.  
> **Needs clarification:** At what point does the system confirm availability, and what response is returned to the competing request?

A good finding pinpoints the issue and impact without prescribing an implementation prematurely. Reviewers may suggest approaches, while content owners and technical teams evaluate together.

## 6. Step 4 — Discussing and Analyzing Findings

After independent reading, the team meets or collaborates to understand, classify, and decide actions. Depending on review type, this can be a formal meeting, walkthrough, pull request discussion, or brief sync.

### 6.1. Preparing the Discussion

The moderator consolidates findings, deduplicates where appropriate, and sorts by location or impact level. The author needs time to preview findings to prepare context and answers. Avoid bringing large numbers of findings lacking locations or clear descriptions into a meeting.

Discussion goals:

- Confirm everyone is referencing the same version.
- Understand each finding and its basis.
- Separate real defects from questions or suggestions.
- Decide to fix, clarify, accept, defer, or escalate to an authorized decision-maker.
- Assign owners and due dates.

### 6.2. Keeping Discussions Focused on the Product

Say:

- "This condition does not state how simultaneous requests are handled."
- "I could not find the source defining when the deadline timer starts."
- "If the user enters quantity 0, what is the expected result?"

Avoid saying:

- "You wrote the requirement wrong."
- "This obviously won't work."
- "QA always has to guess things like this."

Focusing on content, location, and impact helps authors receive feedback constructively. Reviewers must also listen to explanations: an apparent gap may already be governed in a referenced document.

### 6.3. Classifying Discussion Outcomes

| Outcome Type | Meaning | Next Action |
| --- | --- | --- |
| **Defect / work product error** | Incorrect content, contradiction, missing mandatory condition, or fails criteria. | Log and assign to author to fix; decide if re-review is needed. |
| **Question** | Insufficient information to judge correctness or needs owner decision. | Assign respondent and deadline; update product once decided. |
| **Suggestion** | Potentially helpful improvement without necessarily being a defect. | Author/owner considers, accepts, or rejects with rationale. |
| **Out of scope** | Issue belongs to another product or activity. | Record and route to the right place; do not lose track. |
| **Not an issue** | Upon checking reference sources, the finding no longer holds. | Record the basis and close the finding. |

Not every review comment needs a defect ticket. Classification keeps the team focused on actionable items and avoids inflating bug counts.

### 6.4. When to Hold a Meeting vs. Online Comments?

- **Informal review:** direct chat or quick comments; fits small, low-risk changes.
- **Walkthrough:** author guides participants through the product, explaining intent and interpretation; helpful for conveying context or gathering feedback.
- **Technical review:** specialists evaluate correctness, feasibility, and adherence to technical standards.
- **Inspection:** structured process with explicit roles, independent preparation, and strict finding logging and tracking; fits critical or high-risk products.

No single review type fits all cases. Choose formality based on the impact of mistakes, complexity, compliance needs, and team experience. A minor edit in internal docs may only need an informal review; rules affecting money or critical transactions may require a technical review or inspection with audit trails.

## 7. Step 5 — Fixing, Tracking, and Verifying

Ending the discussion does not mean the work is done. Findings must be tracked until a clear outcome is reached.

### 7.1. Recording Decisions and Actions

Each finding should have a status, assignee, and outcome:

| Status | Meaning |
| --- | --- |
| **Open** | Logged, awaiting final decision. |
| **Accepted** | Team confirms this is an issue needing resolution. |
| **In progress** | Being fixed or clarified. |
| **Resolved** | Author reports the fix or answer is complete. |
| **Verified / Closed** | Accountable person has verified the outcome or justified closure. |
| **Rejected** | Not an issue or suggestion declined; rationale must be recorded. |
| **Deferred** | Intentionally postponed, with approver and review date. |

Status names may differ across tools. The team must clearly define when a finding counts as resolved and who has authority to close it.

### 7.2. Verifying Fixes

After the author applies fixes:

1. Re-examine the changed parts and link back to the original finding.
2. Check whether the fix properly resolves the stated issue.
3. Assess impact on related sections; changing one rule can invalidate other criteria or test cases.
4. If changes are large or affect multiple areas, require a re-review of the affected scope.
5. Record evidence, verifier, and closure decision.

For document reviews, verification may mean re-reading the revised wording against rules. For source code, re-reviewing changes can combine static analysis and dynamic testing. A closed review does not mean the system runs bug-free; it means the inspected work product meets review criteria within that scope.

### 7.3. When a Finding Is Not Fixed

A finding may be deferred or accepted if an authorized person evaluates impact and decides on the risk. Record:

- Reason for not fixing or deferring.
- Residual impact/risk.
- Person approving the decision.
- Re-evaluation date or trigger condition.
- Related documents, test cases, or teams to notify.

Never close a finding simply because meeting time ran out or the author disagreed. Without a decision, keep it open or convert it to an owned question.

## 8. Complete Example: Reviewing Group Study Room Booking Criteria

### 8.1. Product Under Review

The team receives a requirement:

> Learners can book a group study room for up to 2 hours. If the room has no availability, the system displays an error.

The review objective is confirming the requirement is clear enough for development and testing.

### 8.2. Independent Reading Results

| ID | Reviewer | Finding | Initial Classification |
| --- | --- | --- | --- |
| F-01 | Tester | Minimum duration and allowed increments are undefined. | Question |
| F-02 | Developer | Handling of two users booking the last spot simultaneously is undescribed. | Risk/missing rule |
| F-03 | BA | "No availability" does not specify whether counted by room, headcount, or time slot. | Question |
| F-04 | UX | Missing UI states while request is processing or on timeout. | Suggestion/question |
| F-05 | Tester | No expected result for duplicate bookings or resent requests. | Missing verification criteria |

### 8.3. Discussion and Decisions

The team agrees on example rules for this implementation:

- Each booking is 30 to 120 minutes, in 30-minute increments.
- A room has a capacity of 6 people; total confirmed attendees in the same time slot cannot exceed 6.
- If two requests compete for the last spots, only the request committed first in a valid transaction is confirmed.
- Resending the same request ID does not create a second booking.
- A successful response must include the booking code and confirmed time range.

These are illustrative rules assumed approved by the team. In real projects, the Product Owner or business owner must confirm values and policies.

### 8.4. Product After Clarification

~~~gherkin
Scenario: Book room when sufficient capacity remains
  Given the learner is logged in
  And room P-01 is published for the selected time slot
  And total confirmed attendees in the time slot is 4 out of capacity 6
  When the learner books 2 people for 60 minutes
  Then the system creates exactly one confirmed booking
  And total confirmed attendees becomes 6
  And the response contains the booking code
~~~

~~~gherkin
Scenario: Reject when request exceeds capacity
  Given the learner is logged in
  And room P-01 already has 5 confirmed people in the time slot
  When the learner books 2 additional people
  Then the system rejects the request
  And total confirmed attendees remains 5
  And no new confirmed booking is created
~~~

### 8.5. Tracking Findings

| Finding | Decision | Assignee | Verification |
| --- | --- | --- | --- |
| F-01 | Accepted; add 30–120 minute range, 30-minute increments. | BA/Product Owner | Tester checks boundary values and invalid minute counts. |
| F-02 | Accepted; add rule for capacity contention handling. | Developer/Product Owner | Tester proposes concurrency cases and data observation points. |
| F-03 | Accepted; define capacity by total confirmed attendees in the same time slot. | BA | Re-read rules and example table. |
| F-04 | Moved to separate UX requirement, non-blocking for business rules. | UX | Review UI copy and states in the relevant cycle. |
| F-05 | Accepted; add duplicate-booking prevention criteria. | Developer/Tester | Test resending the same request ID. |

The review output is not just a bug list. The team gets clearer requirements, recorded decisions, and test cases ready to be designed.

## 9. Review Types and Formality Levels

| Review Type | Characteristics | When Suitable |
| --- | --- | --- |
| **Informal review** | Low ceremony, fast exchange, may lack formal roles. | Minor changes, early feedback, low-risk content. |
| **Walkthrough** | Author presents product, leads participants through content, and gathers feedback. | Introducing workflows, sharing knowledge, aligning understanding. |
| **Technical review** | Specialists evaluate correctness, technical fitness, and standards. | Designs, APIs, architectures, source code, or technical specs. |
| **Inspection** | More formal process; roles, preparation, criteria, and tracking are explicitly defined. | Critical products, high risk, or strict audit control needed. |

Names can vary across organizations. Evaluate the actual activity by how preparation, roles, reading, discussion, and follow-up are carried out—not merely by the meeting title.

## 10. Measuring and Improving Review Activities

Metrics help the team spot where the process adds value or creates waste. However, never use finding counts to rank individuals; that incentivizes generating trivial comments instead of finding critical issues.

Metrics to track:

| Metric | Interpretation | Improvement Questions |
| --- | --- | --- |
| Findings by type/severity | Shows which categories of issues are commonly caught. | Are checklists or requirements missing an entire class of issues? |
| Confirmed finding rate | Share of findings confirmed by the team as actionable. | Are reviewer guidelines clear enough? |
| Time from open to close | Resolution turnaround after review. | Are missing decision-makers or dependencies causing delays? |
| Recurring finding rate | Similar issues repeating across review cycles. | Do templates, checklists, training, or processes need updating? |
| Issues caught before implementation | Indicates how early issues are detected. | Are reviews involved early enough? |
| Reviewer time and workload | Resources spent on the activity. | Is scope too broad or are materials unready? |

Metrics must be read alongside context, product type, and risk. Many findings do not necessarily mean a better review; few findings do not prove a flawless product. The team might be inspecting a well-prepared product, or the reading technique might be ineffective.

### 10.1. Learning from Results

After an important review cycle, the team can hold a brief retrospective:

- Which issues were caught early and prevented rework?
- Which findings caused confusion or recurred?
- Which reference documents were missing?
- Which checklist items need updating?
- Do reviewers need more guidance on a specific product type?
- Can the process be streamlined while keeping needed evidence?

The goal is improving the product and process, not blaming individuals.

## 11. Common Mistakes During Reviews

| Ineffective Practice | Consequence | Improvement |
| --- | --- | --- |
| Not specifying version | Everyone comments on different content. | Freeze version or commit before reading. |
| Omitting objectives and scope | Rambling discussions, critical sections missed. | Explicitly state objective, in-scope, and out-of-scope parts. |
| Meeting without pre-reading | Little time for independent thinking; first speaker anchors the group. | Distribute beforehand and allocate independent reading time. |
| Findings lack location or basis | Hard for the author to understand and fix. | Attach location, rule, impact, and examples. |
| Treating every suggestion as a defect | Increases noise and defensiveness. | Separate defects, questions, and suggestions. |
| Debating the author instead of the product | Hurts collaboration and obscures the issue. | Use neutral language, focus on evidence. |
| No decision-maker | Findings hang open or each person assumes differently. | Assign an owner and deadline per question. |
| Not tracking fixes | Issues are talked about but never resolved. | Use statuses, assignees, and closure verification. |
| Closing reviews with unresolved critical issues | Risks get hidden. | Keep open or record authorized risk-acceptance decisions. |
| Using finding counts to evaluate individuals | Incentivizes quantity over quality. | Evaluate value, impact, and process improvements. |

## 12. Practical Checklist for a Review Cycle

### Before Reading

- [ ] Objectives, scope, and review type are defined.
- [ ] Product and version to inspect are locked.
- [ ] Reference documents and authoritative rules are available.
- [ ] Author, moderator, reviewers, and scribe are assigned when needed.
- [ ] Finding-logging format, communication channel, and deadlines are agreed upon.

### During Independent Reading

- [ ] Read objectives and context before detailed evaluation.
- [ ] Inspected by role/expertise and tailored checklists.
- [ ] Findings include location, type, basis, and impact.
- [ ] Unclear points are logged as questions rather than guesses.
- [ ] Avoided duplicating existing findings or making unflagged out-of-scope comments.

### During Discussion and Follow-Up

- [ ] Confirmed shared understanding of findings and reference sources.
- [ ] Classified defects, questions, suggestions, and out-of-scope items.
- [ ] Every action has an owner and deadline.
- [ ] Revisions were re-checked commensurate with impact.
- [ ] Open or deferred findings have rationale and an approver.
- [ ] Review outcomes and lessons learned are archived.

## 13. Practice Exercises

### Exercise 1 — Choosing a Review Type

A minor change fixes a typo in an internal guide. Another change adjusts authorization rules for customer data access. Propose appropriate review types and explain why.

**Self-check hint:** Fixing a typo can use an informal review or a simple content check. Changing authorization carries higher risk, requiring a technical review with business and security expertise; it may require an inspection or formal process depending on organizational policy.

### Exercise 2 — Writing Evidenced Findings

A requirement states: "Users may book a room if available." Write a finding stating location, issue, impact, and clarification questions.

**Self-check hint:** Location: booking criteria. Issue: capacity and check timing are undefined. Impact: two simultaneous requests could exceed capacity. Question: at what point does the system confirm availability and how are competing requests handled?

### Exercise 3 — Classifying Comments

Classify these comments: (a) "When does the 10-minute timer start?"; (b) "Should add an example for quantity 0"; (c) "Document states max 4 tickets, but the example table allows 5"; (d) "Button color belongs to UI design and is outside this review's scope."

**Self-check hint:** (a) question; (b) suggestion; (c) defect/contradiction needing fix; (d) out of scope, can be routed to design review.

### Exercise 4 — Post-Review Tracking

A finding is marked Resolved by the author, yet the reviewer has not inspected the fix. Can the review be closed? What should be done?

**Self-check hint:** The finding should not be treated as Verified/Closed if the process requires verification. The reviewer or designated verifier must inspect the fix against the finding and record the outcome. Even if independent verification is not required by policy, closure still requires justification and an accountable owner.

### Exercise 5 — Reading Metrics

A review yields 18 findings: 4 confirmed defects, 7 questions, 5 suggestions, and 2 out-of-scope findings. Can we conclude the product has 18 bugs? Propose how to report this.

**Self-check hint:** No. Only 4 findings were confirmed as defects in this classification; 7 questions need answers, 5 suggestions need consideration, and 2 findings were routed or noted as out of scope. The report should state classifications, severities, resolution statuses, and residual risks.

## Key Takeaways to Apply

An effective review has five connected parts: **planning, initiation, independent reading, discussion and analysis, fixing and tracking**. Each finding needs a location, basis, impact, and resolution outcome; each decision needs an accountable owner.

Reviews help detect issues before program execution, yet do not prove a product has zero bugs. Choose review approaches by risk, keep discussions focused on the product, and verify critical fixes. When outcomes are archived and used to improve checklists, documentation, and collaboration, reviews become a practical pillar of software quality.
