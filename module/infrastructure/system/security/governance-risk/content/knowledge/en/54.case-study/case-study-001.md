# Governance for Small Businesses

Small businesses often have to manage numerous information security risks while resources, dedicated personnel, and budgets remain limited. A company may have only a small IT team, use cloud and SaaS services, and outsource website operations, accounting, or customer support. Despite its modest headcount, the business still processes customer data, payment information, employee records, contracts, and intellectual property. An account incident, misconfigured storage, vendor service outage, or data loss can directly impact revenue, trust, and operational continuity.

Governance for small businesses is the practice of establishing decision-making authority, accountability, policies, and oversight mechanisms appropriate to the organization's size and risk level. The goal is not to build a cumbersome governance bureaucracy. The business needs to know what matters, which risks to prioritize, who holds decision-making authority, which controls must be performed, and what evidence proves the work has been completed.

This lesson uses a hypothetical e-commerce business to illustrate how to build practical GRC governance. Learners will progress from business context, assets, and risks to roles, risk appetite, policies, controls, vendors, incident response, reporting, and an implementation roadmap. The examples are learning scenarios; each business must adapt them to its actual legal entity, industry, data, contracts, and obligations.

## 1. Small Business Context

Consider An Binh Company, an online retail business with 42 employees, one office, and one warehouse. The company sells products through its website, social media, and e-commerce marketplaces. Its technology environment includes:

- A website and e-commerce platform operated by a cloud provider.
- A payment service from an intermediary partner.
- Order and warehouse management software.
- SaaS for customer relationship management and customer support.
- Email and document storage services.
- Accounting software and outsourced tax filing services.
- Employee workstations, office network equipment, and warehouse devices.
- A contractor providing technical support for the website under contract.

The business does not have a dedicated CISO or GRC department. The Chief Executive Officer decides budgets and business risk levels. The Operations Manager oversees the warehouse and orders. The Chief Accountant oversees payments, reconciliation, and financial data. One IT staff member coordinates with vendors to manage accounts, devices, and services. Department heads are responsible for staff and processes within their scope.

### 1.1. Business Objectives

An Binh wants to keep its website and order processing stable, protect customer information, process payments accurately, deliver orders on time, and meet obligations to customers, partners, and competent authorities. The business must also avoid spending more on controls than its financial capacity allows.

These objectives raise governance questions:

- Which services must be prioritized during a disruption?
- Which data requires high-level protection?
- Who is permitted to access orders, customer information, and accounting data?
- Who approves payments, changes to vendor bank accounts, or refunds?
- Which vendors could halt business operations if their service goes down?
- Who must the business notify of an incident under law or contract?
- Which risks can be accepted and which must be reduced before proceeding?

### 1.2. Why Small Businesses Still Need Governance

Small size may mean one person holds multiple roles, but that does not reduce the impact of a wrong decision. If one employee has the authority to create a vendor, change payment details, and approve wire transfers, the business may struggle to detect fraud. If a website administrator account is shared and lacks MFA, a single leaked password could compromise the entire sales channel.

Governance helps the business identify critical decisions and establish proportionate controls. A short procedure with clear ownership and evidence is often more useful than a lengthy policy that no one follows.

## 2. Principles of Proportionate Governance

Small businesses should apply the following principles:

1. **Focus on business objectives:** Prioritize protecting operations, data, customers, and cash flow.
2. **Simple yet accountable:** Every critical activity has an owner, an approver, and evidence.
3. **Risk-based:** Allocate more resources to high-impact assets and scenarios.
4. **Leverage built-in controls:** Use MFA, backups, logs, permissions, and reports from existing services where appropriate.
5. **Segregation of duties at sensitive points:** If individuals cannot be separated, use compensating approvals or reviews.
6. **Prioritize maintainable prevention:** Choose measures that rely less on complex manual steps and can be verified.
7. **Record decisions:** Risk acceptance, exceptions, or spending decisions require documented justification.
8. **Periodic improvement:** Review upon changes, incidents, new vendors, or audit findings.

There is no need to establish multiple committees when headcount is small. A brief monthly or quarterly risk meeting can be held with the appropriate participants and recorded decision minutes. What matters is ensuring critical risks are not overlooked because everyone assumes someone else is handling them.

## 3. Defining Governance Scope and Context

Before building a risk register, the business must align on scope:

- Legal entities and operating locations.
- Products, services, and business processes.
- Systems, data, and devices in use.
- Employees, contractors, partners, and vendors with access.
- Sales, payment, delivery, and customer support channels.
- Legal obligations, contracts, licenses, and customer commitments.

### 3.1. Operations and Dependency Map

A simple diagram helps identify the components that need protection:

~~~mermaid
flowchart LR
    C["Customers"] --> W["Website / online store"]
    W --> P["Payment partner"]
    W --> O["Order management"]
    O --> I["Warehouse management"]
    O --> S["CRM / customer support"]
    O --> D["Delivery service"]
    F["Accounting"] --> A["Accounting software"]
    W --> CL["Cloud provider"]
    S --> SA["SaaS provider"]
    IT["IT staff"] --> CL
    IT --> SA
    V["Website support vendor"] --> W
~~~

The diagram illustrates key dependencies and is not a complete technical architecture diagram. The business should add data flows, access permissions, storage locations, and contacts for each vendor when deeper assessment is needed.

### 3.2. Identifying Critical Assets

There is no need to create an overly complex inventory at the outset. It can start with fields such as asset ID, name, type, owner, storage or operating location, associated data, criticality level, and dependent vendors.

| Asset | Owner | Data or Function | Impact if Lost |
|---|---|---|---|
| Sales website | Sales Manager | Catalog, shopping cart, orders | Loss of revenue and sales disruption |
| Customer database | Customer Care Manager | Names, contacts, purchase history | Data disclosure, loss of trust |
| Payment platform | Chief Accountant | Transactions, payment status | Financial discrepancies and complaints |
| Warehouse system | Operations Manager | Inventory, delivery status | Wrong or delayed order fulfillment |
| Accounting software | Chief Accountant | Invoices, payables/receivables, ledgers | Impact on reporting and obligations |
| Administrative identities | IT Staff | System access privileges | Account takeover and incident propagation |
| Corporate email | Operations Director | Communications, contracts, password resets | Fraud, loss of contact, and information leakage |

### 3.3. Data Classification

The business can use three or four simple tiers, for example:

- **Public:** Information approved for public release, such as product catalogs.
- **Internal:** Operational documents and information not intended for the public.
- **Confidential:** Contracts, business data, employee information, and customer information.
- **Highly Sensitive:** Authentication credentials, financial data, trade secrets, or data with special protection requirements.

Each tier needs rules for access, sharing, storage, transmission, and deletion. Data should not be labeled without defining corresponding protection behaviors.

## 4. Establishing Roles and Decision-Making Authority

A small business may combine multiple roles in one person. However, responsibilities must be clearly defined and conflicts controlled.

| Role | Governance Responsibility |
|---|---|
| Chief Executive Officer | Approves policies, budget, risk appetite, and risks exceeding delegated authority |
| Operations Manager | Owns risks related to orders, warehouse, delivery, and continuity |
| Chief Accountant | Owns payment controls, reconciliation, financial data, and segregation of duties |
| IT Staff | Operates accounts, devices, backups, configurations, and coordinates with vendors |
| Department Heads | Confirm access needs, training, and process execution within their teams |
| Data Owners | Define classification, purpose, access rights, and retention periods |
| Vendors | Deliver services and controls per contract; notify and coordinate during incidents |
| Independent Reviewer | Checks sensitive transactions or privileges executed by others |

### 4.1. Minimum Segregation of Duties Rules

Even with limited resources, the business should separate or add reviews for these activities:

- The person who creates a vendor does not approve the first payment to that vendor.
- The person who requests a refund does not approve refunds exceeding an internal threshold.
- The person who requests administrative access does not approve their own access.
- Changes to bank account details must be verified through an independent channel.
- A system administrator does not delete all logs related to their own activities.

If only one person performs technical actions, the CEO or an authorized delegate can review logs and reports afterward. This is a compensating control; the reviewer, frequency, and evidence must be recorded.

### 4.2. Decision-Making Authority Matrix

The business must define who can:

- Approve standard accounts and access permissions.
- Approve administrative privileges and access to sensitive data.
- Accept residual risk.
- Approve policy exceptions.
- Activate incident response and business continuity plans.
- Approve notifications to customers or competent authorities.
- Approve major changes to systems and vendors.

Decision-making authority must be documented in policy or delegation rules. Performing a task does not automatically grant someone authority to accept risk on behalf of the business.

## 5. Defining Risk Appetite and Thresholds

Risk appetite describes the level and types of risk the business is willing to accept to achieve its objectives. Risk thresholds translate appetite into monitorable criteria.

For example, An Binh may establish principles such as:

- Zero tolerance for administrative accounts using weak passwords or lacking MFA where the service supports MFA.
- Zero tolerance for storing sensitive payment data beyond authorized needs and scope.
- Only accept website disruptions within limits approved by leadership.
- Short disruptions to internal tools may be acceptable if workarounds exist.
- Zero tolerance for customer data access exceptions without an owner and expiration date.
- Low risk may be accepted short-term if compensating measures and a remediation plan are in place.

### 5.1. Translating Appetite into Thresholds

| Topic | Illustrative Threshold or Principle | Decision Maker |
|---|---|---|
| Administrative accounts | Mandatory MFA when supported; privileges reviewed periodically | CEO and System Owner |
| Sales website | Recovery targets per BIA; status page and alternative order intake process in place | Operations Director |
| Customer data | Access strictly by job duty; external sharing requires approval | Data Owner |
| Payments | Transactions above internal threshold require second approval | Chief Accountant |
| Critical vendors | Must have incident contacts, continuity plans, and service termination conditions | CEO |
| Exceptions | Must include justification, approver, expiration date, and compensating measures | Per delegation matrix |

Quantitative thresholds such as recovery times, transaction amounts, or review intervals must be determined from actual data and business needs. The table above only illustrates how to turn principles into decisions.

## 6. Building a Simple Risk Register

A risk register is a catalog of risk scenarios that require tracking. Each risk should describe the cause, event, and consequence, avoiding vague labels such as "cyber risk."

### 6.1. Record Structure

A minimal record may include:

- Risk ID and identification date.
- Affected asset, process, or objective.
- Cause and risk event.
- Potential consequences.
- Likelihood and impact per the agreed scale.
- Existing controls and evidence.
- Current risk level.
- Treatment option and actions.
- Risk owner, action assignee, and due date.
- Residual risk and approver.
- Next review date and status.

### 6.2. Examples of Risk Scenarios

| ID | Scenario | Primary Impact | Existing Controls |
|---|---|---|---|
| R-01 | Employee email account is compromised; attacker uses spoofed email to request payment detail changes | Financial loss, fraud, and partner impact | MFA, out-of-band verification, payment approval |
| R-02 | Website or cloud provider outage prevents the business from receiving orders | Revenue loss and reputational damage | SLA, configuration backups, status page, and alternative order intake |
| R-03 | CRM access is not revoked when an employee leaves | Unauthorized access to customer data | Offboarding process, account inventory, and access reviews |
| R-04 | Employee device is infected with malware; internal data is accessed or encrypted | Disruption, data loss, and recovery costs | Patching, endpoint protection, backups, and access controls |
| R-05 | Website support vendor uses a shared administrator account | Difficult accountability and increased abuse risk | Individual accounts, time limits, logging, and reviews |
| R-06 | Backups cannot be restored or are affected alongside the primary environment | Prolonged disruption and data loss | Isolated backups, separate deletion permissions, and restore testing |

### 6.3. Consistent Scoring

The business can use a three-level or five-level scale for likelihood and impact. For example:

- Low likelihood: rare in the current context, controls exist, and few indicators.
- Medium likelihood: plausible, depends on certain conditions, or similar events have occurred.
- High likelihood: likely to occur, indicators present, or controls are weak.

Impact must consider revenue, customers, data, legal, operations, and reputation. A matrix can be used to classify risks as low, medium, or high. If multiplying likelihood and impact scores, remember this is a relative prioritization method, not an exact mathematical probability.

### 6.4. Prioritizing Treatment

High risks require prompt review and mitigation plans. Medium risks require an owner, controls, and a review schedule. Low risks should still be logged if they affect obligations or could escalate as context changes.

Prioritization should not rely solely on total scores. A risk with legal consequences or sensitive data impact may require escalation even if likelihood is rated low.

## 7. Minimum Policies and Controls

Small businesses do not need to write dozens of lengthy policies from day one. They can start with one concise information security policy, followed by procedures or implementation standards for critical topics.

### 7.1. Initial Policy Set

| Policy / Procedure | Minimum Content |
|---|---|
| Overall Information Security | Objectives, scope, responsibilities, principles, and violation handling |
| Access Management | Account creation, modification, review, and revocation; MFA; privileged access |
| Data Classification and Handling | Data labels, sharing, storage, transmission, retention, and deletion |
| Device Management | Updates, screen lock, encryption, permitted software, and lost device handling |
| Backup and Recovery | Scope, frequency, backup protection, testing, and responsibilities |
| Incident Response | Reporting, triage, contacts, containment, notification, and lessons learned |
| Vendor Management | Due diligence, access permissions, contracts, incidents, and offboarding |
| Change Management | Requests, impact assessment, approval, testing, and rollback |

### 7.2. Priority Controls

A starter control set may include:

- MFA for email, cloud, administrative accounts, and critical services.
- Individual accounts for each person; avoid shared accounts where possible.
- Least privilege and periodic access reviews.
- Operating system, browser, and critical software updates.
- Endpoint protection and remote lock/wipe when devices are lost.
- Backups of critical data and restore testing.
- Restricting public sharing and controlling data access permissions.
- Logging administrative changes and security events.
- Independent verification process for bank account changes and sensitive transactions.
- Phishing awareness and incident reporting training.

### 7.3. Policies Must Have Executors

Every policy needs an owner, approver, target audience, effective date, communication method, and review schedule. Policy requirements must be translated into concrete procedures. For example, "access must be reviewed" must specify who conducts the review, which systems are covered, when it occurs, how results are recorded, and who remediates inappropriate access.

## 8. Identity and Access Governance

For small businesses, corporate email is often the central identity because it is used to log in to multiple services and recover accounts. If email is compromised, an attacker can reset passwords across other services.

Practical governance steps:

1. Use individual accounts for each employee.
2. Enable MFA for email, cloud, accounting, CRM, and administrative accounts.
3. Do not use administrative accounts for day-to-day work.
4. Grant permissions by role and job duty; avoid granting global administrative privileges.
5. Record the requester and approver for sensitive permissions.
6. When an employee changes roles, review and remove old permissions.
7. When an employee leaves, disable accounts and revoke sessions, tokens, devices, and third-party access.
8. Review account and permission lists at a frequency commensurate with risk.
9. Manage service accounts and API keys with an owner, purpose, scope, and expiration.

If the IT staff member is the only person with administrative privileges, the CEO must maintain a protected emergency access method and know how to contact vendors. Administrative passwords should not be shared via messaging apps or stored in uncontrolled documents.

## 9. Vendor Governance

Small businesses frequently rely on cloud, SaaS, payments, delivery, and technical contractors. Vendors may process data or hold system access, so they must be managed according to criticality.

### 9.1. Vendor Tiering

| Tier | Characteristics | Management Approach |
|---|---|---|
| Critical | Service loss halts sales, payments, or causes critical data loss | Pre-contract assessment, clear contract, incident contacts, backup/exit plan, and periodic review |
| Important | Impacts a process, though temporary workarounds exist | Identify data, permissions, SLA, and support contacts |
| Standard | Limited impact, does not process sensitive data | Record in inventory, check basic terms, and review upon changes |

### 9.2. Vendor Profile

A minimal profile includes service name, internal owner, data processed, access permissions, contract, term, support contacts, service commitments, incident clauses, data storage location, and exit plan.

### 9.3. Key Clauses to Address

- Service scope and each party's responsibilities.
- Access permissions for vendor staff and subcontractors.
- Data protection, processing locations, and permitted purposes.
- Notification and coordination during incidents.
- Support response times and recovery commitments.
- Rights to data export, data deletion, and transition support.
- Handling upon contract termination.

Do not assume that a vendor's certifications or security commitments replace the business's own assessment of access permissions and configurations. The customer remains responsible for decisions and data within its own scope.

## 10. Incident Response and Notification

The business needs a short procedure so employees know how to report incidents. The procedure should include:

- An easy-to-remember reporting channel that works even if email or primary systems are unavailable.
- Primary and backup responders.
- How to classify incidents and urgency levels.
- Initial actions to protect accounts, devices, data, and evidence.
- Who has authority to temporarily suspend services or activate contingency plans.
- Contacts for vendors, customers, legal counsel, and competent authorities when needed.
- How to record timelines, decisions, evidence, and remediation actions.

### 10.1. Example: Spoofed Email Requesting Bank Account Change

An accounting clerk receives an email appearing to come from a vendor requesting a change to the receiving bank account number. The email uses a lookalike domain and urges immediate payment.

The procedure should require:

1. Never change payment details based solely on an email.
2. Verify via a previously recorded phone number or established contact channel.
3. Notify the accounting manager and log the suspicious email.
4. If action has already been taken, contact the bank and authorized leadership immediately.
5. Preserve the email, headers, timestamps, and transaction history.
6. Check the email account, sign-in sessions, and unusual forwarding rules.
7. Assess whether any other data or accounts were affected.
8. Document the root cause and improve verification procedures.

### 10.2. Obligation-Based Notification

Not every incident carries the same notification obligations. The business must determine its legal role, data types, geographic scope, industry, contracts, and trigger criteria. Legal counsel or qualified specialists must confirm recipients, deadlines, and content. Do not arbitrarily set a single deadline for all incidents.

## 11. Business Continuity and Recovery

Small businesses must identify which activities must continue when primary systems are disrupted. For An Binh, critical activities may include order intake, payment confirmation, inventory management, delivery, and customer support.

### 11.1. Identifying Priorities

| Activity | Impact of Disruption | Workaround |
|---|---|---|
| Order intake | Revenue loss, customers switch to competitors | Status page, controlled alternative order intake channel |
| Payment confirmation | Risk of shipping before payment or misrecording | Reconcile with payment partner before confirmation |
| Warehouse management | Inventory inaccuracies, short or duplicate shipments | Controlled inventory export and reconciliation procedure |
| Customer support | Complaints go unresolved | Backup contact channel and prioritized request list |
| Accounting | Delayed reconciliation and reporting obligations | Data copies and alternative workflow |

### 11.2. RTO and RPO

RTO is the target time to restore a service to a defined operating level. RPO is the recovery point objective, representing the maximum acceptable data loss measured in time. Both targets must be approved based on business impact and technical capability.

For example, An Binh may set an internal goal that the order system must recover faster than internal reporting tools. This is only a prioritization approach; specific values must be determined through a BIA and recovery testing.

### 11.3. Verifying Backups

The business must confirm:

- Which data and configurations are backed up.
- Where backups are stored and who has deletion permissions.
- Whether an isolated copy separate from the primary environment exists.
- Whether keys required for recovery are accessible.
- Who performs recovery and who validates data afterward.
- Whether a restore test has been conducted recently.

A "backup succeeded" status does not prove data can be recovered. Periodic testing with appropriate scope is required.

## 12. Compliance and Evidence Records

The business must identify actual obligations based on data types, operations, jurisdiction, industry, and contracts. Do not copy another business's obligation list without verifying applicability.

An obligation register may include:

- Requirement source and reference clause.
- Applicable activity, legal entity, data, or service.
- Accountable person.
- Fulfilling control.
- Required evidence.
- Deadline or review cycle.
- Status and actions when unmet.

### 12.1. Minimum Evidence

| Activity | Evidence to Retain |
|---|---|
| Policy approval | Policy version, effective date, approver |
| Access provisioning | Request, justification, approver, and actual permissions |
| Access review | Permission list, keep/remove decisions, and execution proof |
| Backup | Backup reports and restore test results |
| Vendor management | Assessment records, contracts, and incident contacts |
| Training | Attendance list, content, and completion confirmation |
| Incident response | Timeline, decisions, evidence, and actions |
| Finding remediation | Owner, due date, evidence, and closure verification |

There is no need to save every email or screenshot. Retain only sufficient evidence demonstrating the control was performed, with clear source and timestamp. Minimize personal data and confidential information in records; apply appropriate access controls and retention periods.

## 13. Governance Reporting for Leadership

Small business leadership needs a concise, decision-focused report. A monthly or quarterly report may include:

- Three to five critical risks and trends.
- Incidents that occurred and their impacts.
- Critical controls not implemented or ineffective.
- Overdue remediation actions.
- Expiring exceptions or risks exceeding appetite.
- Changes or issues involving critical vendors.
- Backup status and restore testing results.
- Decisions or budgets requiring leadership approval.

### 13.1. Suggested Metrics

| Metric | Governance Question |
|---|---|
| Percentage of critical accounts with MFA enabled | Are identities adequately protected? |
| Number of accounts without an owner | Are there orphaned accounts? |
| Percentage of staff completing training | Do employees know how to recognize and report incidents? |
| Percentage of backups tested | Can data actually be recovered? |
| Number of overdue high-severity findings | Which critical risks remain unaddressed? |
| Percentage of critical vendors reviewed | Are external dependencies being managed? |
| Time to revoke access upon departure | Is the leaver process effective? |
| Number of repeat incidents | Have root causes been resolved? |

Metrics need definitions, scope, and owners. A single number does not fully represent risk; trends, root causes, and impacts must be examined.

## 14. Periodic Risk Meeting Process

A monthly or quarterly risk meeting can last 30–60 minutes depending on the number of issues. Participants include the CEO, Operations Manager, Chief Accountant, IT, and relevant owners.

Suggested agenda:

1. Review changes in business, systems, data, and vendors.
2. Review high risks and changes in risk levels.
3. Review incidents, near misses, and lessons learned.
4. Check overdue remediation actions and exceptions.
5. Review status of critical controls.
6. Decide on resources, deadlines, and owners.
7. Identify issues requiring escalation or external advice.

Minutes must record decisions, approvers, owners, deadlines, and follow-up dates. There is no need to transcribe the entire conversation; focus on what was decided and the rationale.

## 15. 90-Day Implementation Roadmap

The business can roll out governance in small steps, prioritizing high-impact controls with reasonable maintenance costs.

### Days 1–30: Understand and Prioritize

- Define objectives, scope, and accountable owners.
- List critical services, assets, data, and vendors.
- Identify three to five priority risk scenarios.
- Establish initial risk appetite and decision matrix.
- Review administrative accounts, MFA, and data access rights.
- Identify legal and contractual obligations needing specialist confirmation.

### Days 31–60: Establish Controls

- Issue a concise information security policy.
- Standardize account provisioning, modification, and revocation processes.
- Establish independent verification for sensitive payments.
- Check backups and perform at least one appropriate restore test.
- Finalize vendor inventory and incident contacts.
- Train employees on phishing and incident reporting.
- Create a risk register and action tracker with owners and deadlines.

### Days 61–90: Test and Operate

- Conduct a tabletop exercise on email compromise or website outage.
- Verify access revocation for an employee role change or departure.
- Review evidence for priority controls.
- Hold the first risk meeting and approve open actions.
- Adjust policies, thresholds, and reporting based on results.
- Plan for the next quarter.

~~~mermaid
flowchart TD
    A["Days 1–30: Understand and prioritize"] --> B["Days 31–60: Establish controls"]
    B --> C["Days 61–90: Test and operate"]
    C --> D["Review results and residual risks"]
    D --> E["Update next quarter plan"]
    E --> A
~~~

This roadmap is a starting point. If the business is facing an active severe incident or an imminent obligation deadline, address that situation first rather than waiting for the 90-day schedule.

## 16. Integrated Case Study: Email Compromise and Payment Fraud Risk

### 16.1. Scenario

An accounting employee at An Binh receives an email requesting payment of a vendor invoice. The email looks legitimate and attaches a notice of bank account change. The employee updates the vendor's details in the accounting software. Later, the vendor calls asking why the payment has not arrived. At the same time, IT discovers an unusual sign-in session on the employee's email account and an automatic forwarding rule to an external address.

### 16.2. Response Objectives

- Prevent the fraudulent transaction if funds have not yet been transferred.
- Identify which accounts and data may have been accessed.
- Preserve emails, logs, and vendor change history.
- Regain control of the account.
- Determine notification obligations and coordinate with the bank and vendor.
- Reduce recurrence risk by modifying payment verification procedures.

### 16.3. Immediate Actions

| Area | Action | Owner |
|---|---|---|
| Account | Terminate unusual sessions, reset credentials, check MFA and forwarding rules | IT |
| Payment | Hold related transactions and contact the bank via official channels | Chief Accountant |
| Vendor | Call the previously recorded phone number to verify the account change | Accounting |
| Evidence | Preserve emails, headers, sign-in logs, and change history | IT |
| Governance | Open incident record, log timeline, and assign incident lead | Operations Director |
| Legal | Assess data, contracts, and notification obligations | Legal/compliance lead or counsel |

### 16.4. Risk Assessment

Possible causes include phishing, leaked passwords, lack of independent verification for bank account changes, and overly broad email access. Consequences may include financial loss and exposure of invoices, contracts, customer data, or credentials for other services.

The business must determine whether funds were transferred, which emails were accessed, whether data was downloaded, whether other accounts were affected, and how long the forwarding rule existed. Conclusions should not be drawn from a single sign-in indicator alone.

### 16.5. Remediation Actions

- Mandate verification of bank account changes through a pre-registered independent channel.
- Require second approval for transactions above threshold.
- Enable MFA and review email recovery methods.
- Alert on external forwarding rules and unusual sign-ins.
- Review administrative permissions for email and accounting software.
- Train staff on vendor impersonation.
- Audit recent bank account changes.
- Update the risk register, owners, and deadlines.

### 16.6. Leadership Decisions

The CEO reviews loss severity, likelihood of recurrence, control costs, and residual risk. If new measures add approval steps, the business must ensure payment timelines are still met. If notification obligations apply, decisions must be grounded in applicable regulations and contracts, with confirmed rationale and deadlines.

### 16.7. Governance Lessons

The incident is not merely an email issue. It exposes an interdependent chain of controls: identity, authentication, vendor change procedures, payment approvals, monitoring, and response. Good governance identifies this chain before an incident and clearly assigns who must act.

## 17. Common Mistakes in Small Businesses

- **Assuming small businesses are not targets:** Accounts, data, and access rights still hold value for attackers.
- **Handing all responsibility to IT:** Risks span operations, legal, HR, vendors, and finance.
- **Writing overly long policies:** Employees do not understand or cannot follow them.
- **Lacking risk owners:** Issues persist with no one tracking them.
- **Scoring risks by gut feel:** No consistent criteria or justification.
- **Accepting risks verbally:** No approver, expiration date, or compensating controls.
- **Using shared accounts:** Impossible to trace who performed an action.
- **Not testing backups:** Trusting a success status without testing restoration.
- **Blindly trusting vendors:** Not knowing where data resides, who has access, or how to exit.
- **Not checking access when employees leave:** Accounts or sessions remain active.
- **Not retaining evidence:** Unable to prove controls were executed.
- **Meeting only during incidents:** Failing to track changes and emerging risks.

## 18. Self-Check

Check whether the business already has clear answers to the following questions:

1. Who is ultimately accountable for information security risk governance?
2. Which three to five assets or activities are most critical?
3. Which data requires high-level protection and who owns it?
4. Who has authority to grant and approve access?
5. How are administrative privileges and departing employee accounts revoked?
6. Which risks exceed appetite and require immediate action?
7. Which vendors could halt business operations?
8. Can the business restore critical data from backups?
9. Through which channel do employees know how to report incidents?
10. What evidence is retained to prove controls?
11. Who has authority to accept risks or approve exceptions?
12. At what cadence does leadership review risk reports?

**Applied Exercise:** Choose a small business you know or continue using An Binh Company. Build a minimum governance package consisting of:

- A list of five critical assets and owners.
- Three to five risk scenarios with cause, event, and consequence.
- Risk appetite statements for identity, data, payments, vendors, and continuity.
- A table of roles and decision-making authority.
- Five priority policies or procedures.
- At least eight controls with executors, frequencies, and evidence.
- One critical vendor profile.
- A procedure for reporting and handling an incident.
- A one-page leadership report covering risks, overdue actions, and decisions needing approval.

Once completed, explain how the business will sustain these activities when staff wear multiple hats and budgets are tight. Indicate which controls must be implemented immediately, which can be phased in, and which risks require leadership acceptance via time-bound decisions.

Governance for small businesses is effective when accountability and decisions are clear, risks are prioritized by business impact, controls are sustainable, and evidence is retained proportionately. A simple model executed consistently will help the business understand risks, protect operations, and improve step by step as scale changes.
