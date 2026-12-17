# Role-based training

Accounting staff process transactions and financial data; software engineers design, test, and deploy code; system administrators hold privileges to change configurations; human resources handles hiring and offboarding; managers approve access and resources. These groups face different risks and need to perform different secure behaviors. A general course can help everyone understand basic principles, but it is not enough to prepare each group for specialized duties.

**Role-based training** is the design and delivery of learning activities based on the tasks, responsibilities, privileges, exposure levels, and required competencies of each role group. The program defines what learners need to know, which actions they must be able to perform, in what situations, and what evidence demonstrates they can perform them securely.

In SECURITY_GOVERNANCE_RISK, role-based training helps translate policies, controls, and risk governance responsibilities into concrete capabilities. Content should align with the assets, processes, and risks each role manages; combine knowledge with practice; assess real-world applicability; and be updated when tasks, technologies, or obligations change.

## 1. What is role-based training?

Role-based training starts with the question: "Which tasks must the person performing this job execute securely?" rather than only asking "Which topics does everyone need to study?" Roles can be defined by function, privileges, managed assets, data types, processes, and potential impact if errors occur.

Examples:

- Finance staff need to know how to verify payee account changes and protect transaction data.
- Developers need to know how to handle secrets, check dependencies, review code, and prevent sensitive data from leaking into logs.
- Cloud administrators need to know how to use privileged access, control configurations, and respond when public resources are detected.
- Managers need to know how to approve access, handle exceptions, and escalate risks beyond their authority.
- HR staff need to know how to protect employee records and trigger access revocation workflows on leaver events.

### Role-based training is more than grouping courses

A program must establish a clear link between roles, tasks, risks, competency objectives, content, assessment methods, and maintenance requirements. Dividing learners by department while giving everyone the same content does not automatically constitute role-based training.

### Roles can overlap

One person may simultaneously serve as a manager, a data owner, and an access approver. In such cases, both shared competencies and specialized competencies must be identified to avoid missing responsibilities caused by overlapping roles.

## 2. Distinguishing awareness, training, and competency

| Concept | Objective | Typical evidence |
|---|---|---|
| Awareness | Recognize risks and know where to find guidance | Identifying scenarios, knowing reporting channels |
| Training | Learn knowledge and practice skills required for tasks | Completing lessons, exercises, or simulations |
| Competency | Ability to perform tasks meeting criteria in a work context | Practical observation, assessment results, and work evidence |

Completing a course does not automatically prove competency. An administrator may correctly answer questions about MFA yet still not know how to grant JIT access or revoke permissions after a support session. Programs must evaluate knowledge, skills, and practical application.

## 3. Why is role-based training needed?

Risks arise from different tasks and privileges. Role-based training helps:

- Focus on actual risks that learners can create or control.
- Avoid overly broad content that is hard to remember and barely relevant.
- Develop practical skills rather than merely memorizing terminology.
- Clarify responsibilities and authority.
- Support compliance with policies, contracts, and obligations.
- Reduce recurring errors in critical processes.
- Increase the ability to identify, report, and respond to incidents.
- Produce competency evidence for sensitive roles.
- Support onboarding, role transitions, and technology changes.

Role-based training also helps organizations prioritize resources: roles with privileged access or handling sensitive data generally require deeper hands-on practice than groups using standard services.

## 4. Program design principles

### Risk-based

Training content and depth should be based on the role's risks, exposure levels, impact, and control requirements.

### Task-aligned

Learning objectives should describe on-the-job actions, such as "verify payment account change requests via an independent channel," rather than only "understand social engineering."

### Tiered competencies

Define foundational, proficient, and advanced competency levels depending on privileges and responsibilities. Do not require every role to reach the same technical depth.

### Practice in a safe context

Use appropriate scenarios, labs, tabletops, and simulations. Practice environments must protect data, avoid impacting live systems, and include remediation guidance.

### Measure applicability

Assessment should not stop at multiple-choice questions. Operations, decisions, and output quality must be observed.

### Update with changes

When technologies, processes, obligations, or threats change, identify which roles are affected and update corresponding content.

## 5. Training needs analysis

Training needs analysis (TNA) identifies gaps between current competencies and required competencies. This is a critical step to avoid deploying courses that fail to address root causes.

### Information sources

- SERVICE_NAME and governance objectives of the module.
- Risk register, KRIs, and recorded incidents.
- Audit results and control assessments.
- Policies, processes, and responsibility matrices.
- Job descriptions and access permissions.
- BIA, asset inventory, and data classification.
- System, technology, and vendor changes.
- Feedback from managers and practitioners.
- Previous training, assessment, and observation results.

### TNA questions

- Which risk-relevant tasks does the role perform?
- Which assets do they have access to or handle?
- What are common errors and their consequences?
- Which controls require the operator to be competent?
- Which knowledge or skills are missing?
- Could the issue stem from tools, processes, or resources rather than lack of training?
- What evidence is needed to demonstrate competency?
- When does competency need to be reassessed?

### Distinguishing competency gaps from system issues

If employees send data through the wrong channel because the approved platform frequently fails, training alone will not solve the root cause. TNA must examine processes, interfaces, permissions, time constraints, and support availability.

## 6. Building a role taxonomy

A role taxonomy is a way to categorize learner groups by task and risk level. An organization can use the following structure as a starting point:

| Role group | Key responsibilities/risks |
|---|---|
| All employees | Secure use of accounts, devices, and data; identifying and reporting issues |
| Direct managers | Leading by example, approving within authority, and reinforcing behaviors |
| Senior leadership/board | Risk oversight, decision-making, and resource allocation |
| HR and recruiting | Protecting employee records, JML, and sensitive information |
| Finance/procurement | Verifying transactions, vendors, and payment detail changes |
| Data owners | Classification, access approval, sharing, and retention |
| Software development | Secure coding, dependencies, secrets, and releases |
| Operations/IT | Configuration, patching, logging, backup, and change control |
| IAM/PAM administrators | Identities, permissions, privileges, and access reviews |
| SOC/Incident response | Detection, analysis, escalation, and response |
| Cloud/platform/network administrators | Guardrails, networks, workloads, and platform configuration |
| Risk/compliance/internal control | Assessment, tracking, evidence, and escalation |
| Procurement/vendor managers | Assessing and monitoring third-party risks |
| Contractors/partners | Security responsibilities per contract and access scope |

### Defining roles by actual duties

Job titles alone should not be relied upon. Two employees with the same title may have different permissions and responsibilities; one person may belong to multiple groups. Actual duties, effective permissions, and assigned assets should be used to determine learning paths.

### Managing role changes

When the organization restructures, deploys new systems, or changes assignments, the taxonomy must be reviewed so learners do not continue receiving outdated content or miss new requirements.

## 7. Competency framework

A competency framework describes the knowledge, skills, and behaviors required for a role.

### Knowledge

The learner understands relevant concepts, policies, risks, obligations, and processes.

### Skills

The learner can perform operations, analyze scenarios, use tools, and produce evidence.

### Attitudes/behaviors

The learner demonstrates a tendency toward caution, verification, reporting, compliance, and proper collaboration.

### Reference competency levels

| Level | Description |
|---|---|
| 1 – Awareness | Recognizes terminology, risks, and support channels |
| 2 – Guided execution | Completes standard tasks with checklists or supervision |
| 3 – Independent execution | Performs common tasks and handles routine exceptions |
| 4 – Analytical/advanced | Analyzes complex situations, supports others, and proposes improvements |
| 5 – Leading/design | Designs controls, processes, guidance, and competency assessments at the organizational level |

Not every role needs to reach level 5. Target levels should be set based on authority and the impact of incorrect execution.

## 8. Role – risk – competency matrix

The matrix helps link tasks to learning content and evidence.

| Role | Primary risks | Required competencies | Assessment evidence |
|---|---|---|---|
| Finance staff | Payment fraud, data leakage | Independent verification, data protection, reporting | Scenario exercises and verification workflow |
| Managers | Improper access/exception approval | Need assessment, SoD, escalation | Approval decision simulations |
| Developers | Code vulnerabilities and secret exposure | Secure coding, dependencies, threat modeling | Code reviews and labs |
| Sysadmins | Weak configurations, overly broad permissions | Hardening, patching, logging, backup | Configuration labs and practical tests |
| IAM admins | Misprovisioned or lingering access | RBAC, JIT, access review, SoD | Provisioning/revocation labs |
| Incident responders | Delayed detection or mishandling | Triage, evidence handling, escalation | Tabletops and drills |
| Data owners | Improper data sharing | Classification, access decisions, retention | Access approval and data flow exercises |
| Vendor managers | Uncontrolled vendor risks | Due diligence, SLA, monitoring, exit | Vendor dossier analysis |

The matrix needs an owner, version, and review date. When risks or processes change, links between roles and competencies must be updated.

## 9. Setting learning objectives

Learning objectives must describe what the learner can do after the program and the evaluation criteria.

### Insufficiently specific objective

"Understand access rights governance."

### Assessable objective

"Cross-check access requests against job duties, determine least privilege, detect SoD conflicts, and route requests to the appropriate approval level per the authority matrix."

### Use observable verbs

- Identify.
- Classify.
- Verify.
- Cross-check.
- Configure.
- Execute.
- Analyze.
- Document.
- Report.
- Escalate.
- Assess.
- Design.

Avoid using only "know," "understand," or "grasp" without specifying how to demonstrate it.

### SMART

Objectives can reference SMART: Specific, Measurable, Achievable, Relevant, and Time-bound. For example: "After the hands-on session, the administrator can create a JIT request within the approved scope, verify permissions, and revoke them post-session with complete evidence in the lab environment."

## 10. Designing role-based learning paths

A learning path may include the following layers:

1. **Core foundation:** baseline knowledge and behaviors applicable to everyone.
2. **Role-specific foundation:** policies, risks, and responsibilities of the role.
3. **Task practice:** practicing critical tasks.
4. **Scenario assessment:** evaluating scenario handling.
5. **On-the-job reinforcement:** workplace guidance, checklists, and support.
6. **Refresher/update:** updates when risks, technologies, or obligations change.

### Sequencing

Learners need to complete prerequisite knowledge before practicing high-risk tasks. For example, IAM learners need to understand identity, authentication, authorization, and least privilege before practicing privileged access provisioning.

### Personalization

Paths can be adjusted by role, baseline competency level, and assessment results. Learners who have already demonstrated competency may be exempted from foundational content per policy; update content and periodic assessments are still required.

## 11. Core content for each group

### All employees

- Recognizing phishing, impersonation, and social engineering.
- Using MFA and protecting credentials.
- Classifying, storing, and sharing data.
- Protecting devices and remote working.
- Reporting incidents and near misses.
- Using approved tools and services.

### Direct managers

- Risk management responsibilities and authority.
- Approving access requests and checking SoD.
- Managing exceptions and residual risks.
- Responding to incident reports.
- Reinforcing behaviors and a reporting environment.
- Tracking remediation actions.

### Leadership and board

- Risk appetite and oversight responsibilities.
- Material risks and trends.
- Interpreting KRIs, dashboards, and reports.
- Investment, risk acceptance, and escalation decisions.
- Overseeing continuity, vendors, and compliance.
- Crisis response and communication.

### Human resources

- Protecting employee records.
- Handling recruitment and contract data.
- Joiner–Mover–Leaver processes.
- Revoking access and recovering devices.
- Identifying unusual data requests.
- Coordinating on sensitive personnel events.

### Finance and procurement

- Independently verifying payment account changes.
- Recognizing invoice and vendor impersonation.
- Protecting financial data.
- Approving according to segregation of duties.
- Managing vendor information.
- Reporting unusual transactions or requests.

### Developers and DevOps

- Secure coding and threat modeling.
- Dependency and software supply chain management.
- Secret management.
- Code review and pipeline controls.
- Environment segregation.
- Logging, data handling, and security testing.
- Change/release governance.

### IT and system administrators

- Hardening and patch management.
- IAM, MFA, PAM, and JIT.
- Network segmentation.
- Backup/restore and recovery.
- Logging, monitoring, and incident escalation.
- Configuration and change management.

### SOC and incident responders

- Event triage and classification.
- Evidence collection and preservation.
- Log and indicator-of-compromise analysis.
- Escalation and coordination.
- Response playbooks and exercises.
- Documenting decisions and post-incident reports.

### Data owners and privacy roles

- Data classification and inventorying.
- Defining processing purposes and sharing scope.
- Approving access.
- Retention, deletion, and data subject handling per obligations.
- Impact assessment and data incident handling.

### Vendor/procurement managers

- Vendor due diligence and tiering.
- Assessing contracts, SLAs, and obligations.
- Shared responsibility and third-party access rights.
- Monitoring, assurance evidence, and remediation.
- Exit, transition, and access revocation.

## 12. Training methods

Methods should align with objectives and required practice levels.

| Method | Suitable for | Points to note |
|---|---|---|
| Microlearning | Short knowledge refreshers, quick updates | Does not replace complex practice |
| E-learning | Foundational knowledge and standardized content | Must check understanding and applicability |
| Workshop | Analyzing and discussing scenarios | Requires an experienced facilitator |
| Hands-on lab | Configuration, tool, and process skills | Use isolated environments and synthetic data |
| Tabletop exercise | Decision-making, coordination, and escalation | Must document decisions and lessons |
| Simulation | Responding to realistic scenarios | Must be safe, transparent in purpose, and fair |
| Coaching/mentoring | Advanced workplace competency | Requires mentors and observation criteria |
| Job aid/checklist | Supporting repetitive tasks | Must be kept updated and easy to find |

A program can combine multiple methods. For example, engineers learn concepts via e-learning, practice in a lab, and are then assessed through code reviews and release scenarios.

## 13. Designing practical scenarios

Good scenarios reflect decisions learners actually have to make.

### Scenario components

- Context and work objective.
- Learner's role and authority.
- Available information and missing information.
- Risk signals.
- Action options.
- Potential consequences.
- Evaluation criteria.
- Evidence to produce.

### Example scenario

A finance employee receives an urgent request to change the bank account for a familiar vendor. The email has the correct signature and logo, but the sender address is unusual. The learner must verify through an independent channel, avoid using contact details from the suspicious email, record the result, and escalate if signs of impersonation appear.

### Evaluating the decision-making process

Do not grade only the final answer. Evaluate whether the learner identifies signals, gathers information, uses the right channel, stays within authority, and preserves evidence.

## 14. Hands-on training for technical roles

Technical roles require practical environments to test execution capability.

### Labs for developers

- Detecting secrets in code.
- Fixing input validation or authorization flaws in safe examples.
- Reviewing dependencies and scan results.
- Designing authentication and authorization flows.
- Creating pull requests and resolving findings.
- Verifying logs do not contain sensitive data.

### Labs for administrators

- Granting role-based and time-bound access.
- Checking effective permissions and SoD.
- Applying hardening baselines.
- Remediating configuration drift.
- Verifying backup/restore in a lab environment.
- Recording changes and evidence.

### Labs for SOC/incident response

- Triaging alerts and determining severity.
- Correlating events.
- Preserving evidence.
- Escalating and coordinating.
- Recording timelines and decisions.
- Conducting post-incident reviews.

### Safety of practice environments

- Do not use real data without proper approval and protection.
- Isolate labs from production.
- Use limited accounts and permissions.
- Provide snapshots or reset capabilities.
- Do not put real credentials into exercises.
- Designate supervisors and lab shutdown procedures.

## 15. Training for managers and approvers

Approvers do not need to perform every technical operation, but they must understand the responsibilities and consequences of their decisions.

### Required competencies

- Identifying genuine business needs.
- Verifying the requester and beneficiary.
- Defining resources and permission scope.
- Identifying privileged access and SoD conflicts.
- Reviewing time limits and compensating controls.
- Knowing when to consult specialists.
- Rejecting or returning incomplete requests.
- Documenting decisions and rationale.
- Tracking exceptions and residual risks.

### Decision simulation

Show learners an access request with a generic justification, broad permissions, and no expiration date. They must identify missing information, request scope adjustments, identify the right approver, and decide whether to escalate.

### Common errors

Approving because the requester is a subordinate, because the request is "urgent," or because permissions were previously granted. Training should emphasize reviewing based on substance and authority rather than personal relationships.

## 16. Training for leadership and the board

Content for leadership should focus on oversight and decision-making, without requiring them to perform technical configurations.

### Key topics

- Governance roles and accountability.
- Risk appetite, tolerance, and risk acceptance.
- Risk trends, KRIs, and threshold breaches.
- Concentration risk and third-party dependencies.
- Business continuity and resilience.
- Evidence quality and reporting limitations.
- Investment, escalation, and risk acceptance decisions.

### Methods

Major incident tabletops, board paper analysis, dashboard interpretation, and resource allocation decision simulations. The goal is to help leadership ask the right questions and demand appropriate evidence.

## 17. Lifecycle-based personnel training

Competency must be developed when a person joins, changes duties, and leaves the organization.

### Joiner

- Complete foundational content before using systems.
- Understand policies, responsibilities, and reporting channels.
- Receive content tailored to role and accessible data.
- Acknowledge understanding of relevant rules.

### Mover

- Assess competency gaps for the new role.
- Supplement required content and practice.
- Update permissions and responsibilities.
- Revoke old permissions and obligations that no longer apply.

### Leaver

- Remind of continuing confidentiality obligations.
- Guide handover of data and assets.
- Revoke permissions and recover devices.
- Confirm completion of relevant requirements.

### Contractors and partners

Content must align with contracts, access scope, data types, duration, and reporting procedures. Clarify who is responsible for providing, verifying, and storing training evidence.

## 18. Periodic and event-driven training

Periodic training helps maintain knowledge, though not all content needs to be repeated at the same frequency.

### Periodic training

Frequency is based on risk level, pace of change, obligation requirements, and assessment results. Privileged or incident-handling roles may require more frequent practice than low-risk groups.

### Event-driven training

- Policy or process changes.
- Deployment of new systems or technologies.
- Changes in privileges and responsibilities.
- Emergence of new threats or phishing techniques.
- Incidents or near misses revealing competency gaps.
- Audit findings or repeated violations.
- Changes in legal or contractual obligations.

### Targeted refreshers

If a group repeatedly makes the same error, design supplemental content addressing the root cause. Resending the entire general course may fail to resolve the specific gap.

## 19. Assessing knowledge, skills, and behaviors

Assessment methods must match learning objectives.

### Knowledge

- Multiple-choice questions.
- Scenario-based questions.
- Explaining processes.
- Identifying risk signals.

### Skills

- Performing tasks in a lab.
- Completing checklists.
- Analyzing data or logs.
- Handling simulated requests or incidents.
- Performing reviews and generating evidence.

### Behaviors and applicability

- Structured workplace observation.
- Evidence-backed manager evaluations.
- Reviewing decision quality.
- Analyzing errors and near misses.
- Feedback from stakeholders.

### Rubric

A rubric can grade against these criteria:

| Criterion | Not met | Met | Proficient |
|---|---|---|---|
| Risk identification | Misses critical signals | Identifies primary signals | Identifies secondary signals and interactions |
| Process execution | Wrong steps or exceeds authority | Follows process correctly | Handles exceptions properly |
| Decision-making | Unsupported | Based on information and criteria | Weighs trade-offs and residual risk |
| Evidence | Missing or untraceable | Complete as required | Clear source, timestamp, and verifiability |
| Escalation | Unsure when to escalate | Escalates on right triggers | Escalates promptly with appropriate context |

## 20. Passing criteria and handling unmet requirements

Passing criteria must be defined in advance, transparent, and aligned with the role's risk level.

### Setting criteria

- Minimum knowledge level.
- Mandatory practical steps.
- Critical errors that must not occur.
- Evidence quality.
- Execution time if required by the task.
- Conditions requiring supervision or reassessment.

### When a learner does not pass

- Clearly communicate unmet areas.
- Provide supplemental materials and guidance.
- Allow re-practice under appropriate conditions.
- Reassess against consistent criteria.
- Determine whether duties or privileges should be restricted until passed.
- Document results and decisions.

For high-impact tasks, the organization should consider requiring supervision or limiting privileges until competency is confirmed. Decisions must follow policy and authority, without automatically applying disciplinary action simply because a learner did not pass on the first attempt.

## 21. Reinforcement and workplace transfer

Knowledge fades easily if unused. Reinforcement helps maintain and transfer competencies into practice.

### Methods

- Spaced learning: dividing content into intervals over time.
- Microlearning: reinforcing a single skill or short rule.
- Job aids: checklists, guides, and diagrams at the point of work.
- Coaching: managers or specialists observe and give feedback.
- Peer learning: sharing experiences within the team.
- Scenario refresh: handling new scenarios.
- Post-incident learning: updating with lessons from incidents.

### Point-of-work support

For example, an access request form can embed prompts about purpose, scope, duration, and SoD conflicts. Employees are reminded at the right moment instead of having to memorize the entire course.

### Verifying transfer

After training, check workplace behaviors: do requests contain more complete information, are permissions granted properly, do errors decrease, is reporting faster? If knowledge improves but behavior does not, examine obstacles in the process and environment.

## 22. Content management and versioning

Training content must be managed as an asset with an owner and lifecycle.

### Content metadata

- Course code and version.
- Roles and target groups.
- Learning objectives.
- Related risks and policies.
- Content owner and subject matter reviewer.
- Release date and next review date.
- Prerequisites.
- Assessment methods and criteria.
- Reference documents.

### Change management

When policies or technologies change, identify affected lessons, who needs retraining, and compliance deadlines. Outdated content should not remain displayed as the current version.

### Quality control

- Subject matter review.
- Link and example verification.
- Accessibility checks.
- Testing questions and labs.
- Verifying synthetic data.
- Recording change history.

## 23. LMS, records, and learner privacy

A Learning Management System (LMS) can manage assignments, progress, assessments, and evidence. Learning data must also be protected.

### Records that may be stored

- Learner identity and role.
- Assigned courses.
- Content version.
- Completion timestamps and status.
- Assessment results.
- Practical evidence where required.
- Retraining requirements and remediation results.
- Approver or competency verifier.

### Data controls

- Restrict access to records.
- Define data usage purposes.
- Set retention periods.
- Protect assessment results and personal information.
- Distinguish aggregated data from individual data.
- Limit using learning scores for performance evaluations outside stated purposes.

### Aggregated reporting

Leadership typically needs coverage rates, results by role, and gap trends. Individual data should only be shared when there is an appropriate purpose and authority.

## 24. Measuring program effectiveness

Program evaluation needs to examine multiple levels, from feedback to work outcomes and risk.

### Reference four-level evaluation

| Level | Question | Example measures |
|---|---|---|
| 1. Reaction | Is the content relevant and useful? | Learner feedback |
| 2. Learning | Did knowledge/skills increase? | Pre-test/post-test, lab scores |
| 3. Behavior | Do learners apply it on the job? | Observation, decision quality, reviews |
| 4. Results | Did risks or control effectiveness change? | Incidents, errors, handling time, repeat findings |

Do not claim a course caused all outcome changes without controlling for other factors. Context, processes, technologies, and concurrent changes must be considered.

## 25. KPIs and KRIs for role-based training

| Metric | Meaning | Notes |
|---|---|---|
| Critical role coverage rate | Reach across groups needing training | Use an updated role directory |
| On-time completion rate | Program completion rate | Does not replace competency assessment |
| Practical assessment pass rate | Rate meeting criteria | Track retakes and critical errors |
| Time to competency | Time from assignment to achievement | Analyze by role complexity |
| On-time content review rate | Program currency | Tie to owner and version |
| Correct application rate | Transfer to workplace | Requires suitable observation methods |
| Repeat errors by role | Competency or system gaps | Analyze root causes |
| Post-assessment action completion rate | Improvement effectiveness | Verify outcomes |
| Sensitive roles with competency evidence | Assurance level for critical tasks | Check evidence quality |
| Retraining rate from risk changes | Program adaptability | Do not optimize to reduce retraining |

### Leading indicators

- New roles have defined learning paths.
- Content approaching review expiration.
- Learners have practiced critical tasks.
- Managers have confirmed needs and time allocation.
- Competency gaps have remediation plans.

### Lagging indicators

- Number of task-related errors or incidents.
- Number of audit findings due to lack of competency.
- Number of improper access grants or non-compliant changes.
- Resolution time for operation-induced incidents.
- Rate of repeat errors after training.

### Caution in interpretation

A 100% completion rate does not prove low risk. High pass rates may result from overly easy questions or assessments misaligned with actual work. Practical data and control outcomes must be combined.

## 26. Continuous program improvement

Training programs need to be updated both periodically and based on events.

### Cycle

1. Collect risk and competency data.
2. Identify priority roles and gaps.
3. Update objectives and content.
4. Design or adjust methods.
5. Conduct subject matter review and testing.
6. Deploy and support learners.
7. Assess knowledge, skills, and behaviors.
8. Analyze impact and root causes.
9. Update programs, matrices, and documentation.

### Update triggers

- Serious incidents or near misses.
- Changes in policies, obligations, or contracts.
- Deployment of new technologies or processes.
- Changes in the role taxonomy.
- Unsatisfactory assessment results or repeated errors.
- Feedback indicating content is hard to apply.
- Audit results uncovering competency gaps.

### Capturing lessons

Each program change should record the rationale, revised content, affected groups, approver, and testing evidence.

## 27. Process for building a role-based training program

A reference process can be implemented in twelve steps.

### Step 1: Define governance objectives

Clarify the risks, policies, and control objectives the program must support.

### Step 2: Analyze tasks

Identify activities, privileges, assets, and decisions for each role.

### Step 3: Classify risks

Assess exposure levels, impacts, and obligation requirements.

### Step 4: Define target competencies

Describe required knowledge, skills, behaviors, and competency levels.

### Step 5: Assess gaps

Compare current competencies against requirements; determine whether causes are human or systemic.

### Step 6: Design learning paths

Select prerequisite, specialized, practical, and update content.

### Step 7: Select methods

Combine e-learning, workshops, labs, tabletops, coaching, and job aids.

### Step 8: Design assessments

Define rubrics, passing criteria, critical errors, and evidence.

### Step 9: Approve and test

Review for technical accuracy, privacy, accessibility, and suitability.

### Step 10: Deploy

Assign, communicate, support, and track progress.

### Step 11: Evaluate effectiveness

Measure knowledge, skills, behaviors, outcomes, and feedback.

### Step 12: Improve

Update matrices, content, criteria, and resources based on evidence.

### Development flow

~~~text
Risks and tasks
        |
        v
Role taxonomy
        |
        v
Competency framework and gaps
        |
        v
Learning paths, content, and practice
        |
        v
Assessments and passing criteria
        |
        v
Deployment and support
        |
        v
Measuring behaviors and outcomes
        |
        v
Continuous improvement
~~~

## 28. Roles and responsibilities

| Role | Typical responsibilities |
|---|---|
| Executive leadership | Approve direction and resources |
| CISO/Information Security | Define security risks, requirements, and content |
| HR/Learning & Development | Manage taxonomy, paths, and learning platforms |
| Business owner | Define tasks and competencies for business roles |
| Line manager | Confirm audiences, enable learning time, and assess application |
| Subject matter expert | Design content and perform technical reviews |
| Risk/compliance | Link content with risks, obligations, and controls |
| IT/LMS administrator | Operate systems, records, and access rights |
| Learner | Participate, practice, and apply properly |
| Internal audit | Independently evaluate evidence and program effectiveness |

### Illustrative RACI

RACI consists of Responsible (executes), Accountable (ultimately accountable), Consulted (consulted), and Informed (informed).

| Activity | CISO | HR/L&D | Business owner | Manager/SME | Risk/compliance |
|---|---|---|---|---|---|
| Define risks and objectives | A/R | C | C | C | C |
| Build role taxonomy | C | A/R | R | C | C |
| Define competencies | R/C | C | A | R | C |
| Design content | A/C | R | C | R | C |
| Subject matter approval | A/R | C | C | C | C |
| Deploy and track | C | A/R | C | R | I |
| Evaluate application | C | C | A | R | C |
| Improve program | R | A/R | C | C | C |

RACI must be tailored to the actual structure. Role managers must confirm needs and applicability; the training team cannot independently define all specialized requirements.

## 29. Practical example: learning path for IAM administrators

### Context

IAM administrators can create accounts, assign roles, modify permissions, and handle privileged requests. Errors can create excessive privileges, SoD conflicts, or unauthorized access.

### Target competencies

- Understand identity, authentication, authorization, and entitlement.
- Apply least privilege and RBAC.
- Detect SoD conflicts.
- Handle JIT and temporary access requests.
- Verify provisioning and revocation.
- Review effective permissions.
- Retain evidence and escalate exceptions.

### Learning path

1. Foundational IAM concepts and policies.
2. Workshop on analyzing access requests.
3. Lab on role-based provisioning.
4. Lab on checking inherited permissions and SoD.
5. Lab on JIT access provisioning and revocation.
6. Simulation on handling break-glass access.
7. Practical assessment using a rubric.
8. Coaching during a supervised work period.

### Passing criteria

Learners must grant accurate permissions within approved scope, detect conflicts, set time limits, verify actual permissions, and store evidence. Errors such as granting out-of-scope admin rights or bypassing approvals are considered critical errors requiring remediation before independent execution.

### Post-training measurement

Track misprovisioned request rates, expired temporary permissions still active, SoD errors, turnaround times, and access review results. If errors persist, check both workflow design and role data quality.

## 30. Practical example: learning path for finance staff

### Context

Finance staff process payments, vendor data, and payee account changes. Risks include impersonation, fraud, misdirected data, and duty conflicts.

### Target competencies

- Verify payment detail change requests via an independent channel.
- Recognize signs of impersonation and urgency pressure.
- Protect financial data.
- Adhere to segregation of duties.
- Record and report unusual requests.

### Learning activities

- Microlearning on vendor impersonation.
- Analyzing simulated emails and payment scenarios.
- Practicing verification through trusted directories.
- Simulating threshold-based approvals.
- Guidance on reporting and preserving relevant information.

### Evaluation criteria

Learners must halt transactions when unusual signs appear, verify via an independent channel, follow authority limits, and record outcomes. Processing speed must not take priority over verification requirements.

### Measurement

Track verification quality, number of unusual requests reported, processing errors, audit findings, and manager feedback.

## 31. Accessibility, fairness, and learnability

Programs need to enable all groups to participate and demonstrate competency.

### Accessibility

- Use clear language and explain terminology.
- Provide captions or accessible formats.
- Allow access across reasonable devices and time windows.
- Account for shift workers, remote staff, and contractors.
- Ensure labs have instructions and support.

### Fair assessment

- Use consistent criteria.
- Distinguish knowledge errors from environment or tool errors.
- Provide practice opportunities and feedback.
- Avoid trick questions unrelated to duties.
- Protect personal data and assessment results.

### Language and context

Examples should match learners' work and environment. Simulated scenarios should avoid stereotypes or assuming one employee group behaves more riskily than another without evidence.

## 32. Common mistakes

- **Grouping courses purely by department:** not tied to actual tasks and privileges.
- **Vague learning objectives:** unclear what needs to be assessed.
- **Relying only on quizzes:** fails to test practical skills.
- **Overly technical content for managers:** does not support decisions and authority.
- **Overly generic content for specialists:** fails to build specialized capability.
- **No TNA:** choosing topics by trends rather than risks.
- **Ignoring systemic issues:** blaming learners when processes or tools cause errors.
- **No version management:** using outdated content.
- **Not updating on role change:** employees lack competencies for new duties.
- **Overly easy passing criteria:** certifying without proving competency.
- **No post-training support:** knowledge fails to transfer to the job.
- **Measuring only completion rates:** ignoring behavior and risk outcomes.
- **Lack of owners:** nobody accountable for content and competency.
- **Misusing learning data:** undermines trust and creates privacy risks.

## 33. Role-based training checklist

Before deploying a program, verify:

- Roles are defined by actual tasks and privileges.
- Related risks and assets are identified.
- Training needs are analyzed using data and feedback.
- Competency frameworks describe knowledge, skills, and behaviors.
- Learning objectives are observable and measurable.
- Role – risk – competency matrix is approved.
- Learning paths include prerequisites and specialized content.
- Methods align with objectives.
- Labs and simulations are safe.
- Rubrics and passing criteria are defined in advance.
- A support process exists for learners who do not pass.
- Content is version-managed and reviewed.
- LMS data is appropriately protected.
- Managers enable workplace application.
- KPIs/KRIs measure learning, behaviors, and outcomes.
- The program has clear update triggers and owners.

## 34. Conclusion

Role-based training develops information security competencies grounded in the tasks, privileges, assets, and risks each group manages. Programs must begin with needs analysis, build a role taxonomy and competency framework, establish assessable objectives, and design appropriate learning paths and practical methods.

Effectiveness is not determined by course completion rates alone. Organizations need to evaluate knowledge, skills, behaviors, and control outcomes; support transfer to the workplace; manage versions; and update when roles, technologies, or risks change. When responsibilities among business owners, managers, specialists, HR/L&D, and learners are clearly defined, role-based training closes competency gaps, improves decision quality, and strengthens information security risk governance.
