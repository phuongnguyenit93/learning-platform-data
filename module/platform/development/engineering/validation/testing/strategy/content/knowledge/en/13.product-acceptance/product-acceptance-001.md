# Identifying User Need Representatives and Acceptance Authority

In the `VALIDATION_TESTING_STRATEGY` testing strategy, the product acceptance decision must be based on two distinct conditions: the team has properly understood the needs of those who will use or be affected by the product, and the authorized person has reviewed the evidence to decide whether the product can be accepted. Therefore, it is necessary to clearly identify **who represents user needs** and **who holds acceptance authority** before organizing acceptance testing.

These two roles may be filled by the same person in a small project, but they usually belong to different people. A direct end user may understand daily work thoroughly yet have no authority to sign contractual acceptance. A customer representative may be authorized to grant acceptance yet not directly perform every task. If the team confuses these two roles, the product may be accepted even though the needs of an important user group have not been verified, or test results may be disputed because the signatory lacked authority.

## 1. Distinguishing Need Representatives and Acceptance Authority

### User Need Representative

A user need representative (user representative) is someone who provides an informed perspective on the work, goals, pain points, conditions, and expectations of one or more user groups. They help the development team understand what the product needs to support in practice.

A representative may be:

- An experienced direct user who performs the work.
- A business expert or key staff member who understands the workflow and exception cases.
- A representative of a specific user group, branch, region, or role.
- A product owner or business analyst responsible for synthesizing and clarifying needs.
- A customer support, operations, or partner representative, when they understand the product's impact on related work.

A representative is not necessarily the highest-level manager. A manager may understand objectives and policies, but the staff directly performing the tasks know the difficult steps, how exceptions are handled, and the constraints of the working environment. For products serving multiple groups, multiple representatives are usually needed rather than a single person.

### Acceptance Authority

An acceptance authority is an individual or role granted the authority to make the formal decision that a product, release, or delivery scope meets the agreed acceptance conditions.

Depending on the context, this person may be:

- A customer representative specified in the contract or acceptance agreement.
- A product owner accountable for product outcomes and authorized by the organization.
- A business owner or sponsor with authority to approve outcomes.
- An approval board or group if the decision requires multiple functions to participate together.

Acceptance authority must be established through appropriate regulations, contracts, delegation mechanisms, or governance decisions. This authority should not be inferred merely from job title, meeting attendance, or the fact that someone submitted feedback.

### The Two Roles May Overlap but Are Not Identical

| Aspect | User Need Representative | Acceptance Authority |
|---|---|---|
| Primary responsibility | Help identify and confirm needs, work, context, and expectations | Make acceptance decisions based on criteria and evidence |
| Perspective | Actual work and experience of the represented user group | Product goals, commitments, scope, and acceptable risk level |
| Typical activities | Interviews, workflow reviews, prototype testing, task execution, UAT feedback | Reviewing results, confirming acceptance conditions, accepting or rejecting, recording exceptions |
| Evidence contributed | Usage scenarios, observations, feedback, issues, and business criteria | Decision record, criteria confirmation, approval, or rejection rationale |
| Limitations | May lack authority to sign acceptance or accept risks | May not directly understand every operational detail of each user group |

A user representative may advise that the product is not yet suitable; the acceptance authority must review that feedback alongside the agreed criteria. Conversely, an authorized person signing acceptance does not by itself prove that every user group has a good experience. Sufficiently reliable representative evidence is needed to support the decision.

## 2. Why Must the Right Participants Be Identified?

Choosing the wrong participants can cause the team to gather unrepresentative information, miss needs, or make decisions beyond their authority.

Common risks include:

- Asking only managers or sponsors, thereby overlooking the difficulties of direct operators.
- Inviting only frequent users, thereby missing issues faced by inexperienced users or those who only use the product in special situations.
- Inviting only one department, when the product affects multiple roles or units.
- Using one person to represent all groups without verifying whether they understand each group's work.
- Letting test executors declare acceptance on behalf of the customer or business owner.
- Having many people give opinions while no one is assigned final decision-making authority.
- Failing to provide the acceptance authority with criteria, evidence, testing limitations, or residual risks.

Identifying the right people helps the team distinguish individual feedback from shared needs, spot conflicts between groups, clarify criteria before testing, and avoid disputes at handover time.

## 3. Identifying User Groups and Stakeholders

Before selecting representatives, map out those who use, receive outputs from, or are affected by the product. Do not only look at who logs into the application; a workflow can affect approvers, notification recipients, support staff, operations teams, end customers, and partners.

### Grouping by Work and Context

Groups can be categorized by:

- **Role:** creator, viewer, approver, administrator, support agent, or operator.
- **Task:** primary work, secondary work, exception handling, and high-consequence tasks.
- **Frequency:** daily, occasional, seasonal, or incident-only use.
- **Experience:** novice, proficient, business expert, and users needing assistance.
- **Environment:** office, field, mobile device, weak network, multiple shifts, or multiple time zones.
- **Accessibility characteristics:** assistive devices, accessibility needs, languages, and different operating conditions.
- **Impact level:** direct users, output recipients, risk managers, and those accountable when the workflow fails.

These groups do not necessarily form mutually exclusive segments. One person may hold multiple roles; one role may include several types of users. The goal is to identify differences that could change requirements or acceptance outcomes.

### Identifying Who Needs to Be Represented

For each group, document their work, needs, decisions they make, problems if the product fails, and evidence that needs to be collected. Prioritize groups with critical tasks, high frequency, major risks, or distinct usage conditions.

| Stakeholder Group | What Needs to Be Understood or Confirmed | Suitable Representatives May Be |
|---|---|---|
| Direct users | Can primary tasks and exceptions be completed? | People performing daily work, with diverse experience levels |
| Business owners | Do workflows and outcomes meet business objectives? | Designated process owners or business experts |
| Customer or commissioning unit | Does the delivery scope meet commitments? | Designated customer representative |
| Operations and support | Can the product be operated, monitored, and supported? | Operations, help desk, or system administration representatives |
| Security and compliance | Are mandatory control conditions met? | Security, privacy, or compliance leads |
| Users with diverse accessibility needs | Are workflows usable under their conditions? | Actual users or specialists with accessibility experience |
| Integration partners | Do data exchange and coordinated workflows work properly? | Partner technical or business points of contact |

Not every project needs all groups. Select groups based on the product's scope, impact, and obligations; if a group is excluded from validation activities, document the reason and associated risks.

## 4. Criteria for Selecting User Need Representatives

Someone with a suitable job title is not necessarily a good representative. Evaluate their ability to accurately reflect the work and diversity within the group they represent.

### Understand the Actual Work

Representatives should directly perform the work or have reliable evidence of the workflow. They need to understand the main steps, exceptions, bottlenecks, related tools, and consequences when errors occur. If they only know the workflow on paper, supplement with observation of actual users.

### Represent the Right Scope

Specify which role, location, customer segment, or task type the person represents. Avoid claiming that one person represents "all users" when they only have experience in one environment or segment.

### Ability to Provide Specific Feedback

A good representative can describe situations, data, conditions, and expected outcomes; distinguish mandatory requirements from preferences; give concrete examples; and explain why an issue affects their work. Feedback such as "the UI is bad" needs to be clarified with the task, the step causing difficulty, and the observable consequence.

### Sufficient Time and Authority to Participate

Representatives need allocated time for interviews, reviews, testing, and feedback. Their managers should be aware and support their participation. If they cannot attend key milestones, a backup person and an information handover process are needed.

### Minimize Bias

Do not select only people who always agree with the development team or are close to the decision-maker. Include diverse perspectives, including dissenting feedback. For large or distributed groups, combine multiple representatives and observational data to avoid relying on a single individual's opinion.

## 5. Selecting Representatives Based on Risk and Diversity

It is not always possible to invite all users to participate. The participant sample must reflect situations likely to change the design or the acceptance decision.

Prioritize:

- People performing tasks with high consequences if done wrong.
- Users with high frequency and high workload volume.
- New or inexperienced users if the product must be approachable for this group.
- Groups working in distinct environments such as the field, legacy devices, or unstable networks.
- Users with different accessibility needs or interaction methods.
- Underrepresented groups that are significantly affected by the product.
- People handling exceptions, complaints, refunds, or recovery situations.

For example, a warehouse management application is used by receiving clerks, inventory counters, warehouse managers, and the accounting department. Inviting only warehouse managers is not enough to confirm barcode scanning, quantity entry, shortage handling, or working offline. Representatives must be selected to cover these tasks and conditions.

### Checking Representativeness

Before starting, cross-check the participant list against the user group map:

- Which groups have participants and which do not?
- Do participants actually perform the tasks in scope?
- Are both normal and exception scenarios adequately covered?
- Are there significant differences in experience, devices, locations, or accessibility?
- Could any omitted group change the acceptance decision?

There is no single fixed sample size suitable for all activities. Exploratory interviews, qualitative usability testing, quantitative surveys, and contractual acceptance have different goals. Choose the number of participants and sampling method based on the questions, diversity, risk level, and required confidence; do not claim statistically representative results if the sampling method does not support that conclusion.

## 6. Identifying the Acceptance Authority

The acceptance authority must be identified before conducting acceptance testing, ideally during requirements clarification and scope agreement. This ensures the team knows who approves criteria, who reviews evidence, and who makes the final decision.

### Basis for Establishing Authority

Acceptance authority may be established from:

- Contracts, statements of work, or acceptance agreements.
- Product governance charters or internal approval processes.
- Written delegation decisions.
- Product owner or business owner roles recognized by the organization.
- Safety, security, compliance, or operational regulations requiring approval by a specialized role.

If there are multiple approval levels, define the decision scope of each level. For example, the business owner confirms the workflow, the customer representative accepts contractual delivery, and the operations lead confirms conditions for putting the service into operation. One role does not automatically replace another role's authority.

### Clearly Defining the Scope of Authority

For the acceptance authority, clarify:

- Which product, feature, release, or portion of scope are they authorized to accept?
- Do they have authority to grant conditional acceptance or accept exceptions?
- Which criteria are mandatory and non-waivable?
- When residual risk exists, who has authority to approve it and under what process?
- If the authorized person is absent, who is the delegate/backup?
- Where is the decision recorded, and is a physical or electronic signature required?

Do not let the project team assume someone has authority simply because they attend acceptance meetings. If authority is unclear, clarify it with the owner of the contract or governance process before relying on that signature.

## 7. Distinguishing Test Participants, Proposers, and Decision-Makers

An acceptance process typically involves multiple roles. Separating roles helps avoid conflicts of interest and ensures decision-makers receive appropriate information.

| Role | Typical Responsibilities | Has Acceptance Authority? |
|---|---|---|
| User representative | Perform tasks, describe needs, provide feedback on suitability | Not by default; only when explicitly delegated |
| Tester/QA | Design and execute tests, report evidence and limitations | Not by default; usually advises on test quality |
| Business analyst | Clarify requirements, rules, and criteria traceability | Per assigned authority; not by default |
| Product owner/business owner | Prioritize needs, confirm product value and criteria | May have it, if authorized by the organization |
| Customer representative | Confirm delivery scope and customer obligations | May have it, per contract or delegation |
| Operations | Review deployability, monitoring, support, and recovery | May have approval authority for operational conditions or blocking authority per policy |
| Security/compliance | Review controls and specialized obligations | May have approval or veto authority within defined scope |
| Project manager/release manager | Coordinate schedule, risks, resources, and release decisions | Does not hold business acceptance authority by default |

Testers are responsible for presenting results truthfully, including unexecuted tests, open defects, environmental conditions, and evidence limitations. Testers should not decide on behalf of users that the product meets needs, nor assume authority to accept risks unless delegated.

## 8. Establishing a Responsibility and Decision Matrix

A responsibility matrix helps everyone know who executes, who is ultimately accountable, who must be consulted, and who must be informed. RACI or an equivalent authorization table may be used.

Illustrative example:

| Activity | User Representative | QA/Test Lead | Product Owner | Authorized Customer Representative | Operations/Security |
|---|---|---|---|---|---|
| Identify user groups and tasks | C | R | A | C | C |
| Clarify business acceptance criteria | C | C | A/R | C | C |
| Design and execute tests | C | A/R | C | I | C |
| Confirm experience and tasks | R | C | A | C | I |
| Consolidate evidence and risks | C | R | A | I | C |
| Make delivery acceptance decision | C | C | C | A/R | C or A per scope |
| Confirm operational/security conditions | I | C | C | I | A/R within specialized scope |

Notation: **R** (Responsible) is the person doing the work; **A** (Accountable) is the person ultimately accountable or holding decision authority; **C** (Consulted) is the person consulted; **I** (Informed) is the person informed. This table is only an example. Each activity should have one clear A point of contact; actual approval authority must follow the organization's contracts and regulations.

If a board holds collective acceptance authority, specify its composition, quorum requirements, voting method, disagreement handling, and minute-taker. Avoid listing multiple people as A without explaining the decision mechanism.

## 9. Connecting User Representatives with Acceptance Criteria

Need representatives must participate from the time requirements are formed, not merely show up at the final UAT session. They help translate actual work into observable scenarios, data, and outcomes.

A good acceptance criterion should describe:

- User role and task objective.
- Preconditions before starting.
- Data and usage context.
- Action or flow to be executed.
- Expected outcomes and exceptions.
- Relevant quality conditions such as timing, accessibility, accuracy, or error messages.
- Evidence and how pass/fail is determined.

For example, the requirement "warehouse staff can confirm receiving slips" is too general. It can be clarified into:

> When staff with Warehouse A permissions open an assigned receiving slip, they can verify item codes, quantities, and units, then confirm the slip. The system displays a clear result, records the confirmer, and updates inventory only once. Staff belonging to Warehouse B or users without confirmation permission cannot perform this action.

Warehouse staff representatives need to confirm the scenario reflects real work; the business owner clarifies rules; QA designs checks; the acceptance authority confirms the criteria and what evidence is sufficient for a decision.

### Distinguishing Feedback, Change Requests, and Pass Criteria

Not every user suggestion automatically becomes a mandatory requirement. The team needs to record the feedback source, rationale, impact, and who prioritizes it. If feedback changes scope or acceptance criteria, update the documentation and assess impact before concluding testing.

Similarly, a criterion agreed upon by users does not mean the product has passed. The scenario must be executed, results recorded, and checked against criteria. Representatives' opinions provide context; test evidence confirms behavior; the authorized person makes the decision per the process.

## 10. Organizing Acceptance Testing and Decision-Making

A clear acceptance process may consist of the following steps:

### Step 1: Confirm Participants and Authority

List user groups, representatives, backups, test executors, reviewers, and acceptance authorities. Clearly record representation scope and source of delegation.

### Step 2: Agree on Scope and Criteria

Define features, workflows, versions, environments, data, preconditions, mandatory criteria, desirable criteria, and out-of-scope cases. Clarify which conditions cannot be waived.

### Step 3: Prepare Scenarios and Environment

Ensure scenarios reflect real tasks, accounts have the right roles, data is safe, and devices and environments are suitable. Instruct participants on how to report defects and record observations without steering them toward a desired outcome.

### Step 4: Execute and Record Evidence

User representatives perform tasks or evaluate the prototype/product. QA records results, failed steps, defects, data, timing, environment, and feedback. Distinguish reproducible defects from opinions or suggestions requiring further analysis.

### Step 5: Evaluate Criteria and Risks

Compare each criterion against evidence. Review open defects, impact levels, testing limitations, untested requirements, and residual risks. If there are differences across user groups, do not merge them into one general conclusion without explanation.

### Step 6: Present the Decision to the Right Person

Prepare a summary report containing scope, results, met/unmet criteria, open defects, exceptions, limitations, and recommendations. The acceptance authority reviews and records the decision: accept, reject, or conditionally accept if the process permits.

### Step 7: Track Conditions and Post-Decision Actions

If conditionally accepted, record the conditions, accountable person, deadline, verification method, and consequences if not completed. If rejected, record the reason, remediation requirements, and criteria to re-test. The decision must be stored in a traceable location.

## 11. Conditional Acceptance and Handling Disagreements

Some organizations allow conditional acceptance when remaining issues do not block usage or have mitigation measures. This form is only valid when permitted by process, contract, and authority.

A conditional acceptance decision must record:

- Unmet criteria or issues.
- Impact and residual risks.
- Rationale for continuing acceptance within the defined scope.
- Mitigation measures or usage restrictions.
- Person with authority to accept the risk.
- Person responsible for remediation and deadline.
- Conditions triggering re-evaluation, suspension of use, or rollback.

Conditional acceptance must not be used to bypass legal, safety, security requirements, or non-waivable criteria. If there is debate over risk, escalate to the authorized level per the process; testers or user representatives do not unilaterally grant exceptions.

### When User Groups Have Conflicting Needs

For example, warehouse staff want fewer operational steps, while the control department requires dual confirmation for high-value transactions. This is not merely a UI debate; it involves productivity and risk control. The team needs to:

1. Record the needs and consequences for each side.
2. Identify mandatory obligations or controls.
3. Use prototypes or trials to compare options.
4. Assess risks, costs, and impact on groups.
5. Present to the decision authority to choose an option and record the rationale.

Do not pick the opinion of a higher-ranking person while ignoring usage evidence. Nor should one user group be allowed to unilaterally waive mandatory controls merely for operational convenience.

## 12. End-to-End Example: Accepting a Warehouse Management Application

Suppose an organization deploys an inbound, outbound, and inventory counting application across multiple warehouses. Users include warehouse staff, shift supervisors, warehouse accountants, and operations. This delivery needs to confirm the receiving workflow, confirmation permissions, and ability to work during network interruptions.

### Selecting Need Representatives

- Invite both experienced receiving clerks and new staff to perform barcode scanning, quantity entry, and shortage handling.
- Invite shift supervisors to confirm approval flows and discrepancy handling.
- Invite warehouse accountants to check reports and reconciliation.
- Invite operations to evaluate alerts, data synchronization, and supportability during connection loss.
- If the app runs on handheld devices or in weak network environments, select people who work under those conditions to test.

Each representative has a clearly recorded scope: for instance, receiving clerks represent receiving tasks at warehouses with barcode scanners; they do not inherently represent accounting workflows or all locations.

### Identifying the Acceptance Authority

Suppose the contract specifies that the designated customer representative signs acceptance. The product owner is responsible for confirming product value and scope; the operations lead confirms support conditions; security confirms controls within its specialized scope. The final acceptance signatory is the customer representative under contractual delegation, after receiving the mandatory confirmations.

### Criteria and Evidence

| Criterion | Perspective Provider | Evidence | Reviewer/Decision-Maker |
|---|---|---|---|
| Receiving clerks complete the receiving workflow correctly | Representative warehouse staff | Task observation, slip results, and inventory data | Business owner/Product owner |
| Only authorized personnel confirm slips | Shift supervisors and authorization specialist | Valid/invalid role tests, logs, and data state | Business owner and security per scope |
| Quantities and units are recorded accurately | Warehouse staff, warehouse accountants | Boundary data scenarios and reconciliation | Business owner |
| System handles disconnection per rules | Field staff, operations | Network loss testing, resync, and duplicate checks | Operations and Product owner |
| Delivery scope meets contract | Customer representative | Test report, open defects, and criteria matrix | Customer representative authorized to sign acceptance |

### Making the Decision

Suppose receiving and permission flows pass, but offline sync testing is only completed on one device type. The report must clearly state the scope of devices tested and what lacks evidence. The acceptance authority reviews the risks, deployment conditions, and support commitments before deciding. If conditional acceptance is permitted, record device restrictions, mitigation measures, deadline for additional testing, and accountable person. If this is a mandatory contractual criterion, it cannot be waived with a generic note.

## 13. Acceptance Decision Evidence and Records

Records must be sufficient for someone not directly involved to understand who confirmed what and on what basis the decision was made.

A record package may include:

- List of user groups, representatives, and representation scope.
- Roles, source of delegation, and acceptance authorities.
- Product version, delivery scope, and test environment.
- Agreed acceptance criteria and change history.
- Scenarios, data, results, defects, and participant feedback.
- Test report, evidence limitations, and residual risks.
- Decision record: accepted, rejected, or conditionally accepted.
- Exceptions, approvers, actions, deadlines, and completion evidence.

User feedback may contain personal information or sensitive business data. Store only necessary information, control access, mask identifying data where appropriate, and comply with retention policies. When quoting opinions, provide enough context so as not to distort the participant's meaning.

## 14. Common Mistakes

**Choosing a manager as the sole representative.** Managers may understand goals but do not know every operational difficulty. Include people directly doing the work and groups with different usage conditions.

**Treating one active user as representative of all.** Differences in experience, devices, frequency, and context can create different needs. Clearly document representation scope and add participants when needed.

**Inviting users only at the end of the project.** By then, discovering misunderstood needs can cause major rework. Involve representatives from requirements clarification, prototype reviews, and criteria definition.

**Letting UAT participants automatically become acceptance signatories.** Test executors provide evidence and feedback; signing authority must come from a contract or explicit delegation.

**Not identifying the final decision-maker.** Collecting many opinions without a mechanism to resolve disagreements delays or causes disputes over decisions. Appoint the authority and backup process early.

**Treating a signature as the sole evidence of quality.** A signature records a decision; it does not replace test results, user feedback, criteria, and risks. Signatories must be provided with complete records.

**Failing to distinguish opinions, requirements, and pass criteria.** Opinions need analysis; requirements need prioritization and approval; pass criteria require verification results. Mixing them causes uncontrolled scope changes.

**Accepting exceptions without proper authority.** Unauthorized individuals may agree on usability, but cannot waive contractual obligations or mandatory controls. Escalate to the authorized person per process.

**Failing to record representation scope and omitted group risks.** Reporting "users confirmed" is too vague. State which groups participated, which did not, which tasks were tried, and the limits of the conclusion.

## 15. Checklist for Identifying Representatives and Acceptance Authority

At project start:

- [ ] Mapped user groups and affected stakeholders.
- [ ] Identified tasks, context, frequency, and risks for each group.
- [ ] Each representative has a clear representation scope and appropriate practical understanding.
- [ ] Underrepresented groups or those with distinct usage conditions have been considered.
- [ ] Backup personnel or a continuation plan exists when representatives cannot participate.

Before acceptance testing:

- [ ] Acceptance authority is established via contract, charter, or delegation.
- [ ] Scope of authority, mandatory criteria, and exception approval rights are clear.
- [ ] Roles of users, QA, Product owner, customer, operations, and control specialists are defined.
- [ ] Acceptance criteria are tied to tasks, conditions, outcomes, and evidence.
- [ ] Decision-makers have agreed on handling defects, disagreements, and conditional acceptance.

At completion:

- [ ] Results and feedback are stored along with participant groups and test context.
- [ ] Confirmed scope and unrepresented groups are clearly stated.
- [ ] Defects, unmet criteria, limitations, and residual risks are reported.
- [ ] The decision is recorded by the proper authorized person and is traceable.
- [ ] Conditions, exceptions, owners, and deadlines are tracked to completion.

## 16. Self-Check

**Scenario 1:** Warehouse staff directly test the app and confirm the receiving operation is suitable. They are the user need representatives for that task. If the contract specifies that the customer's operations director signs acceptance, warehouse staff do not automatically have authority to sign on their behalf.

**Scenario 2:** The Product owner is delegated acceptance authority for the feature, but no user representative has tested the actual flow yet. Decision authority is clear, but evidence of fitness for the work is missing. User representatives or appropriate usage evidence must be added before concluding.

**Scenario 3:** A customer representative signs acceptance despite an open security defect violating a non-waivable mandatory criterion. That signature does not automatically make the violation acceptable. It must be handled according to security processes and designated authority.

**Scenario 4:** Office users confirm the app is easy to use, but field staff using legacy devices and weak networks cannot complete tasks. Results from the office group do not represent the field context. Missing user groups and test conditions must be added, followed by an impact assessment.

**Scenario 5:** Three groups propose different priorities and disagree on a rule. The team needs to record each side's impact, identify mandatory obligations, test options if possible, and escalate the decision to the authorized person. Majority opinion or highest job title should not be used as the sole basis.

When preparing for product acceptance, ask yourself: **who truly understands the work and represents which user group, who is authorized to decide, and what evidence will that person rely on?** If these three questions do not have clear answers, the acceptance process still has gaps in representation or authority.

## Conclusion

User need representatives help the team understand the work and evaluate the product in real-world contexts; the acceptance authority makes formal decisions based on criteria, evidence, and scope of authority. The two roles may overlap but must be identified separately, alongside represented user groups, test participants, reviewers, and decision-makers. When authority, criteria, evidence, and exception handling are agreed upon early, acceptance decisions become transparent, traceable, and better reflective of actual needs.
