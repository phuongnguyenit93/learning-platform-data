# Need-to-know When Using Data

**Chapter:** Internal Data Use  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparency notices and data subject rights; practicing Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments.

A LearnHub Support agent is permitted to open a profile to help a learner restore access to a lesson. While handling the ticket, the agent sees a “Download full learner profile” button containing B2C course purchase history, exam scores, support messages, login IPs, an AI-generated “dropout risk” label, and data from other enterprise programs. The download button works; the system can log who downloaded it. **But does the support agent actually need to view all of that data to resolve the ticket?**

The **need-to-know** principle answers: **not everyone with an internal account, a technical role, or read access to a system has a legitimate need to know every piece of information inside it**. Access should be restricted according to **the specific task, the defined purpose, the minimum necessary data, the authorized person, the timing, and the context**. When the task ends, changes, or no longer has a valid reason, access must be reviewed or revoked according to the process.

Need-to-know does not only protect corporate secrets. For personal data, it helps limit internal recipients, reduce out-of-purpose use, prevent accidental sharing, reduce the impact of compromised accounts, and enable Privacy by Design enforcement. **Access granted by a system does not automatically mean a processing activity has a lawful basis.**

> **Legal note:** Need-to-know is a governance and access control principle. Specific obligations regarding processing bases, sensitive data, employees, children, data subject rights, retention, data transfers, and PIA/DPIA depend on applicable law, the organization's role, and actual operations. Do not use “for work purposes” or “logged in internally” as a universal legal basis. The LearnHub examples, access levels, durations, and processing flows in this lesson are hypothetical for learning purposes and must be evaluated before application.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **need-to-know** and distinguish it from **least privilege, role-based access, confidentiality, purpose limitation, data minimization, consent, and Zero Trust**.
2. Determine necessary access based on **who, for what purpose, which data, in what context, for how long, and what happens next**.
3. Translate business purposes into **record-level, field-level, tenant-level, program-level, and function-level access rules**.
4. Design temporary access, **just-in-time access**, supervised emergency access, and access provisioning/modification/revocation workflows across the job lifecycle.
5. Detect internal risks across **Support, dashboards, CSV reports, data warehouses, logs, AI-inferred data, test environments, and partner integrations**.
6. Embed the principle into **data contracts, policy-as-code, audits, and testing**, while avoiding the creation of excessive employee surveillance repositories.
7. Distinguish between **technical permissions, purpose-based processing authority, and legal authority**, including when handling data subject requests.
8. Evaluate LearnHub B2B/B2C scenarios, propose improvements, test effectiveness, and identify accountable owners.

## 2. What Is Need-to-know?

**Need-to-know** can be understood as: a person or system component may only **access information that is genuinely needed for an authorized and currently active task**, within a scope proportionate to that task.

It should not be interpreted as “people with higher titles get to know more” or “grant once, use forever.” A member of the Security team may need to view signs of anomalous access, but not necessarily the content of a learner's assignment; an on-call incident engineer may need the request ID and stack trace, but not the entire support chat transcript.

**Decision question:** “Without this field/record, can the authorized task be completed safely and accurately? If it is needed, at what level of detail and for what duration?”

| Scenario | What need-to-know may allow | What it does not automatically allow |
|---|---|---|
| Support helping a learner access a course. | Account status, enrollment permission, relevant course, and limited error codes. | All exam scores, purchase history of other courses, health information in old tickets. |
| Data Analyst measuring completion rates. | Aggregated metrics by program/period and fields with an analytical justification. | Email lists paired with all individual behaviors when unnecessary. |
| Enterprise A admin viewing training. | Completion status of assigned courses within A's scope per permissions. | Self-purchased B2C courses, company B's data, or private tickets. |
| Security investigating anomalous logins. | Logs needed for investigation, correlation IDs, and incident-scoped data. | Using those logs to score employee productivity. |
| Billing processing a refund. | Transaction, payment status, and necessary related details. | Course grades, out-of-scope support notes, or AI scores. |
| AI team improving learning recommendations. | Assessed data required for the model, reducing identifiability where appropriate. | Using any available data for training outside the approved purpose. |

**Need-to-know does not claim that a person “never needs” the data.** Access can change on a case-by-case basis; what matters is **verifying the reason and boundaries** instead of granting uncontrolled global permissions.

## 3. How Does Need-to-know Differ from Least Privilege?

The two concepts often go together but answer **two different questions**.

- **Need-to-know:** what **information** is there a need to know in order to perform which **task/purpose**?
- **Least privilege:** what **minimum execution permissions** does an account or service need to complete that task?

**Example:** Support needs to view enrollment status to resolve a ticket. Under need-to-know, they do not need health records or history of all courses. Under least privilege, they may only need `READ_ENROLLMENT_STATUS`, without `UPDATE_GRADES`, `EXPORT_ALL_LEARNERS`, or database admin rights.

| Concept | Focus | Right-direction example | Common misconception |
|---|---|---|---|
| **Need-to-know** | Restricting information by task and purpose. | Support views only the status of the specific learner in the ticket. | “Since you are Support, you can view every account.” |
| **Least privilege** | Restricting actions/operational permissions. | Having read status permission without editing grades or bulk downloading. | “Read-only is safe even if it can read all data.” |
| **Data minimization** | Limiting data collected/used to what is necessary for the purpose. | Not collecting GPS to save the last-viewed lesson. | “Collecting everything but locking down permissions counts as minimization.” |
| **Purpose limitation** | Binding how data is used to the defined, appropriate purpose. | Security logs are not automatically used to score productivity. | “Anyone with read access can use it for any purpose.” |
| **Confidentiality** | Preventing disclosure to unauthorized parties. | Encryption, transport protection, and read permissions. | “If data is encrypted, there are no privacy issues left.” |
| **RBAC/ABAC** | Technical mechanisms enforcing permissions by role/attributes. | Checking role, tenant, program, and conditions. | “A single role is enough to define need-to-know.” |
| **Zero Trust** | Not implicitly trusting access by network location; continuously verifying against policy. | Verifying identity, device/context, and permissions for each appropriate request. | “Being on the VPN means you can view all data.” |
| **Consent** | A legal mechanism for certain activities when appropriate and conditions are met. | Optional marketing activities having a clear choice if based on consent. | “Users agreed to the service, so every employee can view their data.” |

A permission can have **few actions** yet **too much data**: `SELECT` on an entire table containing one million people can still violate need-to-know for someone resolving a single ticket.

## 4. Need-to-know and Processing Basis Are Two Separate Gates

To carry out internal access to personal data, an organization must check both **the conditions for processing under law/purpose** and **the access scope of the executing person/service**.

~~~mermaid
flowchart TD
    A["Data usage request"] --> B{"Appropriate purpose and processing conditions?"}
    B -->|"Unverified or unmet"| C["Do not allow automatically; route for review/redesign"]
    B -->|"Assessed"| D{"Does the task have a specific need-to-know?"}
    D -->|"No"| E["Deny or use less data"]
    D -->|"Yes"| F{"Identity, role, tenant, record, fields, and expiry valid?"}
    F -->|"No"| G["Deny or require appropriate grant"]
    F -->|"Yes"| H["Allow minimal operation, apply protection obligations"]
    H --> I["Log limited evidence, monitor, and revoke when needed"]
~~~

**Someone with a reasonable business need may still lack a sufficient legal basis** to use data for a new purpose. And a processing purpose assessed as valid still does not mean everyone in the organization is permitted to view all related data.

### Example of Data Reuse

Login logs are generated to protect accounts. HR asks to take those logs to rank working hours. An HR employee whose job is personnel management **cannot create their own basis to reuse the logs**. The new purpose, legal conditions, employment relationship, necessity, accuracy, harms, and less intrusive alternatives must be reviewed.

## 5. Formula for Checking an Access Permission

Describe the request using six dimensions:

**Actor → Action → Resource/Data → Purpose/Task → Context/Scope → Time/Obligations**.

| Dimension | Question | Example |
|---|---|---|
| **Actor** | Which person or service is requesting? | Authenticated Support agent. |
| **Action** | View, edit, export, download, share, or delete? | View enrollment status; do not export full profile. |
| **Resource/Data** | Which record/field/derived data? | `enrollment_status` of a single learner. |
| **Purpose/Task** | For which authorized task? | Support ticket `SUP-204`. |
| **Context/Scope** | Which tenant, program, relationship, access location, and sensitivity level? | Only the course in the ticket; no viewing other enterprises. |
| **Time/Obligations** | When is access valid; what are the protection and revocation conditions? | During case handling; minimal action logging, no export. |

**Do not treat a client-supplied `purpose="support"` field as sufficient proof.** The need must be linked to a verified ticket/relationship/workflow; the system must distinguish between **claims** and **verified facts**.

### Counter-Questions

- If this field is removed, will the task genuinely fail?
- Can a **boolean/status** be returned instead of raw data?
- Can **aggregated results or reference IDs** be used instead of direct identities?
- Are all records needed, or only records belonging to a specific ticket, program, or time range?
- Is exporting to a file required, or is viewing in a controlled interface sufficient?
- When the task ends, how will the viewed/downloaded data be handled?

## 6. Three-Layer Model: Permitted to Process, Has a Need, Has Permission

An organization can design checks consisting of:

1. **Processing eligibility:** the purpose and processing conditions have been defined, with usage limits and valid recipients per assessment.
2. **Business need:** which task the person or service is performing, and why this type of data is needed.
3. **Technical authorization:** the system can verify who is allowed to operate on which field/record/tenant at that moment.

**Execution proceeds only when all appropriate layers are satisfied.** The system must also ensure security, transparency, individual rights, and corresponding retention periods.

| Layer | Typical owner/authority | Evidence |
|---|---|---|
| Purpose, basis, applicable conditions. | Privacy/Legal and operational accountable owner per organizational governance. | Processing records, reviews, notices, and relevant conditions. |
| Business need and information boundaries. | Business/Data Owner, Product, or delegated task manager. | Tickets, use cases, field catalogs, and scope. |
| Technical permissions, context-aware enforcement. | IAM/Engineering/Security, system owner. | RBAC/ABAC policies, tests, approval and access logs. |
| Review/revocation/monitoring. | Data owner, IT/Security/Ops per assignment. | Access reviews, recertification, anomaly investigation. |

Groups may overlap in small enterprises; **legal and specialist roles do not automatically disappear because one person wears multiple hats**.

## 7. Different Data Needs Different Scopes of Knowledge

A role group may need **part** of a profile rather than the whole thing.

| LearnHub dataset | Tasks that may need it | Risk if access is broad |
|---|---|---|
| Login/profile records. | Account Support, Security during investigations. | Exposure of contact details, behavioral signals, and privacy settings. |
| Course progress and status. | Learners, learning ops per task, restricted B2B reporting. | Out-of-context capability evaluation or cross-enterprise leakage. |
| Detailed per-question scores. | Defined assessment functions and authorized personnel. | Embarrassment, flawed capability inference, or sharing beyond need. |
| Support tickets. | Support handling the corresponding case. | Exposure of sensitive details, third parties, passwords/attachments. |
| Transaction records. | Billing/Finance per business operations and obligations. | Fraud, exposure of financial details or purchase history. |
| Login logs. | Security ops/investigation within scope. | Out-of-purpose behavioral monitoring, identity re-linking. |
| Analytics data. | Analysts per purpose, using appropriate identifiability levels. | Long-term behavioral profiling, re-identification, or out-of-scope reuse. |
| AI dropout risk scores. | May support learning assistance under an assessed activity. | Labeling, discrimination, loss of opportunity if turned into HR evaluation. |
| Identity verification files. | Specialized team for operations genuinely requiring verification. | Impersonation, lasting harm if exposed. |

**A `CONFIDENTIAL` label is not enough to describe need-to-know.** Purpose, recipients, subjects, duration, and action limits are also required. Conversely, data made public in one context is not automatically permitted for reuse for every purpose.

## 8. Roles, Attributes, and Relationships: RBAC, ABAC, ReBAC

**RBAC (Role-Based Access Control):** defines permissions by role, e.g., Support Agent can view ticket status. Simple, but easily becomes overly broad if there are only `EMPLOYEE` or `ANALYST` roles.

**ABAC (Attribute-Based Access Control):** decides based on attributes of the requester, object, purpose, and context, such as tenant, course, active role, sensitivity level, and case status.

**ReBAC (Relationship-Based Access Control):** checks the relationship between the requester and the resource, e.g., the Support agent **is assigned to handle the ticket** or the administrator **is delegated to manage the program**.

| Approach | Example | Limitation |
|---|---|---|
| RBAC | `support_agent` has `read_ticket_summary`. | The role does not say whose ticket it is or whether it is closed. |
| ABAC | Only read permitted-level data when `assigned_tenant` matches `record.tenant`. | Must ensure attributes are trustworthy, up to date, and audited. |
| ReBAC | Only the handler assigned to ticket `SUP-204` views related details. | Ticket assignments can be stale or abused via self-assignment. |
| Combined | Support role + assigned ticket + record in scope + active time window. | Must test both the policy engine and source data, not just rule syntax. |

**The best mechanism depends on context.** Not every API needs a complex ABAC system; what matters is enforcing the exact need in a verifiable way. For multi-tenant personal data, global RBAC alone is usually insufficient.

## 9. Row-level, Field-level, Action-level, and Purpose-level

A person may be allowed to view a record but not all of its columns; view it in the UI but not export it; use it for support but not for AI training.

### Four Control Dimensions

1. **Row-level:** which records belong to the right person/tenant/program/ticket?
2. **Field-level:** are the fields needed for the task? For example, viewing only `account_status`, not `identity_document`.
3. **Action-level:** view only, or allowed to edit, export, share, print, download, delete?
4. **Purpose-level:** is the specific activity permitted for this purpose, and can it be enforced through policy and workflow?

### Example

An API `GET /admin/learners/123` that returns the entire profile simply because the caller has the `B2B_ADMIN` role is a dangerous design. A role-based permission needs additional checks:

- The tenant the administrator actually has authority over.
- The program being managed.
- The learner is assigned to that program.
- The reporting field set has been assessed for the purpose.
- The export action has separate conditions.
- B2C data and support tickets are excluded from the result.

**Do not merely hide columns on the frontend:** the API payload can still contain sensitive data, get cached, or be captured by extensions or debugging tools.

## 10. Need-to-know Over Time: Never Grant Access Forever

Access that has a valid reason today may no longer be needed tomorrow.

| Event | Access action | Reason |
|---|---|---|
| Employee joins a new department. | Grant minimal role and task-based scope; do not copy all permissions from a peer. | Avoid overly broad default permissions. |
| Support shift or case begins. | Grant ticket/case-related access for a defined duration. | Reduce who can view data outside the time it is needed. |
| Ticket closes. | Revoke or expire special permissions; keep necessary evidence per policy. | Do not retain indefinite access to the learner's profile. |
| Employee changes team/project. | Review and revoke old permissions before or alongside granting new ones. | Prevent privilege accumulation. |
| Employment/partner contract ends. | Disable access, tokens, and active sessions per workflow. | Avoid lingering accounts. |
| Incident investigation ends. | Revoke elevated access, handle temporary exports, and conduct post-review. | Do not turn emergency access into standing access. |
| Tenant changes administrator. | Review delegated admin and reporting permissions. | Prevent unauthorized individuals from viewing data. |

**Time-bound access does not mean immediately deleting all evidence.** Distinguish between data viewing permissions and retention periods for audit/investigation records under legitimate purposes.

## 11. Provisioning Workflow and Workforce Lifecycle Management

A typical workflow is commonly called **Joiner–Mover–Leaver (JML)**:

~~~mermaid
flowchart LR
    A["Joiner: define role and task"] --> B["Request minimal data scope"]
    B --> C["Owner approves per authority"]
    C --> D["IAM grants access with scope and expiry"]
    D --> E["Use, audit, and detect anomalies"]
    E --> F["Mover: change role/ticket/tenant"]
    F --> G["Review and revoke old permissions"]
    G --> B
    E --> H["Leaver or need ends"]
    H --> I["Revoke roles, tokens, sessions, export rights"]
    I --> J["Check residual permissions and evidence"]
~~~

### Control Checkpoints

- **Unique identities and appropriate authentication;** avoid shared accounts without accountability.
- **Minimal default permissions**, especially for production and sensitive environments.
- **Data/Business Owner approval** when permission groups materially affect personal data.
- **Separation of requester and approver** for sensitive access when appropriate.
- **Time limits/revocation mechanisms**, especially for temporary, break-glass, and partner access.
- **Periodic and event-driven access reviews**, rather than waiting only for an annual audit.
- **Inspect permissions through group nesting and service accounts** to avoid missing indirect paths.
- **Do not automatically copy permissions of peers with the same job title** when tasks/tenants differ.

## 12. Just-in-time Access: Right Time, Right Scope

**Just-in-time (JIT) access** limits standing elevated privileges. Someone who needs to assist with an incident can **request temporary access** with a reason, scope, and duration, after which access automatically expires.

### Illustrative JIT Flow

1. An employee needs to assist with a case that has a **ticket ID, purpose, and related data**.
2. The system/Owner checks the role, task relationship, and protection conditions.
3. If permitted, grant only a **proportionate permission set**: e.g., read `enrollment_status` for one account for 30 minutes under an approved internal policy.
4. The task is performed via an audited interface/tool; exports are restricted when unnecessary.
5. Access expires or is revoked early when the ticket closes.
6. Conduct post-review of elevated access and handle temporary copies if any exist.

**The 30-minute duration is only an example**, not a mandatory deadline. The workflow must balance urgency, support capability, and the risk of permissions persisting too long.

### Do Not Confuse JIT with Lawful Purpose

An engineer granted JIT access to a data table **does not gain the right to use that table to test marketing algorithms**. JIT only constrains timing and permissions; the processing purpose must still be appropriate.

## 13. Break-glass: Emergency Access, Not Unconditional Access

Some incidents may require broader access than usual to restore services or protect safety. **Break-glass** is a special mechanism for defined emergencies, subject to appropriate monitoring constraints.

| Component | Design question |
|---|---|
| **Activation trigger** | Which incidents qualify as emergencies; who may request it? |
| **Scope** | Can it be scoped by system/record/time instead of all data? |
| **Authentication** | Is there a mechanism to raise identity assurance and prevent abuse? |
| **Justification** | Is there a verifiable ticket/incident reference and minimal explanation? |
| **Notification** | Are Security/Owner contacts alerted appropriately? |
| **Audit** | Are necessary actions logged without duplicating confidential data? |
| **Expiration** | Does access auto-revoke, including secondary sessions/tokens/credentials? |
| **Post-review** | Are the justification, actions, exports, and remediation reviewed afterward? |

**Break-glass does not legalize unlawful conduct** and is not a shortcut for reporting requests or personal curiosity. Emergency conditions, protection obligations, and authority must be designed according to actual law and processes.

## 14. Support: Know Enough to Resolve the Ticket, Without Opening the Entire Profile

Support is often a contact point for personal data because users supply narratives and documents for assistance. **Need-to-know should be based on the ticket and action**, not automatically on the “Support Agent” role.

### Designing a Scoped Support Screen

| Ticket type | Fields that may be needed | Do not show by default |
|---|---|---|
| Cannot access course. | Enrollment status, relevant course, error code, and account status. | Detailed scores, unrelated purchase history, old tickets. |
| Request to fix progress. | Progress events, source, timestamp, and relevant sync status. | Full login logs or health notes. |
| Billing issue. | Transaction status and necessary payment references. | Passwords, entire learning history, or AI scores. |
| Privacy information request. | Process description, request status, and relevant sources per task. | Verification documents when not yet needed, or others' data. |
| Security incident. | Necessary evidence per event and Security routing. | Arbitrary privilege to read all accounts “to check further.” |

### Recommended Support Mechanisms

- **Ticket-based access** or equivalent scoping whenever possible.
- **Progressive disclosure:** show a summary by default; sensitive fields open only with a verified reason.
- **Controlled masking:** display partial data where sufficient to identify the right person, without hiding details needed for accountability.
- **Do not collect identity documents by default** for every inquiry; verify proportionally before sensitive actions.
- **Restrict attachments and free-text documents**, as they may contain unexpected information.
- **Do not copy real data into group chats** to ask colleagues for help without an approved channel and conditions.
- **Time limits and permissions** on attachments, screenshots, and temporary exports.

## 15. B2B/B2C: Tenant and Program Boundaries

LearnHub may let a learner both purchase individual courses and participate in an enterprise-assigned program. A matching email address **does not mean data across activities may be mixed**.

### Three Distinct Contexts

1. **Individual B2C:** purchasing and taking courses under a personal service relationship.
2. **B2B Program A:** Enterprise A assigns learners to courses within a program, with a specific reporting scope.
3. **Support/tickets:** the learner requests help, which may contain private information unrelated to reporting.

**Sample rule:** a B2B administrator may view **completion status of courses in programs they manage under valid permissions**, and is not automatically permitted to view personal course history, support tickets, security logs, or AI-inferred scores.

### Essential Negative Tests

- Administrator A changes `tenant_id` in the URL/API to B.
- A learner has a `course_ref` belonging to both B2C and B2B; do dashboards/exports mix them up?
- The UI hides columns, but the API returns `support_note` or `risk_score`.
- Same email, but two enterprises have different relationship histories; is access opened based on email domain?
- A former administrator's access was revoked; do caches and tokens expire accordingly?
- Does reporting access for one program expand into permission to download all accounts?

**Never trust a client-asserted tenant.** The backend must verify the requester–tenant–program–record relationship against authoritative sources.

## 16. Data Warehouses and Analytics: Need-to-know Does Not Stop at the Application

Data analytics often uses a warehouse aggregating multiple sources. Granting `SELECT ALL` to every analyst renders user-facing UI restrictions meaningless.

### Viable Measures

| Goal | Less intrusive approach | What to verify |
|---|---|---|
| Measure course completion rate. | Use aggregated figures by program/period; reduce identifiability where sufficient. | Risk of inferring individuals from small groups/combined filters. |
| Analyze submission errors. | Error code events, app version, limited correlation IDs. | Do not collect assignment content, tokens, or support messages. |
| Identify customers needing support. | Use only necessary and assessed data/scope, limiting recipients. | Do not repurpose into employee productivity scoring. |
| Create test datasets. | Fake/synthetic data where appropriate. | Do not copy production data without authorization and conditions. |
| Check data quality. | Run checks on metadata/aggregates where sufficient. | Do not create a new indefinite identity export. |
| Evaluate product. | Purpose-driven metrics with clear retention. | Do not use “future research” as an excuse to keep every event. |

**Pseudonymization** can reduce risk but **does not automatically make data anonymous**; stable IDs, mapping tables, and external sources can still enable re-identification. Separate **those who compute metrics** from **those permitted to link metrics back to identities** when appropriate.

## 17. File Exports, CSVs, and Reports: Read Access Differs from Taking Data Out

An employee may need to **view** the status of a group of learners in the UI, but **does not need to download the entire list** to a device or email.

### Questions Before Allowing Export

1. Does the **export purpose** differ from viewing in the UI?
2. Are **all rows and columns** needed, or only minimal metrics/fields?
3. Are the recipient/device/channel authorized to store this data?
4. Does the file have an **access expiry or deletion criterion**?
5. Can an **authenticated, scoped, time-bound link** be generated instead of an attachment?
6. When access is revoked, how are already-downloaded files handled?
7. Are there **identifying sources** or metadata in the file that allow others to link the data?
8. If a user exercises rectification/erasure rights, are exported copies identified and handled under applicable conditions?

### Example

Training reports for Enterprise A only need a program-scoped `learner_ref` and `completion_state`. An export file containing IPs, personal emails, purchase history, and AI scores **is not a “full version for convenience”** if those fields are unnecessary for the authorized activity.

### Technical Note

CSVs, spreadsheets, or PDFs do not automatically inherit access restrictions from the application. Exports need **recipient policies, field reduction, secure channels, temporary/revocable access where feasible, and retention**, alongside controlling dangerous content (e.g., CSV formula injection) according to usage.

## 18. Logs, Telemetry, and Operational Tools Also Need Need-to-know

Logs can contain **IP addresses, account IDs, URLs, cookies/tokens, request bodies, or search strings**. When shipped to monitoring tools, logs are accessible to more people and vendors than the source system's data.

| Operational need | Data that may be needed | What should not be logged or opened by default |
|---|---|---|
| Identify failing endpoints. | Error code, route template, version, correlation ID. | Full request bodies with contact details/documents. |
| Diagnose anomalous access. | Timestamp, auth result, necessary network/device signals. | Assignment contents, unrelated support messages. |
| Measure latency. | Response time and operation type. | Full identity profiles of individual users. |
| Recover from import failures. | Failing row count, error code, schema version, import source. | Entire CSV files containing sensitive info in general log tables. |
| Track permissions and exports. | Actor, resource scope, action, decision, necessary request ref. | Copying the viewed data records into the audit log. |

**Principle:** having access to an APM/SIEM tool **does not automatically grant permission to view all personal data that might be logged**. Designs must minimize data at the source, enforce tool permissions, set retention, and apply task-based access policies. If sensitive data must be collected for a specific investigation, an appropriate escalation workflow and boundaries must exist.

### An Exception to Examine Carefully

During an incident investigation, an engineer may need to access logs with personal IDs for correlation. **Reference IDs**, JIT access, limited time windows, and audited tool operations can be used instead of exporting a user's entire day of activity. The final choice depends on investigation requirements and appropriate evidence-preservation obligations.

## 19. AI, Profiling, and Internal Data Use Needs

Training data, embeddings, classification labels, and inference scores can remain **personal data** if tied to a person or re-identifiable. Such information can also create **new harms** when used as a basis for decisions.

### Same Data, Three Different Purposes

| Activity | Need-to-know to evaluate | Risks |
|---|---|---|
| Suggesting lessons to the learner themselves. | Appropriate learning data; output only for the learner or necessary component. | Over-personalization, wrong inferences, no feedback path. |
| Advisors supporting struggling learners. | Only assessed indicators, with meaning/confidence limits. | Staff treating AI labels as conclusions about real capability. |
| Enterprise managers wanting AI scores for employee evaluation. | This may be a new purpose requiring separate basis and impact assessment. | Lost opportunities, mislabeling, unexpected surveillance. |

**Do not treat access to a raw dataset as permission to use it to train any new model.** Before use, Data/AI teams must clarify purpose, source, minimal feature set, party relationships, output recipients, retention, and rights fulfillment capability.

### Mechanisms to Restrict Model Data Access

- Use **purpose-approved datasets**, do not freely scan the warehouse.
- Prefer less identifiable features if sufficient for the purpose and verify re-identification risk.
- Separate permissions for **reading raw data**, **reading identity mapping tables**, **training**, and **exporting individual scores**.
- Attach **version and lineage** to data/models/outputs, with an Owner and review timelines/criteria.
- Test whether Data staff can trace back from embeddings, exports, or notebooks to identities.
- Do not put real learner profiles into prompts of external AI tools without assessing purpose, recipient role, and processing conditions.
- Do not present predicted scores as definitive conclusions; build correction paths when inputs are inaccurate.

**The need-to-know of model operators differs from that of result recipients.** Analysts may need to evaluate the model, but enterprise managers do not automatically gain the right to receive individual employee scores.

## 20. Internal Sharing: “Same Company” Does Not Mean “Every Purpose”

Within an organization, data easily moves through chat, email, tickets, shared drives, wikis, or spreadsheets. “Just sending to a colleague” is still **sharing with a new recipient** and can create uncontrolled copies.

### Task-Based Sharing Rules

1. **State the specific purpose and recipients** before sharing.
2. Ask whether the recipient needs **raw data or only a conclusion/status**, one row or the whole table.
3. Verify the recipient has the corresponding **role, case, tenant, and permissions**.
4. Choose an appropriate channel: **authenticated links with narrow permissions** are usually better controlled than distributed attachments, though still require practical evaluation.
5. Ensure **view permission does not automatically allow downloading, copying, or forwarding** when unnecessary.
6. Have **time limits, revocation rules, or copy deletion** per valid purpose.
7. If data contains third parties or sensitive content, conduct enhanced assessment and **minimize fields**.
8. Do not invent a sharing basis via the phrase “everyone in the company signed an NDA.”

### Example

A PM wants to demonstrate a submission bug in a meeting. Instead of sharing a screen recording showing real learner names and assignments, **synthetic data, error codes, and reproduction steps** can be used. If real data must be used for a valid reason, restrict viewers, displayed content, and handle copies afterward.

## 21. Production Data in Test Environments

Engineering, QA, and Data teams need to reproduce bugs, but **technical work does not inherently require copying production to dev/staging**.

| Practice | Benefit | Risks to consider |
|---|---|---|
| Fake/synthetic data. | Easy to test edge cases, avoids using real profiles. | May not reflect full real-data complexity; test appropriately. |
| Field-reduced / de-identified datasets. | Can retain realism needed for testing. | May still be personal data or re-identifiable; requires governance. |
| Read-only production access with JIT. | Avoids creating full copies for limited troubleshooting. | Live production permissions, audit, operational risk. |
| Approved selective production copy. | Supports tests that cannot be reproduced with less data. | Expands access surface, retention, storage locations, and processing obligations. |

### Questions to Decide Before Copying

- Is there a way to use **synthetic data** with better edge cases?
- If real data is needed, **which records/fields** and for what purpose?
- Does the test environment have proportionate **protections, permissions, logging, and retention**?
- Do QA vendors/debugging tools receive the data?
- After testing, **who deletes or restricts copies** and records evidence?
- When a learner rectifies/deletes data at the source, how must test copies be handled per policy?

**Do not automatically call data with the name column removed “anonymous.”** Links via IDs, timestamps, specific learning materials, or external sources can still identify the learner.

## 22. Need-to-know When Handling Data Subject Rights Requests

Data subjects may request information, access, rectification, erasure, restriction, objection, or exercise other rights under applicable legal regimes. The team fulfilling the request may need to access multiple systems, yet that access must still **be tied to the request-handling purpose and proportionality**.

### Appropriate Workflow

1. **Intake:** do not force users to disclose additional sensitive records unless needed to identify the request.
2. **Verification:** check identity/authority proportionately to the action's sensitivity; avoid collecting ID documents by default.
3. **Routing:** only relevant staff assigned to the task view the portion of the profile needed for handling.
4. **Data retrieval:** which stores, which fields, which permissions; protect third-party data as well.
5. **Execution:** update/delete/restrict or provide copies per applicable scope/exceptions.
6. **Downstream reconciliation:** primary DB, BI, cache, vendors, backups, and derived data where relevant.
7. **Honest response:** describe what was handled, what remains pending, and valid retention reasons where applicable.
8. **Closure:** revoke temporary permissions, handle export files, and store minimal evidence per rules.

### Two Opposite Mistakes

- **Overly restrictive:** letting an agent read only a couple of fields, preventing them from verifying scope and fulfilling valid rights. Design **conditional access and escalation workflows**, do not obstruct individual rights.
- **Overly broad:** because they handle DSARs, an agent keeps read access to **all profiles for years**. Need-to-know requires tying tasks to scope and revoking afterward.

**A `RESTRICTED` security label is not an automatic reason to deny valid access rights to the data subject themselves.** At the same time, providing copies must protect others' data and statutory exceptions.

## 23. Incident Response: Controlling Access During Incident Handling

When a breach or suspected misuse occurs, Security/Privacy teams need **sufficient evidence to determine impact**, which may require viewing personal data. A pre-designed workflow prevents turning the investigation into a new data-scattering event.

### Decision Points

| Phase | Need-to-know to define |
|---|---|
| **Triage** | Who views alerts, data types, incident severity, and which systems? |
| **Containment** | Who has authority to lock tokens, block exports, revoke permissions, or stop jobs? |
| **Investigation** | Which logs, which time window, and at what level of subject data? |
| **Evidence preservation** | Who may copy/preserve evidence; retention and access conditions? |
| **Legal/privacy assessment** | Who assesses notification obligations and individual rights under law? |
| **Recovery** | How are emergency permissions revoked; are backups handled properly? |
| **Post-incident** | What measures prevent recurrence, tests, and which Owner verifies? |

**Do not arbitrarily delete evidence needed for investigation or valid obligations**, nor keep all personal data indefinitely under the label “evidence.” Scope and retention must follow actual law and processes.

## 24. Data Contract with Need-to-know Policy

Metadata helps connect business decisions to permission design. The YAML sample below is an **unapproved illustrative artifact**:

~~~yaml
contract_id: LEARNHUB_SUPPORT_ENROLLMENT_V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
governance_status: DRAFT_REQUIRES_REVIEW
data_owner: learning_data_owner
processing_activity:
  id: SUPPORT_COURSE_ACCESS
  description: resolve_access_to_assigned_course
legal_basis_review: PENDING_CONTEXTUAL_REVIEW
subject_groups:
  - registered_learners
data_classification:
  identifiability: PERSONAL_INDIRECT
  internal_security: CONFIDENTIAL
allowed_actor_groups:
  - assigned_support_agent
allowed_relationships:
  - active_ticket_assignment
allowed_actions:
  - read_enrollment_status
  - read_course_access_error
denied_actions_by_default:
  - export_full_profile
  - change_exam_grade
  - read_unrelated_support_tickets
  - view_identity_document
  - view_ai_risk_score
record_scope:
  subject: ticket_linked_subject
  course: ticket_linked_course
  tenant: authorized_tenant_context
allowed_fields:
  - course_ref
  - enrollment_status
  - access_error_code
excluded_fields:
  - full_purchase_history
  - support_free_text_unrelated
  - precise_location
  - exam_answer_content
  - dropout_risk_score
access_lifecycle:
  trigger: active_support_task
  expiry: APPROVED_TTL_POLICY_REQUIRED
  revoke_on:
    - ticket_closed
    - agent_unassigned
    - employment_access_removed
export_policy: DENIED_UNLESS_SEPARATELY_REVIEWED
retention_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
audit_policy:
  record_decision_and_scope: true
  log_raw_personal_fields: false
review_triggers:
  - new_field
  - new_purpose
  - new_actor_role
  - tenant_scope_change
  - emergency_access_rule_change
~~~

### How to Read It

- `SUPPORT_COURSE_ACCESS` is an internal purpose that must be checked against actual operations; it does not create a legal basis on its own.
- `active_ticket_assignment` is a **relationship requiring verification**, not just text self-submitted by the client.
- `ticket_linked_subject` and `authorized_tenant_context` specify record boundaries.
- `APPROVED_TTL_POLICY_REQUIRED` and `TO_BE_APPROVED` are states requiring decisions, not active operational values.
- `DENIED_UNLESS_SEPARATELY_REVIEWED` requires evaluating export purpose and permissions independently from UI viewing.
- Labels and metadata must be paired with **enforcement rules, tests, and monitoring**, not merely stored in a catalog.

## 25. JSON Example: Minimal Task-Scoped Response

A Support endpoint **should not serialize the entire learner object** and merely hide a few columns on the frontend.

### Overly Broad Response

~~~json
{
  "learner_ref": "LRN-1005",
  "email": "user@example.org",
  "phone": "0900000000",
  "course_ref": "PRIV-101",
  "enrollment_status": "ACTIVE",
  "access_error_code": "SESSION_EXPIRED",
  "all_exam_scores": [78, 92, 65],
  "all_support_notes": ["Sensitive free-text content"],
  "purchase_history": ["PERSONAL-COURSE-A"],
  "dropout_risk_score": 0.87
}
~~~

### Response Scoped to Course Access Support Ticket

~~~json
{
  "ticket_ref": "SUP-204",
  "course_ref": "PRIV-101",
  "enrollment_status": "ACTIVE",
  "access_error_code": "SESSION_EXPIRED"
}
~~~

The example uses fake data. The response is **bound to a subject and course verified on the backend**; it does not mean anyone can view it just by typing `ticket_ref=SUP-204`. The `ticket_ref` field is itself a reference requiring access control, not a “harmless ID.”

### Takeaway

Designing **task-specific APIs** and **field allowlists** is usually clearer than a “get full profile” endpoint reused by every feature. If a new field appears, review whether it belongs in Support's scope before pushing it into the response.

## 26. Policy Pseudocode: Permissions and Need-to-know Must Both Pass

Pseudocode helps visualize control gates. **Do not use verbatim as production code or legal conclusions.**

~~~text
function readEnrollmentForTicket(actorContext, ticketRef, courseRef):
    if not isAuthenticated(actorContext):
        return DENY("AUTH_REQUIRED")

    if not hasRole(actorContext, "SUPPORT_AGENT"):
        return DENY("ROLE_NOT_ALLOWED")

    ticket = trustedTicketService.lookup(ticketRef)
    if ticket is null or ticket.isClosed:
        return DENY("TASK_NOT_ACTIVE")

    if not isAssignedToTicket(actorContext.actorId, ticketRef):
        return DENY("NO_ACTIVE_TASK_RELATIONSHIP")

    if not hasActivePurposeApproval("SUPPORT_COURSE_ACCESS"):
        return REVIEW("PROCESSING_PURPOSE_NOT_CONFIRMED")

    if not isWithinAuthorizedTenant(actorContext, ticket.tenantRef):
        return DENY("TENANT_NOT_AUTHORIZED")

    if not ticket.includesCourse(courseRef):
        return DENY("COURSE_OUTSIDE_TICKET_SCOPE")

    if accessGrantExpired(actorContext, ticketRef):
        return DENY("GRANT_EXPIRED")

    if requiresAdditionalPrivacyReview(ticket):
        return REVIEW("SPECIAL_HANDLING_REQUIRED")

    result = trustedLearningService.getEnrollmentStatus(
        subjectRef=ticket.verifiedSubjectRef,
        courseRef=courseRef
    )

    safeAudit(
        actorRef=actorContext.actorAuditRef,
        ticketRef=ticketRef,
        action="READ_ENROLLMENT_STATUS",
        outcome="ALLOWED",
        withoutRawPersonalPayload=true
    )

    return allowlistedResponse(
        courseRef=result.courseRef,
        enrollmentStatus=result.status,
        accessErrorCode=result.accessErrorCode
    )
~~~

### What Pseudocode Cannot Solve on Its Own

- Who has authority to approve the **processing purpose**, and does the scope match applicable law?
- Is **ticket/tenant/actor** information verified against spoofing and race conditions?
- Are there other paths (BI/export/cache) bypassing the policy?
- Are JIT permissions, sessions, and tokens revoked when the task ends?
- Does audit logging align with the privacy protection needs of users and employees?
- During an incident, is there a break-glass process with proper authority and evidence?

**Deny-by-default for unclear access** is usually the right control posture; however, the system must design errors and escalation workflows so it **does not obstruct urgent tasks or valid rights execution**.

## 27. Audit: Enough Accountability, Without Creating a New Sensitive Data Store

Need-to-know requires the ability to **verify how permissions were used**, especially for anomalous access and exports. However, audit logs themselves can also be personal data about learners and employees.

### What May Need to Be Recorded

| Attribute | Reason | Risk-reduction approach |
|---|---|---|
| Actor or controlled reference ID. | Accountability, breach investigation. | Narrow permissions to view the identity mapping table. |
| Action and outcome. | Know who read/exported/edited, whether allowed or denied. | Do not log all data that was read. |
| Ticket/purpose/grant session ID. | Check whether access had an appropriate task. | Do not embed sensitive ticket contents. |
| Resource scope/tenant. | Detect cross-scope access. | Avoid unnecessary detailed personal data lists. |
| Timestamp and policy version. | Explain the decision at the time of access. | Justified retention and integrity protection. |
| JIT grant/revocation events. | Track special access and exceptions. | Do not expose secrets or credentials. |
| Export metadata. | Identify copies and recipients. | Do not attach the entire file to logs. |

### What Not to Do

- Log **passwords, tokens, OTPs, or request bodies** into audit trails.
- Feed Support access logs into employee productivity dashboards without an assessed purpose/basis.
- Allow every manager to view every individual access action of staff without restriction.
- Keep logs indefinitely just because they carry the label “security evidence.”
- Claim “we have audit logs so need-to-know is guaranteed”; logs only aid detection, not replace authorization.

## 28. Access Reviews and Detecting Out-of-Purpose Use

An **access review** is not just counting accounts with permissions. It must ask whether the permission is still needed and narrow enough for the task.

### Usable Review Workflow

1. Extract the list of **actors, permission groups, data/scope, grant source, approver, expiration date**.
2. Cross-check against **current tasks and accountable owners**, rather than bulk-certifying based on old job titles.
3. Look for **long-inactive permissions, accumulated cross-project permissions, ownerless service accounts, and nested groups**.
4. Prioritize reviewing **export rights, production access, identity mappings, AI scores, and sensitive tickets** by risk.
5. Verify that **permission revocation** has taken effect across apps, BI, caches, tokens, and vendors.
6. When signs of anomalous use appear, investigate under a **controlled process**, without presuming employee misconduct from a rare query alone.
7. Record minimal decision evidence and the owner handling remediation.

### Signals Worth Examining

- A Support account viewing many profiles unrelated to tickets.
- Spikes in access to sensitive data outside assigned shift hours.
- An analyst creating large identifiable exports when reports normally only need aggregates.
- A former employee still holding a token/API key to a data store.
- A B2B admin downloading data outside assigned programs.
- A service account having write/delete permissions when only read is needed.

**Do not automatically infer “after-hours = violation.”** Shifts, time zones, or legitimate work may exist; verify context, protect employee privacy, and restrict who can view investigation details.

## 29. Exceptions and Conflicts Between Policies

A request may require data access while simultaneously hitting limits on **purpose, subject rights, security, retention, contracts, or evidence preservation obligations**.

### Responsible Handling

| Situation | Risk if handled mechanically | Resolution approach |
|---|---|---|
| Support access is expiring while the ticket still needs handling. | Granting permanent access “to avoid disruption.” | Renew with task verification and time limits. |
| Learner requests deletion, but records must be validly retained. | Deleting everything or keeping everything. | Assess each data category, basis, exception, and right. |
| Security investigates a serious incident needing restricted logs. | Opening the entire warehouse or skipping the investigation. | Enhanced access workflow with scope and post-review. |
| B2B admin requests detailed scores. | “Paying customer so they have the right.” | Determine purpose, program scope, law, and contract; limit data. |
| AI team wants a training set containing support tickets. | “Already in the system so it can be used.” | Assess new purpose, alternative data, Privacy review, and risks. |
| Manager wants to track staff via access logs. | Using security logs as a default performance metric. | Review purpose, employment context, harms, and other processing conditions. |

Exceptions require **purpose, data scope, authorized person, duration, compensating controls, and post-review**. An internal management approval **cannot make an unlawful activity lawful**.

## 30. Retention, Residual Data, and Need-to-know

Need-to-know does not stop when a user views data. If someone downloads a file, the purpose ends, yet the file remains on a personal drive, the system has lost part of its access control.

### Places to Check Outside the Primary Application

- CSV, Excel, PDF exports, and printed copies.
- Shared drives, chat, email, or collaboration tools.
- Notebooks, dashboard caches, and analytics stores.
- Screenshots and screen recordings used for debugging.
- Staging/test data sourced from production.
- Vendors, subprocessors, and partner processing paths.
- Backups, logs, and dead-letter queues.
- Embeddings, AI outputs, and derived datasets.

### Practical Rules

1. Every dataset/copy needs an appropriate **purpose, Owner, recipients, and retention schedule/end criteria**.
2. When a task ends, **revoking access** does not mean all copies disappear; a copy-handling plan is needed.
3. When an individual exercises rights, relevant locations must be **identified and reconciled** under applicable conditions.
4. Data retained under a valid obligation can be **purpose-/access-restricted**, rather than left in broad active use.
5. When restoring backups, avoid **resurrecting permissions or data** that were supposed to cease processing within workflow scope.
6. Do not declare deletion complete without sufficient status/evidence across the relevant scope.

**Need-to-know and retention reinforce each other:** narrower read access gives fewer people the chance to copy; handling data when the purpose ends reduces the risk surface of any remaining permissions.

## 31. PIA/DPIA and Harm Assessment When Opening Data Access

An internal access request can create **new recipients or new uses**, so risk must be evaluated beyond data sensitivity alone.

### When Is Deeper Review Needed?

- Opening access to data with enhanced statutory protection.
- Creating individual reports for parties in a position of power, such as employers.
- Enabling **detailed behavioral tracking** or linking multiple sources.
- Granting access to location, health, identity, children's data, or protected groups where relevant.
- Using **AI profiling/inferred scores** to impact opportunities, rights, or treatment.
- Expanding recipients/exports at large scale or adding data-use purposes.
- Granting new access to vendors or parties with independent purposes.
- Inability to identify source, retention, deletion capability, and rights execution paths.

### Individual-Focused Risk Assessment

| Event | Harm pathway | Meaningful control |
|---|---|---|
| Support views unrelated tickets. | Learns sensitive details → privacy intrusion, loss of trust. | Ticket scope, field masking, access review. |
| B2B admin views B2C courses. | Exposes personal interests → out-of-scope evaluation. | Context separation, record/program policy, export tests. |
| AI risk score sent to HR. | Mislabeling → lost opportunities. | Purpose/recipient review, no default export, correction channel. |
| Analyst allowed to join identity tables. | Re-identifies behavior → excessive surveillance. | Separate mapping keys, aggregates, purpose-bound access. |
| Engineer holds long-term production access. | Increases unnecessary viewing/copying capability. | JIT, expiry, access reviews, audits. |

**PIA (Privacy Impact Assessment)** and **DPIA** in legal frameworks using these terms are not identical in all cases; mandatory triggers, content, and risk thresholds must be determined under actual applicable law. An internal matrix does not unilaterally decide whether a DPIA is required.

## 32. RACI: Collaboration Across Product, Data, Privacy, Security, and Operations

The table below is an **internal role-assignment example**, not establishing statutory controller/processor liability or an independent DPO function. **R** executes, **A** is accountable for the outcome in the process, **C** is consulted, **I** is informed.

| Activity | Product/Business Owner | Data Owner | Privacy/Legal | Engineering/IAM | Security/Ops |
|---|---|---|---|---|---|
| Describe feature purpose and data needs. | **A/R** | C | C | C | I |
| Identify data types needed for a role/task. | R | **A** for data | C | C | C |
| Assess basis, rights, obligations, and sharing conditions. | C | C | **A/R** within specialist scope | C | C |
| Build roles, policy engine, and record/field controls. | C | C | C | **A/R** | C |
| Manage JIT/break-glass and access revocation. | C | C | C | **R** | **A/R** per operations |
| Test B2B/B2C and APIs/exports. | **A** readiness within authority | C | C | **R** | R/C |
| Review periodic permissions and exceptions. | C | **A/R** data needs | C | R for technical access | R for controls |
| Handle individual rights requests. | C | C | C/A per workflow | R on systems | **R** coordination |
| Respond to unauthorized access incidents. | C/I | C | C/A on obligations when assigned | R | **A/R** incident coordination |
| Review new data-use models/flows. | **R** product request | C | **A/R** on legal assessment | R/C | C |

**It may be necessary to decompose tasks so there is one clear A**, rather than assigning multiple A's to a large activity. Actual decision authority belongs to the organization's approved process.

## 33. Case Study: Who Gets to View a LearnHub Profile When a Learner Needs Help?

**Hypothetical scenario:** learner Minh has both a self-purchased B2C course and a B2B course assigned by Enterprise A. Minh submits a ticket: “I completed Lesson 4, but the company report still shows incomplete.” Support agent S is assigned the ticket. The system has a primary progress table, a reporting warehouse, logs, an AI dropout risk score, and payment history.

### Step 1 — Identify the Real Task

Support needs to **verify the status of Lesson 4 in Enterprise A's program**, find the sync error, and escalate if there is a backend issue.

There is no need to read Minh's **personal course purchase history**, other tickets, identity documents, or AI score. If the ticket requires additional verification, a **scoped escalation path** is needed rather than opening everything upfront.

### Step 2 — Identify Data and Recipients

| Data | Who needs to know | Boundary |
|---|---|---|
| Ticket ID and reported course. | Support S, technical team handling the case. | Only the assigned ticket and relevant course. |
| Completion status in Learning DB. | Support/Engineering per function. | Exact learner, tenant, program, and queried lesson. |
| Status in B2B report. | Support/reporting team, enterprise admin per permissions. | Only Program A, not mixed with B2C. |
| Sync events/correlation ID. | Engineering/Data per task. | Timestamps and IDs needed for diagnosis, minimized in logs. |
| AI dropout risk score. | Not needed for this ticket. | Do not display or send to the enterprise just for debugging. |
| B2C payments and separate tickets. | Not needed for this task. | Keep isolated by purpose. |

### Step 3 — Design the Permission Journey

~~~mermaid
flowchart TD
    A["Ticket SUP-204: incorrect report progress"] --> B["Verify identity and ticket relationship"]
    B --> C["Assigned Support S, temporary access"]
    C --> D["Read Lesson 4 status in Program A"]
    D --> E{"Source data and B2B report match?"}
    E -->|"No"| F["Escalate to Engineering/Data with minimal correlation ID"]
    E -->|"Yes"| G["Explain status, guide if appropriate"]
    F --> H["Fix/reconcile within permission scope"]
    H --> I["Test report and confirm status"]
    G --> I
    I --> J["Reply to Minh and close ticket"]
    J --> K["Expire temporary access; handle exports and audit per rules"]
~~~

### Step 4 — UI and API Controls

- Support sees a **status summary** and correlation ID, not the full profile.
- Profile access is allowed only when there is an **active ticket linked to Minh and Course A**.
- If deeper technical work is needed, handlers receive **issue-scoped temporary access**, without opening all data tables.
- API returns an **allowlist of fields**; every access still checks record-level/tenant on the server.
- Any required export must have its own purpose, recipients, scope, duration, and appropriate review.
- Do not write assignment/ticket data into broad-access debug logs.

### Step 5 — When the Enterprise Admin Asks for an Explanation

Enterprise A can be given information within the assessed **program reporting scope**, such as the corrected completion status, but does not thereby gain access to Minh's Support ticket or B2C history. If the enterprise wants AI scores or internal investigation details, that is a **new request requiring review**.

### Step 6 — Required Evidence

| Test | Condition | Expected result |
|---|---|---|
| LH-NTK-01 | Support S opens an assigned ticket. | Sees only data needed to handle the case. |
| LH-NTK-02 | S tries to open an unassigned ticket. | Backend denies or routes to valid workflow. |
| LH-NTK-03 | S adds `include_full_profile=true` to request. | Does not return fields outside allowlist. |
| LH-NTK-04 | S alters `tenant_id` to Enterprise B. | Cross-tenant request denied. |
| LH-NTK-05 | S tries to view AI score in ticket screen. | Not opened without separate task/conditions. |
| LH-NTK-06 | Ticket is closed. | Special access expires, including tokens/caches. |
| LH-NTK-07 | Minh has a B2C course with the same email. | Self-purchased course is not exported in Report A. |
| LH-NTK-08 | Engineering needs to trace sync logs. | Uses correlation ID and required window; logs contain no excess data. |
| LH-NTK-09 | Engineer finds incorrect data. | Workflow exists to fix source, reconcile BI, and reply to Minh. |
| LH-NTK-10 | Temporary export reaches end of purpose. | Handled per retention with status/evidence. |
| LH-NTK-11 | Former Support member still has old role. | Access has been reviewed/revoked. |
| LH-NTK-12 | Another team asks to use ticket data for AI. | New purpose review triggered; Support permissions are not inherited. |

**Case study conclusion:** a good support screen **does not deprive staff of information needed to resolve issues**; it removes unrelated data and provides a conditional request path when a task demands more.

## 34. Technical Testing: From Roles to Every Data Path

A correct RBAC policy on the main page can still be bypassed through **secondary APIs, exports, GraphQL queries, data warehouses, caches, or service accounts**.

### Reference Test Suite

| ID | Scenario | Expected outcome |
|---|---|---|
| **NTK-01** | Staff without a task opens a learner profile. | No access to data outside permissions. |
| **NTK-02** | Support tasked only with checking course status. | Only needed fields, no full profile. |
| **NTK-03** | User swaps user ID in API. | Backend checks record ownership and scope. |
| **NTK-04** | B2B admin swaps tenant. | Cannot view data of another tenant. |
| **NTK-05** | Same email has B2C and B2B courses. | Personal history is not merged into enterprise reports. |
| **NTK-06** | API hides nothing in payload though UI hides fields. | Contract test detects and blocks field leakage. |
| **NTK-07** | Read-only role tries calling export. | Export has a separate decision, not allowed by default. |
| **NTK-08** | JIT access expires between requests. | New access denied; session/token handled per policy. |
| **NTK-09** | Ticket closes; Support keeps old URL. | Cannot continue reading if task relationship no longer exists. |
| **NTK-10** | Break-glass access is activated. | Has auth, scope, expiry, audit, and post-review per process. |
| **NTK-11** | Analyst wants to join identity mapping table. | Requires separate assessed permission and purpose. |
| **NTK-12** | Export file accidentally sent to group chat. | Detection/control mechanism, incident handling, and copy remediation. |
| **NTK-13** | Ownerless service account calls data API. | Restricted/sent to review, does not retain indefinite global access. |
| **NTK-14** | SDK/logs send extra assignment content. | No data transmitted outside approved contract. |
| **NTK-15** | User withdraws consent for an optional purpose. | Flows dependent on that state are updated per conditions. |
| **NTK-16** | Account deleted at source while BI retains a copy. | Workflow flags pending items, does not falsely report full deletion. |
| **NTK-17** | New AI model wants to read Support tickets. | Triggers new activity review, not auto-allowed via technical access. |
| **NTK-18** | Manager wants Audit data to score employees. | Reviews new purpose and processing conditions, not reused automatically. |
| **NTK-19** | Test file uses unreduced production data. | Source controls, access conditions, and retention apply. |
| **NTK-20** | Access revoked while cache still holds response. | Cache policy and expiry/invalidation are verified. |

### Tests Must Cover Bypass Paths

Do not test only the “My Account” screen. Test **direct APIs, batch jobs, downloads/exports, search, derived data, and services running with separate tokens**. For personal data testing, prefer **fake/synthetic data** and do not send real profiles into broad logging tools.

## 35. Measuring Need-to-know Effectiveness Without Excessive Surveillance

Role count does not reflect whether a system protects privacy. Choose metrics close to **excess permissions, scope errors, and verifiability**.

| Metric or finding | Useful signal | What not to infer |
|---|---|---|
| Number of permissions without clear Owner or purpose. | Governance blind spot needing review. | Fewer roles are always better. |
| Rate of JIT permissions with proper expiry/revocation. | Reduction in standing privileges. | JIT itself proves a lawful processing basis. |
| Stale permissions persisting after role changes. | Risk of accumulation and out-of-task access. | Every role-change lag is intentional abuse. |
| Field leakage in APIs/exports. | Improper data minimization or authorization. | A minor stats table bug equals sensitive data exposure. |
| Cross-tenant and record-level tests. | Ability to catch cross-user/unit access. | Many tests prove every path is safe. |
| Exports lacking retention/Owner. | Risk of losing control over copies. | Deleting every file immediately is always valid. |
| Overdue break-glass permissions. | Uncontrolled exceptions. | Every emergency access is wrong. |
| Detection of profile access outside tickets. | Possible abuse or broken workflow. | An anomalous access is always employee misconduct. |
| Unreviewed access to AI data. | Risk of out-of-purpose reuse. | Every model causes equal harm. |
| Individual rights requests pending downstream. | Limited rights enforcement capability. | Ticket “closed” means every system handled it. |

**Observing employee behavior is also personal data processing.** Monitoring tools must have appropriate purpose, scope, notices/conditions under law, recipients, and retention; do not create “indefinite monitoring of everyone's every action” just because you are implementing need-to-know.

## 36. Anti-Patterns to Avoid

1. **“Every employee gets access.”** Internal status does not prove need-to-know.
2. **“Read-only creates no risk.”** Reading and exporting excess data can still cause harm.
3. **“Department heads see everything due to high rank.”** Managerial authority must align with tasks and data scope.
4. **“Privacy approved the purpose so everyone can view it.”** Processing eligibility differs from individual actor access.
5. **“It's encrypted so purpose control isn't needed.”** Anyone with decryption rights can still misuse it.
6. **“One Support role has access to all tickets.”** Ignores assignment and duration.
7. **“Same email means merge B2B/B2C.”** Can expose personal courses to enterprises.
8. **“Hiding fields on the frontend is enough.”** APIs, caches, and exports may still include them.
9. **“Every analyst needs raw user data.”** Many analyses only need aggregates or reduced identifiability.
10. **“The data warehouse is internal so it's exempt from review.”** Combined repositories can hold data from many sources and purposes.
11. **“Add a CSV export for convenience.”** Copies can escape the source system's permissions, retention, and monitoring.
12. **“JIT access means usable for any purpose.”** JIT only controls access and timing.
13. **“Emergency access left permanently enabled.”** Break-glass must have conditions, limits, and post-review.
14. **“Same job title means same data scope.”** Tasks, tickets, tenants, and programs may differ.
15. **“A colleague asked, so send via chat.”** Sharing channels and recipients must be verified.
16. **“Staging has no personal data.”** Production copies can still link to individuals.
17. **“Having access to security logs allows measuring productivity.”** Security purposes do not automatically extend to HR.
18. **“AI scores are just numbers.”** Inferences can affect opportunities and rights.
19. **“Audit log full payloads for complete evidence.”** Can create a new privacy-sensitive repository.
20. **“No complaints means no improper access.”** Data subjects may not see internal operations.
21. **“Grant access and forget to revoke.”** Tasks and relationships change over time.
22. **“One approval lasts forever.”** Purpose/fields/tenants/recipients can change.
23. **“Export a copy then delete the source is enough.”** Exports carry ongoing risks and lifecycle obligations.
24. **“Privacy requests must read everything about everyone.”** Retrieval can be routed and scoped to the request.
25. **“Staff querying after hours is definitely a violation.”** Must consider shifts, tasks, and employee rights.
26. **“Any manager can waive the law via an exception.”** Internal approval does not replace legal conditions.
27. **“Blocking all access is the best privacy protection.”** Can obstruct services, safety, and valid rights execution.
28. **“Having a paper policy is enough.”** Actual testing across APIs, BI, exports, tickets, vendors, and restores is required.

## 37. Exercises with Solutions

### Exercise 1 — Does Support Need to View Exam Scores?

**Scenario:** a learner cannot open the latest lesson. Support requests permission to view all scores, all tickets, and payment history.

**Hint:** Define the task as resolving an access error. Start with enrollment/access status and ticket-scoped error codes. Do not grant access to scores/other activities without a specific purpose; if escalation is needed to investigate, use a conditional workflow.

### Exercise 2 — Analyst with `SELECT` on Everything

**Scenario:** an analyst needs weekly completion rates but has read access to raw emails, IPs, learning histories, and answers.

**Hint:** Need-to-know may only require aggregated figures by period/program. Minimize data and restrict access to mapping tables; check small groups/re-identification; do not copy entire tables indiscriminately.

### Exercise 3 — Enterprise A Admin Has “learner_view” Permission

**Scenario:** an RBAC permission allows viewing all courses of anyone with a Company A email domain, including self-purchased B2C courses.

**Hint:** Role is insufficient. Add record/program/tenant policies on the backend, check assignment relationships and recipients; write negative tests with accounts holding both B2B and B2C.

### Exercise 4 — Access Granted for 24 Hours, Ticket Closes Early

**Scenario:** an engineer receives 24-hour JIT access to inspect a log; the incident is resolved in 10 minutes.

**Hint:** Revoke access immediately upon task completion; check sessions/tokens, temporary exports, and audits. TTL is only a ceiling, not proof of continued need for 24 hours.

### Exercise 5 — Break-glass Without Logs

**Scenario:** an emergency account allows reading all profiles without linking an incident ID or reviewer.

**Hint:** Design activation triggers, authentication, scope, expiry, minimal audit, and post-review. If a system cannot log fully due to an incident, establish an authorized alternative evidence workflow rather than accepting permanent unmonitored access.

### Exercise 6 — PM Sends Screenshot in Chat

**Scenario:** a PM shares an error screenshot with a learner's real name, email, score, and private notes in a broad product group.

**Hint:** Use fake data or redact/remove fields before sharing; identify who needs to know, the channel, and retention. If data has already spread, handle per incident workflow rather than just deleting a message.

### Exercise 7 — AI Team Wants to Use Support Tickets

**Scenario:** the ML team has read access to the Support database and wants to train a marketing model.

**Hint:** Technical access does not establish conditions for processing a new purpose. Review needed data, basis, notices, recipients, sensitivity, retention, PIA/DPIA where appropriate, and lower-data alternatives.

### Exercise 8 — Employee Transfers Departments

**Scenario:** an employee moves from Billing to Support, receives Support permissions, but retains large transaction export permissions.

**Hint:** Execute a Mover review, confirm the Billing need has ended, revoke old permissions and tokens, and inspect retained exports per policy.

### Exercise 9 — Learner Data Error Needs Correction

**Scenario:** Support cannot edit exam scores and asks to grant full-table `UPDATE` permission to all agents.

**Hint:** Need-to-know does not mean blocking resolution. Design escalation to authorized staff to verify/correct scores, with a workflow, record-level authorization, evidence, and downstream reconciliation; do not grant bulk `UPDATE` to Support.

### Exercise 10 — Audit Logs Turned into a Productivity Tool

**Scenario:** HR proposes using Support query counts in SIEM to rank employees.

**Hint:** This may be a different purpose. Evaluate employee processing conditions, harms, metric reliability, and less intrusive alternatives; do not default to using security logs for surveillance.

### Exercise 11 — Export File Already Downloaded

**Scenario:** an employee downloads a list of 3,000 learners to a personal drive for analysis, and application access is later revoked.

**Hint:** Revoking app access does not delete copies. Enforce export rules, device/channel controls, retention, copy reviews, and purpose-based handling; going forward, prefer aggregated reports or controlled links.

### Exercise 12 — Complaint About Internal Access

**Scenario:** a learner suspects an employee viewed a private ticket out of curiosity.

**Hint:** Route to the proper Security/Privacy contact, preserve necessary evidence, inspect limited actor/task/permission/logs, assess impact on the individual, and remediate. Do not jump to conclusions from an unusual access alone or recklessly disclose employee identities.

## 38. Need-to-know Implementation Checklist

- [ ] **Purpose and processing conditions:** has each data flow been evaluated in context, rather than relying on “internal so permitted”?
- [ ] **Task:** is there a clear description of which fields/records an actor needs to know and why?
- [ ] **Minimization:** have aggregated data, reference IDs, booleans/statuses, or fewer fields been tried?
- [ ] **Permission scope:** are role, task relationship, tenant, program, record, and field checked?
- [ ] **Actions:** are view, edit, export, share, delete, and permission-management rights separated?
- [ ] **Authoritative sources:** do checks avoid relying on client-asserted `actor_id`, `tenant_id`, or `purpose`?
- [ ] **JML:** are permissions provisioned, changed, and revoked on join/role-change/leave?
- [ ] **JIT:** do sensitive permissions have appropriate expiry, scope, approvers, and revocation mechanisms?
- [ ] **Break-glass:** are there emergency triggers, authentication, audit, and post-review?
- [ ] **Support:** is access bound to tickets/cases with progressive disclosure rather than full profiles?
- [ ] **B2B/B2C:** is self-purchased personal data prevented from flowing into enterprise reports?
- [ ] **API:** are response allowlists and server-side authorization checks used?
- [ ] **Analytics:** are warehouses, notebooks, and identity mapping tables scoped by use case?
- [ ] **AI:** do inferred data/embeddings and training uses undergo purpose and impact reviews?
- [ ] **Exports:** do CSV/PDF files and downloads have defined recipients, data, channels, expiry, and Owners?
- [ ] **Logs:** do audit trails allow verification without logging unnecessary raw payloads/secrets?
- [ ] **Internal sharing:** do email, chat, shared drives, and screenshots have data-reduction and permission guidance?
- [ ] **Test/staging:** are unnecessary or uncontrolled production copies avoided?
- [ ] **Vendors:** do processors/suppliers and shared data have appropriate roles, purposes, contracts, and permissions?
- [ ] **Rights:** do subject-request workflows retrieve necessary data without opening the entire repository?
- [ ] **Retention:** are temporary permissions and expired copies handled per schedule or valid exceptions?
- [ ] **Audit/access review:** are accumulated permissions, anomalous access, and task-based reviews checked?
- [ ] **Worker protection:** is access monitoring prevented from automatic HR reuse outside assessed conditions?
- [ ] **Harm assessment:** are sensitive groups, power imbalances, out-of-purpose use, and PIA/DPIA considered where appropriate?
- [ ] **RACI:** are Owners for granting, approving, implementing, revoking, and investigating clear?
- [ ] **Testing:** do negative tests across UI, API, BI, exports, tokens, vendors, and temporary permissions pass?
- [ ] **Change review:** do new roles, fields, reports, models, partners, or purposes trigger re-evaluation?
- [ ] **Release readiness:** is completion backed by evidence of running controls rather than just a policy page?

## 39. Summary and Guiding Principles

**Need-to-know when using data** requires that **only the right person or service, for an appropriate task and purpose, can access the right data, at the necessary level of detail and for the necessary duration**. It complements least privilege without being synonymous: **need-to-know limits what information must be known; least privilege limits what actions an account may perform**. Neither replaces processing bases, notices, data subject rights, or statutory obligations.

In practice, follow the chain: **Assessed purpose → specific task → genuinely needed data → actor/relationship/tenant → action permissions and expiry → UI/API/downstream controls → limited audit → revocation and copy handling → re-evaluation when context changes**.

**Remember:** A system does not achieve need-to-know merely because data is encrypted or staff hold an appropriate role. What matters is that **those handling the work have enough data to do it properly, while unrelated data does not expand in viewers, purposes, copies, or lifespan**. Privacy by Design turns that into verifiable configurations, APIs, workflows, tests, and evidence.
