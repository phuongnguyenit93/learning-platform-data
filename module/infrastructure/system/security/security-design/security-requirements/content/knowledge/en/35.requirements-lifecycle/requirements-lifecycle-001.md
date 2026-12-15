# Security Requirements Elicitation

## 1. Purpose of Elicitation

**Security requirements elicitation** is the process of clarifying what the system needs to protect, against which harmful scenarios, under which operating conditions, and according to which constraints. The output consists of requirements with clear origin, scope, and basis for further specification, design, and verification.

Elicitation includes discussions with stakeholders, observing actual work, analyzing documentation, and reviewing misuse scenarios. Users typically describe what they want to do; the development team must work with them to uncover what needs to be prevented, what data needs to be protected, and what behaviors need to be traced.

For example, the statement "support agents need to view customer tickets" does not answer:

- Which tenant's customer tickets may the agent view?
- Must the agent be assigned to the handling group?
- Do attachments, exports, and background jobs share the same access restrictions?
- When an agent switches groups or leaves the company, how long do old permissions persist?
- Who can view access history, and what data appears in logs?

In the security requirements design module, this activity creates the initial link among **information security objectives, threat models, risks, architecture, and test criteria**. Authentication, authorization, data protection, logging, and recovery must be placed in a concrete business context.

[OWASP SAMM — Software Requirements](https://owaspsamm.org/model/design/security-requirements/stream-a/) encourages starting from functionality, protection objectives, and misuse perspectives to identify suitable requirements. Requirements must be specific, measurable, and relevant to the application.

After this lesson, learners should be able to:

1. Identify the people and information sources that need to participate in elicitation.
2. Ask questions to uncover assets, permissions, risks, and exception scenarios.
3. Turn initial statements into candidate requirements that can be further clarified.
4. Record sources, assumptions, conflicts, and the person responsible for confirmation.
5. Prepare sufficiently clear inputs for subsequent specification and requirements management steps.

## 2. Distinguishing Captured Information

A discussion session often produces many types of information. Putting all of them into a "security requirement" list makes it difficult for the team to design and test the exact things that need protection.

| Information Type | Example | How to Use |
| --- | --- | --- |
| Protection objective | Prevent agents from reading customer data outside their assigned scope | Basis for deriving detailed requirements |
| Business event | An agent can transfer from one handling group to another | Input for the access permission lifecycle |
| Asset | Support ticket content, attachments, contact information | Identify objects that need protection |
| Threat scenario | An authenticated user changes a ticket ID to read another tenant's data | Basis for access control requirements |
| Candidate requirement | Every ticket-reading path must check the subject's permission for the tenant and ticket | Add to the list for clarification and confirmation |
| Proposed solution | Use a specific policy engine library | Record separately for review during the design phase |
| Effective constraint | The application must integrate with the organization-designated IdP | Record the source, scope, and person confirming the constraint |
| Assumption | The email provider does not retain content longer than necessary | Requires evidence; not yet treated as fact |
| Open question | How long must closed tickets be retained? | Assign an owner to answer and a response deadline |
| Evidence of current state | A report shows an old account can still download files | Input for identifying gaps and risks |

Separating requirements from solutions helps keep the purpose clear. "Every ticket-reading API must enforce the defined access policy" states the outcome to achieve. "Use library X" is an implementation choice, unless the organization has issued it as a constraint with a clear source.

It is also necessary to distinguish:

- **Security functional requirements:** authentication, permission management, event logging, or session revocation functions.
- **Quality attributes with security significance:** data loss limits, recoverability, or availability under defined conditions.
- **Process and supplier requirements:** how evidence is handed over, how incidents are handled, or how service changes are notified.

Do not lump all security requirements into a single "non-functional" bucket and skip specifying behavior.

## 3. Defining Scope Before Interviewing

Before asking how secure the system must be, agree on which system is being discussed.

An initial scope description should include:

- Business purpose and main user journeys.
- User groups, administrators, service accounts, and integration partners.
- Target environments: testing, staging, production.
- Data processed, where it originates, where it is stored, and who receives it.
- Interfaces: web, API, email, webhook, background jobs, data import/export.
- Dependent systems: IdP, storage, key management, logging, backup, and external services.
- Parts within project scope and assumptions about external parts.
- Planned changes that could expand risk.

### Running Example

The team is building a **multi-tenant customer support portal**. Each tenant is a customer organization. Users create tickets and upload files; support agents handle tickets by group; tenant administrators manage members. The system has APIs, email-sending jobs, file storage, report exports, and backups.

Elicitation scope must cover processing paths behind the UI. Interviewing only about the ticket-viewing screen may cause the team to miss direct file download permissions, export jobs, or data sent to an email provider.

"The supplier is responsible" does not make a risk disappear from the discovery scope. The team still needs to identify what the supplier protects, the conditions of use, and what the application itself is responsible for.

## 4. Identifying Stakeholders and What to Ask

The project sponsor does not necessarily know the entire operational workflow. Staff handling day-to-day work may know manual steps and exceptions not yet documented.

| Stakeholder | Information to Gather | Prompting Questions |
| --- | --- | --- |
| Product owner or business owner | Objectives, losses to avoid, acceptable behavior | What incident would make the business process unable to continue? |
| Direct users | Actual practices, exceptions, and out-of-system workarounds | When permissions are insufficient or the system fails, how do you currently handle it? |
| Data owner | Sensitivity, purpose of use, authorized recipients | Who needs each data field and for what purpose? |
| Security team | Threats, policies, existing detections and controls | Which harm paths do not yet have corresponding requirements? |
| Architects and developers | Data flows, interfaces, technical limits | Are there background jobs or access paths other than the user interface? |
| QA or assessors | Verifiability, test environments, and test data | How can passing behavior be distinguished from failing behavior? |
| Operations, SRE, SOC | Incident detection, on-call operations, recovery | When the IdP, logs, or data store is lost, what behavior must be maintained? |
| Legal, privacy, compliance | Obligations, contracts, and applicability conditions | Which requirements actually apply to this data type and deployment scope? |
| Procurement and supplier management | Service commitments, dependencies, audit rights, and handover | What evidence is provided and who acts when commitments are not met? |

The facilitator needs to record clearly:

- Who provided the information.
- Who has the authority to confirm business rules or related obligations.
- Who will implement the requirement.
- Who will verify the result.

One person may hold multiple roles, but do not assume that the first person to speak has the authority to decide all content.

## 5. Finding Requirements from Multiple Sources

### 5.1. Source Categories to Consider

[NIST SSDF 1.1, practice PO.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf) addresses identifying requirements from internal and external sources, maintaining them throughout the lifecycle, and communicating requirements to relevant suppliers.

For the customer support portal, a source catalog can be created as follows. The IDs are for lesson illustration only.

| Source ID | Source | Information That May Be Discovered |
| --- | --- | --- |
| SRC-BIZ-01 | Interviews with business owner and support agents | Ticket assignment rules, prohibited behaviors, support exceptions |
| SRC-DATA-01 | Data inventory with data owner | Sensitive content, copies, retention limits, and authorized recipients |
| SRC-ARCH-01 | Context and data flow diagrams | Trust boundaries, background jobs, integrations, and file download paths |
| SRC-POL-01 | Internal security policy | Authentication requirements, privileged accounts, and event management |
| SRC-OBL-01 | Applicable obligations confirmed by the responsible person | Constraints on data processing, contracts, and incident reporting |
| SRC-THREAT-01 | Threat analysis session | Cross-tenant access, account takeover, data export abuse |
| SRC-OPS-01 | Discussions with operations and drill data | Recoverability, monitoring gaps, and dependencies |
| SRC-INC-01 | Past incident reports and findings | Missing rules or rules misaligned with reality |
| SRC-SUP-01 | Supplier documentation and commitments | Service scope, protection limits, and coordination responsibilities |

Each source should have a name, version or record date, provider, and scope of applicability. For restricted-access documents, store references and appropriate conclusions rather than copying all sensitive content into the backlog.

### 5.2. Using Standards to Identify Gaps

[OWASP ASVS](https://asvs.owasp.org/) provides requirements as a basis for designing, developing, and verifying security controls for web applications and web services. When referencing an ASVS requirement, record the version to avoid confusion when IDs or content change.

How to use it during elicitation:

1. Select categories relevant to the application.
2. Cross-check against actual functionality, data, and risks.
3. Record candidate requirements with appropriate scope and verification methods.
4. Record the reason if an item does not apply.
5. Add unclear items to the list needing confirmation.

A standard checklist helps generate questions. It does not by itself supply rules on who can view which tickets, permission revocation timeframes, or acceptable business loss.

[OWASP Developer Guide — Requirements in practice](https://devguide.owasp.org/en/03-requirements/01-requirements/) also distinguishes sources of requirements for software, suppliers, and applicable obligations. Elicitation needs to cover the right sources relevant to the project.

## 6. Choosing Appropriate Elicitation Techniques

The process below is an illustrative practice. Teams may adjust the format based on system scale and risk level.

### 6.1. Scenario-Based Interviews

Start from a real user journey, such as "a support agent opens a ticket attachment," and walk through:

- Preconditions before execution.
- Who initiates it, who benefits, and who might suffer harm.
- What resources and data are used.
- Allowed behaviors and behaviors that must be denied.
- Cases of permission change, session expiration, or data becoming invalid.
- What needs to be observed to know the action occurred properly.
- How to handle failures in a dependent service.

Avoid merely asking "do we need authorization?". That question usually yields only "yes." Asking "can an agent who just switched groups still download files from the old group?" uncovers concrete rules.

### 6.2. Work Observation and Walkthroughs

Ask practitioners to walk through the current process using sample data. Observe:

- Spreadsheets or folders used to exchange information outside the system.
- Shared accounts and emergency support actions.
- Manual permission-granting steps.
- Exports downloaded locally or sent via email.
- Situations where users must ask someone else to act on their behalf.

Observation alone does not prove the current process is right. It reveals risks or needs that new requirements must address.

### 6.3. Cross-Functional Workshops

Workshops are useful when rules require confirmation from multiple parties—for example, logging relates to both incident investigation and data protection.

A working session may include:

1. Lock in the scope and flow under review.
2. Identify assets and behaviors that need protection.
3. Walk through normal flows and exceptions.
4. Pose misuse scenarios.
5. Record candidate requirements, conflicts, and open questions.
6. Read back conclusions, assign confirmers, and set response deadlines.

The facilitator must create opportunities for different roles to voice their views. Many people remaining silent does not mean they agreed with the proposed rule.

### 6.4. Document and Current-State Analysis

Read relevant documents within authorized scope: policies, contracts, designs, operational docs, and incident reports. For each statement, check:

- Is this a current rule, a future goal, or a description of the current state?
- Does it apply to this system?
- Are there conditions or exceptions?
- Who has the authority to interpret it?
- Does it conflict with another source?

Old screenshots or unversioned documents should only be recorded with the corresponding confidence level.

### 6.5. Threat and Abuse Scenario Analysis

For each function, look for ways it could cause harm by outsiders, authenticated users, insiders, or compromised integrations.

For example, the "export ticket report" function leads to these questions:

- Can someone authorized to view one ticket export the entire tenant?
- Under whose identity and permission scope is the export generated?
- Are permissions that change while the job is queued re-evaluated?
- Is the person downloading the export the same person who requested it?
- Where does the file reside and for how long?
- Are there limits on volume, rate, and audit trails?

The result is candidate requirements; it is not yet necessary to choose all implementation algorithms or technologies during the elicitation session.

## 7. Discovering Assets, Data Flows, and Trust Boundaries

### 7.1. Finding Data in Both Primary Paths and Copies

| Location | What to Elicit |
| --- | --- |
| Business database | Data fields, sensitivity, data owner, and access permissions |
| Attachments | Owner, upload/download controls, sharing scope |
| Cache and search indexes | Replicated data, lifetime, synchronization on revocation or deletion |
| Logs and monitoring data | Event fields, fields to scrub, authorized viewers |
| Export files and temp directories | Creator, recipient, retention limit, and cleanup mechanism |
| Email and external services | Transferred data, purpose, and supplier limits |
| Backups and recovery copies | Data scope, restore permissions, retention, and handling of deletion requests |
| Development and test environments | Sample data sources, masking level, and access permissions |

Do not assume deleting a primary record deletes all copies. Also do not promise a deletion deadline without clarifying backups, retention obligations, and feasibility.

### 7.2. Drawing a Diagram Sufficient to Ask Questions

~~~mermaid
flowchart LR
    U[Users and support agents] --> W[Web and API]
    W --> IDP[IdP]
    W --> DB[(Ticket data)]
    W --> OBJ[(Attachments)]
    W --> Q[Queue]
    Q --> JOB[Background jobs]
    JOB --> MAIL[Email provider]
    JOB --> EXP[(Temp exports)]
    W --> LOG[Logging system]
    JOB --> LOG
    DB --> BAK[(Backups)]
    OBJ --> BAK
~~~

The arrows depict an illustrative flow, not yet a complete security design. During a walkthrough, mark places where identity, tenant scope, access permissions, or responsible entity changes.

At each boundary, find out:

- How is the sender authenticated?
- Which attributes can the receiver trust and based on what source?
- Are user permissions propagated accurately to background jobs?
- Is data stored additionally or transferred to another entity?
- What happens when data, identity, or messages are invalid?
- Under what situations should the system deny, retry, alert, or route to manual handling?

Do not assume "inside the internal network" or "coming from the queue" is sufficient basis for trust.

## 8. Question Sets by Requirement Domain

### 8.1. Authentication and Identity Lifecycle

Elicit details about users, service accounts, and recovery mechanisms:

- Who creates accounts, verifies identity, and grants initial permissions?
- Which operations require MFA or step-up authentication?
- Under what conditions are sessions, tokens, and service accounts revoked?
- What is the maximum effective revocation time, measured from which event?
- When the IdP is unavailable, which functions continue and under what conditions?
- Does the account recovery flow create a bypass around protections?
- Who manages, uses, and reviews emergency accounts?

Do not elicit only successful login behavior. Logout, user deactivation, group changes, lost devices, and account recovery often expose missing requirements.

### 8.2. Authorization and Data Isolation

Clarify the **subject — action — resource — condition** relationship:

- What roles exist and what are the permissions of each role?
- Can a user belong to multiple tenants or groups simultaneously?
- Do read, edit, delete, export, and permission-granting rights differ?
- Is cross-tenant support access permitted; who approves it and for how long?
- Do background jobs, file downloads, search, and exports use the same rules?
- When permissions change, how are in-flight requests handled?
- What is the default behavior when permissions cannot be determined?

An initial permission matrix can surface conflicts early. However, role matrices need to be supplemented with conditions such as tenant, assigned group, resource state, and delegated permissions.

### 8.3. Data and Privacy

Identify which data is genuinely needed, rather than collecting every possible field by default:

- What purpose does each field serve?
- Who needs to see full values, and who needs only reduced/masked detail?
- Where is data transmitted and stored?
- How do protection requirements apply to primary records, exports, logs, and backups?
- Which needs and obligations determine retention periods?
- Who confirms requests to correct, delete, or restrict data usage?
- Are there special retention holds that must be managed separately?
- Which keys, secrets, and credentials must be protected?

Record the basis for the requirement. A retention period proposed by the team must be distinguished from one confirmed by a responsible authority.

### 8.4. Logging, Detection, and Investigation

Elicit:

- Which events must be recorded: permission changes, data exports, privileged access, denied actions.
- Which fields are needed to link subject, tenant, action, resource, time, and outcome.
- Which data must be omitted or redacted: passwords, tokens, sensitive content.
- Who may read, edit, delete, or export logs.
- How logs are protected against loss and unauthorized alteration.
- Acceptable latency and how interruptions in log transport are handled.
- Who receives alerts and is responsible for responding.
- Retention period and the basis for that period.

A requirement to "log everything" easily produces both missing evidence and data exposure. The investigative purpose and minimum necessary fields must be clarified.

### 8.5. Availability, Response, and Recovery

Ask the business about the consequences of outage and data loss:

- Which functions are critical, and in what order must they recover?
- How long an outage begins causing unacceptable loss?
- What window of data loss is acceptable?
- Is per-tenant or per-ticket restoration needed?
- What dependencies are required for the service to actually operate again?
- Who has authority to initiate recovery and confirm results?
- Is a read-only mode or manual procedure needed during an outage?
- What drill evidence will be required?

**RTO** is the target time to restore operations within a defined scope. **RPO** is the target acceptable data loss window, expressed in time.

A backup schedule does not by itself define RTO/RPO, nor does it prove data is recoverable.

### 8.6. Abuse, Integrations, and Suppliers

Explore further:

- Which operations can be repeated to exhaust resources or extract data?
- What limits on volume, rate, or scope are needed, and per which subject?
- What is the impact of duplicate, delayed, or out-of-order messages?
- Which suppliers receive data and assist with incident investigation?
- When discontinuing a service, how are data and access rights handed over or destroyed?
- Which commitments need to appear in contracts or acceptance criteria?

These questions help elicit requirements for both the application and its dependencies, rather than focusing solely on source code.

## 9. Turning Raw Statements into Candidate Requirements

### 9.1. An Example from an Interview

A support agent states:

> I only need to see my group's tickets. Team leads can reassign tickets, but people outside the customer company must not see attachments.

This statement contains at least three issues to separate:

1. Read permission by assigned group.
2. Ticket reassignment permission.
3. Tenant isolation for attachments.

Points needing clarification include:

- Does "my group" mean current groups or also previously joined groups?
- Can a team lead transfer tickets within the same tenant or to another tenant?
- Can tenant administrators view all tickets?
- Can customer users view only tickets they created or all tickets of their organization?
- Can file download URLs be shared or used after permission is lost?
- Is there a special cross-tenant support workflow?

Until answers are sufficient, keep the status as needing clarification. Do not fill in a familiar permission model and treat it as a business-accepted requirement.

### 9.2. Initial Phrasing Structure

This template can be used:

**Within [scope/condition], [system or component] must [protective behavior] for [subject, action, resource], with [measurable limit if needed]; the outcome is verifiable by [expected observation or evidence].**

This template helps spot gaps; not every requirement needs a number.

Example candidate requirement after relevant roles confirm the rule:

**SR-AC-02:** When a subject requests to read a ticket or download a ticket attachment, the system must return data only if the subject holds permissions in the tenant owning the ticket and satisfies the role's access rule: support agent belonging to the currently assigned group, tenant administrator within their own tenant, or customer for a ticket they created. Cases where permissions cannot be determined must be denied.

This is a hypothetical example rule, not a default permission model for every support portal.

If there is a cross-tenant support procedure, a separate requirement is needed describing granting conditions, approvers, duration, and audit trail. Do not create implicit exceptions inside SR-AC-02.

### 9.3. Recording Verification Intent During Elicitation

| Expected Scenario | Expected Outcome |
| --- | --- |
| Agent in correct tenant and assigned group | Can read ticket and attachments within permission scope |
| Agent in correct tenant but not in group and lacking another allowing role | Denied; returns no ticket content or attachments |
| Subject in tenant A requests resource in tenant B | Denied; leaks no data belonging to tenant B |
| Customer requests ticket created by another customer | Denied per the example's rule |
| Subject invokes direct file download path | Still subject to the defined permission restrictions |
| Required permission attribute cannot be determined | Does not grant access based on missing data |

This table captures verification intent so parties share the same understanding of a requirement. Detailed evaluation plans, test data, and extended cases will be developed in a later step.

## 10. Recording Requirements with Sufficient Context

### 10.1. Fields to Include

| Field | Purpose |
| --- | --- |
| ID and name | Stable identifier for discussion and linking |
| Requirement statement | Protective behavior or property to achieve |
| Assets and scope | Relevant data, interfaces, environments, and subjects |
| Source | Interview, policy, obligation, or threat analysis |
| Rationale and risk | Explains the loss to avoid |
| Confirmer | Role responsible for deciding content |
| Verification intent | Evidence or observation establishing the outcome |
| Proposed priority | Basis for further analysis, not permission to skip |
| Assumptions and dependencies | Conditions needing confirmation or systems needing coordination |
| Open questions | Unclear details, assigned respondent, and response deadline |
| Content status | Proposed, needs clarification, or confirmed as input to specification |
| Version and history | Know what changed and why |

A complex form is not needed for every team. However, omitting the source, confirmer, or verification intent makes it hard for the team to separate agreed facts from guesswork.

### 10.2. Illustrative Record

~~~text
ID: SR-AC-02
Name: Restrict ticket and attachment reads by tenant and business permission

Scope:
- Support portal list, detail, search, and file download APIs.
- Data export flows must reference the same policy and be clarified separately.

Sources:
- SRC-BIZ-01: assignment and role rules confirmed by the business owner.
- SRC-ARCH-01: read and file download paths.
- SRC-THREAT-01: cross-tenant access scenario.

Risk:
- Exposure of another customer's ticket content or files.

Content confirmers:
- Business owner and data owner.
- Security team assists analysis; QA clarifies verifiability.

Verification intent:
- Include allowed and denied cases for each role.
- Include cross-tenant requests and direct file download paths.

Open questions:
- Policy for jobs already started before the user lost permissions.
- Cross-tenant support mechanism if genuinely needed by the business.

Status:
- Open questions need clarification before locking the full scope.
~~~

The record does not hide unknowns. Part of a rule may already be confirmed while another part still needs clarification.

### 10.3. Initial Candidate List

| ID | Candidate Topic | Primary Sources | Information Still Needing Confirmation |
| --- | --- | --- | --- |
| SR-ID-01 | Revoke access when account is disabled or group changes | SRC-POL-01, SRC-BIZ-01 | Time limits and application to sessions, tokens, background jobs |
| SR-AC-02 | Restrict ticket and attachment reads by tenant, role, assignment | SRC-BIZ-01, SRC-THREAT-01 | Support exceptions and in-flight requests |
| SR-DATA-03 | Protect ticket data across transit channels and storage locations | SRC-DATA-01, SRC-ARCH-01 | Copy scope, key management, and supplier responsibilities |
| SR-LOG-04 | Log permission changes and data exports, avoid secrets in logs | SRC-OPS-01, SRC-POL-01 | Field list, retention period, read permissions, and outage thresholds |
| SR-REC-05 | Recover critical functions and data to business targets | SRC-BIZ-01, SRC-OPS-01 | RTO/RPO, incident scope, and measurement methods |
| SR-LIFE-06 | Manage retention and deletion of ticket data and copies | SRC-DATA-01, SRC-OBL-01 | Retention basis, backups, and special holds |
| SR-SUP-07 | Security coordination requirements with email and storage suppliers | SRC-SUP-01, SRC-OBL-01 | Evidence, response times, and termination responsibilities |
| SR-ABUSE-08 | Limit abuse of ticket creation, file uploads, and data exports | SRC-THREAT-01, SRC-OPS-01 | Limit units, thresholds, and impact on legitimate users |

The list above is not yet an approved baseline. It helps the team see the scope needing clarification and avoid dropping responsibilities.

## 11. Handling Unknown Thresholds, Conflicts, and Overly Broad Requirements

### 11.1. Do Not Turn Assumptions into Mandatory Numbers

If the business says "revoke permissions immediately," the team needs to determine:

- The event that starts the clock.
- Which access paths must stop.
- Whether in-flight jobs are allowed to complete.
- Impact if there is latency.
- Mechanism to observe the outcome.

The engineering team may propose a **5-minute** limit for a specific scope, but must record this as an illustrative proposal awaiting confirmation. Do not treat that number as a standard requirement or data owner consent.

Similarly, when RTO/RPO are unknown, record who will determine them and what basis needs to be gathered. Do not use the current backup schedule as the answer for business needs.

### 11.2. Resolving Conflicts via Scope and Purpose

For example, operations wants to store full request bodies for investigation; the data owner wants to minimize copying customer information.

The team needs to jointly determine:

1. Which types of incidents require investigation.
2. Which fields are truly needed to correlate events.
3. Whether resource IDs can be used instead of content.
4. Who needs access to detailed information and for how long.
5. Which data can still be linked to an individual even after detail reduction.
6. Which obligations and policies apply.
7. Who has authority to confirm the resolution.

The result may be logging requirements split by event group, access permissions, and separate retention periods. Do not choose "log everything" or "log nothing" merely because it is easy to implement.

### 11.3. Recording Obligations at the Right Level of Certainty

For laws, contracts, and policies:

- Record the document, version, clause, and confirmed scope of applicability.
- Distinguish original text from its interpretation into software requirements.
- Assign a responsible person to confirm unclear points.
- Record applicability conditions and exception mechanisms if any.

A requirement appearing "common" is not enough to conclude it is mandatory for every system. Conversely, marking a priority low does not make an applicable obligation optional.

### 11.4. Splitting Overly Broad Requirements

"Protect all data" needs to be broken down by asset, flow, and behavior:

- Protect data in transit.
- Control access on read or modify.
- Protect stored data and keys.
- Minimize data in logs and exports.
- Control lifecycle and deletion.
- Recover data within authorized scope.

Child requirements must maintain links back to the parent objective. Splitting must not lose shared processing paths or cross-component responsibilities.

## 12. Initial Prioritization and Handover

Elicitation does not end simply because there are many lines in the backlog. The team needs to know what is clear, what could cause wrong decisions, and who will carry work forward.

### 12.1. Prioritization Criteria

Considerations may include:

- Impact if the requirement is not met.
- Exposure level and likelihood of harmful scenarios.
- Obligations confirmed as applicable.
- Criticality of the function.
- Degree to which design depends on the answer.
- Cost of rework if discovered late.
- Uncertainty of current information.

An unresolved question about tenant isolation may need addressing before an already-clear UI requirement, because it affects the data model and every access path.

Implementation cost is a planning input. It does not by itself decide risk acceptance or waiving obligations. Those decisions require the right people and the right process.

### 12.2. Deliverable Output Package

An elicitation output package should include:

1. Scope description and appropriate context or data flow diagram.
2. Stakeholder list and confirmers for each content group.
3. Asset, data, and information source catalog.
4. Protection objectives and notable threat scenarios.
5. Candidate requirements list with sources and verification intent.
6. Assumptions, conflicts, open questions, and owners.
7. Proposed priorities with rationale.
8. Changes or new information needing monitoring.

The next team uses this output for detailed specification, dependency analysis, agreeing on acceptance criteria, and establishing a baseline. It is not necessary to wait for every detail of the entire system to be finalized before clarifying one functional scope; unknowns and their impact level must be managed.

## 13. Common Elicitation Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Asking only the product owner | Misses actual operations and data obligations | Map roles, invite practitioners and responsible owners |
| Starting by picking a tool | Requirements are constrained by product features | Ask about protection outcomes and risks before evaluating solutions |
| Copying a checklist verbatim | Many items but missing business rules | Cross-check each item against assets, functions, and scope |
| Considering only happy paths | Misses permission revocation, retries, and dependency failures | Walk through exceptions, direct actions, and background jobs |
| Treating "internal" as secure enough | Overlooks compromised accounts and insider abuse | Examine each identity, permission, and trust boundary |
| Writing "fast", "complete", "secure" | Cannot agree on passing outcomes | Clarify conditions, observations, and grounded thresholds |
| Locking numbers without a confirmer | Assumptions become false constraints | Label proposals, record sources, and assign decision-makers |
| Not recording open questions | Teams interpret things differently on their own | Maintain an issue list with owners and response deadlines |
| Using real data unnecessarily in workshops | Increases copying and exposure of sensitive info | Use sample or appropriately redacted data |
| Treating supplier requirements as out of project scope | Unclear responsibility when controls fail | Elicit commitments, evidence, and service limits |
| Not confirming meeting notes | Statements are misunderstood or lose accompanying conditions | Read back conclusions and record confirmers |
| Eliciting only once | Requirements go stale when data or architecture changes | Define events that trigger follow-up elicitation |

## 14. Completion Criteria for an Elicitation Round

These are criteria for information readiness to move to the next step. They do not prove the system is secure or that requirements have been implemented.

- [ ] Scope, assets, data, and key interfaces have been described.
- [ ] Relevant business, technical, operational, and governance roles have been considered.
- [ ] Sources exist for important candidate requirements.
- [ ] Normal flows, exceptions, and misuse scenarios have been walked through.
- [ ] Authentication, authorization, data, logging, and recovery have been placed in system context.
- [ ] Background jobs, exports, copies, and suppliers have not been overlooked.
- [ ] Each important requirement has a scope and initial verification intent.
- [ ] Proposed solutions are distinguished from protection outcomes to achieve.
- [ ] Unconfirmed thresholds, assumptions, and unclear obligations are recorded transparently.
- [ ] Conflicts and open questions have owners.
- [ ] Responsible persons have confirmed content within their authority.
- [ ] Output is sufficient for the next team to continue specification without having to guess critical rules.

An elicitation round must be reopened when there are significant changes to business goals, data, user roles, integrations, architecture, obligations, or threat intelligence. New requirements must continue to retain traceability to their origin and links to the changed scope.

## 15. References

- [OWASP SAMM — Security Requirements](https://owaspsamm.org/model/design/security-requirements/): scope of security requirements practices for software and suppliers.
- [OWASP SAMM — Software Requirements](https://owaspsamm.org/model/design/security-requirements/stream-a/): how to discover and organize requirements by functionality, protection goals, and information sources.
- [OWASP Application Security Verification Standard](https://asvs.owasp.org/): reference source for requirements and guidance on citing versions with requirement IDs.
- [OWASP Developer Guide — Requirements in practice](https://devguide.owasp.org/en/03-requirements/01-requirements/): requirement source categories in software development.
- [NIST SP 800-218 — SSDF Version 1.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf): practice PO.1 on identifying, maintaining, and communicating security requirements.
