# Subject, Data, and Responsibility Matrix

**Chapter:** Data Subjects and Scope  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparent notices, exercising subject rights, managing sharing, retention, data deletion, and privacy impact assessment.

A single feature may simultaneously involve learners, course buyers, support staff, and vendor personnel. Their data traverses websites, APIs, databases, analytics stores, email systems, and business teams. When a deletion request or mis-sharing incident occurs, the question “who is responsible?” often goes unanswered if teams maintain only a list of data fields.

**The subject, data, and responsibility matrix** is a tool linking **whose data it is**, **which information**, **how and why it is processed**, **which party decides or executes**, alongside **operational and control owners**. The matrix helps translate Privacy by Design principles into reviewable, modifiable, and documentable decisions.

> **Application limits:** This lesson presents a practical methodology, and does not assume one matrix template satisfies every legal obligation. Concepts of controller, processor, notice duties, processing bases, retention periods, and impact assessments must be determined under the regulations genuinely applicable to each activity, organization, and territory.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the structure and value of the **subject × data × processing activity × responsibility** matrix.
2. Distinguish **legal roles in data processing** from **work-management roles** such as Owner, Responsible, or Accountable.
3. Build a matrix row with sufficient info to decide on purpose, legal basis, collection minimization, recipients, retention, and subject rights.
4. Apply the matrix to user, customer, employee, and partner-contact data in multi-vendor systems.
5. Use the matrix to verify privacy requirements, impact assessments, feature changes, and data incidents.

## 2. What problem does the matrix solve?

In an online learning system, product knows the `learning_events` table holds `learner_id`, `course_id`, `completed_at`. Infrastructure knows the table sits on a database cluster. Support knows enterprise customers want to export learning progress. Legal knows customer relationships are governed by a contract. Yet without connecting those facts, the organization struggles to answer:

- **Which person** does the progress record describe, and how can they be identified?
- **Who decides** the purpose of collecting and using progress; who merely operates per instructions?
- May support view **individual scores** or only course status?
- Can data be exported to an analytics warehouse, AI tool, or enterprise customer?
- When a learner requests access, correction, or deletion, who coordinates and where does data live?
- Until when is data retained; upon expiration, which system must delete and who verifies?

A well-maintained matrix forms a **responsibility map per processing activity**, preventing teams from seeing only one slice of the data lifecycle.

### The matrix does not replace other records

| Tool / document | Core question | Relationship to the matrix |
|---|---|---|
| **Data inventory** | What data categories exist, and where do they reside? | Supplies data sources and storage locations for matrix rows. |
| **Data flow diagram** | Which systems and recipients does data pass through? | Clarifies sources, destinations, transfers, and auxiliary systems. |
| **Record of Processing Activities (RoPA)** | In what structure does the organization log processing activities? | The matrix can support generating or reconciling RoPA where legally required. |
| **RACI matrix** | Who executes, who is ultimately accountable for a task? | Clarifies internal duties; does not itself decide legal roles of organizations. |
| **PIA / DPIA** | What impacts and risks does an activity pose to individuals, and what mitigations apply? | Uses the matrix to scope involved parties and controls needing evaluation. |
| **Retention policy and schedule** | Which data category is kept until when, and why? | Provides expiration and deletion rules for each activity. |

There is no need to duplicate identical data across multiple hard-to-sync tables. Link each matrix row to source records using stable reference IDs and clear data owners.

## 3. Four fundamental axes of the matrix

### Axis A — Data subjects (WHO)

The data subject is always **the individual whose data is processed**, even if business relationships carry labels like user, customer, employee, or partner.

| Subject group | Subgroups to account for | Data examples |
|---|---|---|
| **Users** | Visitors, trial users, learners, app admins. | Cookies/session IDs, email, progress, learning results, access logs. |
| **Individual customers** | Buyers, payers, support requesters. | Contact info, transactions, receipts, refund requests. |
| **Enterprise customer individuals** | Company-provisioned learners, admins, procurement contacts. | Work email, assigned classes, progress, access permissions. |
| **Internal personnel** | Applicants, employees, contractors, former staff. | Recruiting files, attendance, work accounts, reviews, logs. |
| **Partner individuals** | Representatives, technicians, contract contacts, contractors. | Contact info, account identity, system access logs. |
| **Third parties whose data appears** | People mentioned in tickets, email recipients, relatives, people in photos/files. | Names, phones, chat contents, or images provided by others. |

**Key takeaway:** one person can belong to multiple groups simultaneously. Do not automatically merge data across these contexts merely because of a shared email or personal ID. A corporate customer or vendor is an **organization**; their contact person is the individual whose rights over their own data must be determined.

### Axis B — Data types and sources (WHAT)

Classify data by **nature and linkability to an individual**, not merely by table name:

| Data type | Examples | Notes when filling the matrix |
|---|---|---|
| **Identity and contact** | Name, email, phone number, account ID. | Note direct identifiability or identifiability via mapping table. |
| **Transaction and contract** | Orders, service plans, invoices, payment status. | Separate receipt-retention obligations from marketing or analytics purposes. |
| **Behavior and service usage** | Pages visited, lessons viewed, study time, app events. | Check whether device IDs, cookies, or logs link to a person. |
| **Performance and evaluation** | Quiz scores, employee reviews, exam results, dropout risk predictions. | Inferred data can also be personal data; watch risks impacting people. |
| **Technical and security** | IP, user agent, session ID, admin logs, timestamps. | Logs may hold personal data and secrets; restrict access and retention. |
| **Potentially sensitive** | Health data, biometrics, precise location, or special categories under applicable law. | Check processing conditions and extra safeguards; avoid assuming one universal legal list everywhere. |
| **Derived / aggregated data** | Completion rates, risk scores, group reports. | Check group size, linkability, and re-identification before calling it anonymous. |

Record the **source**: self-provided by the individual, observed by the system, uploaded by an enterprise customer, transferred by a vendor, or model-inferred. Source affects transparency, accuracy, and duties in handling data requests.

### Axis C — Activities and purposes (WHY / HOW)

One data category may serve multiple **distinct processing activities**. For instance, email is used for authentication, sending invoices, account support, and newsletters. These purposes need separate evaluation; email existing in the system creates no free right to use it for a new purpose.

The matrix should specify: **specific purpose**, processing actions (collect, use, analyze, share, delete, etc.), corresponding processing basis, required notices or choices, usage boundaries, and purpose-based retention period. “Improve experience” is only a rough sketch; clarify which data improves which part, for whom, and how.

### Axis D — Responsibilities (WHO DECIDES / WHO ACTS)

Record responsibilities across two **distinct yet connected** layers:

1. **Roles in data processing relationships:** which organization decides purposes and essential means (controller), which processes per instructions (processor), and whether joint control or independent control exists. Classification depends on activity and applicable law.
2. **Task execution duties:** which internal unit or person executes, approves, is consulted, or informed; who handles implementing least-privilege access, deleting copies, fulfilling requests, and responding to incidents.

**Do not equate** an internal “Data Owner”, account holder, tenant admin, or contract signatory with **data controller**. An internal department may be the business owner, whereas the operating legal entity or another party is the organization deciding processing purposes under relevant rules.

## 4. Designing a project-ready matrix structure

One row should represent **a sufficiently specific processing activity**, on **one subject group and one related dataset**, with evaluable **purposes, accountable parties, and governance rules**. If the same data serves two purposes with different roles, recipients, or retention periods, create two rows or link to two separate activities.

### Minimum columns

| Column | Meaning | Example |
|---|---|---|
| **Activity ID** | Stable ID to trace changes and link records. | P-LEARN-01 |
| **Subject group / context** | Whom the data is about, in which relationship. | Learners of enterprise customer A. |
| **Data / source** | Field types, collection source, and related identifiers. | learner_id, course_id, completion status; received from learning app. |
| **Purpose / activity** | Why and how it is processed. | Record learning results for assigned program. |
| **Basis and notice** | Basis needing identification, corresponding notice or choice. | Per legal assessment for activity; link to notice version. |
| **Organizational roles** | Controller, processor, joint controller, or independent controller per activity. | Defined among A, operator, and infrastructure vendor. |
| **Owner / executing unit** | Business and technical operational contacts. | Product Learning / Backend / Privacy. |
| **Systems and recipients** | Sources, storage, APIs, analytics warehouses, vendors with access. | App → API → DB; export reports only per permissions. |
| **Access rules** | Which groups can view which fields in which context. | Learners; tenant admins per defined authorization. |
| **Retention / deletion** | Duration or criteria, start trigger, method, and execution contact. | Per applicable retention schedule; purge copies/analytics when due. |
| **Rights / risks / assessment** | Individual request channel, risks, and PIA/DPIA outcome if needed. | Subject verification, deletion review, link to impact assessment. |
| **Status / review date** | Who checked and when content remains valid. | Confirmed by Business Owner; review upon onboarding new vendor. |

Do not fill “contract exists” in the **basis** column for every row while skipping assessment of individual rights; a contract with an organization and the processing basis for each individual's data raise separate questions. Similarly, the retention column must be actionable; “keep as needed” does not help engineering know when to delete.

### Appropriate granularity

**Too broad:** “All users — all data — operate and improve product — whole company”. Such a row cannot control access or risks.

**Actionable:** “B2B learners — learner ID and assigned course progress — display progress reports to tenant admins — only records belonging to authorized tenant and program — retention and rights policies per agreement, law, and defined design”.

There is no need to create a separate row for each individual or each learning record. The goal is classifying at the **activity level**, clear enough to decide and oversee.

## 5. Example matrix for an online learning platform

Assume **LearnHub** sells courses to retail buyers (B2C), provides training accounts to enterprises (B2B), employs support staff, and uses infrastructure vendors. The table below is **illustrative**, not concluding legal roles for every deployment; parties must finalize based on actual allocation of decision-making power.

| ID | Subject | Core data | Activity and purpose | Roles / contacts to finalize | Access / retention / notes |
|---|---|---|---|---|---|
| **LH-01** | Visitors | Cookie ID, IP, page events | Measure load and protect website | LearnHub sets purpose; Web/Security executes; review external trackers. | Limit logs, cookies; clarify notices and choices when needed; separate purpose-based duration. |
| **LH-02** | Individual buyers | Name, email, order ID, payment status | Process course purchase, support transactions | Commerce owns business side; determine payment processor's role. | Only Finance/Support have needed access; receipts carry periods per related duties. |
| **LH-03** | Individual buyers | Email and subscription preference | Send course newsletters | Marketing is contact; evaluate processing basis and email vendor. | Separate marketing choice from account obligations; support opt-out and deletion rules. |
| **LH-04** | B2B learners | Learner ID, assigned courses, progress | Deliver courses and record completion for company program | Clarify roles between enterprise and LearnHub per activity; Product Learning operates. | Tenant permissions; report strictly within permitted scope; retain per applicable policy/agreement. |
| **LH-05** | B2B learners | Progress, scores, certificate status | Export reports for enterprise admins | Enterprise and LearnHub must establish basis, report scope, and rights-request duties. | Exclude self-purchased courses; limit detail by need; check file-download channels. |
| **LH-06** | Support requesters | Ticket content, email, related logs | Investigate and resolve service issues | Support Owner; Security joins when safety/security involved; review ticket tool role. | Tickets may contain third-party data; minimize fields, redact, and delete on schedule. |
| **LH-07** | LearnHub employees | Work account, admin logs | Control access and detect anomalous behavior | Security/IT operates; HR/Privacy join when changing log usage purpose. | Restrict viewers; avoid repurposing logs for HR evaluation without appropriate basis. |
| **LH-08** | Applicants | CV, contact, interview notes | Evaluate recruitment | HR Owner; recruiting platform assigned role per reality. | Restrict panel access; set schedule for unsuccessful files; watch volunteered sensitive data. |
| **LH-09** | Partner contacts | Name, work email, portal account ID | Coordinate contracts and grant integration access | Partnerships Owner; IT grants/revokes access; check role when partner receives other data. | Project-scoped permissions; keep contact history appropriately; revoke account upon end. |
| **LH-10** | Users receiving recommendations | Learning history, inferred profile | Recommend courses based on progress | Product/Data Owner; Privacy reviews new purpose and model impact. | Minimize data, restrict re-identification, assess misprediction risk and output retention. |

### Two points not to overlook when using the example table

**First: roles can change by activity.** LearnHub may independently decide purposes for account management or B2C services, yet process learning progress per an enterprise's instructions in a B2B activity. One fixed role cannot be slapped onto the entire relationship and applied mechanically to every data flow.

**Second: identically named data categories do not guarantee identical purposes.** A learner's email may be used for login, lesson-completion notices, invoicing, and marketing. If different purposes or recipients exist in practice, separate activities clearly in the matrix.

## 6. Distinguishing legal responsibility, internal responsibility, and access rights

These three groups of terms are often conflated in design meetings:

| Concept | Answers the question | Example |
|---|---|---|
| **Data controller** | Which organization decides purposes and essential means of processing? | Organization deciding to use learning progress to generate program transcripts. |
| **Data processor** | Which organization processes on behalf, per permitted instructions of the controller? | Hosting vendor storing databases per instructions and contract. |
| **Joint / independent controllers** | Co-deciding purposes and means, or each party deciding separate activities? | Two organizations co-designing a program, or each pursuing its own processing purpose. |
| **Internal Data Owner** | Who owns governance accountability for a dataset or business purpose? | Head of Learning accountable for quality and reporting scope. |
| **System Owner / Data Custodian** | Who operates infrastructure, permissions, backups, logs, retention? | Backend and SRE teams operating databases and executing deletion rules. |
| **DPO / Privacy contact** | Who advises, oversees, and coordinates data protection work under the applicable model? | Privacy team reviewing impact assessments and individual requests. |
| **RBAC / ABAC** | Who is **permitted** to view or act on a specific record? | Tenant A's admin views only A's learners and authorized courses. |

An employee with DB admin privileges can **execute queries** technically, yet that privilege does not create a **valid processing purpose**. Conversely, a controller accountable for processing decisions still needs to restrict practical access rights.

### Using RACI for a specific process

**RACI** is a task-assignment method:

- **R — Responsible:** person/team directly doing the work.
- **A — Accountable:** person/team holding final accountability for the task outcome in internal governance; there should be one clear primary owner.
- **C — Consulted:** parties consulted before a decision.
- **I — Informed:** parties updated on outcomes.

Example **internal RACI matrix for LearnHub** covering data lifecycle management:

| Task | Product Owner | Backend/SRE | Privacy/Legal | Security | Support |
|---|:---:|:---:|:---:|:---:|:---:|
| Define purposes and minimum data fields | **A/R** | C | C | C | I |
| Implement API permissions and tenant isolation | A | **R** | C | C | I |
| Review privacy policy / processing basis | C | I | **A/R** | C | C |
| Implement retention and deletion rules in system | A | **R** | C | C | I |
| Define technical controls for sensitive data | C | R | C | **A** | I |
| Receive individual rights requests | I | C | **A** | C | **R** |

**How to read:** Product Owner is accountable for purpose and minimal data outcomes; Backend/SRE implements technically; Privacy/Legal advises and handles legal content. The table illustrates internal structure only. Another organization may assign differently; never infer from RACI that an individual Product Owner is the legal “data controller”.

For requests spanning multiple legal entities, clearly state contacts and **inter-organizational coordination** workflows in contracts, DPAs, or applicable agreements. Internal RACI cannot replace defining responsibilities between enterprise customers, operators, and vendors.

## 7. Matrix across the data lifecycle

A useful matrix tracks responsibilities **before, during, and after** processing:

~~~mermaid
flowchart TD
    A["Identify subjects and purpose"] --> B["Classify data and assess necessity"]
    B --> C["Basis, notice, choice"]
    C --> D["Collect, generate, or receive data"]
    D --> E["Store, use, and authorize"]
    E --> F{"Sharing / analytics / new purpose?"}
    F -->|"Yes"| G["Review roles, recipients, risks, and update matrix"]
    G --> E
    F -->|"No"| H["Review retention limits and subject requests"]
    H --> I["Delete, destroy, anonymize, or retain when valid basis exists"]
~~~

| Stage | Decisions in the matrix | Subjects / contacts to involve |
|---|---|---|
| **Feature shaping** | Why is data needed; is there a less intrusive solution? | Product Owner, Privacy, business leads. |
| **Collection** | Which fields are needed, when notified, where does data come from? | Product, UX, Backend, Privacy. |
| **Processing** | Who accesses, how are tenants isolated, is data inferred and used for decisions? | Backend, Security, Data, business. |
| **Sharing** | Who receives, what role, which data, where transferred, for what purpose? | Partnerships/Vendor Management, Security, Privacy, Product. |
| **Retention** | What are start and end triggers; does data carry independent retention duties? | Data Owner, Legal/Privacy, Backend/SRE. |
| **Deletion or anonymization** | Which data is deleted, who executes and verifies, how are backups handled? | Backend/SRE, Data Owner, Privacy contact. |
| **Requests and incidents** | Who receives, verifies, decides, executes, and responds? | Support, Privacy, Security, Data Owner, relevant parties. |

Do not leave the **“retention” column blank** merely because a feature is still unfinished. This is a design requirement: when no finalized policy exists, record “to be determined” and assign an owner plus pre-launch condition.

## 8. From matrix to permission limits and data sharing

Suppose enterprise customer A orders training for employee Lan. Lan also has an account for purchasing personal courses. The same person appears in two **processing contexts**:

~~~text
Lan
├─ Context 1: Learner belonging to Enterprise A
│  ├─ Data: assigned courses, Program A progress
│  ├─ Recipients: A's admins within defined scope
│  └─ Rule: report only data belonging to Program A
└─ Context 2: Individual customer
   ├─ Data: self-purchased courses, private invoices, support requests
   ├─ Recipients: Lan herself and departments with matching duties
   └─ Rule: never automatically put into A's training reports
~~~

An account identifier may link the two profiles, yet that does not permit sharing all info across contexts. The matrix should state **tenant scope**, **course scope**, **purpose**, **exportable fields**, **export channel**, **recipient role**, and **post-export access limits**.

### Checklist when adding a recipient

1. **Recipient status:** someone in the same organization, another unit, service vendor, processor, or party deciding purposes independently?
2. **Purpose:** what will the recipient use data for; does it match the defined purpose or constitute a new purpose?
3. **Scope:** which fields are genuinely needed; can record counts and identifiability be reduced?
4. **Basis and transparency:** have sharing conditions, notices, and individual choices been reviewed?
5. **Safeguards and contracts:** are there limits on instructions, staff access, subprocessors, cross-border transfers, security controls, and termination handling?
6. **Lifecycle:** how long does the recipient retain data, how is it deleted or returned, and which contact handles rights requests and incidents?

**Example of what not to do:** downloading an entire Excel file containing names, emails, scores, and logs to send to an analytics partner “to see what insights exist” without defining purpose, data scope, and duties. One can start with appropriate aggregated reports, minimized fields, or a controlled evaluation environment after establishing a processing basis.

## 9. From matrix to handling data subject rights

Individual rights may include information, access, rectification, deletion, consent withdrawal, objection or restriction of processing, and data portability under applicable rules. Rights, conditions, exceptions, duties, and response deadlines must be determined per law and actual relationships.

A request saying “let me see my data” must trace across **all matrix rows relating to that person**: learning account, personal transactions, tickets, company-assigned training results, technical logs, inferred data, partner data, and analytics stores when appropriate.

### Activity-level coordination

~~~mermaid
flowchart LR
    A["Individual submits request"] --> B["Receive and verify proportionately"]
    B --> C["Query matrix: subject + context + systems"]
    C --> D["Identify controller / processor per activity"]
    D --> E["Assess rights, exceptions, retention duties"]
    E --> F["Owners execute across systems and recipients"]
    F --> G["Confirm, respond, log appropriate processing trail"]
~~~

| Scenario | Use the matrix to identify | Mistakes to avoid |
|---|---|---|
| User requests **access** | Which systems hold their personal data, which fields can be provided, who responds. | Pulling only the `users` table, missing learning history and inferred profiles. |
| Customer wants to **correct info** | Which source of truth is authoritative, which systems received synced copies. | Fixing one system while leaving stale copies in active use. |
| Individual requests **deletion** | Which activities can be deleted, which records carry valid retention duties, who deletes copies and vendors. | Promising to delete everything immediately without checking retention duties or party roles. |
| Employee **resigns** | Difference between revoking account access, ending permissions, and record retention periods. | Accidentally deleting evidence needing retention or leaving access accounts active. |
| User **withdraws marketing consent** | Marketing activity row, where preferences live, and email service provider. | Deleting the main service account or continuing newsletters due to unsynced preferences. |

**Rule:** the same person can have multiple contexts and multiple retention bases. The matrix aids discovery yet does not itself decide whether a request is valid; verification, exception evaluation, and responses must be carried out by authorized parties.

## 10. Matrix for retention and deletion management

For a matrix row to drive real operations, do not merely write “retention = 12 months” before checking applicable conditions. Clarify:

- **Record classification:** login logs, learning progress, invoices, tickets, and HR files follow different rules.
- **Start trigger:** record creation time, contract termination, account inactivity, request completion, or another milestone.
- **Retention purpose and basis:** retained to deliver service, satisfy statutory duties, resolve disputes, or other valid reasons.
- **Duration or criteria:** clear numbers and conditions per approved policy; ways to handle special exceptions.
- **Locations and copies:** primary DB, caches, export files, BI, support tools, partners, backups.
- **Execution and confirmation:** who runs workflows, who monitors errors, and who verifies completion.

Illustrative retention row:

~~~yaml
activity_id: LH-06
subject_group: support_requesters
data_category: support_ticket
purpose: resolve_support_issue
source_system: ticket_portal
locations:
  - ticket_service
  - operational_backup
retention:
  rule_reference: TICKET_RETENTION_POLICY
  start_event: ticket_closure
  duration: determine_from_approved_policy
  deletion_owner: support_platform_team
  backup_handling: follow_documented_backup_expiry
rights_workflow: privacy_request_process
review_status: pending_approved_duration
~~~

This is a **governance structure illustration**, not an approved policy. Specifically, backups may follow separate expiry cycles; safeguards are needed to prevent improper restores and handle restored data per applicable rules and policies.

## 11. Building the matrix in six steps

### Step 1 — Pick boundaries and list activities

Select a clear system, product, or workflow—for example, “enrollment, learning, and report exports for B2B customers”. Identify concrete activities: creating accounts, recording progress, sending study reminders, exporting reports, analytics, and deleting after expiry.

### Step 2 — List subject groups and data sources

For each activity, ask whom the data is about: learners, enterprise admins, buyers, support staff, partner individuals, or third parties. Review direct inputs, logs, uploaded files, organization-supplied data, and inferred results.

### Step 3 — Map flows and purposes per activity

Identify where data travels from and to, storage locations, analytics tools, vendors, and export APIs. Record purpose for each meaningful use; if data is reused for a new purpose, add a row or review updating the existing row.

### Step 4 — Determine roles and assign ownership

Assess which organization decides purposes and essential means; which processes per instructions; and which receives data. Assign business owners, technical teams, Security, Privacy, and partner ops units. Clarify RACI or equivalent contacts for multi-team work.

### Step 5 — Attach protection and execution requirements

Fill in processing bases from authorized review, notices and choices, field limits, context-based access permissions, retention and deletion periods, sharing/transfer conditions, rights-handling channels, and risks needing PIA/DPIA.

### Step 6 — Confirm, apply, and update

Have each Owner confirm rows within their scope, recording version and review date. Embed the matrix into feature design, schema changes, vendor contracting, access reviews, and deletion planning. Re-review when changing purposes, adding partners, introducing new data types, or when applicable laws change.

~~~mermaid
flowchart LR
    A["1. Scope and activities"] --> B["2. Subjects and sources"]
    B --> C["3. Flows and purposes"]
    C --> D["4. Roles and Owners"]
    D --> E["5. Lifecycle controls"]
    E --> F["6. Confirm and review"]
    F -->|"System / purpose change"| C
~~~

## 12. Checking completeness and quality of the matrix

A long matrix is not automatically useful. Evaluate whether the matrix answers **decision-making** questions.

| Check | Sign of passing | Sign needing fixes |
|---|---|---|
| **Subject coverage** | Includes unauthenticated users, B2B users, customers, employees, partners, and third parties when relevant. | Only “users” label for every record. |
| **Clear purpose** | Row describes purpose concretely enough to check necessity. | “Analytics”, “business”, “for future use” fail to explain processing. |
| **Grounded roles** | Each activity identifies decision-makers and processors based on reality, with review contacts. | Labeling every vendor a processor merely because the contract says vendor. |
| **Access boundaries** | Specifies tenant scope, data fields, and permitted viewing groups. | “Admin: full access” for every purpose. |
| **Minimal data** | Explains why each data type is needed, considering less intrusive options. | Collecting entire profiles for convenient future use. |
| **Sharing** | Records recipients, purposes, flows, and appropriate safeguards. | Listing only API names without showing who receives data. |
| **Retention and deletion** | Has rules, triggers, Owners, and copy-handling methods. | “Keep forever”, “delete as needed”. |
| **Subject requests** | Shows how to find data across systems and coordinating contacts. | Knowing only how to delete the main accounts table. |
| **Currency** | Has Owner, review date, policy references, and update triggers. | Table left unreviewed after onboarding an AI vendor. |

### Warning when spotting blank cells

A blank cell in **“processing basis”**, **“recipients”**, or **“retention”** should never be read as “not applicable”. Use explicit statuses like **unverified**, **not applicable with rationale**, **pending review**, or **approved**, along with an owner and completion criteria. This avoids readers mistaking silence for a decision.

## 13. When the product changes: using the matrix to assess impact

Suppose LearnHub wants to use an AI model to **predict learners at risk of dropping out** and send the list to enterprise customers' training managers.

Engineering proposes pulling learning progress, IP addresses, online hours, ticket contents, and personal course purchase history. The current matrix only permits recording progress to serve assigned courses.

Questions to verify before expanding:

1. **Which subjects are impacted?** Enterprise learners, potentially including people who also buy personal courses.
2. **Which data is genuinely necessary?** Start with relevant progress data; exclude detailed logs, tickets, or personal purchase history unless necessity and processing conditions are proven.
3. **What is the new purpose?** Shifting from completion tracking to behavioral prediction and sharing risk labels. Must re-assess basis and compatibility under applicable law.
4. **Who decides the model and recipients?** Does the enterprise decide the prediction purpose, does LearnHub independently decide data reuse, and does the AI vendor use data for its own purposes?
5. **How are learners informed?** Clearly state analyzed data, prediction outputs, recipients, and corresponding rights/choices.
6. **What are the risks to individuals?** Misprediction, adverse profiling, excessive monitoring, exposing private traits, or joining profiles out of context.
7. **Which controls reduce risk?** Minimize fields, validate model quality, restrict recipients, avoid using risk scores for high-impact automated decisions without evaluating relevant conditions, and set suitable retention limits.

A **PIA** helps analyze purpose, impact, and design options; a **DPIA** may be mandatory in high-risk cases under applicable rules. The matrix pinpoints **which activity rows change**, keeping impact assessment focused and outcomes trackable.

### Sample change table

| Aspect | Before adding AI | Proposed after change | Decisions needing completion |
|---|---|---|---|
| **Purpose** | Store assigned course progress. | Infer dropout risk. | Assess new purpose and related basis. |
| **Data** | ID, course, completion status. | Add IP, tickets, personal purchase history. | Drop or limit unneeded fields, inspect sensitivity and sources. |
| **Output** | Completion report. | Individual risk score. | Treat as inferred personal data and misdecision risk. |
| **Recipients** | Admins authorized for the program. | Training managers and AI vendor. | Establish roles, scope, contracts, proprietary data-use potential. |
| **Retention** | Per learning progress schedule. | Copies of training data and predictions. | Add rules and deletion/rights-response mechanisms. |

## 14. Practice exercise with worked solution

**Context:** an enterprise buys 100 learning accounts from LearnHub. Employee Bình is provisioned an account. Bình submits a support ticket containing a screenshot with a colleague's name. LearnHub hires `MailService` to send study reminder emails and plans to sell aggregated behavioral analytics reports to a consulting firm.

**Requirements:** Draft initial matrix rows and identify points needing further verification.

| Row | Subject | Data | Activity | Responsibilities / items to verify |
|---|---|---|---|---|
| **T-01** | Bình, enterprise learner | Work email, account ID | Provision and authenticate account | Establish LearnHub/enterprise roles; Product and Identity run operations; enforce tenant limits. |
| **T-02** | Bình | Completion history and study timestamps | Record assigned course progress | Finalize enterprise reporting scope, basis, and duration; Learning Owner/Backend execute. |
| **T-03** | Bình **and colleague appearing in screenshot** | Ticket, image, third party's name | Troubleshoot error | Support restricts access and redacts excess data; check retention and upload channel. |
| **T-04** | Bình | Email, reminder status | Send service notices via MailService | Establish purpose, MailService's role, transmitted fields, deletion/opt-out duties. |
| **T-05** | Learner group; individuals deducible in small groups | Study counts, completion rates | Share report with consulting firm | Check re-identification potential, new purpose, recipient, and sharing conditions before export. |

**Explanation:**

- Bình's screenshot contains **third-party** data; one cannot inventory only Bình simply because Bình opened the ticket.
- If `MailService` processes emails on LearnHub's instructions, its processing role must appear in contracts and the matrix; if the vendor uses data independently for other purposes, assess that activity separately.
- “Aggregated” reports are not automatically anonymous. A group of one learner or overly granular filters can expose personal info.
- When Bình leaves the enterprise, examine account revocation requirements, retention schedules, and deletion/retention scope for each activity. Do not delete tickets or transaction data under a blanket rule without assessing valid needs and obligations.

### Self-check questions

**1.** Why should a single row “everyone's email” not be used in the matrix?  
**Suggested answer:** Emails serve multiple purposes (login, invoicing, notifications, marketing) and multiple subject groups; processing basis, recipients, duration, and rights can differ.

**2.** Does a department assigned **A** in RACI automatically become a data controller?  
**Suggested answer:** No. **A** is internal work-governance accountability; controller is determined by actual decisions over purposes and essential means under applicable law.

**3.** If a report removes names and emails, can it be sent to any partner?  
**Suggested answer:** Cannot conclude so. Must evaluate linkability, re-identification, purpose, sharing basis, recipient role, and safeguards.

**4.** Why does the same person appear in both “B2B learner” and “B2C customer” rows?  
**Suggested answer:** One individual can hold multiple relationships and contexts; data, access rights, decision-makers, and retention periods are not necessarily identical.

## 15. Handover checklist for an actionable matrix

Before considering the matrix ready for implementation, cross-check:

- [ ] Are **subject groups** and relationship contexts complete, without missing accountless individuals or third parties appearing in data?
- [ ] Does each row have a concrete **purpose and activity**; has reusing data for other purposes been identified and assessed?
- [ ] Are data fields and sources recorded sufficiently to check **collection minimization** and identifiability?
- [ ] Have **purpose decision-makers, processors, recipients**, and internal **Owner/RACI** been identified without conflating the two layers?
- [ ] Are there **role- and context-based access rules**, especially for tenants, employee data, and vendors?
- [ ] Have **processing bases, notices, consent/choices when needed**, sharing policies, and data transfers been examined within applicable scope?
- [ ] Are there **retention periods or criteria**, deletion execution contacts, and handling plans for copied data?
- [ ] Can Owners and systems needing coordination be identified when **data subject requests** arise?
- [ ] Have risks of **monitoring, profiling, potentially sensitive data, automated classification**, and PIA/DPIA needs been evaluated?
- [ ] Are review date, version, links to source records, and update mechanisms upon feature or vendor changes present?

**Key takeaway:** A subject, data, and responsibility matrix works only when every row answers **whose data, which categories, processed for what purpose, who decides and executes, who has access, to whom shared, how long retained, and how individual rights are resolved**. It bridges product design, data governance, party accountabilities, and Privacy by Design execution across the entire personal data lifecycle.
