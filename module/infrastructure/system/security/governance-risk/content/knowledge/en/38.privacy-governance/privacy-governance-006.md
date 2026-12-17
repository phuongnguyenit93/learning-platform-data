# Privacy impact assessment — Evaluating privacy impacts

Every activity that collects, uses, stores, shares, or analyzes personal data can affect people's rights and interests. A new application might collect more information than needed; an analytics system might infer sensitive attributes; a vendor might access data beyond expected scope; or an automated model might make adverse decisions that individuals struggle to understand or contest. These impacts can emerge even when the organization has implemented information security controls.

**Privacy impact assessment (PIA)** is a systematic process for describing a personal data processing activity, identifying privacy impacts, assessing risks, and selecting measures to avoid or reduce adverse impacts. The assessment is conducted early enough for results to influence design, technology selection, contracts, processes, and deployment decisions.

In certain legal frameworks, a form of data protection impact assessment (DPIA) may be a mandatory obligation when processing is likely to create high risk to individuals' rights and freedoms. Exact scope, triggering criteria, contents, and procedures depend on applicable law. PIA is commonly used as a broader governance method to assess privacy impacts across the lifecycle of products, services, and processes. Organizations must verify current legal requirements with legal or qualified specialists rather than assuming every internal PIA substitutes for a statutory DPIA.

PIA is part of privacy governance and privacy by design. Results help the organization decide whether to proceed, adjust, delay, or halt processing; who is accountable; what residual risks remain; and what must be monitored post-deployment.

## Learning objectives

After this lesson, learners can:

- Explain PIA, DPIA, and the role of impact assessments in privacy governance.
- Distinguish privacy impacts from information security risks and business risks.
- Determine when screening is needed and when an in-depth assessment is required.
- Describe purposes, data, data subjects, processing flows, recipients, and retention periods.
- Evaluate necessity, proportionality, purpose limitation, and data minimization.
- Identify harm scenarios and assess impact severity on individuals.
- Select mitigations suited to design and the processing lifecycle.
- Consult stakeholders, record feedback, and address residual risks.
- Document a PIA, track actions, and update the assessment when changes occur.

## 1. What is a PIA and why conduct one?

A PIA is a structured assessment examining a personal data processing activity from a privacy perspective. It explores what data is processed, why processing is needed, who can access it, where data goes, how long it is kept, how individuals can exercise their rights, and what harm could occur if processes or controls fail.

A PIA does not evaluate only whether data could be stolen or leaked. It also evaluates inappropriate data usage, lack of transparency, exceeding purposes, sensitive inference, excessive surveillance, discrimination, unfair automated decisions, or depriving individuals of control over their information.

### Benefits for individuals

- Reduces collection and use of data beyond actual needs.
- Detects potential harm, discrimination, or loss of control early.
- Improves transparency and ability to exercise rights.
- Lowers risks of data misuse or excessive retention.
- Creates opportunities to build safeguards from the outset.

### Benefits for the organization

- Identifies risks before investment or deployment.
- Reduces costly system redesigns after going live.
- Clarifies responsibilities across business units, technology, legal, and vendors.
- Supports demonstrating accountability and privacy governance.
- Strengthens trust among customers, employees, partners, and stakeholders.

### PIA as a decision-making activity

A PIA report is valuable only when findings translate into design decisions or owned actions. If an assessment is finalized after architecture is locked, contracts are signed, and data is already collected, change options become constrained. Therefore, a PIA should begin during ideation or design and be updated whenever scope changes.

## 2. Distinguishing PIA, DPIA, and other assessments

Assessment activities may share input data yet maintain distinct focuses.

| Assessment | Focus | Core question |
|---|---|---|
| PIA | Privacy impacts of processing activities | How could this activity affect individuals and how can impacts be mitigated? |
| DPIA | Data protection impact assessment under an applicable legal framework | Does it meet legal requirements for impact assessment and related procedures? |
| Information security risk assessment | Confidentiality, integrity, availability, and security risks | How could assets or systems be compromised? |
| Enterprise risk assessment | Impacts on objectives, finances, operations, and strategy | How could events affect organizational goals? |
| Data impact assessment | Impacts on data quality, usage, and data governance | Is data accurate, appropriate, and properly managed? |
| AI ethics assessment | Fairness, transparency, accountability, and societal impacts of AI | Could the AI system produce unfair or unexplainable outcomes? |

### PIA and information security assessments

Both activities complement each other. Security assessments identify threats of unauthorized access, data loss, or disruption. A PIA further examines whether collecting, combining, inferring, sharing, or using data is appropriate and could harm individuals.

For example, encrypting data reduces exposure if stolen. However, encryption does not resolve continuous location collection when only point-in-time transaction location is needed, or using location data for advertising that was not appropriately explained.

### PIA and DPIA

A PIA can be an internal method or part of a privacy management program. A DPIA typically ties to requirements of a specific legal framework. When law mandates a DPIA, the organization must verify triggers, content, consultations, approvals, and subsequent duties strictly under applicable rules. An internal PIA satisfies that mandate only if its content and workflow genuinely meet corresponding legal conditions.

## 3. When is screening or a PIA needed?

Organizations should establish a screening step to identify activities requiring assessment. Not every minor change needs a full PIA, yet every personal data processing activity should be reviewed to determine the appropriate assessment depth.

### Situations calling for screening

- Developing new products, applications, or services processing personal data.
- Collecting new data categories or increasing data granularity.
- Changing usage purposes or combining data across sources.
- Transferring data to new vendors, partners, or recipients.
- Transferring data across borders or changing storage locations.
- Deploying new technologies, biometrics, recognition, tracking, or behavioral analytics.
- Using AI, profiling, or automated decisions affecting individuals.
- Processing sensitive data, children's data, or vulnerable groups' data.
- Systematic monitoring of workplaces, public spaces, or online activity.
- Significantly changing scale, frequency, retention duration, or subject count.
- Integrating legacy data into new systems or purposes.
- Altering contract terms or roles of the organization and vendors.

### High-risk indicators requiring close review

One or more of these factors may indicate a need for in-depth assessment, depending on organizational criteria and applicable law:

- Evaluation or scoring with significant consequences for individuals.
- Processing sensitive data or data revealing private characteristics.
- Systematic or large-scale monitoring.
- Combining multiple datasets, re-identification, or inferring new attributes.
- Automated decisions capable of affecting rights, opportunities, or service access.
- Processing data of children or groups less able to protect their interests.
- Data shared across many parties or traversing complex vendor chains.
- Difficulty for individuals to know data is collected or to object to processing.
- Impacts that are hard to reverse or remediate once they occur.

### Screening is not the final word

If screening concludes no in-depth PIA is needed, record the answers, scope, rationale, and approver. When new information emerges or processing changes, the screening decision must be revisited.

## 4. Roles in a PIA

A PIA requires participation from people who understand business purpose, data, technology, obligations, and impacts on individuals.

| Role | Responsibilities |
|---|---|
| Sponsor / executive management | Ensure resources and make decisions within authority |
| Business owner | Explain purpose, benefits, workflows, and processing needs |
| Processing activity owner | Accountable for how the organization defines and operates the activity |
| Privacy / DPO or data protection contact | Advise on methodology, data protection rules, and risk levels |
| Legal | Review legal basis, obligations, contracts, and consultation duties |
| Information security | Assess security threats, architecture, and technical safeguards |
| Architects / data specialists | Describe data flows, systems, integrations, and data lifecycle |
| HR / operations | Clarify impacts on employees and real-world processes |
| Procurement / vendor management | Identify processors, subprocessors, and contract clauses |
| Independent reviewer | Challenge assumptions and review assessment quality |
| User / affected individual representatives | Provide perspectives on expectations, comprehension, and practical impacts |

### Accountability

The PIA facilitator is not necessarily the final accountable person for the processing activity. The business owner or organizationally designated role must own decisions and actions. The privacy contact may advise and oversee, but should not be treated as replacing operational unit accountability.

### Vendor role

Vendors must supply information on data, processing locations, access rights, subprocessors, retention periods, deletion mechanisms, incidents, and safeguards. Contracts and assurance files must be checked to distinguish verified facts from mere commitments.

## 5. Describing the processing activity

Before assessing risks, the PIA team must accurately describe the activity. Without knowing what data is processed and where it flows, impact identification lacks grounding.

### Processing purpose

Describe the specific purpose, why data is needed, and desired business outcomes. Avoid broad labels like "improve service" without explaining what data is used, for what, and under what circumstances.

### Data subjects

Identify relevant individual groups, such as customers, users, employees, candidates, children, representatives, or vendor contacts. Consider vulnerability levels and how well individuals can understand or object to processing.

### Data categories

List data categories, sensitivity levels, collection sources, direct identifiers, and data linkable to identify individuals. List not only raw fields, but also inferred or derived data.

### Scale and frequency

Record estimated number of individuals, collection frequency, processing duration, transaction volume, geography, and system scope. Large scale can amplify affected populations and control difficulty.

### Participating parties

Identify internal units, controllers, processors, recipients, subprocessors, and authorities able to access data. Clarify actual roles per activity and contract; do not rely solely on document labels.

### Technology and processing methods

Describe applications, platforms, APIs, storage, analytics, AI, endpoints, tracking tools, processing locations, and integration mechanisms. Note whether humans review or systems act automatically.

## 6. Mapping data flows

A data flow map illustrates how data is collected, transmitted, used, stored, shared, and deleted. It is a vital input for spotting risk emergence points.

### Stages to describe

1. Collection: does data originate from individuals, devices, partners, records, or public sources?
2. Ingestion: which applications or devices capture the data?
3. Transmission: which networks, APIs, platforms, or vendors carry it?
4. Use: which units and systems access, analyze, or make decisions?
5. Sharing: to whom is data provided, for what purpose, and under what conditions?
6. Storage: where does data reside, in what environments, and for how long?
7. Secondary storage: do copies, backups, logs, caches, or derived data exist?
8. Retention: what conditions keep data retained?
9. Deletion or anonymization: how is data deleted, key-destroyed, anonymized, or retired at lifecycle end?

### Simple data flow example

A scheduling app may collect names, phone numbers, and appointment times from customers; send data to a calendar system; sync a subset to a messaging vendor; store transaction history; and move data into an archive per policy. The map must also show messaging logs, backups, vendor support access, and deletion request handling.

### Verifying the map

- Cross-check architecture documents against live configurations and systems.
- Interview operators and data owners.
- Inspect integrations, APIs, service accounts, and data exports.
- Identify test, analytics, and backup environments.
- Clarify subprocessors and processing locations.
- Record assumptions, unknowns, and owners assigned to verify them.

### Data flows evolve over time

A map drawn at design time may become inaccurate after adding features, integrations, or vendors. A PIA requires version tracking and review dates; change management workflows must trigger updates when data flows shift.

## 7. Assessing purpose, necessity, and proportionality

Before selecting safeguards, verify whether processing is genuinely necessary and appropriate. Reducing data at design time is usually more effective than collecting excessively and trying to protect it afterward.

### Purpose limitation

Purposes must be specific, clear, and defined before processing. To reuse data for a new purpose, evaluate compatibility, applicable basis, transparency, and individual rights under relevant rules.

### Necessity

Ask:

- Can the business objective be achieved without processing personal data?
- Can aggregated or less-identifying data be used?
- Can fewer fields be collected or precision reduced?
- Can processing occur on-device or at source rather than centralizing data?
- Is there a less privacy-intrusive way to achieve the goal?

### Proportionality

Weigh processing benefits and needs against intrusion into private life, data scope, retention duration, affected groups, and potential consequences. A convenience feature does not automatically justify continuous tracking or collecting sensitive data.

### Data minimization

Collect only data relevant and necessary for the specified purpose. Reduce fields, frequency, precision, number of users with access, or retention duration.

### Accuracy and currency

Inaccurate data can lead to adverse decisions. Identify authoritative sources, correction mechanisms, update flows, and processes when individuals report inaccuracies.

### Storage limitation

Define retention periods by purpose and applicable rules. When needs end, delete, anonymize, or handle per approved procedures. Account for backups, logs, vendor copies, and derived data; deletion may follow separate schedules, but must be explained and controlled.

### Transparency and ability to exercise rights

Information supplied to individuals must be easy to find, easy to understand, and reflect actual practices. Processes must support applicable rights such as access, rectification, deletion, objection, or others depending on the legal framework.

## 8. Identifying privacy impacts

A PIA must focus on how processing can affect individuals. Organizational losses and harm to individuals may relate, yet they are not always identical.

### Material impacts

- Financial loss or loss of economic opportunity.
- Loss of access to services or entitlements.
- Identity theft or information used for fraud.
- Threats to physical safety or personal location exposure.
- Unwanted tracking or contact.

### Non-material impacts

- Loss of privacy or personal autonomy.
- Stress, anxiety, embarrassment, or reputational damage.
- Stigma, discrimination, or mislabeling.
- Loss of trust in organizations or services.
- Chilling effect causing self-censorship due to feeling surveilled.

### Impacts on rights and opportunities

- Inaccurate or unfair automated decisions.
- Difficulty appealing or requesting human review.
- Denial of service, employment, credit, or opportunities.
- Inability to control onward data sharing.
- Not understanding why one was categorized or scored.

### Differentiated impacts across groups

The same activity can affect groups differently depending on age, circumstances, accessibility, economic position, health status, or service dependency. Examine vulnerable groups and their difficulty objecting or remedying harm.

### Cascading impacts

Initial data may combine with other sources, generate new inferences, or influence decisions in unrelated domains. For example, delivery location data could reveal home address, routines, or relationships if linked with other datasets.

## 9. Building privacy risk scenarios

A risk scenario describes how a processing activity can lead to adverse impacts. Scenarios must be concrete enough to evaluate causes, conditions, affected individuals, and controls.

### Scenario components

- Involved assets or data.
- Processing activity and purpose.
- Threat actor or triggering condition.
- Vulnerability or enabling condition.
- Undesirable event.
- Affected individual groups.
- Potential consequences or harm.
- Existing controls and gaps.

### Common scenario categories

| Category | Example |
|---|---|
| Excessive collection | App collects continuous location when only booking-time location is needed |
| Purpose misuse | Customer support data used for ad profiling beyond explained purpose |
| Unauthorized access | Employees or vendors view data outside job duties |
| Improper sharing | Data sent to recipients lacking clear purpose or conditions |
| Excessive retention | Data persists after need and retention period expire |
| Re-identification | Presumably anonymized data linked with other sources to identify individuals |
| Sensitive inference | Model infers health, habits, or private traits from other data |
| Adverse decisions | Wrong profiles or biased models lead to opportunity denial |
| Lack of transparency | Individuals unaware data is collected or used for decisions |
| Failure to fulfill rights | Workflow fails to locate data or process requests on time |
| Data loss | Data leaked, destroyed, or unrecoverable |
| Vendor failure | Processor uses subprocessor outside evaluated scope |

### Distinguishing security events and privacy impacts

A security incident can cause privacy impacts, yet not all privacy impacts require a security incident. Excessive collection, purpose misuse, or unfair decisions can happen inside technically sound systems.

## 10. Evaluating likelihood and impact severity

Risk evaluation must examine both scenario likelihood and harm severity if realized. Methods must reflect impacts on individuals, not solely organizational cost or reputation.

### Likelihood

Consider:

- Ease of the event occurring.
- Number of access points and participating parties.
- Processing frequency and scale.
- Data flow complexity.
- History of incidents, deviations, or complaints.
- Effectiveness of existing controls.
- Ability to detect before harm occurs.

### Impact severity

Consider:

- Data category and sensitivity level.
- Number and characteristics of affected individuals.
- Potential for material or non-material harm.
- Difficulty reversing or remediating harm.
- Duration of impact and spread potential.
- Consequences for vulnerable groups.
- Individuals' ability to exercise rights and receive support.

### Illustrative rating scale

| Level | Likelihood | Impact severity on individuals |
|---|---|---|
| Low | Unlikely conditions; verified controls | Limited, easily remediated, short-term impact |
| Medium | Possible under certain conditions | May cause inconvenience, loss of control, or remediable harm |
| High | Many enabling conditions or weak controls | May cause significant harm, affect opportunities, or expose sensitive data |
| Very high | Highly likely scenario or active indicators | Severe, prolonged, hard-to-reverse harm or many individuals affected |

### Scoring does not replace reasoning

Organizations can use likelihood-impact matrices to classify risk levels. However, ordinal scores are merely prioritization tools. Document scenarios, evidence, assumptions, and rating rationale. A very severe impact on a small group may still demand high priority despite a low headcount.

### Inherent and residual risk

Inherent risk describes risk before accounting for controls. Residual risk is risk remaining after considering existing or planned measures, per organizational methodology. Distinguish active controls from planned measures. Do not lower risk ratings based solely on unimplemented or unverified commitments.

## 11. Assessing necessity and proportionality per scenario

Necessity evaluation should not sit only in a report's opening section. Re-examine it whenever a scenario reveals data or usage may exceed its purpose.

### Verification questions

- Can the same goal be met with less sensitive data?
- Can data be processed locally or linkability reduced?
- Can user access or retention duration be reduced?
- Can continuous tracking or profiling features be removed?
- Can automated decisions be replaced by human-reviewed workflows?
- Can individuals use the service without supplying non-essential data?
- Can clear choices be offered without unfair penalty?

### Weighing benefits and impacts

Document specific benefits to individuals, the organization, or society; data necessity; alternatives; impacts of not processing; and privacy intrusion levels. Internal convenience alone should not justify broader data processing.

### Design decisions

If a purpose cannot be met via less intrusive options, explain the rationale and safeguards. If the purpose is unclear or impact is disproportionate, redesign or decline to deploy the activity.

## 12. Selecting mitigation measures

Measures should align with scenarios and root causes, combining design changes, procedures, contracts, and technology.

### Avoiding or eliminating unnecessary processing

Often the strongest control. Remove unnecessary data fields, tracking features, secondary purposes, or unneeded sharing steps.

### Reducing data volume and identifiability

- Collect fewer fields.
- Reduce precision or frequency when objectives allow.
- Use aggregated data.
- Anonymize when goals can still be met and re-identification risk is assessed.
- Pseudonymize to separate direct identifiers from business data.
- Limit linkage across datasets.

Anonymization and pseudonymization differ. Pseudonymized data can still link back to individuals using additional info. Data labeled anonymous must be assessed for re-identification potential against available datasets and combinable sources.

### Access and usage controls

- Apply least privilege and segregation of duties.
- Restrict access by purpose, role, and duration.
- Log access and review periodically.
- Segregate development, test, and production environments.
- Control data exports and copy usage.

### Technical safeguards

- Encryption in transit and at rest.
- Key management and administrative privilege separation.
- Protecting endpoints, APIs, and data stores.
- Monitoring anomalous access.
- Backup, recovery, and integrity protection.
- Security testing and vulnerability remediation.

Security measures lower access or data loss risks, yet do not replace purpose controls, transparency, individual rights, and proportionality.

### Transparency and individual rights

- Deliver clear, timely notices.
- Explain purposes, data categories, recipients, and durations.
- Design intake and fulfillment workflows for individual requests.
- Provide mechanisms to correct wrong data and handle complaints.
- Plan how to notify when purposes change.

### Controlling automated decisions

When processing involves profiling or automated decisions, evaluate accuracy, bias, explainability, human involvement, and how individuals request review. Clearly identify decisions with significant impact and applicable duties under each framework.

### Vendor management

- Assess before sharing data.
- Specify purposes, scope, security, and durations in contracts.
- Control subprocessors and processing chain changes.
- Require incident notification and individual rights assistance.
- Verify data deletion or return at service termination.
- Check evidence and appropriate inspection rights.

### Storage limitation and deletion

Establish retention schedules aligned with purposes, obligations, and practical needs. Handle data in primary systems, analytics stores, copies, logs, and vendor environments. Where certain backups cannot be deleted immediately, enforce expiration schedules, usage limits, and processes preventing deleted data from returning to live systems upon restoration.

## 13. Evaluating measures and residual risk

A measure counts toward risk reduction only when evidence shows it is properly designed and operable.

### Assessing measure quality

- Does it address the exact scenario or cause?
- Does it cover all relevant systems, recipients, and data?
- Does it have an owner, resources, and timeline?
- What evidence verifies effectiveness?
- Does it introduce new risks or impair other rights?
- Does it rely on unverified vendors or technologies?

### Residual risk

After defining measures, re-evaluate likelihood and impact severity. Specify which measures are live, which remain incomplete, and what assumptions persist.

### Decisions on residual risk

Depending on level and authority, the organization can:

- Accept residual risk within permitted bounds.
- Add mitigation measures.
- Narrow purpose or scope.
- Switch to a less intrusive processing method.
- Delay until protective conditions are satisfied.
- Halt processing if risk cannot be reduced to an acceptable level.

Internal risk acceptance cannot eliminate legal obligations or individual rights. If the applicable framework mandates consultation or other procedures before high-risk processing, complete them properly.

## 14. Consultation and stakeholder engagement

Consultation surfaces impacts a project team might overlook. Select appropriate participants and safeguard sensitive information.

### Internal consultation

May include legal, privacy/DPO, information security, risk management, HR, architecture, data, operations, procurement, and customer care. Each group contributes perspectives on obligations, technology, processes, and individual experience.

### Consulting individuals or representatives

Where appropriate, gather input from users, employees, representative groups, or independent specialists to understand expectations, impacts, and comprehension. Choose suitable methods without collecting unnecessary sensitive data.

### Consulting competent authorities

Some legal frameworks require prior consultation before deployment if residual risk exceeds certain levels. Legal must verify triggers, dossiers, and timing under applicable law.

### Recording feedback

Records should capture who was consulted, questions raised, feedback received, decisions to adopt or decline input, and rationale. Consultation is not a formality; input must be considered before deployment decisions.

## 15. Twelve-step PIA execution workflow

A PIA process can be executed in twelve steps.

### Step 1: Initiate and assign ownership

Identify the sponsor, processing activity owner, facilitator, and participants. Clarify which decision the PIA supports.

### Step 2: Screen

Gather initial facts, evaluate triggering criteria, and define assessment scope. Document rationale if an in-depth PIA is deemed unnecessary.

### Step 3: Describe processing

Record purposes, data subjects, data categories, scale, sources, recipients, technologies, duration, and party roles.

### Step 4: Map data flows

Diagram flows from collection to deletion, covering systems, APIs, vendors, backups, and derived data.

### Step 5: Review requirements and necessity

Identify applicable obligations, purpose, necessity, proportionality, purpose limitation, minimization, and retention limits.

### Step 6: Identify impacts

Construct harm scenarios for individuals, considering vulnerable groups and direct or cascading consequences.

### Step 7: Assess risks

Evaluate likelihood, impact severity, scope, reversibility, and effectiveness of existing controls.

### Step 8: Define mitigations

Select design changes, data reductions, access controls, transparency measures, vendor governance, retention rules, and rights handling.

### Step 9: Evaluate residual risk

Check post-mitigation risk levels, assumptions, dependencies, and incomplete measures.

### Step 10: Consult and review

Gather input from stakeholders and specialists; execute external consultation procedures if required.

### Step 11: Decide

Authorized decision-makers approve proceeding, modifying, delaying, or halting the activity; specify conditions, actions, and accountability.

### Step 12: Monitor and update

Track actions, metrics, and changes. Revisit the PIA when purposes, data, scale, technology, recipients, or risk context shift.

## 16. PIA report contents

A PIA report must provide enough information for decision-makers to understand the activity, impacts, risks, and choices.

| Section | Content |
|---|---|
| General info | Activity name, version, date, owner, and participants |
| Objective | Reason for assessment and decision supported |
| Screening | Result and rationale for in-depth assessment |
| Processing description | Purpose, subjects, data, scale, technology, and recipients |
| Data flows | Diagram of collection, use, storage, sharing, and deletion |
| Applicable obligations | Relevant legal, contractual, and policy requirements |
| Necessity | Alternatives, minimization, and proportionality |
| Impacts | Harm scenarios, subject groups, and consequences |
| Risk evaluation | Likelihood, impact, controls, and residual risk |
| Mitigations | Actions, owners, deadlines, and evidence |
| Consultation | Parties consulted, feedback, and disposition |
| Decision | Proceed, adjust, delay, or halt; attached conditions |
| Monitoring | Metrics, review dates, and reassessment triggers |
| Approval | Decision-maker and approval date |

### Documenting assumptions and limitations

If a subprocessor, storage location, or deletion method has not been verified, clearly state the limitation, accountable owner, and verification deadline. Do not present assumptions as verified facts.

### Version management

Log every change in scope or measures. Retain prior and updated versions to trace decisions, risk shifts, and adjustment rationale.

## 17. Integrating PIA into product and change lifecycles

PIAs are effective when embedded in active workflows rather than treated as standalone one-off forms.

### Ideation stage

Screen early to spot unclear purposes, sensitive data, or high-impact technologies. Outcomes can shape feature choices and product options.

### Design stage

Map data flows, evaluate alternatives, and specify privacy-by-design/default measures and vendor requirements.

### Development stage

Inspect test data, permissions, logs, configurations, notice UIs, and rights execution capabilities. Avoid using real data in test environments unless necessary.

### Pre-deployment

Verify PIA actions are closed, critical safeguards operate, documents are approved, and operators are briefed.

### Operations

Monitor complaints, rights requests, incidents, vendor changes, purpose shifts, and metrics. Check whether actual operations still match the PIA.

### Upon change or retirement

Reassess when data, purposes, scale, technologies, recipients, or retention change. At retirement, confirm data is returned, deleted, or retained under valid grounds.

## 18. Tracking actions and metrics

PIAs often generate actions across multiple teams. Tracking mechanisms are needed so actions are not forgotten once a report is approved.

### Action record fields

- Action ID and linked PIA.
- Risk scenario or finding addressed.
- Description of desired outcome.
- Owner and coordinating units.
- Priority and deadline.
- Dependencies and resources.
- Completion evidence.
- Verifier and verification result.
- Residual risk and related decisions.

### Sample metrics

| Metric | Meaning |
|---|---|
| Percentage of projects privacy-screened pre-deployment | Measures lifecycle integration of PIA |
| Percentage of PIAs completed before deployment decision | Measures assessment timeliness |
| Overdue PIA actions by severity | Tracks mitigation gaps |
| Percentage of actions verified for effectiveness | Measures real outcomes |
| Number of processing changes triggering reassessment | Tracks change management |
| Number of unverified data flows | Identifies mapping blind spots |
| Percentage of vendors with suitable privacy assessments | Tracks processing chain oversight |
| Rights requests or complaints tied to activity | Signals individual impact and experience |
| Incidents or deviations rooted in data processing | Tracks control effectiveness |

Metrics must be interpreted alongside scope, scale, risk severity, and data quality. Low PIA counts are not necessarily positive; screening may be insufficient. High PIA counts also fail to prove strong governance if assessments are merely perfunctory.

## 19. Example: PIA for a scheduling and notification app

An enterprise develops an app allowing customers to book service appointments. The app plans to collect name, phone number, appointment time, address, device location, and usage history. Data is sent to the operational platform and a messaging vendor for appointment reminders.

### Processing description

The primary purpose is creating and managing bookings, sending related notifications, and supporting customers. Data subjects are customers and contact persons. Location data may be collected when users invoke a location-finder feature.

### Screening

An in-depth PIA is considered because the app involves identifying data, addresses, location, vendor sharing, and potential future purpose expansion. Whether a statutory DPIA is mandatory must be determined separately under applicable scope and legal criteria.

### Impact scenarios

- Location is collected continuously though only point-in-time search location is needed.
- Messaging vendor receives more data than needed to send notifications.
- Support staff view customer histories and addresses outside duties.
- Data is used for advertising without informing individuals appropriately.
- Data persists in copies after purpose completion.

### Necessity evaluation

Name, phone number, and appointment time may be necessary for booking. Continuous location may be unnecessary; the app can request a one-time location when the user selects location search. The messaging vendor may only need the phone number, minimal reminder text, and a transaction ID.

### Mitigations

- Request location only when the user actively invokes the relevant feature.
- Do not store location history without a defined purpose and valid basis.
- Limit data sent to the messaging vendor.
- Enforce role-based access for support personnel.
- Log access and review permissions.
- Set retention and deletion schedules aligned with purposes.
- Deliver clear notices and rights execution workflows.
- Inspect contracts, subprocessors, and data deletion mechanisms.

### Decision

The activity can be considered for deployment after critical controls are implemented and verified. If vendor storage locations or deletion mechanisms remain unconfirmed, establish clear pre-conditions before transferring live data.

## 20. Example: PIA for an employee performance analytics system

An organization plans to use login data, app usage time, meeting calendars, and work outputs to generate an employee performance dashboard. The system may produce scores and alert managers when an employee scores low.

### Potential impacts

- Excessive monitoring eroding workplace privacy.
- Activity metrics failing to reflect true work quality.
- Flawed scores or biased models harming evaluations, bonuses, or opportunities.
- Employees not understanding what data is collected and how it is used.
- Data reused for disciplinary or hiring purposes beyond original scope.
- Employees struggling to object due to employment dependency.

### Assessment questions

- Can management goals be met with less granular data?
- Is monitoring outside working hours necessary?
- Must communication content be analyzed, or do aggregated metrics suffice?
- Are scores used for decisions with significant impact?
- Do humans review context and allow employee feedback?
- How long is data retained and who can access it?
- How are employees informed and consulted?

### Measures

The organization can eliminate off-hours tracking, limit data to necessary scope, favor aggregate statistics, prohibit using automated scores as the sole basis for major decisions without valid grounds, enable human review, test for bias, and provide explanation and feedback channels. Legal and HR must check obligations governing labor relations and personal data.

### Decision

If goals cannot be met without excessive surveillance or disproportionate impact, redesign or decline deployment. Management convenience alone does not justify continuous monitoring.

## 21. Privacy in AI, profiling, and automated decisions

AI systems can process multi-source data, create new inferences, and affect individuals in hard-to-detect ways. A PIA must examine input data, models, outputs, and how humans use those outputs.

### Input and training data

Identify sources, purposes, usage rights, representativeness, accuracy, and sensitive data. Check whether data contains inappropriate material or can re-identify individuals.

### Inferences and derived data

Models may infer attributes never directly provided. Assess accuracy, sensitivity, whether individuals can know or object, and risks of repurposing inferences.

### Profiling

Analyzing or predicting traits, preferences, behavior, or risk levels can build personal profiles. A PIA must evaluate criteria, data, reliability, discrimination potential, and profile consequences.

### Automated decisions

Identify which decisions are automated, whether humans review, impact severity, explanation mechanisms, and how individuals request reconsideration. Specific legal mandates depend on applicable frameworks.

### Testing and monitoring

- Evaluate data quality and bias.
- Test outputs across relevant demographic groups.
- Monitor drift and model changes.
- Record model versions, datasets, and parameters.
- Maintain mechanisms to intervene, halt, or roll back versions.
- Control access to input data and outputs.

## 22. Integrating PIA with vendor management and data sharing

Privacy risks can emerge at any point in the processing chain. Organizations must know whom data is shared with and how those parties use it.

### Information to gather

- Roles and responsibilities of each party.
- Purposes, data categories, and data subject groups.
- Processing and storage locations.
- Subprocessors and change-approval mechanisms.
- Access permissions of vendor staff.
- Safeguards, monitoring, and incident response.
- Assistance with exercising individual rights.
- Retention limits, data return, and deletion.
- Cross-border transfer mechanisms if applicable.
- Assessment evidence and appropriate inspection rights.

### Data transfers

When data moves to another country or region, identify origin, destination, recipients, purposes, transfer mechanisms, and applicable legal mandates. Do not assume encryption or standalone contract clauses satisfy all transfer requirements.

### Subprocessor changes

Primary vendors may add new subprocessors or shift processing locations. Contracts and change management workflows must require advance notification, impact assessment, and proper approval before changes take effect.

## 23. Records, evidence, and PIA management

PIA records demonstrate that assessments and decisions were conducted responsibly. Records also support reassessment when activities change.

### Records to retain

- Screening results and decision rationale.
- Processing activity description and purposes.
- Data flow maps and versions.
- Catalog of data, subjects, recipients, and subprocessors.
- Necessity and proportionality evaluations.
- Impact scenarios and rating methodology.
- Existing and supplemental safeguards.
- Residual risk and acceptance or treatment decisions.
- Consultation input and responses.
- Action plan, owners, deadlines, and evidence.
- Approval decisions and review schedule.

### Evidence quality

Evidence must be relevant, complete, accurate, current, traceable, and protected. Vendor or project owner assertions must be corroborated against contracts, configurations, test results, or appropriate artifacts.

### Protecting PIA records

Records may contain system diagrams, data flows, vulnerabilities, vendor details, and personal data. Restrict access, store securely, version properly, and follow retention limits.

## 24. Monitoring, reassessment, and change management

A PIA is a living document tied to the processing activity. Assessments must be updated when initial assumptions no longer hold.

### Reassessment triggers

- Changes to purposes or processing bases.
- Additional data collection or increased sensitivity.
- Increases in subject count or geographic scope.
- Adding recipients, subprocessors, or transfers.
- Changes to algorithms, AI models, or automated decisions.
- Changes to retention periods or deletion methods.
- Emerging complaints, rights requests, or incidents.
- Key controls losing effectiveness.
- New regulations, contracts, or guidance.
- Observing real impacts differing from initial assumptions.

### Periodic reviews

Even without major changes, set review cadences based on risk severity and pace of change. High-risk activities or fast-changing technologies may require more frequent reviews.

### Monitoring safeguard effectiveness

Do not merely check whether actions closed; verify whether safeguards stay effective, introduce side effects, and remain aligned with live operations.

### Incidents and lessons

When an incident, complaint, or rights request occurs, cross-check the PIA to see whether the scenario was identified, which assumptions failed, and which safeguards underperformed. Findings can drive updates to the PIA, procedures, or design.

## 25. Common mistakes

**Conducting PIAs too late.** Once designs and contracts are fixed, options shrink and organizations may end up only logging risks without reducing them.

**Evaluating only data security.** Encryption and access controls do not solve excessive collection, purpose misuse, or adverse decisions.

**Overly broad purpose descriptions.** Unclear purposes make it hard to define needed data and usage limits.

**Failing to map data flows.** Missing APIs, logs, backups, subprocessors, or derived data leaves scope gaps.

**Considering only organizational impact.** PIAs must center on individual rights and interests even when the organization faces no direct financial loss.

**Treating pseudonymized data as anonymized.** If re-linkage remains possible, identification risk persists.

**Using scores without explanation.** Matrices do not replace scenarios, evidence, assumptions, and reasoning.

**Listing only planned safeguards.** Unimplemented controls cannot count as reducing risk.

**Failing to consult the right people.** Lacking legal, privacy, engineering, operations, or affected group input can leave major impacts unseen.

**Not managing subprocessors.** Actual flows may extend beyond what primary contracts describe.

**Treating risk acceptance as exempting obligations.** Internal decisions do not eliminate individual rights or legal duties.

**Failing to update PIAs after changes.** Outdated reports stop reflecting current purposes, data, and controls.

**Closing actions without verifying effectiveness.** Completing paperwork or configurations does not prove impacts fell.

## 26. PIA quality checklist

Before approval, assessment teams can use this checklist:

1. Are PIA owner, objective, and scope clear?
2. Are screening results and rationale for/against in-depth review saved?
3. Are processing purposes specific and defined upfront?
4. Are data subjects, data categories, scale, and vulnerable groups identified?
5. Does the data flow map include systems, APIs, subprocessors, logs, and backups?
6. Are party roles and data recipients verified?
7. Have necessity, proportionality, and less intrusive alternatives been examined?
8. Are retention limits, deletion, and derived data handling clear?
9. Have impacts on individuals been analyzed via concrete scenarios?
10. Do risks account for likelihood, severity, scope, and remediability?
11. Do mitigations have owners, deadlines, and effectiveness evidence?
12. Has residual risk been assessed and routed to proper authority?
13. Has consultation feedback been recorded and addressed?
14. Have DPIA or consultation duties under applicable law been verified?
15. Does the rollout decision carry clear conditions and accountability?
16. Are metrics and reassessment triggers established?
17. Are records protected, versioned, and traceable?

## Self-check

**Scenario:** An e-commerce platform wants to add a purchase-likelihood prediction feature. It plans to combine order history, search keywords, approximate location, visit timestamps, and support interaction data. An AI vendor will process the data to build interest segments and prediction scores. The product team wants to retain data indefinitely to improve future models. Users currently receive only a generic notice stating data is used to improve services.

Determine:

- Why should this activity be screened and potentially undergo an in-depth PIA?
- Which data categories, subjects, recipients, and flows must be described?
- Which purposes need clarification and which data may be unnecessary?
- What privacy impacts could arise from profiling and interest inference?
- What measures can reduce data volume, limit purposes, and boost transparency?
- How should the AI vendor and derived data be assessed?
- What conditions must be met before launch and when must reassessment happen?

**Suggested answer:** The activity combines multiple sources, creates profiles and interest inferences, shares data with an AI vendor, and plans unlimited retention. Describe input data, sources, purposes, duration, systems, recipients, subprocessors, and output usage. Product must define concrete prediction purposes, check truly needed data, consider dropping location or lowering precision, limit retention, and assess aggregated data options. Impacts may include sensitive attribute inference, unwanted ads, discrimination, loss of control, and repurposing outputs. Controls include clear notices, purpose limits, objection or choice rights per applicable rules, access controls, bias testing, limiting score usage, and human review workflows for significant decisions. Assess vendor role, training data, processing locations, subprocessors, deletion rights, and data usage terms. Launch only after key safeguards are verified, residual risk is properly approved, and applicable legal obligations are confirmed. Reassess when models, data, purposes, vendors, or scale change.

## Conclusion

A privacy impact assessment helps an organization understand and mitigate how personal data processing affects human rights and interests. A quality PIA accurately describes purposes, data, subjects, processing flows, and participating parties; tests necessity, proportionality, and minimization; identifies harm scenarios; assesses risks; and defines verifiable safeguards. Results must be consulted on, approved by authorized leaders, translated into owned actions, and tracked across the processing lifecycle. Whenever purposes, data, technologies, or recipients change, revisit the PIA so it stays true to operations. In this way, privacy enters design and operational decisions rather than being examined only after problems emerge.
