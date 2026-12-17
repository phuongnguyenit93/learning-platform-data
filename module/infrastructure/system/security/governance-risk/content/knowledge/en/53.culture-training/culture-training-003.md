# Awareness program

People are involved in almost all activities of creating, processing, storing, and sharing information. An employee might accidentally send data to the wrong recipient; an administrator might skip a verification step when handling an urgent request; a development team might put secrets into source code; a support staff member might disclose information when someone impersonates an identity. These situations show that technology and policies are only effective when people understand the risks, recognize unusual signals, and know how to act.

An **awareness program (information security awareness program)** is a planned, governed, and measured program designed to help target groups understand security responsibilities, recognize work-related risks, and perform appropriate behaviors. The program typically combines communications, short guides, hands-on activities, role-based training, just-in-time reminders, and feedback mechanisms.

In the SECURITY_GOVERNANCE_RISK module, an awareness program helps reduce behavioral risks, improve event detection and reporting, strengthen policy compliance, and generate evidence of governance activities. The program must align with the risk profile, controls, incidents, legal requirements, and business objectives. Success is evaluated through levels of understanding, applicability, and risk-relevant behavioral change, not merely attendance numbers.

## 1. What is an awareness program?

An awareness program is a set of activities designed to sustain awareness and promote appropriate security behaviors across the entire organization or within a defined target group. The program helps participants answer three questions:

1. **What risks are relevant to me?** Participants understand the data, systems, processes, and responsibilities impacted by their work.
2. **What do I need to recognize?** Participants identify signs, situations, or unusual requests that could lead to an incident.
3. **What do I need to do?** Participants know how to handle, report, request support, and protect information according to process.

Awareness is an ongoing activity. A single communication session or a mandatory course can be part of the program, but it does not create lasting awareness on its own. Behavior is influenced by the work environment, tools, processes, time pressure, management support, and how leadership demonstrates commitment.

An effective program must be designed as a governance capability: with objectives, an owner, a budget, a plan, target audiences, content, delivery channels, metrics, and an improvement cycle.

## 2. Distinguishing awareness, training, and education

These three activities are related but differ in objective and depth.

| Activity | Objective | Example |
|---|---|---|
| Awareness | Help participants recognize risks, responsibilities, and required actions | Identifying phishing emails and knowing how to report them |
| Training | Build skills to perform a specific task | Practicing how to process access requests and verify requesters |
| Education | Build systematic knowledge, analytical capability, and long-term expertise | Applied security or risk governance academic programs |

For example, an awareness campaign reminds employees not to share one-time authentication codes. Training for the support desk teaches how to verify account reset requests. Education for IAM specialists delves into authentication architecture, identity management, and threat modeling.

A single generic course should not be used to replace all needs. General users, administrators, developers, executives, and staff handling sensitive data have different levels of risk exposure.

## 3. Program objectives

Objectives must tie to observable risks and behaviors. Common objectives include:

- Helping employees understand security policies, responsibilities, and support channels.
- Increasing the ability to recognize phishing, impersonation, psychological manipulation, and unusual requests.
- Reducing behaviors that expose data, credentials, or assets.
- Improving the quality and speed of reporting suspicious events.
- Helping users select appropriate channels for sharing, storing, and processing data.
- Reinforcing the use of strong authentication, approved devices, and authorized software.
- Equipping roles that hold special privileges or responsibilities with dedicated security skills.
- Supporting compliance with legal, contractual, and policy obligations.
- Building an environment that encourages asking questions, reporting, and learning from mistakes.
- Reducing recurring risks through feedback from incidents, audits, and assessments.

Each objective must specify the target group, desired behavior, related risk, timeframe, and measurement method. For instance, "raise phishing awareness" is still vague. It can be made concrete as: "Employees check the sender and link destination, do not enter credentials on untrusted sites, and report suspicious messages via the designated channel."

## 4. Principles for designing an awareness program

### 4.1. Risk-based

Prioritize topics based on the organization's risks, data, operations, and user groups. Content should not be chosen merely because it is trending in the media.

### 4.2. Relevant to daily work

For example, finance staff need to recognize changes to payment account details; HR needs to protect employee data; developers need to manage secrets and dependencies; administrators need to control privileged access.

### 4.3. Concise and actionable

Messages should use clear language, work-relevant examples, and specific actions. Avoid overloading content with unexplained jargon.

### 4.4. Repeated at appropriate moments

Awareness needs reinforcement periodically and when risks arise. Reminders before holidays, billing cycles, or new tool rollouts can be more effective than static content alone.

### 4.5. Enabled for proper execution

Employees cannot be expected to act securely if processes are too difficult, tools are unavailable, or managers pressure them to skip control steps. The program needs to collaborate with process owners to remove obstacles.

### 4.6. Avoiding a blame culture

Early reporting of a mistake helps the organization reduce impact. Honest reporting and constructive feedback should be encouraged, while intentional violations are addressed through a separate process.

### 4.7. Measurement and improvement

Evaluate reach, comprehension, skills, behaviors, and risk outcomes. Use results to revise content, processes, and support.

## 5. Program governance and alignment with GRC

An awareness program needs an owner and must be embedded into information security governance mechanisms.

Governance components:

- A policy or standard defining awareness responsibilities.
- An executive sponsor and a program owner.
- Objectives tied to the risk profile and security plan.
- Allocation of budget, time, and resources.
- Target audience and content requirement matrix.
- Communication, training, and assessment plans.
- Completion tracking and handling of overdue cases.
- Metrics, reporting, and escalation thresholds.
- Management of training vendors or platforms.
- Protection of participant data and assessment results.
- Periodic reviews and post-incident improvements.

The program must connect with GRC activities:

| GRC input | Use in awareness |
|---|---|
| Risk register | Identify priority behaviors and groups |
| Incident register | Select topics based on incidents and root causes |
| Control framework | Translate control requirements into clear actions |
| Compliance obligations | Determine mandatory content and applicable audiences |
| Audit findings | Supplement content when competency gaps are found |
| Third-party risk | Define awareness requirements for vendors |
| Business continuity | Guide roles and actions during disruptions |
| Change governance | Communicate when tools or processes change |

Awareness supports controls but does not replace technical controls, segregation of duties, monitoring, or risk governance. If a process allows funds transfer based solely on an email without independent verification, training staff to spot impersonation is insufficient to address the full risk.

## 6. Risk-based needs assessment

Before selecting topics, understand which risks involve human behavior and competency.

Information sources may include:

- Risk register and unit-level risk assessments.
- Incidents, near misses, and employee reports.
- Audit results and control testing.
- Data classification and processing flows.
- Asset inventory, access rights, and roles.
- Product, technology, and process changes.
- Awareness survey and skill test results.
- Feedback from managers, helpdesk, and security teams.
- Contractual, legal, and customer requirements.
- Exercise and business continuity testing outcomes.

### How to prioritize topics

Each topic can be evaluated based on:

1. Impact if the wrong behavior occurs.
2. Likelihood or frequency of the situation arising.
3. Exposure level of the target group.
4. Extent to which human behavior increases or reduces risk.
5. Effectiveness of existing controls.
6. Urgency driven by new changes or incidents.

For instance, if the organization records frequent email requests to change payee bank accounts, the topic of independently verifying payment detail changes may take priority over a generic topic less tied to current risks.

Do not conclude that every incident is caused by a lack of awareness. Root causes may be unclear processes, confusing interfaces, overly broad permissions, missing technical controls, or operational pressure. Awareness is only one part of the treatment plan.

## 7. Audience segmentation

A general program can establish a baseline, but content needs to be tailored to job duties and privileges.

| Target group | Common risks | Priority content |
|---|---|---|
| All employees | Phishing, data leakage, devices, passwords | Recognition, reporting, data and device handling |
| New hires | Unfamiliarity with policies and support channels | Onboarding, responsibilities, reporting processes |
| Leadership and managers | Urgent decisions, approvals, information sharing | Oversight duties, escalation, incident handling |
| Finance/accounting | Payment fraud, payee account changes | Independent verification, segregation of duties |
| Human resources | Personal data, spoofed requests, access rights | Record protection, identity verification, and sharing |
| Customer support | Social engineering, information disclosure | Customer verification, handling sensitive requests |
| Developers | Secrets, source code, libraries, APIs | Secure coding, dependencies, and pipelines |
| Administrators | Privileged access, configuration, emergency accounts | Least privilege, logging, change control |
| SOC/incident response | Triage, investigation, evidence preservation | Playbooks, coordination, and escalation |
| Data owners/stewards | Data quality, sharing, and retention | Classification, lineage, data handling |
| Vendors/contractors | Access to and processing of organizational data | Clauses, reporting channels, and access rules |

Segmentation should be based on actual roles and access permissions, not job titles alone. An employee may belong to multiple groups and need to complete the corresponding modules.

## 8. Defining target behaviors

Each topic should be translated into observable behaviors. Use concrete verbs such as check, verify, report, lock, store, classify, or escalate.

Examples:

| Topic | Target behavior |
|---|---|
| Phishing | Check context, sender, and links; report suspicious messages |
| Authentication | Do not share passwords or OTPs; use MFA per policy |
| Data | Apply the right classification label and approved sharing channel |
| Devices | Lock screens, update software, and report lost devices promptly |
| Payments | Independently verify changes to payee details |
| Incidents | Stop suspicious actions, preserve relevant info, and report via official channels |
| Vendors | Verify identity, scope, and approvals before granting access |
| Development | Do not put secrets into repositories; handle dependencies per process |

A well-defined behavior requires enabling conditions. For instance, if employees do not know where the phishing report button is, telling them to "report it" is not enough. The channel, timeframe, required information, and post-report feedback must be made clear.

## 9. Developing content and messaging

An awareness piece should have an actionable structure:

1. Realistic scenario.
2. Potential risks and consequences.
3. Signs to recognize.
4. Correct actions to take.
5. Actions to avoid.
6. Support or reporting channels.
7. Check-in question or short scenario.

Example message on payment requests:

- Scenario: receiving an email requesting a vendor bank account change.
- Risk: the email may be spoofed or a legitimate account may be compromised.
- Signs: sudden change, time pressure, request for secrecy.
- Action: verify via an independently stored phone number or contact channel.
- Avoid: calling the new phone number provided inside that email.
- Report: forward suspicious requests to finance and security per process.

Messaging should avoid making every external contact seem dangerous. The goal is to help users verify properly in specific contexts.

## 10. Core awareness topic catalog

Depending on the risk profile, the organization can select from the following topics:

| Topic | Key content |
|---|---|
| Policies and responsibilities | Employee obligations, asset usage rules, and support channels |
| Phishing and social engineering | Email, messaging, calls, executive and vendor impersonation |
| Identity and authentication | Passwords, MFA, OTP, passkeys, privileged accounts |
| Data classification and handling | Data labels, sharing, storage, transmission, and deletion |
| Devices and remote work | Company devices, public networks, screens, and documents |
| Incident reporting | Signs, channels, timelines, and required details |
| Payments and fraud | Verifying account changes, invoices, and approvals |
| Privacy | Personal data, purpose of use, and data minimization |
| Secure development | Secrets, source code, libraries, and testing |
| System administration | Least privilege, logging, changes, and emergency access |
| Vendors | Access rights, data, notifications, and contractual obligations |
| Business continuity | Roles during disruptions, fallback channels, and recovery |
| AI and emerging tools | Permitted input data, output verification, and usage rights |
| Physical and environmental | Visitor access, devices, documents, and restricted areas |

Topics must be reviewed periodically and updated when technologies, risks, or obligations change.

## 11. Delivery channels and formats

No single channel fits every group and every message. Programs can combine:

- Internal emails or newsletters.
- Portals, intranet, and login screens.
- Short videos, infographics, and one-page guides.
- Team meetings, town halls, and leadership messages.
- Microlearning and online courses.
- Workshops, hands-on practice, and drills.
- In-app or in-workflow reminders.
- Posters in appropriate areas.
- FAQs, internal chatbots, or Q&A channels.
- Short quizzes and simulated scenarios.
- Guidance at the time of access provisioning or role change.

Multiple channels should be used without sending so many messages that employees tune them out. Channels must be accessible, support appropriate devices and languages, and provide options for staff who do not regularly use computers.

## 12. Awareness planning and calendar

A plan needs a cadence, topics, audiences, owners, and measurement methods.

A sample schedule:

| Timing | Topic | Audience | Format | Expected outcome |
|---|---|---|---|---|
| Month 1 | Policies and incident reporting | All staff | Microlearning | Know responsibilities and reporting channels |
| Month 2 | Phishing and impersonation | All staff | Short scenarios | Recognize and report |
| Month 3 | Data handling | Staff handling data | Workshop | Choose proper channels and sharing permissions |
| Month 4 | Payment verification | Finance/procurement | Hands-on practice | Independently verify changes |
| Month 5 | Privileged access management | Administrators | Role-based training | Control and report access |
| Month 6 | Device protection and remote work | All staff | Video and checklist | Reduce device risks |
| Month 7 | Secure coding and secrets | Development teams | Workshop | Handle secrets and dependencies |
| Month 8 | Vendors and third-party access | Vendor owners | Scenarios | Verify access and obligations |
| Month 9 | Incident response | Relevant teams | Tabletop | Coordinate and escalate |
| Month 10 | Privacy | HR, support, sales | Microlearning | Reduce out-of-purpose data sharing |
| Month 11 | Business continuity | Critical teams | Exercise | Know roles and fallback channels |
| Month 12 | Review and assessment | All staff | Survey and report | Determine next year's priorities |

This is a reference schedule. The organization needs to adjust it based on seasonality, risk levels, release schedules, system changes, and actual events.

### Risk-cycle planning

Beyond an annual calendar, there should be a mechanism to deliver event-driven messages. For example, when changing a data-sharing tool, provide guidance before rollout; after a phishing incident, communicate verified lessons; before peak payment periods, remind staff of the verification process for payee detail changes.

## 13. Onboarding and role changes

New hires need to understand fundamental rules before receiving broad access or handling sensitive data.

Onboarding content may include:

- Asset and information usage policies.
- Data classification, storage, and sharing.
- Authentication, passwords, and MFA.
- Devices, remote work, and screen protection.
- Recognizing phishing and social engineering.
- How to report incidents and request support.
- Rules for using email, internet, collaboration tools, and AI.
- Responsibilities when using third-party assets or data.

When employees change roles, both content and permissions must be reassessed. For instance, someone moving to finance needs to learn payment verification; someone moving to system administration needs to learn privileged access controls. Role changes must also align with access provisioning and revocation workflows.

## 14. Awareness for high-risk roles

Certain roles need deeper content because they hold privileges, influence, or the ability to cause significant impact.

### Leadership and approvers

- Governance responsibilities and risk appetite.
- Recognizing spoofed or high-pressure requests.
- Escalation and emergency approval processes.
- Protecting strategic information.
- Responsibilities during major incidents.

### Finance and procurement staff

- Verifying vendor bank account changes.
- Separation of creator and approver.
- Handling unusual invoices and payment requests.
- Protecting banking details and transaction data.

### Administrators and operations

- Using privileged access.
- Emergency accounts and logging.
- Change management, backups, and recovery.
- Verifying access requests from vendors.
- Reporting configuration drift and unusual activity.

### Developers and engineers

- Managing secrets and keys.
- Checking source code, libraries, and dependencies.
- Protecting pipelines and repositories.
- Handling test data.
- Reporting vulnerabilities and insecure changes.

### Staff handling personal data

- Purpose and usage limits.
- Verifying recipients and access rights.
- Minimal sharing and appropriate retention.
- Reporting misdirected sends or improper access.

Specialized content should be developed together with process owners to reflect actual tools and workflow steps.

## 15. Practice and simulation

Learners typically retain and apply better when handling scenarios close to their actual work.

Practice formats:

- Analyzing a simulated phishing email or message.
- Selecting an action upon receiving a payment account change request.
- Handling a file containing sensitive data that needs to be shared.
- Identifying the reporting channel when a device is lost.
- Practicing how to report a suspicious event.
- Running a tabletop on a system-disrupting incident.
- Simulating a vendor access request.
- Checking multi-channel identity verification workflows.
- Exercising roles in the business continuity plan.

Exercises need objectives, instructions, observation criteria, and feedback. Learners should not only be asked whether they remember definitions; they must be tested on choosing the right action in specific contexts.

## 16. Phishing simulation and usage boundaries

Phishing simulations can help evaluate recognition and reporting capability, but they must be governed carefully.

Before deploying, the organization should define:

- Learning objectives and questions to answer.
- Target groups, scope, and frequency.
- Simulation content appropriate to risk levels.
- Approval and governance notification mechanisms.
- What data is collected and retention limits.
- Who is authorized to view individual results.
- How feedback and support are provided to participants.
- Stop criteria if unintended impacts occur.

Simulations must not be used to humiliate, punish, or publicly rank individuals. Results must be interpreted in context: someone might click a link because the message closely mirrors a real workflow, due to workload pressure, or due to lacking a convenient verification channel. The goal is learning and improvement, not finding someone to blame.

Simulations must not collect real passwords, OTPs, or sensitive data. The landing page should clearly identify the simulation when a user interacts and provide a brief explanation of signs to notice. For sensitive roles, tabletop scenarios can be used instead of simulated campaigns that disrupt work.

## 17. Building incident reporting capability

An awareness program must make reporting easy and psychologically safe.

Users need to know:

- Which signs should be reported.
- Which button, address, phone number, or system to report through.
- What information needs to be provided.
- Whether to delete or forward suspicious messages.
- When urgent contact is required.
- What happens after reporting.
- How to report when the primary channel is down.

Messaging should encourage early reporting, even when users are unsure whether an event is an incident. Receiving teams must respond and provide clear guidance. If employees report and receive no response or are criticized, future reporting will likely drop.

Good-faith reporting must be distinguished from intentional violations. HR and disciplinary policies must be applied through a separate, transparent, and appropriate process.

## 18. Communication from leadership and direct managers

Leadership and direct managers influence whether employees view security as part of their job or merely an extra chore.

Supporting actions:

- Leadership clearly states security responsibilities and priorities.
- Managers allocate time for employees to complete mandatory activities.
- Teams are encouraged to ask before performing risky operations.
- Incident reporters receive positive feedback.
- Business processes are adjusted to support secure behaviors.
- Managers participate in exercises and share lessons learned.
- Remediation actions are tracked until completion.

If managers tell staff to skip verification to meet deadlines, awareness messaging loses its effect. Leadership must lead by example by following the same processes that apply to everyone.

## 19. Measuring program effectiveness

Course completion rate should not be the sole yardstick. Metrics must reflect multiple layers of outcomes.

| Measurement layer | Question | Example metrics |
|---|---|---|
| Reach | Did the right group receive the content? | Percentage of target group reached |
| Completion | Did participants complete the activity? | On-time completion rate |
| Knowledge | How well do participants understand the content? | Scenario question scores |
| Capability | Can they perform the task? | Practical or exercise results |
| Behavior | Did actual behavior change? | Reporting rate, proper verification rate |
| Risk outcome | Did related risks decrease? | Repeat incidents, losses, or control deviations |

Metrics must have definitions, sources, scope, measurement periods, and owners. Avoid inferring causality from correlation alone. For instance, a rise in reported phishing incidents after a campaign may reflect better reporting rather than higher risk.

## 20. Common awareness metrics

| Metric | How to measure | Interpretation notes |
|---|---|---|
| Reach rate | Group members who received content / total target group | Account for staff with limited email use |
| Completion rate | Completed users / assigned users | Does not prove behavioral change |
| Assessment pass rate | Users meeting threshold / test takers | Consider question quality and attempt count |
| Report rate | Reporters of simulation or event / reached users | Distinguish valid reports from duplicates |
| Click rate | Users interacting with simulation / recipients | Should not be used alone to rank individuals |
| Time to report | Time from recognition to report | Requires reliable timestamp markers |
| Repeat incident rate | Incidents recurring with same cause or behavior | Check process and technical factors |
| Role-based coverage | Percentage of high-risk roles completing relevant content | Reconcile against actual role roster |
| Confidence/helpfulness | Learner rating of practical applicability | Self-reported feedback; does not replace observation |
| Remediation closure | Percentage of program-uncovered issues resolved | Measures ability to turn results into improvement |

Click rate should not be optimized at all costs. A program might drive down click rates while users still do not know how to report or verify. Multiple metrics must be viewed alongside behavior quality checks.

## 21. Pre- and post-program evaluation

Evaluation can combine baselines and post-activity outcomes.

One approach:

1. Define target behaviors and audiences.
2. Collect appropriate baseline data.
3. Design content and activities.
4. Deploy within defined scope.
5. Re-measure knowledge, capability, and behavior.
6. Compare with baseline and equivalent groups if appropriate.
7. Analyze other factors that may have an influence.
8. Decide to sustain, revise, or change the program.

For example, before the program, staff often processed payment detail change requests via email without independent verification. After a workshop, the organization checks the rate of requests verified via stored channels and examines exceptions. It must also evaluate whether the process itself supports verification; not every deviation can be blamed on users.

## 22. Reporting program results to leadership and GRC

Reports should show which risks the program is reducing, which groups still have gaps, and what actions are needed.

Report content may include:

- Objectives and priority risks for the period.
- Target groups and reach coverage.
- Completion rates by role.
- Knowledge and practical assessment results.
- Trends in behaviors or event reporting.
- Topics linked to incidents and audit findings.
- At-risk or non-compliant groups.
- Data limitations and interpretation guidance.
- Improvement actions, owners, and deadlines.
- Resource needs or required decisions.

### Concise report template

~~~text
AWARENESS PROGRAM REPORT

Reporting period:
Program owner:
Target audience:
Priority risks:

1. Objectives and target behaviors to improve
2. Activities delivered
3. Reach and completion levels
4. Knowledge and practical assessment results
5. Indicators of behavioral change
6. Related incidents/findings
7. Groups with remaining gaps
8. Data limitations and interpretation
9. Improvement actions, owners, and deadlines
10. Support or decision needs
~~~

Reports should link to the risk register or control register where relevant. High completion rates should not be presented as sole proof that human risk is under control.

## 23. Privacy and learner data protection

An awareness program may process employee data such as attendance lists, test scores, simulation behaviors, and feedback. This data must be governed appropriately.

Principles:

- Define collection purposes before deployment.
- Collect only necessary data.
- Restrict who can access individual results.
- Establish retention and deletion periods.
- Protect data in transit and at rest.
- Provide transparent notice regarding simulations or assessments per policy.
- Do not use data beyond stated purposes.
- Aggregate or anonymize when reporting at the organizational level where appropriate.
- Establish mechanisms to handle data access or correction requests.
- Assess learning platform vendors and storage locations.

Simulation results should not be used as the sole basis for performance reviews or disciplinary action. If a separate HR purpose exists, it must be evaluated against applicable policy and legal grounds, with proper notice and authority.

## 24. Accessibility and inclusion

Programs must serve users with differing work conditions, languages, and accessibility needs.

Considerations:

- Languages spoken by target groups.
- Shift workers or staff without regular email access.
- Field or remote workers.
- Mobile device accessibility.
- Captions, transcripts, and readable formats.
- Accommodations for users with special accessibility needs.
- Cultural and local context suitability.
- Activity duration that avoids excessive operational disruption.

A program that only emails office staff may miss warehouse, manufacturing, logistics, or field contractor personnel. Channels suited to the work environment must be used.

## 25. Vendors, contractors, and external personnel

External personnel may access organizational systems, data, or facilities. Awareness requirements must be defined in contracts and onboarding workflows.

Points to clarify:

- Which policies apply to vendors.
- Mandatory content prior to granting access.
- Access and data handling rules.
- Incident reporting channels.
- Role-based training requirements.
- Completion evidence and deadlines.
- Subcontractor obligations.
- Handling vendor personnel changes.
- Access revocation and offboarding.

Do not assume a vendor has trained its staff to the organization's standards simply because they run their own program. Minimum requirements, evidence, and audit rights must be specified in contracts.

## 26. Tools, platforms, and automation

Awareness platforms can assist in managing learner rosters, delivering content, testing, sending reminders, reporting, and storing evidence. However, deploying tools must go hand in hand with governance processes.

Commonly needed capabilities:

- Syncing target groups from authoritative HR sources.
- Assigning content by role and risk level.
- Content version management.
- Recording completions and scores.
- Sending reminders per policy.
- Generating aggregated reports.
- Integrating with identity and learning systems.
- Managing access permissions for learner data.
- Exporting evidence for audits.
- Monitoring sync errors and inactive accounts.

Automation reduces administrative burden, but it does not guarantee suitable content or changed behavior. Content reviewers, data checks, exception tracking, and deviation handling are still needed.

## 27. Content management and program lifecycle

Awareness content can become outdated as tools, policies, processes, or threats evolve.

Each piece of content should record:

- ID and title.
- Learning/behavioral objective.
- Target audience.
- Related risks and controls.
- Content owner.
- Source and verification date.
- Version and effective date.
- Delivery channel.
- Duration and completion requirement.
- Assessment method.
- Next review date.

Management process:

1. Identify needs from risks, incidents, or changes.
2. Author content with specialists and process owners.
3. Review for accuracy, privacy, and accessibility.
4. Approve and publish.
5. Track reach, results, and feedback.
6. Update or retire content when no longer applicable.
7. Archive versions and deployment evidence.

If a process changes, related content must be updated before or alongside the change so users do not continue following outdated instructions.

## 28. Handling when the program misses targets

If completion rates are low, practical outcomes are weak, or behaviors fail to improve, analyze root causes before increasing message volume.

Possible causes include:

- Content misaligned with roles.
- Unrealistic duration or schedule.
- Unsuitable delivery channels.
- Learners lacking permissions or tools to do the right thing.
- Managers not allocating time.
- Guidance conflicting with actual processes.
- Assessments failing to measure true competency.
- Missing or inaccurate measurement data.
- Risk driven primarily by technical design, unresolvable via awareness alone.

Actions may include revising content, adding practice, improving processes, changing interfaces, increasing support, updating technical controls, or reassigning responsibilities. If awareness cannot reduce the risk, transition to appropriate risk treatment options.

## 29. Practical example: Anti-payment-fraud awareness program

An enterprise regularly receives emails requesting changes to vendor bank accounts. The risk profile indicates that impersonation or email compromise could result in fraudulent payments.

### 29.1. Objective

Finance and procurement staff independently verify all changes to payee details, document evidence, and escalate when unusual signs appear.

### 29.2. Target audience

- Staff creating and processing payments.
- Transaction approvers.
- Vendor management staff.
- Finance managers.
- Helpdesk or identity verification teams when handling related requests.

### 29.3. Content

- Signs of spoofed and high-pressure requests.
- How to check detail changes.
- Using independently stored contact channels.
- Separation of preparer and approver.
- Protecting banking data.
- How to report and pause suspicious transactions.

### 29.4. Activities

- Short scenario videos.
- Workshops on handling account change emails.
- Practicing verification via independent channels.
- Updating checklists and approval workflows.
- Reminders prior to peak payment cycles.

### 29.5. Measurement

- Completion rate within target groups.
- Rate of choosing the right action in scenarios.
- Rate of change requests independently verified.
- Number of unusual cases reported.
- Number of transactions processed outside process.
- Turnaround time for verification requests.

### 29.6. Improvement

If staff know they need to verify but cannot locate reliable contacts, the organization needs to update its vendor directory and workflow. Awareness must accompany independent verification controls and segregation of duties.

## 30. Practical example: Awareness for new hires and administrators

An organization hires new employees while granting system operations access to several personnel.

The program has two tracks:

**New hire track:** introduces policies, data handling, authentication, devices, remote work, phishing recognition, and incident reporting. Content must be completed before staff handle sensitive data or receive corresponding access per policy.

**Administrator track:** beyond foundational content, administrators learn about privileged accounts, emergency access, change management, logging, backups, keys and secrets, verifying vendor requests, and response procedures.

Results must integrate with onboarding and access management workflows. If an employee changes roles or receives additional permissions, the system should identify supplemental content. When an employee leaves, accounts and permissions must be processed through offboarding; completing awareness does not replace identity lifecycle controls.

## 31. Common mistakes

**Measuring only completion rates.** Completing a course does not prove learners can apply it.

**Using one content set for all roles.** Different risk levels and duties require tailored content.

**Running fragmented campaigns.** One-off messages do not build sustained capability.

**Blaming users.** Incidents may stem from processes, tools, permissions, or control design.

**Using phishing simulations for punishment.** This can undermine trust and reporting willingness.

**Lacking clear reporting channels.** Users recognize risks but do not know what to do.

**Outdated content.** Old guidance may conflict with current tools or processes.

**Ignoring contractors and external staff.** They may access critical assets and data.

**Failing to protect learner data.** Individual results can be misused.

**Ignoring process obstacles.** Reminding staff to do the right thing is insufficient if the workflow does not support the right behavior.

**Failing to use incidents and audits as inputs.** The program will fail to reflect real risks.

## 32. Case exercise

An organization recorded the following issues over two quarters:

- Many employees forward suspicious emails to colleagues instead of reporting through official channels.
- Several finance staff processed vendor bank account changes based solely on email.
- Administrators regularly use privileged accounts for day-to-day work.
- New hires completed the general course yet still do not know how to classify data.
- Support contractors hold system access without evidence of completing required awareness content.

### Tasks

1. Identify priority risks and target groups.
2. Write target behaviors for each group.
3. Design at least three role-based awareness or training pieces.
4. Select delivery channels and timing.
5. Propose metrics for reach, knowledge, capability, and behavior.
6. Specify personal data to collect and protection measures.
7. Propose accompanying process improvements or technical controls.
8. Define how results are reported to GRC and leadership.

### Analysis guidance

General staff need to know how to report instead of forwarding suspicious messages. Finance staff need practice in independent verification. Administrators need role-based training on privileged access versus standard daily accounts. New hires need data classification content tied to real examples and tools. Contractors need contractual requirements, evidence, and tracking mechanisms.

Metrics should not stop at completion rates. Measure proper-channel reporting rates, independently verified payment request rates, compliant privileged account usage rates, and accurate scenario classification rates. Pair with process changes: if staff lack a report button or a standard vendor directory, the program must address those obstacles.

## 33. Knowledge self-check

**Question 1.** What is the primary objective of an awareness program?

- A. Only ensuring everyone completes a course.
- B. Helping target groups understand risks, recognize signs, and perform appropriate security behaviors.
- C. Replacing all technical controls.
- D. Ranking employees by number of mistakes.

Answer: **B**. The program must foster behaviors tied to risks and responsibilities.

**Question 2.** How does awareness differ from training?

Suggested answer: Awareness helps recognize risks and required actions; training develops skills to execute a specific task. The two activities complement each other.

**Question 3.** Why is audience segmentation necessary?

Suggested answer: Roles, access permissions, and risk exposure differ. Role-specific content helps learners perform their actual work correctly.

**Question 4.** Does a high course completion rate prove behavior has changed?

Answer: **No**. Knowledge, capability, behavior, and risk outcomes must also be measured.

**Question 5.** How should phishing simulations be governed?

Suggested answer: With learning objectives, scope, approvals, data protection, restricted access to results, feedback, and safeguards against humiliating or punishing participants.

**Question 6.** If employees know they need to verify but the process provides no verification channel, what must be done?

Suggested answer: Improve processes, directories, tools, and responsibilities; awareness must be paired with enabling conditions for secure behavior.

**Question 7.** How should learner data be protected?

Suggested answer: Define purposes, minimize collection, restrict access, establish retention/deletion limits, provide transparent notice, and avoid using results beyond stated purposes.

**Question 8.** When should the program be updated?

Suggested answer: When risks, incidents, policies, tools, roles, obligations, or processes change, as well as on a defined review cycle.

---

An awareness program translates security policies and requirements into actionable awareness and workplace behaviors. When the program is risk-based, properly segmented, grounded in realistic content, equipped with clear reporting channels, protective of learner data, and measured on both behavior and outcomes, the organization can strengthen its security culture and reduce risks that people can recognize or control.
