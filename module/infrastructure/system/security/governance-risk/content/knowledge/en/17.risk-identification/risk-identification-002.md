# Stakeholder Interviews

People who directly operate systems, handle data, serve customers, or manage vendors often recognize situations that could disrupt organizational objectives before those situations appear in incident reports. Stakeholder interviews help the risk governance team gather that knowledge in a structured way, uncover blind spots in existing records, and turn scattered observations into verifiable risk scenarios.

In information security risk governance, interviewing is a risk identification method. It supports understanding assets, objectives, threats, weaknesses, existing controls, dependencies, and potential consequences. Interview findings serve as inputs for further analysis and evaluation; a statement raised during a discussion does not automatically become a verified fact or a conclusion on risk level.

## Learning Objectives

After this lesson, learners can:

- Explain the role of interviews in the information security risk identification process.
- Identify the right stakeholder groups to involve based on assets, processes, and assessment scope.
- Prepare objectives, topics, questions, and evidence requests prior to an interview.
- Conduct semi-structured interviews, ask open-ended questions, and probe with concrete examples.
- Record, verify, and translate interview information into risk scenarios.
- Recognize biases, information gaps, and how to handle disagreements among stakeholders.

## 1. Role of interviews in risk identification

Risk identification needs to answer basic questions: what could happen, to which asset or activity, why it could happen, and what impact the organization might suffer. Technical documentation and governance records provide part of the answer, but often do not fully reflect how work actually takes place in practice.

For example, a system diagram may show that an application is backed up daily. An operations engineer may note that the most recent restore failed because the backup lacked the decryption key. Business staff may add that they have no procedure to process orders when the application goes down. Together, these three perspectives yield a far more complete risk picture than merely reading backup settings.

Interviews deliver several benefits:

- **Adding context:** understanding objectives, actual workflows, peak periods, and system dependence levels.
- **Uncovering risk conditions:** finding manual workarounds, informal access rights, bypassed control steps, or undocumented dependencies.
- **Clarifying impact:** understanding how an incident could affect customers, revenue, contractual obligations, compliance, and operations.
- **Identifying existing controls:** learning how controls are designed, who operates them, how often they run, and what evidence demonstrates effectiveness.
- **Building shared understanding:** aligning stakeholders on scenarios and responsibilities requiring further verification or treatment.

Interviews do not replace inspecting configurations, logs, contracts, incident reports, or control tests. They provide information and hypotheses that the assessment team validates with appropriate evidence.

## 2. Identifying stakeholders to interview

A stakeholder is an individual or group that can affect, be affected by, or hold information relevant to risks within the assessment scope. Interviews should not be limited to leadership or the IT department. Information security risks often arise at the intersection of people, processes, technology, vendors, and business objectives.

### 2.1. Common stakeholder groups

| Group | Information they can provide | Example focus questions |
|---|---|---|
| Business unit heads or process owners | Objectives, priorities, disruption limits, decisions, and accountability | Which activities must be maintained? What level of disruption is unacceptable? |
| Asset owners | Asset value, data classification, protection requirements, and authorized users | What data does the asset hold? Who has access and why? |
| Operations staff | How systems actually run, day-to-day tasks, common errors, and response actions | Which tasks are regularly handled manually? What typically stalls the workflow? |
| Information security team | Threats, weaknesses, alerts, incidents, and security controls | What signals indicate an attack or anomalous behavior? |
| Development and system administration teams | Architecture, changes, technical accounts, configurations, and dependencies | Which components have broad access or are difficult to update? |
| Legal, compliance, and privacy | Legal and contractual obligations, notification deadlines, and retention requirements | Which incidents could trigger reporting or notification obligations? |
| Procurement and vendor management | Outsourced services, terms, commitments, and dependencies | If a vendor stops service, what alternatives does the organization have? |
| Customer support and commercial teams | Customer expectations, seasonality, service commitments, and commercial impact | At which step will customers notice an incident? |
| Internal audit or risk management | Historical findings, open issues, exceptions, and oversight mechanisms | Which recommendations remain unresolved and why? |

The list above is illustrative. One person may perform multiple roles, so clarify which capacity they are speaking from. For instance, a system administrator can describe technical configurations but is not the authority to accept business risk.

### 2.2. Stakeholder mapping

Before sending invitations, determine:

1. **Assessment scope:** which systems, processes, units, locations, data, or services are in scope?
2. **Owners and users:** who is accountable for the assets, who operates them, who uses them, and who is impacted?
3. **Dependent parties:** which vendors, platforms, integrations, or internal units does the organization rely on?
4. **Missing perspectives:** which groups hold practical knowledge but are not yet included?
5. **Authority:** who can confirm events, provide evidence, decide on measures, or accept risk?

A simple matrix can track the plan:

| Stakeholder | Role in scope | Topics to clarify | Participation format |
|---|---|---|---|
| Payment process owner | Accountable for the process | Objectives, disruption tolerance, and partner obligations | Individual interview |
| Payment platform administrator | Technical operations | Configuration, permissions, monitoring, and recovery | Individual interview |
| Reconciliation staff | Day-to-day execution | Exceptions, manual handling, and recurring errors | Small-group interview |
| Legal / compliance | Obligation advisory | Contracts, reporting requirements, and evidence retention | Individual interview |

Prioritize people with direct operational knowledge and those with decision-making authority. Interviewing only managers risks missing practical workarounds. Interviewing only operators risks missing context on organizational objectives and risk tolerance thresholds.

## 3. Preparing for the interview

An effective interview starts with a clear goal of what needs to be learned. Scheduling a meeting without concrete objectives easily leads to unfocused discussions or generic statements.

### 3.1. Define objectives and scope

Objectives should tie to a specific slice of operations, such as:

- Identifying where sensitive data is created, stored, transmitted, and shared.
- Understanding how access is provisioned, modified, and revoked.
- Identifying situations that could disrupt services or corrupt data.
- Clarifying how vendors participate in the process and their incident obligations.
- Checking how existing controls are operated and evidenced.

State the relevant timeframe and systems clearly. If the interview focuses on the payment process, avoid expanding into every enterprise security topic unless a new finding has a direct link and needs to be logged for follow-up.

### 3.2. Review available information

Before the discussion, the assessment team may review documents authorized within its scope of work, such as process diagrams, asset inventories, data flow diagrams, access policies, incident reports, audit findings, service contracts, and business continuity plans.

The goal is to prepare targeted questions and spot items needing verification. Do not assume documentation always reflects reality. Ask interviewees whether documents are up to date and what differences appear in day-to-day operations.

### 3.3. Prepare questions and recording methods

Structure questions by theme while leaving room for follow-up probes. Semi-structured interviews work well: the interviewer carries a general topic guide while digging deeper when important details emerge.

Before starting, agree on:

- Duration and participants.
- How the information will be used and how notes will be stored.
- Whether the session is recorded; record only when disclosed and consented to under applicable rules.
- Which sensitive details require restricted access.
- How notes will be confirmed and who will provide follow-up evidence afterward.

Make it clear that the purpose is to understand conditions and improve risk governance, not to assign blame for an unverified issue.

## 4. Conducting a flexible, structured interview

An interview typically follows four phases: opening, exploring operations, probing risk scenarios, and confirming takeaways.

### 4.1. Opening and setting context

Introduce the objective, scope, duration, and how the information will be used. Confirm the participant's role and relationship to the assets or process. Begin with easy-to-answer questions so interviewees can describe the work in their own words.

Examples:

- Which part of this process are you responsible for?
- What steps does a typical transaction go through?
- Which systems or teams must be functioning for the process to complete?

### 4.2. Exploring operations and assets

Ask questions to identify critical data, systems, people, and dependencies:

- What types of data does the process create or use?
- Where is the data stored and which parties is it shared with?
- Which accounts or roles hold the highest privileges?
- Do any steps depend on a single individual, device, or vendor?
- Which times of the month or year carry the highest workload?

When hearing a response, ask for a recent example. A statement such as "access is reviewed periodically" needs clarification: how often, by whom, which scope is checked, and what evidence exists.

### 4.3. Eliciting risks with open-ended questions

Open-ended questions help participants surface situations the assessment team has not yet considered:

- What could prevent your work from completing on time?
- Which step is most prone to mistakes or being skipped?
- If a critical account were exposed, what could happen next?
- Under what circumstances could data be viewed, altered, deleted, or become unavailable?
- Which external services does the system depend on?
- Are any exceptions handled manually or without a formal procedure?
- Which controls sometimes cannot be executed as designed?
- What incidents or near misses have occurred previously?

Avoid simply asking "Are there any risks?". That question is too broad and usually produces generic replies like "no issues" or "there's a risk of cyberattack."

### 4.4. Probing with follow-up questions

When an issue is raised, clarify its components:

| Component to clarify | Follow-up questions |
|---|---|
| Asset | Which data, system, service, or process is involved? |
| Condition / cause | What enables this situation? Are there factors making it more likely? |
| Event | What specifically could happen? Who or what component could perform that action? |
| Consequence | If it happens, which work is affected? Could data be exposed, altered, or inaccessible? |
| Controls | What measures currently prevent, detect, or reduce harm? |
| Evidence | Are there logs, tickets, reports, test results, or records confirming this? |
| Likelihood and timing | When does this condition typically arise? Do seasonal peaks or changes increase exposure? |
| Accountability | Who operates the control? Who can verify it and who has decision authority? |

For example, when an interviewee says "the vendor sometimes responds slowly," ask which service depends on them, what delays have occurred before, which process is affected, whether response time commitments exist in the contract, and whether the organization has an alternative option.

### 4.5. Closing and confirming

At the end of the session, summarize the situations heard, clarified points, assumptions, and open gaps. Ask participants whether any part of the workflow was misunderstood or any dependencies were missed. Agree on who will supply evidence, response deadlines, and how to handle items requiring confirmation from another unit.

Do not declare a risk confirmed solely because participants agreed with the summary. They confirm what was discussed within their knowledge; the assessment team still needs to verify evidence and cross-check related perspectives.

## 5. Topic-based question bank

The bank below supports interview preparation. Select questions suited to the participant's role instead of reading the entire list as a rigid questionnaire.

### 5.1. Objectives, assets, and data

- Which output of the process is considered most critical?
- Which data is sensitive or requires high accuracy?
- How is data collected, stored, transmitted, and destroyed?
- Who is allowed to access, export, or share data?
- Is any data stored on personal devices, shared folders, or external tools?

### 5.2. Access rights and people

- What approval steps are required to grant new access?
- When an employee transfers roles or leaves, how is access revoked?
- How are shared accounts or service accounts managed?
- Are there activities requiring elevated privileges that lack adequate monitoring?
- Through which channels do staff know to report suspicious behavior or incidents?

### 5.3. Technology and operations

- Which component represents a single point of failure for the process?
- How are configuration or software changes tested and approved?
- What alerts monitor the system?
- When was the latest backup tested for restoration?
- Are legacy systems or unsupported components still kept in operation?

### 5.4. Vendors and dependencies

- Which services would be directly impacted if the vendor went offline?
- To what extent can the vendor access internal data or systems?
- How does the organization receive notifications of incidents and service changes?
- What do contracts specify regarding recovery times, support, and data protection responsibilities?
- Is there a failover plan or interim manual workflow when the service is unavailable?

### 5.5. Incidents, controls, and recovery

- What incidents or near misses have been recorded?
- Which controls prevented a past incident from escalating further?
- Are any controls documented on paper but rarely executed in practice?
- Who detects, triages, and coordinates incident response?
- How long does the organization need to restore operations and data?
- Which lessons from past incidents have not yet been translated into actions?

## 6. Recording information and converting it into risk scenarios

Interview notes should be detailed enough for others to understand the context, trace sources, and separate verified facts from opinions or assumptions. Avoid recording only a list of keywords such as "passwords," "vendor," or "backups."

### 6.1. Interview record template

| Field | Information to record |
|---|---|
| Interview ID | Unique reference identifier |
| Date and scope | Time, process, system, or asset discussed |
| Participants | Roles and business units; limit personal data per retention rules |
| Interviewers | Facilitator and note-taker |
| Key observations | Points described by participants |
| Examples or events | Specific situations, timing, and known scope |
| Cause / condition | Conditions believed to give rise to the situation |
| Plausible event | What could happen to the asset or process |
| Potential consequences | Impact on data, operations, customers, finances, or compliance |
| Existing controls | Measures, operators, and evidence mentioned |
| Evidence to collect | Documents, logs, configurations, or individuals needed for confirmation |
| Verification status | Checked, newly raised, pending confirmation, or differing views |
| Next actions | Action owner and due date |

Record the source of every observation. If two people describe things differently, capture both perspectives and define what needs verification; do not arbitrarily pick the more convenient view.

### 6.2. Turning accounts into scenarios

Suppose an operations staff member states: "When an employee leaves unexpectedly, sometimes their account remains usable for a few days because HR sends the notice late."

This information can be analyzed as follows:

| Element | Preliminary content |
|---|---|
| Asset | User accounts and business data accessed through those accounts |
| Condition / cause | Departure notification process between HR and account administration is not timely |
| Risk event | A departed employee's account can still be used to access systems |
| Consequence | Individuals no longer authorized may access or download data; the organization struggles to prove timely access revocation |
| Controls to verify | Access revocation workflow, HR roster reconciliation, login alerts, and access reviews |
| Required evidence | Offboarding tickets, notification timestamps, account disablement logs, and access review reports |

Preliminary risk statement:

> Because employee status change notices are not forwarded promptly to identity administration, departed employees' accounts may remain active and be used to access business data, resulting in unauthorized access and affecting the organization's information protection obligations.

This remains a hypothesis requiring verification. The assessment team must inspect specific cases, actual revocation timelines, permission scopes, and the effectiveness of existing controls before determining the risk level.

## 7. Verifying information and handling discrepancies

Interviews can be influenced by memory, perspective, personal interests, or participant familiarity. Therefore, the assessment team must verify important claims.

### 7.1. Cross-checking multiple sources

Information can be cross-checked against:

- Approved records and standard operating procedures.
- System configurations, account lists, and access permissions.
- Access logs, alerts, and incident reports.
- Change tickets, service requests, and exception logs.
- Backup, recovery, or control test results.
- Contracts, service addenda, and vendor reports.
- Interviews with other operators or process owners.

For example, a manager states that all privileged accounts are reviewed monthly. Inspect review history, the scoped account list, approvers, and evidence that unneeded permissions were removed. If only calendar invites exist without review results, there is insufficient basis to conclude the control operates effectively.

### 7.2. Distinguishing facts, opinions, and assumptions

- **Verified facts:** supported by appropriate evidence, e.g., logs showing an account remained active after the contract termination date.
- **Participant opinions:** views or judgments based on experience, e.g., "access revocation is usually slow."
- **Assumptions requiring verification:** statements temporarily used to frame a scenario without evidence, e.g., "that account can access all customer records."

Labeling status prevents readers from mistaking verbal accounts for test results. For information that strongly affects decisions, identify the person responsible for verification and a completion deadline.

### 7.3. Handling differing opinions

Two departments may describe the same process differently because they see different steps. For example, HR believes departure notices are sent the same day, while IT states requests arrive only on the next business day.

When discrepancies arise:

1. Record each perspective accurately along with the provider's role.
2. Identify whether the difference lies in timing, scope, terminology, or responsibility.
3. Request an example or record from a concrete case.
4. Cross-check timestamps and actual workflows.
5. Update verification results, who confirmed them, and what remains unclear.

Do not force verbal consensus when evidence is insufficient. Disagreement may indicate that the process is not uniformly understood or handoff responsibilities are unclear; that itself may be a risk-relevant finding.

## 8. Common biases and errors in interviews

| Error or bias | Manifestation | Mitigation |
|---|---|---|
| Leading questions | "Do you agree this process is insecure?" | Use neutral phrasing: "What situations could cause this process to fail?" |
| Asking only managers | Information reflects policy on paper but misses actual practice | Also interview direct operators and users |
| Confirmation bias | Ignoring data that contradicts initial beliefs | Actively ask what could prove the assumption wrong |
| Blaming individuals | Focusing on the operator while overlooking process design | Ask about tools, guidance, authority, and working conditions |
| Overly broad questions | "Are there any security issues?" | Break down by assets, processes, access rights, data, and dependencies |
| Accepting generic answers | "We have backups" recorded as an effective control | Ask about scope, frequency, operator, and restore test results |
| Treating opinions as facts | Unverified claims entered directly into the risk register | Tag verification status and source for every claim |
| Missing source attribution | Unclear who provided the claim or where evidence resides | Record interview ID, role, reference documents, and follow-up actions |
| Scope creep | A minor issue pulls the interview off track | Log out-of-scope items for triage and routing to the proper contact |

Interviewers should listen actively and avoid arguing to defend their own hypotheses. When an answer is unclear, restate it in neutral language and ask the participant to confirm.

## 9. Organizing interviews in a risk governance program

Interviews create value only when results feed into the governance process and have clear ownership.

### 9.1. Roles and responsibilities

- **Risk governance team or assessors:** define scope, prepare questions, facilitate, record, and synthesize scenarios.
- **Interviewees:** provide information within their knowledge, highlight uncertainties, and point to relevant evidence.
- **Asset or process owners:** confirm context, asset value, objectives, and operational impact.
- **Risk owners:** review scenarios, coordinate assessment, and track treatment actions within their authority.
- **Control owners:** confirm how controls are designed, operated, and evidenced.
- **Governance authority:** review issues exceeding risk appetite or requiring exception decisions.

One individual may hold multiple roles. Records should clearly show the accountability of each role for specific decisions.

### 9.2. Post-interview outputs

After each session, the assessment team should finalize:

1. Interview notes and information sources.
2. List of newly identified or updated assets, processes, and dependencies.
3. Preliminary list of risk scenarios with causes, events, and consequences.
4. List of existing controls requiring verification.
5. List of missing evidence and responsible providers.
6. Out-of-scope items to route to the appropriate contact.

Scenarios with sufficient information move into analysis and evaluation according to organizational methodology. Scenarios lacking data stay in a pending verification state with assigned actions and deadlines. Formal risk ratings should not be assigned based solely on impressions from a single interview.

### 9.3. Protecting interview information

Notes may contain personal data, configuration details, vulnerabilities, or contractual information. Organizations need appropriate classification, access controls, retention periods, and sharing rules. Collect only information necessary for assessment objectives; avoid recording unrelated sensitive details. When using quotes or examples in reports, follow internal anonymization and approval requirements.

## 10. Practical example: interviewing the order processing workflow

An online retailer wants to identify risks in its order processing workflow. The assessment team interviews three roles: operations manager, platform administrator, and reconciliation staff.

**Information gathered:**

- The operations manager states orders must be reconciled before being sent to the warehouse.
- The platform administrator states order data is synced through an integration service operated by an external vendor.
- Reconciliation staff state that when the sync service is slow, they download data files and re-enter them manually; files are occasionally emailed to coordinate processing.

**Preliminary analysis:**

| Component | Observation |
|---|---|
| Assets | Order data, customer information, and sync service |
| Cause / condition | Dependence on an external service; fallback relies on manual files; file sharing channel may not be adequately controlled |
| Risk event | Sync service disruption or data sent over an unsuitable channel |
| Consequences | Delayed order processing, manual data entry errors, or unauthorized access to customer data |
| Controls to verify | Service commitments, encryption in transit and at rest, file access permissions, record reconciliation, and temporary file deletion procedures |
| Evidence to collect | Vendor contract, sync logs, masked file samples, fallback procedures, and reconciliation records |

**Follow-up questions:**

- How long and when has the service experienced outages?
- Which data fields are in the fallback file? Are any fields unnecessary for reconciliation?
- Which channel sends the file, who receives it, and who can download it?
- Is there encryption, a retention limit, and a deletion step after completion?
- How are duplicate or erroneous entries detected?
- If the vendor fails to recover on time, what alternative handles the orders?

The assessment team does not immediately conclude that data was exposed. Interview findings only indicate that a manual workaround may introduce extra exposure points. Configuration samples, transmission channels, access rights, and operational history must be inspected to determine actual exposure.

## 11. Practice workflow and checklist

The following workflow can be used for a risk identification interview cycle:

1. **Define scope:** specify assets, processes, units, and assessment objectives.
2. **Build stakeholder list:** identify owners, operators, users, support teams, and third parties.
3. **Set session objectives:** select specific topics to clarify rather than asking everything at once.
4. **Prepare questions and evidence requests:** review available documents and draft open-ended and follow-up questions.
5. **Invite and brief:** send purpose, scope, duration, recording method, and preparation requests.
6. **Conduct interview:** listen, ask for examples, and clarify causes, events, consequences, and controls.
7. **Summarize and confirm:** recap content, open points, and next actions.
8. **Cross-check evidence:** verify key claims and compare against other perspectives.
9. **Draft risk scenarios:** record assets, causes, events, consequences, controls, and verification status.
10. **Hand off and track:** pass scenarios to responsible owners for analysis, evaluation, or treatment.

Before closing an interview session, self-check:

- Were objective and scope clearly stated?
- Were perspectives obtained from both direct operators and accountable owners?
- Does each major claim have an example, source, or verification action?
- Were facts, opinions, and assumptions clearly separated?
- Were existing controls and operational evidence asked about?
- Were impacts on data, services, customers, and obligations considered?
- Does every follow-up action have an owner and due date?

## 12. Self-check

### Question 1

An assessment team interviews only the Head of IT to identify risks for the timekeeping system. Which perspectives might be missed?

**Hint:** the team may lack input from HR, department managers, employees using the system, payroll staff, and the vendor. Those parties can uncover data discrepancies, workarounds, payroll impacts, and service dependencies.

### Question 2

An interviewee says: "We always back up all data completely." List at least four follow-up questions to verify the claim.

**Hint:** ask about data scope, frequency, backup storage location, access controls, encryption, retention period, failure monitoring, and the most recent restore test. Request appropriate evidence such as backup reports and restore test results.

### Question 3

Why should every claim made in an interview not be entered immediately into the risk register as a verified fact?

**Hint:** participants may know only part of the workflow, rely on memory, or hold an individual perspective. Separate facts, opinions, and assumptions, then verify against documents, configurations, logs, or independent sources.

### Practical exercise

Choose a familiar workflow such as new hire access provisioning, payment processing, data backup, or vendor management. Plan interviews with one process owner and one direct operator.

| Item | Requirement |
|---|---|
| Scope | State the assets, process, and objectives to protect |
| Stakeholders | Identify the roles of both interviewees and why they were chosen |
| Questions | Prepare at least five open-ended questions and three follow-up questions |
| Scenario | Draft one preliminary scenario with cause, event, and consequence |
| Evidence | Specify documents or data to collect for verification |
| Actions | Assign owners and due dates for missing information |

Once completed, check whether your questions are neutral, whether information is attributed to sources, and whether the scenario clearly distinguishes conditions, events, and consequences.

## Key Takeaways

Stakeholder interviews help identify risks from the perspectives of those who understand actual assets and operations. Output quality depends on selecting the right participants, preparing targeted questions, asking for concrete examples, recording sources, and verifying claims. When verbal accounts are converted into scenarios containing causes, events, consequences, controls, and evidence, the organization gains a stronger basis to analyze risks, assign accountability, and select appropriate actions.
