# Selecting UAT Activities Fit for Users and Environments

## Lesson Objectives

User Acceptance Testing (UAT) helps determine whether a product supports users in completing real-world work according to agreed needs and criteria. UAT typically takes place when a product or part of its functionality is complete enough for user representatives to evaluate. The quality of this activity depends heavily on choosing the right participants, the right business situations, and an environment sufficiently representative of how the product will be used.

In the `VALIDATION_TESTING_STRATEGY` strategy, UAT is not merely asking users to click through a few screens and asking if they are satisfied. The team must identify which decision needs support: confirming a business workflow, evaluating roles and permissions, verifying migrated data, confirming operational readiness, or deciding whether to accept a release version. Each objective requires appropriate activities, participants, data, and environments.

After this lesson, learners will be able to:

- Distinguish UAT from system testing, functional testing, and usability evaluation.
- Select user representative groups by role, experience, needs, and working context.
- Choose UAT activities aligned with business goals and risks to confirm.
- Evaluate the suitability of environments, data, devices, and integrations.
- Design UAT sessions with scenarios, tasks, criteria, and evidence-recording methods.
- Categorize feedback into defects, requirement gaps, improvements, or training issues.
- Synthesize results and make well-founded acceptance decisions.

## 1. What Does UAT Confirm?

**UAT** is the activity of evaluating a product from the user or business representative perspective to confirm it meets usage needs, workflows, and agreed acceptance criteria. UAT typically answers the questions:

- Can users complete real-world tasks using the product?
- Does the workflow align with policies, business rules, and each role's responsibilities?
- Is the information displayed, stored, and forwarded sufficient and accurate for users to make decisions?
- Are exceptions and common situations handled in the expected business manner?
- Can the product be put into use under expected environments and working conditions?
- Are residual risks acceptable prior to release?

UAT is typically performed after development and testing teams have completed necessary technical checks. Users should not have to discover basic defects such as the app failing to start, APIs not responding, or core features not integrated. Those technical issues must be resolved beforehand or clearly communicated if they are known limitations of the UAT session.

### 1.1. Distinguishing UAT from Other Activities

| Activity | Primary Question | Typical Executors | Evidence |
|---|---|---|---|
| Unit, integration, and system testing | Do components and the system work per specifications and technical requirements? | Developers, testers, technical specialists. | Test results, logs, technical reports, measurements. |
| Functional testing | Does the function execute described rules and behaviors correctly? | Testers, developers, business experts. | Pass/fail results per test case. |
| UAT | Does the product fit users' work and acceptance criteria? | User representatives, business owners, product owner. | Task results, feedback, business discrepancies, and acceptance decision. |
| Usability testing | Do users understand and operate easily and efficiently? | User representatives, UX/research specialists. | Observations, completion time, operational errors, and feedback. |
| Alpha/beta or pilot testing | How does the product perform and create value in a trial group or real usage environment? | Internal staff, pilot customer groups, or selected users. | Usage data, incidents, feedback, and monitoring results. |
| Operational acceptance testing | Can the operations team deploy, monitor, support, and recover the system? | Operations, support, system administrators, and service owners. | Runbooks, alerts, backup/restore, drills, and readiness confirmations. |

Activities may be combined within the same acceptance program, provided goals and accountable owners are clearly stated. A UAT session may uncover usability issues; that does not turn UAT into a full UX study. Likewise, users can confirm business workflows without replacing specialized security reviews.

## 2. Selecting the Right UAT Participants

Participants must represent those who will use or be affected by the product. Picking people simply because they are available can bias results: they might not understand the workflow, lack permissions to perform tasks, or never encounter the situations the product must support.

### 2.1. Identifying User Groups by Role

Start by listing roles and their work:

- People performing daily business operations.
- Approvers or controllers.
- Managers needing to view reports and make decisions.
- Support staff or exception handlers.
- Administrators configuring users, permissions, and data.
- Customers or partners interacting through external portals.
- Users with specific accessibility needs or using assistive devices.

Not every UAT session requires every role. Select based on change scope and risk. If a release changes the approval workflow, both requesters and approvers are needed. If changes only affect management reports, daily operators may not be a primary participant group.

### 2.2. Choosing Representative Participants

Consider the following factors:

| Factor | Selection Question |
|---|---|
| Role and permissions | Does the participant perform the exact tasks or decisions within UAT scope? |
| Experience | Are both proficient users and new users included if both belong to the target audience? |
| Workload scale and frequency | Does the participant understand common cases and peak periods? |
| Location and working conditions | Are there differences across branches, regions, shifts, or network environments? |
| Devices and accessibility | Are different devices, browsers, languages, or assistive technologies used? |
| Exception handling | Is there someone who regularly handles abnormal cases, complaints, or manual adjustments? |
| Independence | Can participants give honest feedback without pressure to confirm the product passes? |

A small group properly representing key roles can provide better evidence than a large group composed solely of users familiar with the project. For products serving multiple user groups, organize multiple sessions or split samples by role rather than asking everyone to run the same scenario.

### 2.3. Avoiding Recruitment Bias

- Do not choose only people involved in designing the product; they may know how to operate it beforehand in ways new users do not.
- Do not choose only managers; people directly doing business operations usually see real steps and exceptions.
- Do not choose only power users; newcomers can spot confusing instructions or terminology.
- Do not pressure participants to agree with the project team's conclusions.
- Clearly explain that feedback is used to improve the product, not evaluate personal performance.
- If accessibility evaluation is needed, invite users with corresponding needs and assistive technologies with proper preparation.

## 3. Selecting UAT Activities by Objective

No single UAT method fits every type of product. Start from the decision that needs to be made and pick activities that help participants provide evidence for that decision.

| Activity | Suitable Objective | When to Choose | Evidence to Collect |
|---|---|---|---|
| Business scenario testing | Confirm an end-to-end workflow meets rules and expected outcomes. | Workflow is clear, with acceptance criteria and coordinated steps. | Step-by-step results, output data, discrepancies, and exceptions. |
| Task-based testing | See if users can independently complete real work. | Need to evaluate suitability of operations and work outcomes. | Completion rate, time, operational errors, assistance needed. |
| Exploratory UAT | Find unanticipated issues in real-world usage. | Requirements have many exceptions or workflows are not fully described. | Observations, discovered situations, data, and feedback. |
| Process walkthrough | Evaluate workflow, responsibilities, handoff points, and decisions. | Multiple roles participate together or workflow changes significantly. | Bottlenecks, missing steps, unsuitable permissions, and business decisions. |
| Role- and permission-based UAT | Confirm each role sees and performs only permitted work. | Changes to authorization, sensitive data, or approval flows. | Results of permitted and denied actions, data displayed per permission. |
| Data reconciliation and validation | Confirm data is imported, migrated, calculated, or reported accurately. | Schema changes, system migration, calculation rules, or reports. | Reconciled figures, sample records, discrepancies, and handling methods. |
| Pilot or limited trial | Evaluate the product under real working conditions with controlled scope. | Staging does not fully simulate workflows or real usage data is needed. | Operational metrics, feedback, incidents, and expansion decision. |
| Operational readiness confirmation | Confirm the organization can support and maintain the service. | Release affects operational workflows or support responsibilities. | Runbooks, alerts, support procedures, backup/restore, and drill results. |

### 3.1. Business Scenario Testing

A scenario describes a work goal with a starting point, conditions, steps, and expected outcomes. For example: staff receive a refund request, verify eligibility, submit for approval, and track status.

Scenarios should use business language and avoid asking users to inspect technical details like endpoint names or SQL queries. They should include:

- Executing role.
- Work purpose.
- Initial conditions and data.
- Key steps or decisions.
- Expected outcomes.
- Exception cases to evaluate.
- Acceptance criteria and evidence to save.

A good scenario does not have to describe every mouse click. It gives participants enough goal and context to perform work naturally, while letting observers know what to confirm.

### 3.2. Task-Based Testing

In task-based activities, participants are given a task such as "Find the customer's order and determine why delivery is delayed." Facilitators observe whether they can complete it, whether they have to ask for help, and whether they understand the displayed results.

If the goal is evaluating usability, limit step-by-step guidance. If the facilitator has to continuously point the way, that signals an issue in the UI or workflow. If the goal is confirming business workflows, information about roles and rules may be provided while still letting users perform operations themselves.

### 3.3. Guided Exploratory Sessions

Not every behavior can be predicted upfront. Exploratory sessions allow users to try cases close to their actual work, ask questions, and point out anomalies.

The facilitator can give a broad goal and observe how users approach it. Record data, conditions, actions, and outcomes rather than merely noting general remarks like "hard to use." When issues are found, ask participants what they expected and why that matters to their work.

### 3.4. Multi-Role Process Walkthroughs

For workflows with multiple participants, walkthroughs help check handoff points. For example, staff create a dossier, managers approve, operations execute, and customers receive results. The team needs to confirm:

- What information passes from one role to another?
- Does the recipient have enough data to continue the work?
- Are responsibilities and decision authorities clear?
- Does workflow status accurately reflect progress?
- Are any steps skipped or repeated?
- When exceptions occur, who handles them and what information do others see?

## 4. Choosing a Suitable UAT Environment

The environment must be representative enough for results to be meaningful, while protecting data and avoiding unintended impact on live operations. Not all UAT needs to run in production. The team needs to identify which conditions must match production and which can be safely simulated.

### 4.1. Environment Options

| Environment | Suitable For | Limitations and Controls |
|---|---|---|
| Dedicated UAT/staging environment | Business scenarios, role testing, representative data, and pre-release confirmation. | Must keep configuration, version, and integrations close to production; clearly note remaining differences. |
| Provider sandbox | Checking payments, identity, notifications, or external APIs. | May differ from production in data, limits, latency, and behavior; must additionally check unsimulated risks. |
| Limited live pilot | Confirming workflows or behaviors observable only under real operational conditions. | Requires approval, user and data limits, monitoring, stop plan, and support. |
| Controlled production | Only when objectives cannot be sufficiently verified in other environments and proper controls exist. | Risk of live impact; requires approved authority, data, accounts, timing, and recovery plan. |

The UAT environment should be prepared as part of the plan, rather than waiting until the day users arrive only to find accounts cannot log in or integrations are unready.

### 4.2. Degree of Production Parity

Not every configuration must match identically, yet factors affecting UAT goals must be simulated closely enough:

- Application version and relevant configuration.
- Roles, access permissions, and authentication flows.
- Integrated systems and error-handling behavior.
- Devices, browsers, screen sizes, and networks.
- Time zones, languages, currencies, and data formats.
- Data volume, record states, and workload.
- Notification, approval, and exception-handling workflows.

List differences between the UAT environment and production. If a sandbox does not send real SMS messages, UAT can confirm message content and notification status, yet does not prove SMS delivery capability via carriers. Residual risks must be checked separately or confirmed in a controlled pilot.

### 4.3. Managing UAT Data

Data must be realistic enough for users to evaluate, yet safe and reproducible.

- Use synthetic or anonymized data where appropriate.
- Do not copy personal or confidential production data into unauthorized environments.
- Create sufficient normal, boundary, and exception cases.
- Prepare separate data per session or participant to avoid cross-interference.
- Define how to restore state after test sessions.
- Clearly note which data is mocked and which is synced from approved sources.
- Do not use real accounts or payment credentials if a sandbox can meet the goal.

If production data is needed in a pilot, approval and safeguards compliant with organizational data policies are required. Participant convenience should not be seen as sufficient reason to bypass data controls.

## 5. Choosing How to Conduct UAT Sessions

UAT may happen in person, remotely, self-service, or in groups. The format should fit locations, digital literacy, complexity, and ability to observe work.

| Method | When Suitable | Preparation Needed |
|---|---|---|
| Facilitated in-person | Complex workflows needing interaction observation or multi-role discussion. | Room, devices, data, facilitator, note-taker, and scenarios. |
| Facilitated remote | Users across multiple locations or needing to reduce travel time. | Meeting tool, screen sharing, access permissions, security guidelines, and note-taking plan. |
| Scripted self-service | Clear tasks where participants can operate independently and submit feedback. | Instructions, accounts, isolated data, feedback forms, and support channel. |
| Multi-role workshop | Cross-departmental workflows or needing to align decisions and responsibilities. | Process map, situations, decision-makers, and minutes. |
| Monitored pilot | Needing confirmation under real usage conditions. | Limited participant group, expansion/stop criteria, monitoring, and support. |

### 5.1. In-Person and Remote

In-person sessions are advantageous when facilitators need to observe how users work, exchange documents, or handle complex situations. Remote sessions can reach users across multiple locations and better reflect real devices and connections.

For remote sessions, verify links, access permissions, screen sharing, accounts, and data beforehand. Do not ask users to share passwords or sensitive information. If recording audio or video, state the purpose, storage scope, and obtain consent per applicable regulations.

### 5.2. Self-Service and Facilitated

Self-service fits when tasks are simple, criteria are clear, and users can execute independently. However, free-form feedback may lack context. Require participants to record the task, steps taken, expected outcome, actual outcome, and screenshots or reference IDs where appropriate.

Facilitated sessions fit new workflows, numerous exceptions, or when needing to understand why users choose a particular way of operating. Facilitators should ask neutral questions and avoid steering participants toward desired answers.

## 6. Designing UAT Plans and Scenarios

A UAT plan should connect acceptance objectives with participants, activities, and environments.

### 6.1. Minimum Plan Contents

- UAT objectives and scope.
- Version, features, and untested limitations.
- User groups and roles needing representation.
- Persons responsible for facilitation, recording, and decision-making.
- Activities and scenarios to execute.
- Environment, devices, data, and accounts.
- Pass criteria, finding severity levels, and stop conditions.
- How to log feedback, defects, and change requests.
- Schedule, duration, and support channels.
- Result synthesis and approval process.

### 6.2. Scenario Template

~~~text
Scenario ID:
Business Name:
User Role:
Work Objective:
Initial Conditions:
Data Needed:
Steps or Tasks:
Expected Outcomes:
Exception Cases:
Acceptance Criteria:
Evidence to Save:
Environment/Device:
~~~

Scenarios must be clear enough to be repeatable, yet should not turn users into executors of a mechanical click sequence if the goal is to see whether they can complete the work on their own.

### 6.3. Covering Real-World Cases

Scenarios should balance between:

- Frequent flows with high business value.
- Boundary cases that could cause significant consequences.
- Exception flows such as rejection, cancellation, editing, undoing, or escalation.
- Multi-role and handoff situations.
- Data state before and after execution.
- Operational conditions like slow networks, different devices, or work shifts.

Not every data combination needs to be put into UAT. Technical testing can cover many detailed combinations; UAT should focus on work suitability and decisions users need to make.

## 7. Acceptance Criteria and Result Evaluation

Acceptance criteria must be agreed upon before the UAT session. Simply asking participants "does this look okay?" makes it hard for the team to reach consistent decisions.

Criteria may include:

- Critical tasks complete with correct business outcomes.
- Data is displayed and saved accurately per agreed rules.
- Roles can perform permitted tasks and cannot access beyond their permissions.
- Major exceptions are handled or have clear guidance.
- Users understand status and next steps to take.
- No unresolved critical defects remain within acceptance scope.
- Residual risks have owners and are accepted by authorized personnel.
- Necessary support, operational, and training requirements are ready.

Quantitative criteria can be used where appropriate, such as task completion rate, critical defect count, processing time, or data discrepancy rate. Do not apply one uniform threshold across all products. Thresholds must reflect business goals and risk levels.

### 7.1. Categorizing Results

| Result | Meaning | Action |
|---|---|---|
| Pass | Task meets criteria with no material discrepancies. | Save evidence and move to overall evaluation. |
| Fail due to defect | Product behavior deviates from agreed requirements or criteria. | Log defect, prioritize, investigate, and re-test after fix. |
| Fail due to missing requirement | Business need or rule was not clarified or not implemented. | Clarify with business owner, determine defect vs. scope change. |
| Needs improvement | Product meets requirements, yet users suggest a better way. | Log to backlog, evaluate value, and prioritize separately. |
| Environment/data issue | UAT session could not evaluate due to wrong environment, accounts, or data. | Fix conditions, re-run affected portion; do not conclude product passed. |
| Training/guidance issue | Users do not understand workflow or terminology, though product behavior may be right. | Review guidance, training, and usability; verify root cause before categorizing. |

Do not lump all feedback into software defects. Conversely, do not label wrong behavior violating acceptance criteria as a "training issue" to avoid fixing the product.

## 8. Facilitating and Observing UAT Sessions

Facilitators need to create conditions for participants to work naturally and give honest feedback.

A session may proceed in the following sequence:

1. Introduce objectives, scope, timing, and logging methods.
2. Confirm participants have the right roles and required permissions.
3. Verify accounts, environment, devices, and data.
4. Assign tasks or scenarios in understandable language.
5. Observe without excessive guidance.
6. Ask participants to explain what they expected and what they observed.
7. Record discrepancies, evidence, and impact levels.
8. Summarize findings, confirm understanding, and outline next steps.

### 8.1. Neutral Questions

Recommended questions:

- "What work are you trying to complete?"
- "What do you expect to happen at this step?"
- "What information helps you decide the next step?"
- "Is there anything making you pause or ask someone else?"
- "In real work, how do you handle this case?"
- "If this result appeared during a normal workday, what would the impact be?"

Avoid leading questions such as "Do you find this feature more convenient?" or "You agree the workflow is right, don't you?". Such questions can produce biased feedback.

### 8.2. Recording Evidence

Each finding should include:

- Session ID and related scenario.
- User role, without necessarily recording personal identity if unneeded.
- Version, environment, device, and timestamp.
- Initial conditions and data.
- Actions taken.
- Expected and actual outcomes.
- Screenshots, logs, or reference IDs if appropriate and safe.
- Impact on work and priority level.
- Initial classification and assigned handler.

Evidence must be sufficient for the team to reproduce and evaluate, without collecting personal information or sensitive content beyond UAT purposes.

## 9. Handling UAT by Environment and Usage Conditions

### 9.1. Device and Browser Differences

If actual users work across multiple devices, UAT must select representative devices based on usage and risk. For example, an internal app running mainly on counter PCs can prioritize counter browsers and resolutions; a customer app may also require mobile devices and common screen sizes.

Do not let participants use a device convenient for the project team if that device does not represent the real working environment.

### 9.2. Network and Location

For products used across branches or regions with varying network quality, connection conditions must be considered. Sessions can be held at representative locations, or latency, interruptions, and constrained bandwidth can be simulated in the test environment.

Testing only on a high-speed internal network risks missing synchronization, timeout, or connection-loss issues encountered by real users.

### 9.3. Language, Time Zones, and Local Processes

Products serving multiple regions must verify date/time formats, currencies, numbers, languages, notifications, and local business rules. Participants need to understand local processes and be able to confirm appropriate content.

### 9.4. Accessibility

If the product serves users with diverse accessibility needs, choose appropriate activities and participants. Task-based UAT can be combined with keyboard navigation, screen readers, content magnification, or other assistive technologies. Accessibility specialists can evaluate technical standards; real users help confirm task completion in their context.

## 10. When to Use a Pilot or Controlled Production Environment?

Some behaviors can only be fully evaluated when the product interacts with data, devices, workflows, and people under real conditions. In such cases, a pilot may be more suitable than pure staging sessions.

A pilot requires:

- Clear objectives and scope.
- Limited user group, location, or transactions.
- Approval from the business owner and necessary parties.
- Controlled data and access permissions.
- Support staff and incident reporting channel.
- Monitoring metrics and stop thresholds.
- Plan to disable the feature, revert to the old workflow, or recover.
- Criteria to expand after evidence is gathered.

Controlled production is not the default choice. Use it only when other environments cannot produce sufficiently reliable evidence and risks are managed. If real transactions, real notifications, or real data are involved, limit impact and ensure reconciliation capability.

### 10.1. Example Pilot Criteria

An internal request management system is deployed to one branch first. The team may define:

- Only staff of that branch have the feature enabled.
- Every newly created request has a tracking ID and can be reconciled.
- Request creation success rate must stay within the agreed threshold.
- No critical defects in access permissions or data loss.
- Staff can complete primary tasks without unapproved off-system workarounds.
- Can revert to the old workflow if incidents exceed thresholds.
- Business owner reviews results before expanding to the next branch.

Specific thresholds must be determined by the project based on impact severity and workload volume.

## 11. Practical Example: UAT for an Expense Approval System

An organization replaces an email-based expense approval process with a request management application. Roles include staff submitting requests, approving managers, finance staff reconciling, and administrators configuring limits.

### 11.1. Selecting Participants

- Staff who frequently submit travel expense requests.
- Managers accountable for approving within spending limits.
- Finance staff handling reconciliation and exceptions.
- Administrators configuring roles and policies.
- Several new users to evaluate understandability of instructions.

### 11.2. Selecting Activities

| Activity | Objective |
|---|---|
| Business scenarios | Confirm the workflow to create, submit, approve, reject, and complete requests. |
| Role-based UAT | Confirm staff, managers, and finance only see and act within their permissions. |
| Data reconciliation | Compare amounts, limits, statuses, and reports against agreed rules. |
| Exploratory sessions | Find exception cases such as requests missing receipts, exceeding limits, or absent approvers. |
| Single-unit pilot | Confirm workflow across real work shifts and network conditions. |

### 11.3. Selecting Environments

The initial phase uses staging with representative synthetic data and role-based accounts. Email integration is replaced with a sandbox to confirm notification content. Once staging criteria pass, a limited pilot is run in one unit with approved permissions and data.

### 11.4. Evaluating Results

UAT does not merely ask whether the app runs. The team needs to confirm:

- Can staff submit the right request type and know what status the dossier is in?
- Do managers see enough information to make decisions?
- Are spending limit rules and approval hierarchies applied correctly?
- Can finance reconcile figures and locate supporting documents?
- When an approver is absent, does the workflow have an approved handling method?
- Do users need additional guidance or UI changes?

If the app works correctly yet the new workflow requires an unagreed approval step, that is a business issue requiring a decision. If the system lets staff approve their own requests in violation of policy, that is a critical defect or risk that must be resolved before acceptance.

## 12. Synthesizing Results and Acceptance Decisions

At the end of UAT, the team must synthesize evidence by scope, role, and impact level. Do not merely write "UAT pass" if scenarios went unexecuted, the environment had discrepancies, or defects remain open.

The report should include:

- Evaluated scope, version, and environment.
- Participating roles and user groups.
- Scenarios and tasks executed.
- Passed, failed, and unexecuted results.
- Defects, improvement requests, environment issues, and training needs.
- Severity and business impact.
- Residual risks, mitigation measures, and acceptors.
- Differences between UAT and production environments.
- Recommendation to accept, conditionally accept, or not yet accept.

### 12.1. Decision Statuses

| Decision | When Appropriate | Conditions to Record |
|---|---|---|
| Accept | Important criteria pass, no blocking defects remain, and residual risks are within allowable limits. | Evidence, tested scope, and approver. |
| Conditionally accept | Limited issues remain with clear mitigations, owners, and resolution deadlines. | Exceptions, risks, usage restrictions, monitoring conditions, and deadlines. |
| Do not accept | Defects or missing evidence affect business goals or risks are unacceptable. | Issues to resolve, re-testing, and conditions for re-evaluation. |
| Defer decision | Environment, data, or participants are insufficient for a valid evaluation. | Missing conditions, accountable person, and reschedule date. |

Acceptance authority belongs to the person or role designated by the organization, typically the business owner or authorized representative. The UAT facilitator synthesizes evidence and recommendations; they do not replace the person accountable for accepting risk.

## 13. Common Mistakes

- **Inviting only managers:** overlooks how people directly doing the work use the product.
- **Testing only happy paths:** misses exceptions, handoffs, rejections, cancellations, and bad-data handling.
- **Using overly detailed scripts:** participants merely follow instructions without revealing gaps in understanding or doing the work.
- **Using an environment too different from production:** results fail to reflect real configuration, permissions, integrations, or usage conditions.
- **Using unrepresentative data:** edge cases and realistic volumes are not evaluated.
- **Letting the facilitator lead answers:** feedback becomes biased and hides problems.
- **Mixing defects with improvement requests:** distorts priority levels and acceptance decisions.
- **Treating UAT as a substitute for technical testing:** users are not responsible for verifying all security, performance, or technical integrity attributes.
- **Not defining criteria before sessions:** the team argues over outcomes after observing them instead of relying on agreements.
- **Not documenting environment differences:** a passing session in staging may not be sufficient evidence for production.
- **Lack of clear decisions and approvers:** UAT results fail to translate into accountable release decisions.

## 14. Checklist Before Organizing UAT

- [ ] Acceptance objectives and release scope are defined.
- [ ] Participants represent affected roles and user groups.
- [ ] Both business operators and exception handlers are included where needed.
- [ ] Selected activities match the questions needing verification.
- [ ] Scenarios and tasks use business language with clear expected outcomes.
- [ ] Pass criteria, stop conditions, and decision authority are agreed upon.
- [ ] Environment, configuration, integrations, devices, and network are sufficiently representative.
- [ ] Test data is safe, representative, and reproducible.
- [ ] Participant accounts, permissions, and support are ready.
- [ ] A method exists to record feedback and evidence without collecting unnecessary data.
- [ ] A process exists to categorize defects, improvements, environment issues, and training needs.
- [ ] A pilot, monitoring, and recovery plan exists if a live environment must be used.
- [ ] A report template and authorized approver are in place.

## Conclusion

UAT is valuable when participants accurately represent real work, chosen activities match acceptance goals, and the environment is representative enough to produce reliable evidence. Select business scenarios, tasks, exploration, walkthroughs, reconciliation, or pilots based on risks and decisions to be made. Prepare users, data, devices, permissions, and criteria before the session; clearly record defects, improvements, limitations, and residual risks. Acceptance decisions must rest on evidence and be owned by an authorized person.
