# Users, Customers, Employees, and Partners

**Chapter:** Data Subjects and Scope  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparent notices, exercising data subject rights, managing sharing, retention, data deletion, and privacy impact assessment.

A system may process data of multiple groups of people simultaneously: app trial users, service-paying customers, operating employees, and contact persons at partner enterprises. Each group interacts with the system for different reasons; one individual may even belong to multiple groups. If labeled generically as “user data”, an organization easily overlooks processing purposes, retention policies, access rights, and appropriate request intake channels.

This lesson focuses on **whom the data is about**, where the scope of their information appears, and how to translate classification into privacy protection decisions in system design, operations, and data sharing.

> **Legal note:** Subject categories, organizational roles, legal bases for processing, and specific obligations depend on applicable law, contractual relationships, and actual processing practices. The classifications in this lesson are a practical framework; one should not infer that every user is a customer, every partner is a data processor, or every deletion request can be fulfilled immediately without exceptions.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish between **users**, **customers**, **employees**, and **individuals belonging to partner organizations** when inventorying personal data.
2. Recognize the difference between **an individual data subject** and **an organization's role** in deciding or performing processing activities.
3. Identify common data types, purposes, collection points, and risks for each group.
4. Analyze situations where one person is simultaneously an employee, a customer, or a user; avoid using data out of purpose when linking profiles.
5. Propose approaches for notices, access control, sharing, retention, deletion, and fulfilling requests from each subject group following Privacy by Design principles.

## 2. First, who is the “data subject”?

**A data subject** is an **individual** to whom personal data being processed relates. A person does not need to register an account or have a direct contract with an organization to become a data subject. For example, website access logs of unauthenticated visitors, applicant details in recruitment files, or contact names in vendor contracts can all relate to individuals.

Three conceptual layers must be separated clearly:

| Classification layer | Question | Examples |
|---|---|---|
| **Data subject group** | **Whom** is the data about? | Visitors, learners, buyers, applicants, employees, partner contacts. |
| **Organization's processing role** | **Who decides purposes and means**, and who processes under instructions? | Platform operator, enterprise customer, infrastructure vendor, analytics provider. |
| **Person's business role** | What does the person **do in the product or business relationship**? | Learner, enterprise admin, support staff, instructor, procurement representative. |

An enterprise can be a **customer** under a service contract, yet the legal entity itself is not a natural person to be equated with a data subject. In transaction records with that enterprise, full names, work emails, personal phone numbers, and activities of representatives can still be personal data.

Similarly, a **partner** company may act as a data processor or data controller, while employees of that company remain **data subjects** regarding information about themselves. Subject groups should not be conflated with legal roles.

### Are users, customers, employees, and partners mutually exclusive?

**No.** These are labels based on **relationship or context**, not four completely separate sets:

- An employee who buys a course for themselves is both an **employee** in the HR system and an **individual customer** in the sales system.
- An enterprise customer administrator is both a **user** logging into the platform and a **customer contact** in the account management system.
- A contract specialist from a vendor company is both a **partner individual** and holds **admin user** privileges if provisioned a work account.
- Someone visiting a landing page without creating an account can still be a **user/visitor** in terms of behavioral and device data processing.

Recognizing multiple contexts helps determine the right purposes, access permissions, retention periods, and request-handling sources. Data from one context must not be assumed usable for the purpose of another context.

## 3. User group: visitors, accounts, and actual users

A **user** is someone interacting with a product or service. They may be a UI-anonymous visitor, a registered account holder, a learner provisioned a seat by their company, a trial user, or an administrator.

| Subgroup | Data touchpoints | Examples of generated data | What to watch out for |
|---|---|---|---|
| **Visitors** | Website, app, landing pages, contact forms. | IP, cookies, device ID, URL paths, access timestamps, self-entered info. | Not logging in does not mean indirect identification is impossible. |
| **Registrants / trial users** | Registration, activation, feature trials, support contact. | Email, display name, account ID, trial history, communication content. | Distinguish data needed to run the trial from data desired for advertising. |
| **Authenticated users** | Login, studying, exams, progress saving, profile settings. | User ID, progress, test results, action history, privacy settings. | Tie accurately to the person, restrict access to results, and align retention with purpose. |
| **Organization-provisioned users** | Accounts inside a tenant/enterprise. | Work email, classes, assigned courses, completion status. | May simultaneously be enterprise customer employee data; must examine party roles. |
| **Privileged / admin users** | Managing classes, learners, permissions, or reports. | Admin account, action logs, lists of affected individuals. | Admin privileges do not mean viewing all data for every purpose. |

**Example:** a visitor clicks a course page and leaves. The system stores a persistent cookie ID and page-view event. If that ID enables tracking the person across visits or links to an account when they later log in, the data may be personal data even without an initial name.

### Purposes to distinguish in the user group

- **Service operation:** authentication, progress management, saving course selections, account syncing.
- **Security assurance:** detecting anomalous logins, anti-fraud or anti-abuse, incident investigation when needed.
- **User support:** receiving tickets and resolving emerging issues.
- **Experience analytics:** measuring feature effectiveness, finding bugs, improving learning flows.
- **Personalization and marketing:** recommending courses, sending promotional content, or building audience segments.

These purposes do not automatically share the same legal basis, data scope, retention period, or choice mechanism. When integrating a new tracking tool, clearly define which events it records, whether they combine with identity, and whether the tool vendor uses data for its own purposes.

## 4. Customer group: individual buyers, enterprise customers, and payers

A **customer** is a party participating in purchasing, renting, using a service, or bearing payment responsibility under the business model. The product user and the customer may be the same person, two different people, or one organization and many individuals.

### B2C: individual customers

In a direct course-selling model, the buyer may simultaneously be the learner. Data typically arises in these activities:

| Activity | Illustrative data categories | Privacy issues to check |
|---|---|---|
| Order creation | Name, contact info, purchased course, order ID, payment status. | Minimize form fields; separate learning data from payment data when linking is unnecessary. |
| Payment / refund | Necessary payment info, transaction reference, receipts. | Store only info for which the entity has a valid role and need; avoid unnecessarily storing card data yourself. |
| Customer care | Contact email, support requests, resolution history. | Tickets may contain others' data or sensitive data volunteered by the customer. |
| Plan management | Purchased plan, expiration date, access rights, plan changes. | Distinguish contract fulfillment obligations from expanded marketing activities. |

Do not infer that because a customer bought one course, they consented to receive all promotional newsletters, be tracked across other websites, or have their learning scores published.

### B2B: enterprise customers

Enterprise A buys 200 accounts for employees to study. In that scenario:

1. **Enterprise A** is the contractual customer.
2. **The buyer / contract contact** has personal contact data in CRM, emails, and transaction records.
3. **The 200 provisioned employees** are users and also data subjects of their learning history.
4. **Enterprise A's administrators** may access certain learner information under defined roles.
5. **The platform operator** processes data according to the actual purposes and roles of each activity.

This is not a one-way data relationship. One activity, such as managing the contract with procurement staff, may differ in purpose and processing role from storing employee learning progress on Enterprise A's instructions.

**Key design point:** determine whether the enterprise may view **individual-level** reports or only **aggregated** reports. The organization paying for accounts does not automatically resolve all questions regarding legal basis, transparency, purpose, and scope of access to employee results or behavior.

## 5. Employee group: applicants, workers, and former employees

**Employees** in privacy scope typically must be viewed across the entire employment lifecycle: from recruitment, onboarding, and internal system usage through contract termination. Depending on context, this also includes interns, collaborators, outsourced staff, or contract specialists.

| Stage | Common data | Primary purpose | Risks to note |
|---|---|---|---|
| **Application** | CV, contact info, interview schedule, evaluation notes, applicant-submitted materials. | Recruitment evaluation and contact. | Collecting info unrelated to the role; retaining files indefinitely; sharing evaluations out of scope. |
| **Onboarding** | Necessary ID info, HR file, work accounts, benefit choices. | Establishing employment relationship and access rights. | Duplicate data entry; over-broad permissions; collecting data beyond valid need. |
| **Active employment** | Payroll, attendance, work schedule, performance reviews, corporate account activity, IT support requests. | HR management, operations, security, and related obligations. | Excessive surveillance; combining logs with personal evaluations beyond specified purpose. |
| **Development** | Internal training results, certifications, competency feedback. | Training planning and upskilling. | Exposing scores or personal comments to people who do not need to know. |
| **Offboarding** | Handover records, access status, remaining obligation files. | Completing employment relationship, complying with record-retention obligations, valid investigations if any. | Accounts remaining active; files kept too long; mistakenly deleting data legally required to be retained. |

### Why must employee data be examined separately?

In an employment relationship, employees may find it difficult to refuse a request from their employer. Therefore, **consent should not be assumed to always be an appropriate basis for all HR data processing activities**. Conditions of applicable regulations, necessity, and practical alternatives must be evaluated. When an activity requires consent, voluntariness and the ability to refuse/withdraw must be taken seriously.

**Monitoring example:** logging logins to detect account takeover serves an information security purpose. Using those exact same logs to automatically score employee productivity is **a different use** requiring separate evaluation of purpose, legal basis, accuracy, impact, and transparency. One cannot rely merely on “the logs already exist”.

Information about health, private circumstances, relatives, biometrics, or detailed monitoring can heighten risk. Access must be restricted, sensitive fields separated when appropriate, and retention limits plus controls against out-of-purpose use established.

## 6. Partner group: information about organizations and about people working for them

A business **partner** may be a vendor, distributor, system integrator, consulting firm, collaborator, or co-delivery party. In privacy relationships, one must ask **whom the data is about** and **what role the partner actually plays in processing data**.

### Personal data about individuals at partners

Examples of data that may appear:

- Full name, job title, work email, phone number of contract contacts.
- Partner accounts granted portal access, login history, and action logs.
- Information of delivery personnel, deployment specialists, technical support recipients, or meeting attendees.
- Photos, voice, interview records, and personal comments during vendor evaluations, if any.

A contract signed with **Company B** does not turn the name, email, or activity of **Ms. M, the contact person at B**, into “corporate legal-entity data” unrelated to an individual. Conversely, a company name, corporate revenue, and commercial terms are not automatically personal data if they do not relate to or enable identifying a person in context.

### Partners receiving or processing data of other groups

A partner may also **receive user, customer, or employee data** to deliver a service:

| Situation | Role to examine | Core questions |
|---|---|---|
| Infrastructure vendor storing learner data under instructions | May be a **data processor** for that storage activity. | Instruction scope, safeguards, subprocessors, deletion/return of data upon contract termination? |
| Marketing partner selecting its own audiences and ad objectives | May be an **independent data controller** for self-determined activities. | On what basis is data shared, how are notices given, how are individual rights handled? |
| Two parties jointly decide essential purposes and means of a program | **Joint controllership** may arise in legal systems recognizing this relationship. | Who is responsible for each activity, rights channels, and transparency obligations? |
| Vendor has two activities: storing data for customers and managing its own billing accounts | May hold **multiple roles depending on activity**. | Which data is processed under instructions, and which data serves the vendor's own purposes? |

A **data controller** determines essential purposes and means of processing; a **data processor** processes on the controller's instructions within the relevant scope. Labels like “partner”, “vendor”, or “service provider” in a contract are not enough to conclude legal roles. Actual activities and decision-making authority must be examined.

In processor relationships, organizations typically need appropriate terms covering processing scope, security, subprocessors, rights-fulfillment assistance, incident management, data deletion or return, and cross-border transfer flows if any. Exact obligations depend on applicable regulations and agreements.

## 7. Summary matrix of the four target groups

| Group | Who is typically the data subject? | Common collection sources / systems | Typical purposes | Easily overlooked items |
|---|---|---|---|---|
| **Users** | Visitors, registered accounts, learners, product admins. | Website, mobile app, auth service, logs, behavioral analytics. | Providing functionality, security, support, recommendations, analytics. | Indirectly identifying data, cookies, inferred results, and company-provisioned accounts. |
| **Customers** | Individual buyers, payers, enterprise customer contacts. | CRM, contracts, orders, payments, customer care. | Sales, contract fulfillment, invoicing, support, relationship management. | The payer is not always the user; transaction data may carry separate retention obligations. |
| **Employees** | Applicants, current/former staff, interns, or contractors depending on relationship. | ATS, HRIS, payroll, device management, attendance, internal LMS. | Recruitment, employment, training, security, fulfilling obligations. | Power imbalance when obtaining consent; evaluation and monitoring data; post-exit records. |
| **Partner individuals** | Contacts, representatives, technicians, vendor or distributor personnel. | Partner portal, email, contracts, access provisioning, tickets, meeting calendars. | Partnership management, contact, deployment, access security. | Work email info can still be personal data; partners may also process other groups' data. |

The matrix helps locate **subjects**, but is not sufficient to conclude **legal basis** or **controller/processor roles**. Those two conclusions must be made at the level of **specific processing activities and purposes**.

## 8. One individual with multiple roles: the identity-linking problem

Suppose Mr. Nam works for enterprise customer A and is provisioned a learning account. After hours, Nam personally buys a separate course using the same email address; later, he transitions to working as an implementation contractor for the platform operator.

Across three contexts, three profiles may exist:

~~~text
Profile 1 — Learner belonging to Enterprise A
  subject: Nam
  context: corporate_learning
  data: progress on courses assigned by A
  purpose: deliver training under A's program

Profile 2 — Individual customer
  subject: Nam
  context: personal_purchase
  data: orders, self-purchased courses, support requests
  purpose: provide personal courses and transactions

Profile 3 — Implementation partner individual
  subject: Nam
  context: vendor_access
  data: access rights, admin logs, contract contact
  purpose: manage deployment work and system security
~~~

These profiles may share an email or technical identifier yet have **different purposes, different authorized viewers, different retention periods, and different reporting regimes**.

Common errors when merging profiles:

- Reports sent to Enterprise A's administrator accidentally include progress of courses Nam **purchased personally**.
- CRM uses Nam's internal learning performance info to send sales offers without an appropriate basis.
- When Nam stops working as a contractor, partner account deactivation mistakenly deletes his personal learning account.
- A data access request from Nam only searches the `users` table, missing HR, contract, or log systems.

**Design principle:** link identities only when there is a clear purpose, appropriate basis, **context-based** access controls, and measures preventing data from bleeding into unrelated contexts. Distinguish one person holding multiple **roles** from one account having multiple **permissions**.

### Example classification structure

A simple metadata model can be represented as:

~~~json
{
  "subject_key": "subj_7d9c",
  "relationship": "enterprise_learner",
  "processing_context": "tenant_a_training",
  "purpose": "deliver_assigned_courses",
  "data_categories": ["account", "learning_progress"],
  "authorized_audience": ["subject", "authorized_tenant_admin"],
  "retention_rule": "review_against_policy",
  "rights_contact": "privacy_contact_for_this_context"
}
~~~

This is an illustrative model showing how to attach **processing context** to data, not a contract or complete compliance configuration. `subject_key` may still be personal data if linkable to Nam; assigning a random code does not automatically render a profile anonymous. Specific reporting scopes, periods, and party roles must be defined in the real product.

## 9. Data lifecycle by group: same principles, different details

~~~mermaid
flowchart LR
    A["Identify subject group and context"] --> B["Purpose, basis, notice"]
    B --> C["Collect minimal data"]
    C --> D["Use and authorize by context"]
    D --> E["Controlled sharing"]
    E --> F["Review retention periods"]
    F --> G["Delete / destroy / anonymize when appropriate"]
    D --> H["Receive and handle individual requests"]
    H --> F
~~~

### Purpose specification and collection minimization

**Users:** to save learning progress, the system usually needs a learner ID and lesson status; it does not by default need home address, date of birth, or precise location.  
**Customers:** to process an order, collect only necessary transaction data and contact info; avoid sending full payment details to a recommendation engine.  
**Employees:** in recruitment, do not request private-life details irrelevant to candidate evaluation without a valid requirement.  
**Partner individuals:** to grant portal access, collect only account-identifying and duty-permission info; do not automatically collect personal data of all partner staff.

### Timely transparency notices

A useful privacy notice should answer: who processes, which data categories, purposes, legal basis under applicable regulations, collection source when relevant, recipients or recipient categories, retention period or criteria, individual rights, and contact channels. Presentation must suit each relationship:

| Group | Reasonable notice placement |
|---|---|
| Users | Upon registration, first use of a new data-collecting feature, in privacy settings, or on access-providing pages. |
| Customers | During ordering flow, contracts, consultation forms, or CRM interactions. |
| Employees / applicants | On recruitment forms, onboarding materials, internal policies, or before deploying a new monitoring activity. |
| Partner individuals | When entering contact info, receiving a portal account, contracting, or communicating about data processing during collaboration. |

**Notice** and **consent** are two distinct concepts. Publishing a policy does not prove valid consent was obtained when consent is required. Conversely, not every processing activity shares the same consent requirements; the corresponding basis and conditions must be determined.

### Sharing, access, and retention

| Group | Access permissions to restrict | Examples of retention rules to design |
|---|---|---|
| Users | Learners view only their own data; support views only fields needed to troubleshoot; tenant admins see only data within their tenant and permission scope. | Access events, learning progress, and support tickets may have different retention periods. |
| Customers | Accounting staff view payment info; care staff view transaction records by assignment. | Transaction records may carry separate retention obligations; marketing data should have distinct opt-out and deletion rules. |
| Employees | HR views HR files; managers view only what is needed for work; engineering does not by default have permission to view health data. | Unsuccessful applicant files, payroll, and security logs need separate retention criteria. |
| Partner individuals | Vendor accounts are scoped by project, system, and assignment duration. | Revoke access when collaboration ends; review retention periods for minutes, contacts, and access logs. |

Policies must account for data copies in analytics systems, caches, exports, support tools, vendors, and backups. **Deleting a visible account in the UI** does not automatically mean all related data has been processed under a valid request.

## 10. Data subject rights: one request may traverse multiple systems

Rights may include information, access, rectification, deletion, consent withdrawal, objection/restriction of processing, or receiving/porting data within legal scope. **Which rights apply, eligibility conditions, limits, exceptions, and handling deadlines** depend on the relevant regulations.

A request must be processed according to **the requester's data**, not merely the label “customer” or “employee”. For instance, an employee with a personal learning account may have data across multiple contexts, each with different contacts and retention grounds.

Practical workflow:

1. **Intake** through an appropriate channel and log the requested right type.
2. **Proportionate identity verification**; do not collect more sensitive documents than needed just to fulfill a simple request.
3. **Identify relevant contexts:** learning account, CRM, HR, partner portal, logs, analytics stores.
4. **Determine party responsibilities:** which party decides, which party must assist under agreement, which party owes the response.
5. **Assess scope, grounds, and exceptions** for each data group; avoid disclosing third-party data.
6. **Execute, log, and respond** within regulatory deadlines; handle copies and recipients to the necessary extent.

~~~mermaid
flowchart TD
    A["Individual's request"] --> B["Proportionate verification"]
    B --> C["Locate data relationships / contexts"]
    C --> D{"Who is in charge of each processing activity?"}
    D --> E["Controller: decides and responds"]
    D --> F["Processor: assists per instructions / agreement"]
    E --> G["Assess rights, exceptions, deadlines"]
    F --> G
    G --> H["Execute changes / provide appropriate info"]
    H --> I["Record and notify outcome"]
~~~

**Scenario:** a learner leaves their job at enterprise customer A and requests deletion of their learning progress. Operations should not promise full immediate deletion upon receiving the message. First, determine controller and processor roles between the platform and A, the retention purpose, eligibility conditions for the right, and remaining retention obligations. Simultaneously distinguish learning data belonging to program A from that same person's personal account and courses. The outcome should clearly explain what was processed, what remains validly retained, and why, within permitted bounds.

## 11. Designing subject-scope management with Privacy by Design

When starting a new feature, build a **data subject mapping** before locking in schemas, APIs, and tracking tools. A minimal map must define:

| Inventory field | Questions to answer |
|---|---|
| **Subject groups and roles** | Whose data is it; are there visitors, applicants, partner contacts, or third parties? |
| **Relationship context** | Is this person a corporate learner, individual buyer, employee, or partner-provisioned user? |
| **Purpose and legal basis** | Why is this person's data processed; what basis applies under relevant regulations? |
| **Data sources and categories** | Self-provided, observed, provided by another organization, or model-inferred? |
| **Access boundaries** | Who can view personal data, aggregated data, inferred info; what tenant or duty do permissions depend on? |
| **Recipients / processing roles** | Which vendors receive data, who is controller/processor per activity, and are there cross-border transfers? |
| **Retention and end of lifecycle** | When an account is locked, contract ends, or employee leaves, which fields are retained, deleted, or anonymized? |
| **Rights and impact** | Where do individuals submit requests; are there surveillance, adverse profiling, or re-identification risks requiring PIA/DPIA? |

In technical implementation, consider corresponding mechanisms:

- **Tenant and context isolation:** enforce access checks in APIs, data queries, and reports; do not just hide UI buttons.
- **Least privilege:** support staff, customer buyers, instructors, and vendors see only data genuinely needed for their duties.
- **Field minimization and identifier separation:** analytics services receive purpose-fit data; identity mapping tables have restricted access when beneficial and feasible.
- **Integration flow controls:** assess purpose, recipients, and contracts before pushing data into marketing, BI, or AI tools.
- **Appropriate audit logging:** log activity useful for security, accountability, and request handling, while limiting logs themselves, logged data, and retention periods.
- **Relationship-termination mechanisms:** distinguish disabling a work account, ending a contract, trial expiration, and grounded deletion requests.

### When should a privacy impact assessment be conducted?

A **Privacy Impact Assessment (PIA)** helps examine risks to individuals, purposes, necessity, less intrusive alternatives, and mitigations. A **Data Protection Impact Assessment (DPIA)** may be legally mandatory for certain high-risk activities; mandatory thresholds and content must be determined under the applicable legal regime.

Changes worth bringing into early review include: combining employee data with learning behavior to score performance; providing detailed behavioral reports to enterprise customers; using biometric data for exam authentication; sharing multi-group data with advertising parties; or building AI models capable of producing conclusions that significantly affect individuals.

## 12. End-to-end scenario: learning platform for enterprises and retail buyers

**Context:** A company operates learning platform `LearnHub` offering courses to individuals and selling training packages to enterprise `GreenCo`. LearnHub hires hosting vendor `CloudHost`, collaborates with `ChannelPartner` for deployment, and uses an email provider for notifications. Entity names are illustrative only.

On the same day, the system records:

1. **Lan** visits the website and views an introductory article without registering.
2. **Minh** buys an individual course and enters an email for the invoice.
3. **Hà**, a GreenCo employee, completes a company-assigned course.
4. **Quân**, a LearnHub employee, opens a ticket to support Hà.
5. **Vy**, a ChannelPartner technician, is granted access to the integration portal.

### Data analysis by subject and relationship

| Individual | Relationship group with LearnHub | Data that may arise | Questions to resolve |
|---|---|---|---|
| Lan | User / visitor | IP, cookies, page-view events. | Is there cross-session tracking or identity linking; what are the purpose and notice/choice mechanisms? |
| Minh | User **and** individual customer | Account, order, email, progress, support requests. | Are invoice, learning, and marketing email data separated by purpose? |
| Hà | Enterprise-provisioned user; has employment relationship with GreenCo. | Work email, assigned courses, results, study timestamps. | What granularity may GreenCo view; what processing roles do LearnHub and GreenCo hold per activity? |
| Quân | LearnHub employee, also internal tool user. | HR profile, support account, ticket access logs. | Is ticket access scoped and reviewed; what purposes are Quân's logs used for? |
| Vy | Partner individual with technical account. | Contact name, account ID, system permissions, action logs. | When the project ends, who revokes permissions and handles access data? |

**CloudHost** is an organization participating in processing; it is not a “data subject” of learner records. However, CloudHost's employees have their own personal data during transactions and access. CloudHost's role regarding learner data must be determined by contract and actual processing; it may often be a data processor for storage under instructions.

### Design decisions for three new requests

**Request A:** “Allow GreenCo to download Hà's learning progress report.”

Before building the API, determine the training program's purpose, which reports GreenCo may receive, how Hà is notified, the parties' roles, appropriate granularity, and safeguards. Reporting all personal learning history outside GreenCo's program creates cross-context sharing risk.

**Request B:** “Use Quân's support action history to evaluate work speed.”

This may be processing employee data for performance evaluation, differing from security and ticket-resolution purposes. Purpose, necessity, metric accuracy, legal basis, transparency, access rights, and impact on Quân must be assessed. Already having logs does not automatically suffice for a new purpose.

**Request C:** “Give Vy a non-expiring admin account for convenient support.”

This design risks access persisting beyond need. Grant task-scoped access, set an appropriate expiration, log necessary access, require an approver, and revoke upon task completion. Vy's access logs must also be managed as data relating to an individual when linkable to Vy.

### Lessons learned

Every request carries two independent yet closely connected questions: **“Whom is the information about?”** and **“Who gets to decide, use, and access that information for what purpose?”**. Relying solely on the accounts table or the paying entity makes it easy to merge data erroneously and expand access beyond the original context.

## 13. Common misconceptions

1. **“Customers and users are always the same.”** In B2B, the customer may be the company buying a plan while users are hundreds of provisioned employees.
2. **“Only registered people are data subjects.”** Visitors, applicants, or partner contacts can be data subjects even without an account.
3. **“Employee data on company devices has no privacy.”** Data still relates to individuals; monitoring and use must follow applicable purposes, legal bases, and obligations.
4. **“Partner contact work emails are company data, not personal data.”** An email can identify or link to a specific person.
5. **“Every partner is a data processor.”** Roles depend on each activity; a partner may decide purposes independently or jointly with another party.
6. **“Accounts sharing the same email can have all info merged.”** Same identity does not mean same purpose, access rights, or retention period.
7. **“An enterprise paying for seats can view all employee activity on the platform.”** Feature scope, party roles, notices, and appropriate processing bases must be established.
8. **“Publishing a privacy policy is enough for every data use.”** Notice does not replace specifying purposes, legal bases, limits, and other processing conditions.
9. **“For former employees, just delete all records immediately.”** Classify data and valid retention obligations, revoke access, and handle requests per applicable scope and deadlines.
10. **“Every data subject question should be decided independently by tech support.”** There must be a point of contact, clear controller/processor role allocation, and cross-system coordination workflows.

## 14. Checklist before collecting or sharing data

Use this checklist in feature design sessions, partner integrations, or system reviews:

- [ ] Have **users, customers, employees, partner individuals**, and third parties whose data appears been fully listed?
- [ ] Have **individual subjects**, **organizational contracting parties**, and **controller/processor roles** per activity been distinguished?
- [ ] Have purpose, legal basis, source, and minimum level for each data category been identified by context?
- [ ] If one individual has multiple roles, have cross-context data merging and sharing without an appropriate basis been prevented?
- [ ] Have relevant groups been clearly notified at the right time with choice mechanisms where needed?
- [ ] Are least-privilege access, tenant boundaries, partner controls, and timely permission revocation in place?
- [ ] Have retention periods been defined by **data category and purpose**, along with deletion or copy-handling methods?
- [ ] Can a single individual's rights request be received, verified, and coordinated across multiple systems?
- [ ] Have risks of monitoring, profile linking, sensitive data use, re-identification, and PIA/DPIA needs been reviewed?
- [ ] Is there an owner responsible for updating the subject map when adding new products, tenants, vendors, or purposes?

**Takeaway:** “Users”, “customers”, “employees”, and “partners” describe **different relationships and contexts** of data. To protect privacy effectively, identify **which individuals have data**, **what purposes are pursued**, **which parties are accountable**, **who has access**, and **how long data persists**. Accurate classification right from design is the foundation for collection minimization, transparency, data subject rights, and end-to-end personal data lifecycle management.
