# Process Analysis

Information security risks frequently arise while an organization carries out daily work: employees receiving requests, verifying identities, entering data, approving transactions, sharing information, operating systems, or coordinating with vendors. Relying solely on asset inventories or technical scans can miss how work actually takes place and where mistakes, misuse, or disruptions can affect business objectives. **Process analysis** examines operations step by step—across roles, information, systems, and dependencies—to identify risks in a practical context.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, risk appetite definition, impact assessment, and response selection to residual risk monitoring. Process analysis is a key approach during identification: it reveals how information is created, accessed, modified, and transferred; who holds decision authority; where controls reside; and how an incident at one step can cascade to others. Analysis outputs provide the basis for drafting risk statements, assigning owners, and prioritizing evaluation.

## Learning Objectives

After this lesson, learners can:

- Explain the role of process analysis in information security risk identification.
- Define the scope, objectives, owner, inputs, outputs, steps, and stakeholders of a process.
- Gather and cross-check information through documentation, interviews, observation, and operational data.
- Map a process and identify information flows, systems, assets, decision points, and dependencies.
- Uncover risks at each step by examining errors, intentional actions, technical failures, and third-party disruptions.
- Evaluate existing control points, gaps, and consequences to objectives.
- Convert findings into risk scenarios with owners and evidence for entry into the risk register.

## 1. Process analysis in risk identification

A **process** is a set of related activities performed in a defined sequence or logic to transform inputs into outputs serving an objective. A process may span multiple individuals, departments, systems, and vendors. Examples include hiring, customer onboarding, order processing, payments, change management, software release, incident handling, and employee offboarding.

**Process analysis** is the activity of understanding how a process is designed and operated in practice, identifying steps, roles, information, assets, systems, decisions, controls, and dependencies. In risk identification, the goal is to discover what could go wrong, be abused, be disrupted, or fail to meet requirements at each step, along with the consequences to objectives.

For example, a vendor payment process may include invoice intake, detail checking, purchase order matching, approval, payment instruction creation, and bank reconciliation. Looking only at the accounting system might overlook the risk of spoofed emails requesting bank account changes, approvers sharing accounts, or vendor master data being altered without independent verification.

### What questions does process analysis answer?

- Why does the process exist, and what outcome counts as success?
- Where does the process start and end, and which activities fall within scope?
- Who executes, approves, owns, and monitors each step?
- What information is collected, created, used, modified, stored, or shared?
- Which systems, devices, locations, and vendors support the process?
- Which decision points and handoff points could introduce errors or be abused?
- Which controls currently prevent, detect, or correct incidents?
- If a step or dependency fails, how are the process and business objectives impacted?

Analysis should examine both the documented process and how staff actually work. Official procedures often omit manual workarounds, personal spreadsheets, informal communication channels, or exceptions that have become routine.

## 2. Scope and principles of analysis

Before collecting information, define the scope so the analysis has sufficient depth and can be completed.

### Select the process to analyze

Select processes based on business objectives, service criticality, data classification, technology dependence, obligations, and risk signals. Processes handling sensitive data, financial transactions, privileged access, critical services, or heavy vendor reliance generally warrant priority.

You do not have to analyze every process in the organization at once. You may choose an end-to-end workflow or a high-risk segment, while clearly documenting boundaries and external interfaces that can influence outcomes.

### Define objectives and success criteria

Record what output the process produces, who it serves, and what criteria demonstrate proper operation. For instance, the order processing objective is to record orders accurately, collect payment properly, transmit details to the warehouse, and deliver as promised. Criteria may include transaction accuracy, processing time, traceability, and availability.

Objectives clarify which consequences matter. A delay of a few minutes may be negligible for an internal report, yet highly impactful for a payment transaction or a time-bound service.

### Define end-to-end boundaries

Record triggering events, inputs, ending conditions, outputs, and output recipients. Clarify whether the process includes preparation, approval, exception handling, reconciliation, recordkeeping, and closure.

For example, an access provisioning process might begin when a manager submits a request, yet you must clarify whether it covers need verification, approval, technical provisioning, user notification, periodic review, and revocation. Analyzing only up to account creation would miss the risk of lingering excessive permissions.

### Examine multiple operating modes

A process may have standard flows, exception flows, emergency flows, and manual fallback flows when systems fail. Ask about different shifts, locations, user groups, and peak-volume surges. Infrequent operating modes with high impact still require review.

### Distinguish design from actual practice

Document the prescribed process separately from the actual workflow. Where the two diverge, investigate why and assess risks introduced by the deviation. Do not automatically label differing behavior a policy violation before understanding the cause; documentation may be outdated, actual workflows may have evolved, or staff may be using workarounds.

## 3. Gathering information about the process

No single source captures everything about how a process runs. Combine multiple methods and cross-check findings to avoid relying on one viewpoint.

### Document review

Documents may include process diagrams, standard operating procedures, policies, forms, guides, access matrices, system inventories, contracts, service agreements, incident records, audit reports, and operational metrics.

During review, check version, effective date, owner, and scope. Outdated documents help explain history but should not be treated as current reality without verification.

### Interviewing operators and owners

Interview the process owner, frontline staff, approvers, IT, information security, legal, and vendors when appropriate. Frame questions around actual work:

- Where do you receive requests from, and how do you verify they are valid?
- How is information entered, checked, modified, and passed along?
- Which steps require approval, and who holds approval authority?
- When systems fail or data is missing, how do you handle it?
- Are there manual steps, personal files, or off-process communication channels?
- What errors, fraud attempts, or incidents have occurred or nearly occurred?
- How do you know a step is complete, and what evidence remains?

Ask operators for recent concrete examples rather than merely asking whether they follow procedure. Generic answers such as "everything gets checked" should be clarified with exact actions, criteria, and records.

### Direct observation

Observing one or more executions uncovers practices absent from written procedures: scratch notes, shared accounts, sending files via personal email, skipping steps under overload, or informal channel approvals. Notify stakeholders and conduct observation in line with organizational privacy, security, and operational rules.

Observing once does not prove every run behaves identically. Review normal, exception, and high-volume runs whenever possible.

### Operational data analysis

Data such as system logs, transaction records, turnaround times, queues, error rates, support tickets, reconciliation outputs, and change histories can highlight where delays or discrepancies occur. Interpret data with an understanding of its source, scope, quality, and limitations.

For instance, a spike in rejected transactions might stem from integration faults, inaccurate input data, or insufficient validation steps. Metrics serve as signals to investigate rather than automatic proof of root cause.

### Cross-checking multiple sources

If documentation states every request is approved before provisioning, yet logs show accounts created prior to approval timestamps, investigate the discrepancy. Causes may include clock drift, emergency workflows, incomplete records, or an ineffective control. Conclusions must rest on additional evidence.

## 4. Describing process components

A useful description captures enough elements to analyze workflow execution and risk points.

| Component | Information to capture | Example in a payment process |
|---|---|---|
| Objective | Outcome the process must achieve | Pay the right vendor, the right amount, on time |
| Triggering event | Condition initiating the process | Receipt of a vendor invoice |
| Inputs | Information or documents to process | Invoice, purchase order, acceptance record, bank details |
| Activities | Steps executed in sequence or conditionally | Validate invoice, match PO, approve, generate payment order |
| Roles | Executors, approvers, monitors, and recipients | Accounts payable clerk, budget manager, payment approver |
| Decisions | Criteria to accept, reject, or escalate | Whether invoice is valid and matches the purchase order |
| Outputs | Results created or handed off | Payment instruction, voucher, and notification |
| Information | Data viewed, created, modified, or shared | Vendor details, amount, bank account |
| Systems and devices | Supporting applications, infrastructure, and tools | ERP, email, e-banking portal, workstations |
| Controls | Preventive, detective, or corrective mechanisms | Segregation of duties, bank detail change verification, reconciliation |
| Dependencies | Vendors, services, or other processes | Bank, purchasing system, e-invoice provider |
| Exceptions | Handling when standard flow cannot run | Urgent invoice, missing documentation, banking portal outage |

Also note who or which system receives the output of each step. Risks frequently emerge at handoff points where accountability is blurred or data is altered between units.

## 5. Process mapping

Diagrams help stakeholders see step sequence, roles, decision points, and information flows. Simple flowcharts, swimlane diagrams, or BPMN can be used depending on complexity.

### Basic flowcharts

Common symbols:

- Rectangle: activity or processing step.
- Diamond: decision or branching condition.
- Oval: start or end point.
- Arrow: workflow direction or step sequence.
- Document or data store symbol: information created, used, or stored.

Diagrams need not be overly intricate. The aim is helping readers pinpoint where data, decision authority, controls, and dependencies sit.

### Role-based swimlanes

Swimlanes partition a diagram by responsible individual, team, or system. This is particularly effective when processes cross multiple departments. Lane transitions help spot interfaces requiring controls such as data handoff, approval, identity verification, and completion sign-off.

Example access provisioning flow:

```text
User                Manager             Data/System Owner        IT / IAM
  |                    |                         |                   |
  |-- Submit request ->|                         |                   |
  |                    |-- Confirm need -------->|                   |
  |                    |                         |-- Approve ------->|
  |                    |                         |                   |-- Provision
  |<---------------- Completion notice ------------------------------|
  |                    |                         |                   |
  |            Periodic access review / upon role change             |
  |                    |                         |                   |-- Revoke
```

The diagram above shows only the basic flow. Real processes may add identity proofing, segregation-of-duties checks, additional approvals, temporary access grants, post-provisioning checks, and emergency request handling.

### BPMN or equivalent notation

For complex workflows, BPMN can express events, activities, gateways, messages, and role lanes. Avoid advanced notation if participants are unfamiliar with it. Every diagram should include a legend, scope, version, validator, and update date.

### Capturing information flows separately

Process diagrams depict activities; data flow diagrams show where information originates, travels, processes, resides, and with whom it is shared. The two complement each other. For sensitive data, also capture copies, exports, logs, backups, test environments, and remote support access where relevant.

## 6. Identifying risks at each step

Once the process is documented, evaluate each step with a consistent set of questions. Six scenario categories can be examined:

1. **Errors or omissions:** inaccurate entry, skipped steps, incomplete checks, misdirected outputs, or unupdated records.
2. **Intentional acts or abuse:** impersonation, fraud, privilege abuse, unauthorized data use, concealed changes, or collusion.
3. **Technology failures:** system downtime, misconfiguration, integration errors, sync failures, software bugs, or hardware breakdowns.
4. **Loss of confidentiality, integrity, or availability:** information leaked, altered, deleted, or inaccessible when needed.
5. **Third-party failures:** vendor unresponsiveness, vendor incidents, loss of capacity, or unannounced service changes.
6. **Non-compliance or lack of traceability:** unmet obligations, missing records, unidentifiable approvers, or inability to prove actions.

### Step-by-step questions

- Can inputs be spoofed, erroneous, incomplete, or originate from untrusted sources?
- Are sender and operator identities verified?
- Do operators hold privileges exceeding job requirements?
- Can one person create, approve, and reconcile the same transaction?
- Can data be altered or shared without leaving an audit trail?
- Does the system contain single points of failure, shared dependencies, or capacity limits?
- When a step fails, are detection, alerting, handling, and recovery mechanisms present?
- Is evidence complete, accurate, and protected?
- Are exceptions approved, time-bound, and reviewed?

### Examining handoff points

Handoffs carry elevated risk because one party transmits information while another receives and relies on it. Verify format, integrity, recipient, acknowledgment, timing, transmission channel, and accountability when data is missing or erroneous.

For example, when HR notifies IT of employee departures, if the roster excludes accounts in vendor-managed applications, access may remain active. The risk sits at the interface between HR workflows and identity management, not solely inside the IAM system.

## 7. Analyzing controls within the process

Do not stop at recording what could go wrong; examine existing controls and evidence showing they operate.

### Functional control classification

- **Preventive:** reduce event likelihood, such as access controls, strong authentication, pre-approval, and segregation of duties.
- **Detective:** detect events or anomalies, such as alerts, reconciliations, log reviews, and sample checks.
- **Corrective:** reduce consequences or restore state, such as access revocation, backup restoration, data correction, and incident handling.

Effective processes generally combine control types. Relying purely on post-event detection may be insufficient when consequences materialize rapidly or are difficult to reverse.

### Evaluating control points

For each control, document:

- Control objective and target risks.
- Control owner, operator, and approver.
- Execution timing or frequency.
- Covered systems, data, and transactions.
- Pass criteria, thresholds, and exception handling.
- Design evidence and operating evidence.
- Dependencies on data, tools, or vendors.

Do not conclude a control is effective just because a procedure mentions a verification step. Verify whether the check actually runs, by authorized staff, across full scope, with reliable results.

### Finding control gaps

Gaps may take the form of missing controls, flawed design, incomplete scope, inconsistent execution, unreliable evidence, or missing accountability. A control can also be undermined by another step—for instance, approval occurs, yet the approver shares an account with the transaction creator.

### Avoid counting controls as risk assessment

Control count does not indicate how much risk has been reduced. Several controls may exist yet leave a critical decision point unprotected. Assess actual capability to prevent or detect events, impact reduction, and real operational evidence.

## 8. Identifying assets and dependencies in the process

Each process step may rely on diverse assets. Record assets impacting objectives and dependencies capable of spreading risk.

| Asset or dependency category | Examples | Risks to consider |
|---|---|---|
| Information and data | Customer records, invoices, contracts, transactions | Disclosure, corruption, data loss, improper retention |
| Applications and software | ERP, CRM, document management systems, APIs | Application bugs, unauthorized access, uncontrolled changes |
| Infrastructure | Servers, networks, cloud, storage devices | Outages, misconfiguration, single points of failure |
| Identities and permissions | Employee accounts, service accounts, vendor accounts | Account takeover, stale permissions, privilege abuse |
| People and knowledge | Processing staff, specialists, approvers | Human error, skill gaps, single-person reliance, collusion |
| Locations and devices | Offices, warehouses, endpoints, mobile devices | Theft, physical access, hardware failure, unsuitable environment |
| Vendors and partners | Banks, cloud providers, couriers, data processors | Disruption, leakage, service changes, concentration dependence |
| Records and evidence | Logs, approval tickets, minutes, backups | Missing, altered, falsified, or unretrievable records |

### Identifying critical dependencies

Ask what happens if a system, specialist, connection, site, or vendor becomes unavailable. Check shared dependencies across processes. For instance, multiple services may share a single identity provider; an outage there can disrupt login, approval, and monitoring simultaneously.

### Recognizing informal assets

Personal spreadsheets, shared folders, emails, chat messages, mobile devices, and shared accounts often become part of actual operations. Include them when they store or move valuable information. Do not ignore them merely because they sit outside official system catalogs.

## 9. Translating findings into risk scenarios

A finding uncovered during analysis is not automatically a complete risk statement. Translate it into a scenario showing conditions, events, and consequences to objectives.

Example finding: "The departing employee list is emailed weekly and IT updates permissions manually." This describes operations and highlights a weakness. A corresponding risk scenario could read:

> Because departure notification and access revocation depend on a manually emailed weekly list, accounts of departed employees may continue accessing applications during the un-updated window, leading to unauthorized access or internal information disclosure.

A scenario should clearly specify:

- Affected process and objective.
- Relevant step or handoff point.
- Assets, systems, and stakeholders.
- Contributing cause or condition.
- Unwanted event that could occur.
- Consequences if the event occurs.
- Existing controls and evidence to inspect.
- Risk owner and coordinating units.

### One finding can generate multiple risks

A single weakness can lead to multiple scenarios. Broad access rights may elevate the risk of unauthorized viewing, unauthorized modification, or deletion. When consequences, owners, or treatments differ substantially, split them into distinct risk statements.

### One risk can span multiple steps

An event may start at one step and impact subsequent steps. Unauthorized alteration of vendor bank data can affect approval, payment execution, reconciliation, and financial reporting. Describe propagation scope so assessment is not confined solely to the point of origin.

## 10. Step-by-step process analysis workflow

The sequence below supports a structured analysis engagement.

### Step 1: Select the process and define objectives

Choose a process based on criticality, risk, and assigned scope. Document objectives, owner, internal or external customers, and outcomes to preserve.

### Step 2: Define boundaries and stakeholders

Record start/end triggers, inputs, outputs, participating units, vendors, and linked processes. Identify individuals able to validate actual execution.

### Step 3: Gather evidence and describe current flows

Review documentation, conduct interviews, observe execution, and inspect operational data. Map standard and exception flows. Note discrepancies between documentation and practice.

### Step 4: Detail each step and decision point

For every step, record performer, system, information, required access, inputs, outputs, acceptance criteria, and handoffs. Clarify manual versus automated activities.

### Step 5: Identify assets and dependencies

Link each step to relevant data, applications, infrastructure, identities, people, locations, vendors, and records. Flag single points of failure and shared dependencies.

### Step 6: Identify risk events and conditions

Examine errors, abuse, technology faults, outages, disclosure, alteration, data loss, non-compliance, and third-party failures. Focus on handoffs, approval rights, and exceptions.

### Step 7: Identify existing controls

Record preventive, detective, and corrective controls; accountable owners; scope; frequency; evidence; exceptions; and dependencies. Verify how controls run in reality.

### Step 8: Analyze consequences and draft risk statements

Link events to objectives, operations, and stakeholders. Write clear scenarios, avoiding bundling unrelated events. Note assumptions and facts needing verification.

### Step 9: Validate and enter into the risk register

Review with the process owner and risk owner to confirm scope, causes, events, and consequences. Assign accountability and link assets, controls, and evidence.

### Step 10: Advance to evaluation and monitoring

Assess likelihood, impact, and control effectiveness under organizational methodology. Prioritize risks, assign actions, and define triggers to re-review when the process changes.

## 11. Practice case: analyzing an online order processing workflow

A retail enterprise receives orders via website and mobile app. Orders enter the e-commerce platform, flow to the warehouse management system, process payments through an external provider, and ship via a delivery carrier. Customer support staff can edit select details upon customer request.

### Objectives and scope

The objective is to capture orders accurately, collect payment correctly, deliver to the right recipient, and update tracking statuses for customers. Scope starts at order submission and ends when the order is delivered, reconciled, and archived per requirements.

Participants include customers, sales platform, payment team, warehouse, customer support, payment provider, delivery carrier, and system operations.

### Process flow description

| Step | Activity | Role / system | Key information | Checkpoints |
|---|---|---|---|---|
| 1 | Customer places order | Customer, website/app | Items, quantity, address, contact info | Session authentication, input validation, and bot/fake-order protection |
| 2 | Order confirmation | E-commerce platform | Order ID, price, inventory, status | Price and status integrity; duplicate submission prevention |
| 3 | Payment processing | Payment gateway and order system | Amount, transaction ID, payment status | Callback verification, payment data protection, and reconciliation |
| 4 | Dispatch to warehouse | Order system, WMS | Order ID, SKUs, shipping address | Integration interface authentication and data completeness |
| 5 | Pick and hand over | Warehouse staff, delivery carrier | Pick list, tracking number | Order verification, recipient validation, and handover proof |
| 6 | Change support | Support agent, CRM | Address change or cancellation request | Requester verification, authority, and change timing cutoff |
| 7 | Delivery and closure | Delivery carrier, platform | Delivery status, proof of receipt | Authenticity of delivery status and protection of recipient details |
| 8 | Reconciliation and archiving | Finance, reporting system | Transactions, refunds, fees, vouchers | Independent reconciliation, access rights, and evidence retention |

### Step-by-step risk identification

| Step | Condition or weakness | Plausible event | Potential consequences |
|---|---|---|---|
| Order creation | Inadequate input validation and rate limiting | Bots or users generate massive fake orders | Inventory locked improperly, system overload, and manual cleanup |
| Order confirmation | Price or status modifiable via insufficiently protected interface | Orders confirmed with altered prices or statuses | Revenue loss, disputes, and data corruption |
| Payment | Payment provider callbacks not thoroughly verified | Orders marked paid despite unsuccessful transactions | Goods shipped without payment or fraud |
| Warehouse transfer | Integration lacks integrity checks and idempotency | Warehouse receives duplicate or incorrect item requests | Wrong shipments, shortages, and inventory discrepancies |
| Carrier handover | Insufficient verification of pickup driver and handover records | Parcels handed to wrong party or delivery status spoofed | Lost goods, disputes, and reimbursement costs |
| Change support | Support staff can edit shipping address without adequate verification | Fraudsters impersonate customers to redirect shipments | Hijacked orders and inventory loss |
| Order closure | Delivery status depends entirely on unverified external updates | Status updated inaccurately or delayed | Complaints, erroneous refunds, and inaccurate reporting |
| Reconciliation | Adjustment and approval permissions not segregated | Transactions adjusted without proper audit trail | Financial misstatements and investigation difficulty |

Scenarios require verification via transaction logs, integration logs, support procedures, access permissions, and reconciliation outputs. Do not treat assumed vulnerabilities as confirmed; distinguish observed facts from items requiring further verification.

### Controls to examine

Controls may include risk-based customer authentication, input validation, idempotency checks, signature or trust verification on integration messages, payment reconciliation, role-based access control, order change approvals, audit logging, pickup verification, and exception monitoring.

For address changes, organizations can require customer verification via a trusted channel, restrict the window when edits are allowed, log the operator, and require secondary approval on high-value orders. Specific controls should balance customer experience, risk level, and operational capacity.

### Converting into a risk statement

Example:

> Because support staff can modify shipping addresses based on requests received via channels lacking independent verification, fraudsters may impersonate customers to redirect orders, resulting in loss of merchandise, disputes, and financial loss.

The risk owner can be the business owner of the order processing workflow. Action owners may include customer support management, the platform team, and information security. The risk record should link to the change-support step, address data, edit permissions, verification controls, and log evidence.

## 12. Analysis documentation outputs

An analysis engagement should produce outputs usable downstream in risk governance.

| Output | Minimum content | Intended use |
|---|---|---|
| Process description | Objective, scope, boundaries, inputs, outputs, and owner | Confirm analysis context |
| Process diagram | Steps, roles, decision points, and handoffs | Visualize workflow and interfaces |
| Information flow diagram | Sources, destinations, systems, stores, and recipients | Identify assets and data flows |
| Asset and dependency list | Information, systems, people, locations, and vendors | Link with asset management |
| Control inventory | Objective, owner, operator, frequency, scope, and evidence | Evaluate design and operating effectiveness |
| Findings list | Deviations, gaps, exceptions, and items to verify | Track issues and root causes |
| Risk statements | Cause/condition, event, and consequence | Enter into risk register |
| Action list | Actions, owners, due dates, and completion evidence | Close gaps and reduce risk |

Outputs should include version, date, author, validator, and scope. Mark drafts clearly so they are not mistaken for approved descriptions.

## 13. Roles and responsibilities in process analysis

Process analysis requires collaboration between business owners and specialists in risk, data, and technology.

| Role | Responsibilities |
|---|---|
| Process owner | Confirms objectives, scope, workflow, and business impact; accountable for the process |
| Process participants | Describe actual work, exceptions, manual tasks, and operational pain points |
| Risk owner | Confirms risks in scope and tracks treatment decisions |
| Information / data owner | Determines value, classification, usage rights, and information-related impacts |
| IT / System owner | Describes systems, integrations, configurations, dependencies, and technical controls |
| Information security / Risk | Facilitates methodology, identifies scenarios, analyzes controls, and maintains risk records |
| Legal / Privacy / Compliance | Advises on obligations, personal data, contracts, and sector rules |
| Vendors or partners | Provide details on services, interfaces, responsibilities, and controls within contract scope |

Analysts should record differing views and highlight items needing verification. No single individual should unilaterally confirm an entire cross-departmental or vendor-dependent process.

## 14. Common mistakes

**Reading only written procedures.** Documents may be outdated or skip actual workarounds. Combine interviews, observation, and operational data.

**Choosing an overly broad scope.** Analyzing the whole organization at once yields superficial descriptions. Define clear process boundaries and objectives while noting out-of-scope interfaces.

**Ignoring exception flows.** Incidents frequently happen when standard paths break down. Examine emergency, manual, missing-data, and outage fallback paths.

**Focusing solely on technology.** Risks can stem from role assignments, approvals, handoffs, competence, contracts, or how staff handle information. Review the entire process and all stakeholders.

**Overlooking handoff points.** Many errors happen when information or accountability passes from one unit to another. Verify sender, recipient, confirmation, and evidence.

**Assuming documented controls operate.** Check real operating evidence, scope coverage, and execution consistency.

**Confusing findings with risk statements.** "No approval" is a finding; describe the plausible event and consequence to form a risk scenario.

**Bundling distinct scenarios.** Overly broad statements impede scoring and ownership. Split scenarios when causes, consequences, or owners differ significantly.

**Not validating diagrams with operators.** Analyst-drawn diagrams can omit steps or misrepresent flows. Conduct walkthroughs and obtain process owner sign-off.

**Failing to update when processes change.** New integrations, vendors, role shifts, or automation introduce new risks. Tie analysis to change management.

## 15. Self-check questions

1. Why does process analysis identify risks better than inspecting a system inventory alone?
2. Define the end-to-end boundaries of an access provisioning process and name two critical handoff points.
3. Distinguish between a process as designed and a process as actually executed. Which sources verify the difference?
4. A process uses personal spreadsheets to handle customer data. Which risks should be examined?
5. Why must exception flows and manual workarounds be analyzed?
6. Give examples of preventive, detective, and corrective controls in a payment process.
7. Convert the finding "support staff can edit shipping addresses" into a risk statement with cause, event, and consequence.
8. Which outputs should be preserved after a process analysis session?

## Conclusion

Process analysis helps identify risks in actual working context by clarifying objectives, scope, processing steps, roles, information, systems, controls, and dependencies. Combining documentation, interviews, observation, and operational data uncovers deviations in standard flows, manual workarounds, and risks at handoff points. When findings are converted into scenarios with causes, events, consequences, owners, and evidence, the organization can evaluate, prioritize, and treat risks consistently in alignment with business operations.
