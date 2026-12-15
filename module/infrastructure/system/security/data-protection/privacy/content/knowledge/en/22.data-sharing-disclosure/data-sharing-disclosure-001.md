# Internal Sharing and External Sharing

> **Chapter:** Data Sharing and Disclosure  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Understanding and governing activities that allow other individuals, teams, systems, or organizations to access personal data: from inter-departmental exchanges to transfers to vendors, partners, competent authorities, or public disclosure on the Internet. Distinguishing data sources, recipients, purposes, roles, and lawful bases/conditions for processing; applying access restrictions, minimization, transparency, contracts, technical verification, retention/deletion, and accountability.

A learning platform stores names, emails, learning progress, and support requests. The product team wants to share learning progress with the customer support department to assist learners. The marketing team wants to receive emails to promote new courses. A partner company asks for a list of learners who completed a course to issue certificates. An analytics vendor wants an API for event tracking. A support agent intends to send a CSV file to a colleague via a group chat to handle a complex case.

All of the above requests may be broadly referred to as **"data sharing"**, but they differ in **purpose, recipient, access rights, scope, lawful basis/processing conditions, transparency, contracts, risks, and retention period**. A single statement like "the data stays within the company" or "the partner has signed a confidentiality agreement" is not enough to conclude that the activity is compliant.

A sound process must answer seven questions:

1. **Who** is the person or organization receiving the data, and in what actual role?
2. **Which data** is accessed, at what granularity and volume?
3. **For what purpose**, and how does it differ from the original collection purpose?
4. **Under what conditions**, and who has the authority to approve?
5. **Through which channel**, with what capabilities to view, download, combine, and onward-share?
6. **How long is it retained**, and where can it be rectified, restricted, or erased?
7. **How is it demonstrated** that notices, rights, controls, and commitments have been fulfilled?

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, internal and external sharing must be viewed as part of the **entire personal data lifecycle**: purpose specification, collection/sharing minimization, transparent notice, data subject rights, Privacy by Design, retention/deletion controls, and privacy impact assessments.

> **Legal Notice:** Terms such as controller, processor, joint controller, recipient, disclosure, and transfer have different definitions, conditions, and consequences under different legal systems. This lesson uses several familiar concepts from the GDPR as analytical examples; **it does not assume by default that the GDPR applies in Vietnam or that every activity is permitted solely by contract or consent**. In practice, applicable Vietnamese law (where relevant), the laws of the jurisdictions where data is processed, each party's role, data protection obligations, data transfers, notices, and authority to disclose must all be examined. This is training and operational material, not legal advice.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between **internal access**, **cross-team/cross-system sharing**, **external sharing**, **disclosure**, and **publication**.
2. Explain why belonging to the same legal entity **does not automatically allow every employee or department to view all data**.
3. Distinguish recipients as **authorized staff, processors, independent controllers, joint controllers, vendors/subprocessors, competent authorities, or the general public** based on the activity and applicable law.
4. Identify the purpose, necessity, lawful basis/processing conditions, and transparency requirements before granting others access to data.
5. Restrict data according to the principles of **need-to-know, least privilege, purpose limitation, and data minimization**.
6. Assess sharing via **dashboards, CSVs, email, APIs, webhooks, SDKs, cloud storage, remote support access, AI, or synchronization mechanisms**.
7. Design processes for recipient vetting, appropriate contracts/agreements, onward-sharing restrictions, retention periods, rights handling, and incident response.
8. Identify triggers requiring **PIA/DPIA** screening, cross-border data transfer assessments, or specific legal conditions.
9. Enforce technical controls such as **object/tenant-level authorization, field allowlists, export limits, dedicated credentials, auditing, and egress controls**.
10. Handle situations involving misdirected transmissions, over-scoped sharing, vendor purpose changes, withdrawal of choices, data rectification/erasure, and external requests.

## 2. Core Vocabulary: Access, Sharing, Disclosure, and Publication

### 2.1. Access

A person, application, or system **can read, use, or act upon** data. Access does not necessarily create a copy: an employee may view a profile via a dashboard, a service may read via an API, or a contractor may view a remote support screen.

**Key takeaway:** Allowing others to **view** data can also be a processing activity that requires control, even if no file is downloaded or sent.

### 2.2. Sharing

Granting another person, group, system, or organization access to or receipt of data within a defined processing scope. Sharing can occur:

- Within a department or across departments.
- Between technical services within the same organization.
- Between companies within a corporate group.
- With a vendor processing on the organization's behalf.
- With a partner using data for a specified independent purpose.
- With the relevant individual or a valid representative.

**"Sharing" is a factual description**; it does not by itself indicate whether the activity is lawful, requires consent, or involves a change of controller.

### 2.3. Disclosure

In governance terminology, **disclosure** usually emphasizes making data known or available to another party. It can be:

- **Authorized and controlled**, such as providing information within the scope of a valid request from a data subject.
- **Out-of-scope or unauthorized**, such as sending a record to the wrong email address.
- **Public**, such as an unauthenticated endpoint exposing profiles.

Do not assume that the term "disclosure" always means a **data leak incident**. Some forms of disclosure are valid processing activities when corresponding conditions are met; others must be reported and responded to as incidents.

### 2.4. Publication

When data can be viewed, copied, or saved by a broad or undefined set of recipients, **control over consequences usually decreases**. Examples include a leaderboard with real names open to anyone with the link, or a public API containing profiles. Distinctions must be made between:

- A user actively choosing to display certain fields, with appropriate information and processing conditions.
- The system making data public by default.
- Exposure caused by misconfigured permissions.

**Having an unguessable link does not mean access is restricted to authorized people.** Recipients can forward the link, and the URL can appear in browser history, logs, or referrer headers.

### 2.5. "Data Transfer" Has Multiple Meanings

In engineering, transfer may simply mean **copying or transmitting data**. In law, certain terms such as **cross-border data transfer** carry specific conditions. These concepts must not be used interchangeably without checking their legal definitions.

### 2.6. A Quick Comparison Table

| Scenario | Party Able to Access | Is This a Sharing/Disclosure Issue Requiring Governance? |
| --- | --- | --- |
| Employee views a profile as part of assigned duties | Person within the organization | Yes: requires appropriate purpose, permissions, and auditing |
| Granting dashboard access to the entire company | Many employees without a clear need | Yes: risk of overly broad internal sharing |
| Backend calls a CRM vendor | Vendor | Yes: must review role, data, contract, and actual flow |
| Marketing sends a CSV to a partner | External organization | Yes: must review purpose, conditions, scope, recipient, and retention |
| User downloads their own data | Data subject | Yes: requires verification, package protection, and protecting others' rights |
| Publishing a course completion list | A group or the general public | Yes: must review scope, choice, copyability, and consequences |
| Misdirected email sent to the wrong person | Unauthorized recipient | Yes: may constitute a data incident requiring response |

## 3. Internal Sharing Is Not a "Rule-Free Zone"

### 3.1. Same Legal Entity Does Not Mean Same Need

A billing team may need invoice details; Support may need transaction status; Product needs aggregate metrics on feature effectiveness; Marketing wants to run campaigns. **Working in the same organization does not create a default need to view all fields or use data for all purposes**.

A company may have multiple teams:

| Team | Example Need | Data Likely Not Needed |
| --- | --- | --- |
| Support | Account status, ticket ID, technical error | Health history or full financial records outside scope |
| Billing | Invoice ID, transaction, and required receipts | Unrelated personal chat contents |
| Learning operations | Learning progress of assigned classes | All other classes and full advertising behavioral data |
| Product analytics | Feature usage metrics, completion rates | List of real names and addresses if only statistics are needed |
| Security | Security events and related indicators | Full private message contents when not needed for investigation |
| Marketing | Data within permitted marketing purposes | Sensitive data or unnecessary detailed learning records |

This table shows functional examples and does not automatically determine specific permissions. **Need must be evaluated in context**, not inferred from a department name.

### 3.2. Need-to-Know Principle

Internal users may only access data **needed for the legitimate task currently being performed**. "I have an admin account" is not a justification to look up profiles of friends, colleagues, celebrities, or any user unrelated to a ticket.

### 3.3. Least Privilege Principle

Grant the exact permissions required:

- View only relevant fields.
- Perform only necessary read/edit/delete/export operations.
- Scope only to assigned data groups or tenants.
- Grant only for the required duration.
- Enforce export and bulk-access limits.
- Revoke upon role change, offboarding, or project completion.

Not everyone needs to see the same information at all times; **permissions bound to objects, work status, and purpose** can be more important than generic roles.

### 3.4. Internal Email and Chat Are Still Sharing

An employee sends an entire customer list to a colleague via internal email to ask them to check one record. Even though the recipient is an employee, that action creates **new copies** in mailboxes, search indexes, backups, and potentially mobile devices. If only a ticket ID or a single masked record is needed, sending the entire file is usually disproportionate.

### 3.5. Dashboards, BI, and Internal Analytics Warehouses

A dashboard may contain user names in detail tables even if the main screen only displays aggregate charts. Permitted users may download raw data or create filters targeting a group of one person. Assess:

- Drill-down and export permissions.
- Small data groups and inference risks.
- Whether the BI system integrates with external vendors/cloud services or AI assistants.
- Query purpose and retention of result copies.
- Permissions by region, project, class, or tenant.

**Ingesting data into an internal data warehouse does not automatically generate the right to use it for undefined purposes.**

### 3.6. Break-Glass and Emergency Access

During an incident, SRE or Security may need elevated permissions. Permissions should be granted **conditionally, time-bound, audited, and reviewed**. An emergency does not mean data can be used for personal purposes or unilaterally passed to outsiders.

### 3.7. Access Audits Must Not Become a New PII Store

Audits may record who, when, purpose/ticket, resource, operation, and outcome at the level needed for accountability. Avoid logging full payloads, passwords, tokens, or sensitive profile contents when reference IDs suffice.

## 4. Sharing Between Internal Systems

### 4.1. Microservices Also Have Purpose Boundaries

A system may consist of:

- Account service holding emails and account status.
- Learning service holding lesson history.
- Payment service holding transactions.
- Recommendation service holding recommendation data.
- CRM/support service holding tickets and contact channels.

Being deployed under the same domain or in the same cloud account does not automatically grant every service the right to read every table. Document **the purpose, required fields, authorized consumers, and copy lifecycle**.

### 4.2. Publishing an Event Does Not Mean Pushing the Entire Profile

When emitting a **CourseCompleted** event, the consumer may only need:

- Learner reference ID within the permitted scope.
- Course ID and completion milestone.
- Status required to perform the business action.

It does not necessarily need email, phone number, address, detailed score records, or chat contents. If multiple consumers subscribe to the same event, **adding fields can expose data to more parties than intended**.

### 4.3. Internal APIs Are Not Automatically Safe

APIs called over a private network must still authenticate and authorize by service, resource, and purpose. A missing tenant check can allow service A to read customer B's data; an internal gateway does not replace server-side authorization checks.

### 4.4. Event Buses and Queues Hold Copies

Data may remain in message retention, dead-letter queues, replay logs, consumer caches, or APM tools. When a user withdraws a choice, rectifies/erases data, or when a purpose ends, you must know **which queues and consumers hold the data**.

### 4.5. Restricting Reuse Across Purposes

A consumer receiving an event to issue certificates should not unilaterally reuse that event for marketing if the secondary purpose has not been assessed. **Technical access to data does not equate to meeting the conditions for every purpose**.

## 5. External Sharing: Different Types of Recipients

### 5.1. Vendors Processing on Behalf of the Organization (Processors)

An organization may engage cloud infrastructure, call centers, email services, storage, or support management tools to process data within the scope of instructions and appropriate conditions. In legal frameworks that use the term **processor**, the role depends on **who determines the purposes and essential means and the nature of the activity**, not merely the contract title.

For example, a provider sending transactional emails using an organization-supplied list may act as a processor for that activity. However, if they **unilaterally use the list for their own advertising**, the role and appropriateness of that data use must be reassessed; not all purposes can be labeled "processing on behalf" simply via a contract label.

### 5.2. Independent Controllers

A recipient may independently determine purposes and means of processing within the limits permitted by law. For example, a service partner receiving data to fulfill its own legal obligations may hold an independent role. In such cases, examine:

- Why the data is being transferred.
- Each party's purpose.
- Lawful basis/processing conditions and information provided to data subjects.
- Individual rights after the data reaches the recipient.
- Onward-sharing restrictions and information/coordination obligations.

**A contract between two parties does not by itself create a lawful basis for the disclosing party to transfer data.**

### 5.3. Joint Controllers

In some frameworks, when multiple parties **jointly determine the purposes and essential means** of the same processing activity, joint controller obligations may arise. Do not assume that signing a partnership or accessing the same dashboard automatically places parties in this category; examine **each party's actual decision-making regarding the specific activity**.

### 5.4. Subprocessors

A processor may engage other vendors to process part of an activity. Check the contract and law regarding the use of sub-parties, rights to approve or be notified where applicable, data scope, processing locations, safeguards, data subject rights, and incident response mechanisms.

### 5.5. Subsidiaries, Parent Companies, and Group Affiliates

"Same corporate group" does not mean the same legal entity or unrestricted sharing rights. Sharing may involve different controllers or processors, cross-border data transfers, and independent purposes. Determine roles per flow, rather than looking solely at a shared brand.

### 5.6. Government Authorities or Competent Bodies

A request from a competent authority may have specific bases/conditions under the law and the organization's obligations. Support must not unilaterally export a profile just because an email carries an agency logo; validity, authority, scope, legal basis, deadlines, and approvers must be verified through proper procedures. Nor should a valid request be automatically refused when disclosure is legally required.

### 5.7. The General Public

Public disclosure carries distinct risks due to **unknown recipients, copying, indexing, and onward sharing**. Information once "viewed by a small group" can become difficult to retract once made public; purpose, expectations, and consequences for individuals must be assessed separately.

## 6. Legal Roles Are Not Determined by Technical Labels

### 6.1. Questions to Determine Roles

For **each activity**:

1. Who decides why the data is processed?
2. Who decides the essential means and subsequent uses?
3. Does one party process solely under the permitted instructions of the other?
4. Does the contract reflect actual decision-making authority?
5. Does the recipient independently combine the data with other sources or exploit it for its own purposes?
6. Who receives and handles rights requests, incident investigations, and data deletion/retention?
7. Does any party jointly determine purposes and essential means?

### 6.2. One Party Can Hold Multiple Roles Across Activities

A CRM vendor may process support data **on behalf of** a customer in one activity, while processing its own enterprise customer account management data in a different role. Never assign a single label to an **entire commercial relationship** when activities have different purposes.

### 6.3. Recipient Does Not Automatically Mean Processor

A shipping carrier, bank, government agency, or individual customer may receive information without necessarily being a processor. Determine roles based on the nature of processing and the law, rather than applying a standard processor contract template to every recipient.

### 6.4. Internal Authorized Personnel Differ from Independent Organizations

Employees acting under the organization's authority generally have a different accountability relationship than an external enterprise. However, employees still require **authorized scope and purpose**; an employee account within the same company does not automatically legitimize arbitrary data viewing.

### 6.5. Role Assignment Does Not Replace Technical Controls

Even if a contract states that a recipient processes only on instructions, if an API allows them to download all data and retain it indefinitely, the organization still needs to review **actual permissions, technical design, auditing, and verification of commitments**.

## 7. Purpose, Necessity, and Lawful Basis/Processing Conditions

### 7.1. Every Sharing Flow Must Have a Specific Purpose

A good description:

> "Transfer only order ID, delivery address, and contact number for confirmed orders to the shipping carrier to fulfill delivery; do not transfer learning history, marketing information, or support contents."

A poor description:

> "Share customer data with partners to improve services."

The second description fails to specify **who receives it, which fields, for what purpose, how long it is kept, and under what permissions**.

### 7.2. Initial Collection Purpose vs. Sharing Purpose

Users provide an email to create an account. Sharing that email with an email provider to send verification codes may have a different purpose than sharing it with an ad network. Do not automatically convert the lawful basis/condition for registration into permission for advertising or profiling outside user expectations.

### 7.3. Data Minimization at the Disclosing Party

Restrict:

- **Fields:** Only attributes strictly necessary.
- **Records:** Only individuals/transactions in scope.
- **Granularity:** Can region be sent instead of exact coordinates?
- **Frequency:** Is continuous sync needed, or only an event upon occurrence?
- **Duration:** How long does the recipient need the data?
- **Permissions:** View a single record only, or is full export required?
- **Secondary purposes:** Does the recipient need to use it for its own analytics?

If a party only needs confirmation of "eligible for certificate", evaluate sending a **status flag** instead of the full learning history.

### 7.4. Lawful Basis Does Not Automatically Come from a Sharing Contract

A commercial contract/DPA may allocate obligations and controls between parties, but **does not replace the lawful basis/processing conditions required toward individuals**. Depending on applicable law, an activity may rely on different conditions; there is no universal formula such as "all sharing requires consent" or "external sharing only needs an NDA."

### 7.5. When Relying on Consent

If the law requires consent or the organization genuinely relies on consent for a sharing purpose:

- Users need to understand the recipient/categories of recipients and the purpose to the level required by law.
- Independent purposes may require separate choices under applicable conditions.
- Do not treat pre-ticked checkboxes or merely viewing a page as automatic evidence.
- Provide a mechanism to modify/withdraw consent where required by law.
- Technical systems must block sharing outside permitted conditions, including SDKs, batch jobs, and queues.
- Do not switch lawful bases to bypass a user's choice after withdrawal without proper assessment.

**A blanket clause saying "By using the service, you consent to all sharing" is not a default solution for every type of recipient and purpose.**

### 7.6. Do Not Use "Compatible Purpose" Arbitrarily

In frameworks that allow assessing further use of data under certain conditions, examine the link between purposes, collection context, reasonable expectations, data categories, consequences, and safeguards. Concluding simply that "both benefit the company" or "same product suite" is insufficient.

## 8. Transparency: What Do Users Need to Know About Sharing?

### 8.1. Notices Must Describe Substance

Depending on the law and activity, a privacy notice may need to explain:

- The responsible entity and contact details.
- Purposes and lawful basis/processing conditions.
- Categories of data shared.
- Recipients or categories of recipients, at an appropriate level of detail.
- Transfers outside the applicable jurisdiction and related safeguards where required.
- Retention periods or criteria at involved parties within the scope of obligations.
- Individual rights and how to exercise them.
- Profiling/automated decision-making activities if disclosure obligations apply.
- Significant changes in recipients or purposes.

Everything does not need to be crammed into a single dialog box; layered notices can be used, but **do not bury an important purpose behind hard-to-find links**.

### 8.2. Users Need to Understand the Consequences of Refusal

Example:

> "Your delivery address and contact number will be passed to the shipping carrier to deliver the order you placed. Without providing the necessary delivery details, we may not be able to fulfill door-to-door delivery. Using this information for marketing purposes is a separate activity and will be handled under its corresponding conditions."

This passage is an **illustrative example** and must be tailored to actual conditions and services. It does not by itself determine that consent is the lawful basis for delivery.

### 8.3. Do Not Promise "We Do Not Share with Third Parties" When Using Vendors

A service may engage cloud hosting, customer support tools, and email providers. Whether they qualify as a "third party" under a specific statutory definition or as a processor/recipient requires classification. However, a broad promise that "no one outside the company accesses data" is inaccurate if vendor support staff have access rights or systems automatically transmit data to them.

### 8.4. When Recipients Change, Notices and Controls Must Be Reviewed

When integrating a new vendor, enabling a new purpose, or moving data to another region, check:

1. What has changed in the data-flow map?
2. Have legal roles and conditions changed?
3. Do users need additional information or choices?
4. Is an impact assessment or transfer condition required?
5. Are existing users' rights and historical data affected?

Editing a line in a policy **does not automatically legitimize** technical changes.

## 9. Internal vs. External: Decision Question Matrix

| Question | Internal Sharing | External Sharing |
| --- | --- | --- |
| Who receives? | Roles, employees, teams, services | Legal entities, vendors, partners, authorities, individuals |
| Why needed? | Assigned duties, functions, and purposes | Each party's specific purpose/activity |
| Authorized? | Need-to-know, RBAC/ABAC, tenant scope | Legal role, contract, conditions, technical permissions |
| What data moves? | Minimum fields/records, export limits | Data contract, schema, volume, frequency |
| Who controls downstream? | Internal owner, IAM, audit, retention | Recipient, subprocessors, onward-sharing conditions |
| Transparency needed? | Check obligations and expectations for internal activities | Check recipients, purposes, rights, and applicable law |
| Where is it stored? | DB, logs, BI, tickets, caches | SaaS, cloud, APIs, files, processing locations across countries |
| When purpose ends? | Revoke access, delete/restrict retention, close tickets | Stop exchanges, handle data at recipient, confirm where needed |
| When an incident occurs? | Unauthorized access, unauthorized export | Misdirected transfer, purpose misuse, vendor data breach |

**Interim conclusion:** Both categories differ in organizational and governance mechanisms, yet both require **purpose, processing conditions, necessity, limits, transparency, technical controls, and accountability**.

## 10. Mapping Sharing Flows and Recipient Catalogs

### 10.1. Start from Data, Purpose, and Users

A sharing map must answer:

- **Source system:** Does data come from forms, sensors, transactions, support records, or partners?
- **Data subjects:** Buyers, learners, employees, gift recipients, children, or third parties?
- **Data categories:** Direct identifiers, events, private content, sensitive information, or inferences?
- **Source purpose:** Why was the data originally collected and used?
- **Recipient purpose:** What function does the recipient use it for, and is there further use?
- **Role:** Is the recipient an internal unit, processor, independent controller, or another category per activity?
- **Flow:** API, SDK, batch, dashboard, file, remote access, or analytics copy?
- **Conditions:** Lawful basis/processing conditions, notice, contract, transfer, or related choices?
- **Retention/rights:** Who keeps it, for how long, and can it be rectified/erased/restricted and respond to requests?
- **Verification:** How do we know the actual flow matches the map?

### 10.2. Example Learning Platform Data Map

~~~mermaid
flowchart LR
    A[Learner] --> B[Account service]
    A --> C[Learning service]
    B --> D[Internal Support CRM]
    C --> E[Learning Operations Dashboard]
    B --> F[Transactional Email Provider]
    C --> G[Certification Partner]
    B --> H[Marketing service - separate purpose]
    C --> I[(Data warehouse)]
    I --> J[BI dashboard]
    F --> K[Sub-provider when authorized]
    B --> L[Retention and Rights Management]
    C --> L
    D --> L
    E --> L
    F --> L
    G --> L
    H --> L
    I --> L
~~~

The diagram only illustrates **possible flows**; it does not assume every arrow is permitted by default. For example, **Marketing service** must be assessed separately for purpose/conditions, and the certification partner may only need specific fields per concrete requirements.

### 10.3. A Minimum Recipient Catalog

| Field | Meaning |
| --- | --- |
| Recipient ID/name | Verifiable identification of the recipient |
| Role per activity | Internal authorized user, processor, independent/joint controller, etc., as applicable |
| Internal owner | Person accountable for the flow |
| Purpose and basis/conditions | Why it is sent and under which law it was assessed |
| Subject/data categories | Whose data, what kind, which fields |
| Transmission/access mechanism | API, dashboard, event, file, remote access |
| Processing locations/subprocessors | Points with access or copies |
| Retention/deletion | Lifecycle at each party and rights requests |
| Contract/agreement | Documentation matching the role and law |
| Approval status | Unreviewed, conditional, permitted, paused |
| Last verification | Network trace, logs, tests, or other evidence |
| Re-evaluation triggers | Vendor change, new schema, new purpose, incident |

### 10.4. A Procurement Vendor List Is Not a Data Map

A company may sign contracts with many SaaS tools, only some of which receive personal data. Conversely, an SDK loaded via a tag manager may send metadata to a recipient not listed in procurement records. Therefore, **contracts, configurations, and actual flows must be cross-checked**.

### 10.5. Where Can Shared Data Reside?

Do not stop at the endpoint:

- Queues, retries, and dead-letter queues.
- Snapshots, backups, and object storage.
- Dashboards/BI, extract tables, and notebooks.
- Outbound emails, CSV files, download links, and internal chats.
- API logs, APM, monitoring, and alerting systems.
- Subprocessors, support centers, and secondary processing regions.
- Caches, search tools, and indexers.

These locations affect accountability, rights fulfillment, and incident handling.

## 11. Sharing Channels: Same Data, Different Risks

### 11.1. Dashboards and Internal Applications

A dashboard may provide temporary viewing rights without creating a file, yet:

- Users can take screenshots.
- Export features may be unrestricted.
- Menu-based permissions may not protect underlying APIs.
- Small filters can infer personal information.
- Shared accounts destroy audit trails.

Prioritize task-specific views, restrict drill-down and exports, and enforce access control server-side.

### 11.2. CSV/Excel Files and Email

Files containing personal data are easily misdirected, forwarded, downloaded, synced, and kept indefinitely. If the business process does not require a file, consider an **authenticated portal or API with role controls and TTL**. If a file is genuinely required:

1. Verify the recipient and purpose.
2. Extract exact fields/records.
3. Verify permissions, recipient address, and channel.
4. Apply appropriate file/link protection.
5. Set expiration and download permissions.
6. Record the accountable owner and post-purpose disposal.

**A downloaded file can leave copies behind**, so revoking a link later does not guarantee all downloaded copies are deleted.

### 11.3. APIs

APIs may return data on demand or in batches. Require:

- Client authentication and role/scope/purpose-based authorization where appropriate.
- Backend **object-level and tenant-level authorization** checks.
- Returning only fields on an allowlist.
- Volume limits, pagination, and export controls.
- Minimized metadata logging.
- Credential expiration, rotation, and revocation.
- Testing when the recipient changes purpose or has access disabled.

### 11.4. Webhooks and Event Buses

Webhooks can automatically send data whenever an event occurs. Once registered, thousands of events can leave the system without anyone clicking "Send". Require:

- Only approved subscribers/endpoints.
- Appropriate message signing and authentication.
- Minimal payloads and schema versioning.
- Retry and dead-letter policies.
- Ability to stop delivery when the recipient is no longer authorized.
- Avoiding sensitive data in URLs or error logs.

### 11.5. SDKs and Tag Managers

An SDK may automatically collect IPs, URLs, user agents, device IDs, approximate locations, or user events upon initialization. Adding an SDK to a website/app can **create external sharing flows before any direct API call is made by the team**.

Verify:

- Data sent before and after relevant user choices.
- Whether identifiers link across sessions/devices.
- Vendor endpoints and subprocessors.
- Actual purpose: security, analytics, advertising, personalization?
- Changes upon SDK updates or remote config changes.

### 11.6. Cloud Storage and Remote Access

When a vendor or contractor has read access to a bucket/database, that can constitute **data access capability** even if no file export appears in logs. Restrict IAM/policies, duration, region, network, and monitor actual behavior.

### 11.7. Screen Sharing and Support Calls

A remote support session can inadvertently expose other information visible on screen. Display only relevant content, obtain permission per procedure, avoid excessive recording, end the session when finished, and control recordings if any exist.

### 11.8. AI and Vendor Assistance Tools

Feeding ticket contents, customer profiles, or debug logs containing PII into external AI is a data flow that requires assessment. Determine:

- Is the tool approved for that data category?
- Where is data stored and for what purpose is it used?
- Does the provider train models or process data further?
- Can outsiders access prompts/outputs/logs?
- Can synthetic fixtures or de-identified summaries be used instead?

Do not use "AI only helps summarize" as a default basis to share real content.

## 12. Data Contracts: Limiting What Gets Sent

### 12.1. Technical Data Contracts Differ from Legal Contracts

A **data contract** in engineering describes schemas, versions, fields, and transmission rules. A **legal contract or processing/sharing agreement** defines rights and obligations between parties. Both layers **complement, rather than replace, each other**.

For example, a certification partner may only need:

- Learner reference ID within the permitted scope.
- Display name on the certificate where appropriate.
- Course code.
- Pass status/standard and confirmation timestamp.

It does not necessarily need home address, phone number, location, or support history.

### 12.2. Example Field Matrix

| Field | Internal Support | Transactional Email | Certification Partner | Independent Marketing |
| --- | --- | --- | --- | --- |
| Account reference | May be needed | May be needed | May need surrogate ID | Only when processing conditions apply |
| Email | When ticket requires | For transactional messaging | Not needed by default | Only within permitted purpose scope |
| Name on certificate | When supporting certificates | Not by default | May be needed | Not by default |
| Detailed progress | When business case fits | Not needed | Not by default; pass status may suffice | Not by default |
| Home address | Usually not needed | Not needed | Not needed | Not permitted by default |
| Marketing choice | Only when handling rights/choices | Not transactional email content | Not needed | Must enforce current state |
| Session/OTP token | Do not provide | Do not send secrets outside designed auth flow | Never needed | Never needed |

Do not treat this table as a legal determination for every service. It illustrates **assessment by recipient and purpose**, rather than sending every consumer a full user object.

### 12.3. Explicit Allowlists Instead of Automatic Object Copying

If the backend has a **userRecord** object with 30 fields, do not send the entire JSON to a vendor expecting the vendor to drop unneeded fields. Construct a **purpose-specific payload** and validate it at the backend before it leaves the system.

### 12.4. Record-Level and Point-in-Time Limits

An approved schema contract does not mean a vendor can download **all accounts**. It may be necessary to transfer only records of users who completed a transaction or accounts belonging to a specific program, tied to defined events and timeframes.

### 12.5. Schema Versioning and Risk Changes

Adding **birthDate**, **preciseLocation**, or **healthCategory** to an existing event is not just an API change. The recipient may suddenly gain sensitive information. Require **privacy review on field changes**, test payloads and processing conditions, and do not ship merely because the code builds cleanly.

### 12.6. Controlling Inference

Even when sending "few fields", a party may infer an individual from:

- Persistent linkage identifiers.
- Detailed sequences of timestamps and locations.
- Overly small groups in reports.
- Combination with external sources.
- Social graph relationships or rare behaviors.

Therefore, minimization should consider **linkability and inference**, not just column count.

## 13. Contracts, Commitments, and Recipient Obligations

### 13.1. Why Appropriate Agreements Are Needed

With external recipients, the organization must establish who may process data, for what purpose and scope, and their obligations for security, rights assistance, incident handling, retention/deletion, and onward sharing. Depending on roles and law, documentation may be a service agreement, data processing addendum (DPA), data sharing agreement, controller-to-controller terms, joint controller arrangement, transfer instrument, or statutory obligation.

**No single DPA template fits every type of recipient.** First determine actual roles and processing conditions.

### 13.2. Topics to Review in Records/Contracts

| Topic | Verification Question |
| --- | --- |
| Role | Does the recipient process on behalf of the organization or have its own purpose? |
| Purpose | What are the permitted and prohibited activities? |
| Data categories | Is there a list of fields and data subject groups? |
| Instructions | When acting as a processor, how are valid instructions delivered? |
| Security | Access control, encryption, logging, response, and audits |
| Subprocessors | Who may receive data downstream, and what notice/approval conditions apply? |
| Processing locations | Is there cross-border access or transfer? |
| Individual rights | Who receives, coordinates, and rectifies/erases/retrieves within what timeframes? |
| Retention | When service ends, what happens to data and copies? |
| Incidents | Reporting channels, content, investigation cooperation, and evidence |
| Auditing | Ability to verify commitments at an appropriate level |
| Termination | Revoking access, export, deletion/return, handling backups |

This illustrative list does not mean every item uses identical wording in every agreement; check legal requirements and context.

### 13.3. NDAs Do Not Replace Processing Conditions

A non-disclosure agreement (NDA) may restrict public disclosure, but fails to answer:

- Can the recipient **use data to train models**?
- How long can they retain it, and to whom can they transfer it?
- What is the lawful basis/condition for sharing personal data?
- How can data subjects exercise their rights?
- When an incident occurs, who must do what?

### 13.4. Audit Rights Are Insufficient If Never Checked

Audit clauses matter when backed by proportionate verification mechanisms: self-assessments, certification reports, technical evidence, configuration checks, or reviewing how rights/incidents are handled. Do not assume a clause saying "vendor is secure" proves permissions at the recipient are properly restricted.

### 13.5. Onward Sharing

A vendor may pass data to cloud hosting, support centers, payment processors, analytics tools, or subprocessors. Understand significant dependency chains per law/contract; an organization does not always receive a list of every contractor used by a vendor, but must have **information and controls meeting applicable obligations**.

### 13.6. Contract Termination

When ending a relationship:

1. Disable APIs, webhooks, SDKs, or account access.
2. Revoke secrets, tokens, keys, and permissions.
3. Determine data to be returned, deleted, or retained under obligations.
4. Coordinate handling of copies and subprocessors.
5. Verify outcomes where possible and per contract.
6. Check whether data could reappear via queues or restores.
7. Update notices, recipient catalogs, and runbooks as needed.

An expired contract does not automatically sever technical connections or delete existing copies.

## 14. Cross-Border Transfers and Remote Access

### 14.1. "No Files Downloaded Abroad" Does Not Guarantee No Transfer

A support engineer abroad with remote database access, a cloud vendor processing across multiple regions, an SDK sending events to an overseas endpoint, or an added subprocessor can all raise **cross-border data transfer/access** issues under applicable law.

Whether an activity falls under a specific legal transfer concept must be evaluated against the definitions and conditions of the applicable legal regime.

### 14.2. Screening Questions

- Which laws govern the data subjects' data?
- Who is the transferring entity, who receives, and what are their roles?
- In which regions is data stored, and who accesses it from where?
- Are there subprocessors or remote support teams?
- Do direct SDK/third-party flows differ from server-sent flows?
- Which instruments, contracts, safeguards, or assessment records are required?
- Are there notice, impact assessment, registration, or other statutory procedures?
- If the recipient changes processing locations, is there a re-assessment gate before the change?

### 14.3. Examples of Legal Mechanisms

Different legal systems may require adequacy determinations, transfer clauses, destination country/region assessments, impact assessments, competent authority decisions, or specific statutory exceptions. **Do not apply one jurisdiction's mechanism everywhere** and do not claim data is permitted to transfer simply because a provider has secure servers.

### 14.4. Post-Transfer Responsibilities

Even when a transfer satisfies initial conditions, the organization must still manage:

- Changes in recipients or subprocessors.
- Further use for new purposes.
- Vendor incidents.
- Individual rights and retention periods.
- Destruction/revocation upon contract termination.
- Quality of notices, data catalogs, and audit evidence.

### 14.5. Cross-Border Intra-Group Sharing Still Requires Review

A company with domestic and overseas offices using a shared support system can still generate flows requiring assessment of legal entities, authorized personnel, and access locations. "Only group employees view it" does not automatically resolve transfer obligations.

## 15. Privacy by Design in Sharing Decisions

### 15.1. Designing Around "Do Not Share Unless Necessary"

When proposing a sharing flow, ask:

1. Can the goal be achieved **without transmitting personal data**?
2. Can **verification results or statuses** be used instead of detailed profiles?
3. Can processing happen **locally at the source system**, returning aggregate results?
4. Can precision, frequency, or field count be reduced?
5. Can long-term copies at the recipient be avoided?
6. Can access be scoped to the exact user or object?
7. Can real data be replaced with **fixtures/synthetic data** when the goal is only testing?
8. If sent, is there a way to verify and block reuse outside the purpose?

### 15.2. Example: Certificate Issuance

A partner needs to confirm a learner completed a course. Different designs carry different exposure levels:

- Sending full learning history and grades: more data than typically needed.
- Sending full name, course code, and pass result: less data, still requires appropriate conditions.
- Providing an API to confirm whether a certificate code is valid: can reduce data, but must control code enumeration and learner inference.
- Allowing users to proactively share a certificate within informed and legally permitted scope: can enhance user control, though does not automatically satisfy all obligations.

No single option is always optimal in every context; assess functionality, risk, and conditions.

### 15.3. Bounded by Purpose and Duration

A partner needing to check eligibility for three days may not need to retain data forever. However, **actual retention periods** must be based on purpose and applicable obligations—never treat an illustrative number as a statutory limit.

### 15.4. Privacy by Default

Unless functionality and conditions genuinely require otherwise, avoid defaulting to:

- Public leaderboards with real names.
- Public profiles upon account creation.
- Continuous location sharing with partners.
- Enabling full export simply because a role is "support".
- Enabling optional SDKs before conditions are met.

### 15.5. Designing Access Rights Around Minimum Data

Systems should provide internal users with **task-specific interfaces** rather than full profile tables that place the filtering burden on staff. Protections in both UI and backend matter.

## 16. Technical Controls: More Than Protecting Transport

### 16.1. Why TLS Is Not Enough

TLS can protect data in transit, but does not prevent:

- Sending via a secure channel to an **unauthorized recipient**.
- Sending **too many fields** in the payload.
- The recipient using data for another purpose.
- Copies persisting past retention limits.
- Cross-tenant access caused by authorization bugs.
- Exporting to CSV and sending via chat.

### 16.2. Control Layers to Consider

| Layer | Control | Verification Question |
| --- | --- | --- |
| Identity | SSO/MFA, dedicated service accounts | Who is actually accessing? |
| Authorization | RBAC/ABAC, tenant/resource/purpose scope | Can records outside the task be read? |
| Data | Field allowlist, substantive masking where needed | Does the payload have excess fields? |
| Volume | Rate limits, export thresholds, pagination | Can bulk downloads happen beyond need? |
| Channel | TLS, endpoint allowlists, certificate checks | Is data sent to unlisted hosts/vendors? |
| Secrets | Vault, rotation, short-lived tokens | Are tokens misused or retained post-contract? |
| Sync | Event schemas, consumer allowlists, stop/retry logic | Does data keep flowing after restriction? |
| Monitoring | Audits, unusual export/access alerts | Are scope violations detected early enough? |
| Retention | TTL, deletion, copies, vendor confirmation | Where does data persist after the purpose ends? |
| Release | Change review, SDK/API testing | Does an update silently create a new recipient? |

### 16.3. Server-Side Authorization, Not Just Hiding UI

If a dashboard menu is hidden but the API still returns data for all tenants to any logged-in account, out-of-scope sharing still occurs. Authorization checks must occur where data can be accessed, not merely in the presentation layer.

### 16.4. Preventing Misrouting with Network Egress Policies

For sensitive data or vendor APIs, use endpoint allowlists, isolated projects, controlled proxies, or suitable solutions to block unassessed destinations. **Restricted egress does not replace purpose/lawful basis**, but helps prevent misconfigurations.

### 16.5. Bulk Export Controls

May require:

- Separate export permission distinct from view permission.
- Scoping by tenant/class/project.
- Additional approval for sensitive fields or large volumes.
- Short-lived download links and secure channels.
- Auditing actor/subjects/scope without storing entire file contents.
- Export file retention limits and revocation mechanisms.

### 16.6. Audits Must Support Accountability Without Retaining Excess Payloads

Log what is needed for verification: activity ID, recipient, data contract ID, timestamp, action type, record scope, count, and status. Do not default to retaining personal content in logs longer than business data.

## 17. The Line Between Valid Sharing and Over-Sharing

### 17.1. A Real Task Can Still Use Too Much Data

Support genuinely needs to help customers. Yet when an agent sends the entire purchase history of one million customers to a contractor to inspect a minor bug, the support need **does not justify the sharing scale as necessary**.

### 17.2. A Contracted Partner Can Still Receive the Wrong Data

The contract specifies that the carrier receives delivery information. If the API automatically adds learning history, date of birth, and marketing flags, this is a **payload, purpose, and scope** issue—not solved by pointing to the existing contract.

### 17.3. "Hashed Data" Can Still Be Personal Data

Hashed emails, device IDs, or pseudonymous IDs can enable linkage to an individual, especially when the recipient holds reference sources. Do not automatically classify data as non-personal because of a single transformation.

### 17.4. Aggregate Statistics Must Account for Small Groups

A report on "health program participation rates by department" can expose information when a department has only one person. Reducing drill-down capability, enforcing group thresholds, and restricting filters may be required.

### 17.5. Repeated Sharing Differs from One-Time Sharing

A one-off CSV and an API syncing all data every minute carry different risks. Consider **frequency, accumulation, monitoring capability, and termination**, not just schema.

### 17.6. A Long-Standing Permission Is Not Automatically Still Needed

When employees switch teams, vendors finish projects, or programs end, API, bucket, or dashboard permissions must be reviewed. **Never let legacy permissions become purposeless sharing channels.**

## 18. Data Subject Rights in a Sharing Ecosystem

### 18.1. Sharing Creates Additional Traceability and Action Duties

When someone requests access, rectification, erasure, restriction, objection, or withdrawal of a choice regarding a processing activity under applicable law, the organization must know **where the data has gone**. Searching only the primary database without mapping vendors, caches, queues, and derived data can yield results that fail to reflect reality.

### 18.2. Subject Rights Vary Across Laws

For instance, some legal frameworks provide rights to information/access, rectification, erasure, restriction, objection, data portability, withdrawal of consent, or rights concerning automated decisions under specific conditions. **Do not assume identical rights, deadlines, and exceptions apply everywhere** across all countries, data categories, and purposes.

### 18.3. Multi-Party Coordination Workflow

1. **Intake:** Support identifies the request and logs a case ID.
2. **Proportionate verification:** Verify the requester/authority before disclosing or altering data.
3. **Scope assessment:** Privacy/Legal and owners determine rights, data, conditions, and statutory exceptions.
4. **Lineage lookup:** Operations/Data identify relevant systems, recipients, copies, and purposes.
5. **Execution:** Dispatch instructions to in-scope systems/vendors and update status.
6. **Verification:** Do not equate "command sent" with "recipient executed".
7. **Response:** State only what has been verified, what remains incomplete, and any approved exceptions.
8. **Monitoring:** Prevent batches/queues from regenerating data or continuing out-of-condition sharing.

### 18.4. Not All Recipients Share Identical Obligations

A processor may need to assist the controller in fulfilling rights per contract and law. An independent controller may have its own obligations and different coordination mechanisms. Sending data to a party does not allow **unilaterally promising immediate deletion of all independent copies** without verification and authority.

### 18.5. Withdrawing Consent Does Not Automatically Erase All Valid History

If a sharing purpose relies on consent and the user withdraws it under applicable conditions, in-scope activities must stop as required; retention obligations for data under other purposes/bases may still exist. Distinguish **halting future processing**, **handling previously transferred data**, and **retention exceptions**.

### 18.6. Publicly Disclosed Data Is Hard to Retract

Once a leaderboard has been copied by others or indexed by search engines, disabling public access at the source does not prove all external copies are gone. Be transparent about what can be retracted and assess appropriate remediation/obligations.

### 18.7. Rectifying Inaccurate Data at Recipients

If an address or certificate was inaccurate and transferred to a partner, establish the update workflow, impact on historical records, and which recipient has the obligation/capability to rectify. Do not simply fix the account UI and assume all previously issued records are accurate.

## 19. Retention and Terminating Sharing

### 19.1. Every Recipient Has Its Own Lifecycle

A flow sending data to a vendor can create:

- Operational business records.
- Copies in caches and queues.
- Traces, logs, and monitoring reports.
- Backups and snapshots.
- Exports downloaded by authorized users.
- Derived, inferred, or statistical data.

Define **purpose, retention limit, deletion policy, access rights, and traceability** per copy type.

### 19.2. Retention Is More Than a Contract Number

When a contract states "delete upon end of service", clarify:

1. How is end of service defined?
2. Which sources are in scope?
3. Who initiates the deletion order?
4. Are there separate processing windows or backup schedules?
5. Do subprocessors receive corresponding requests?
6. Are there retention exceptions to meet specific legal obligations?
7. What level of deletion evidence is sufficient for accountability?

No single retention/deletion period is valid across all data types and systems. **Limits must be grounded in actual purpose, obligations, and conditions**.

### 19.3. Stopping an API Does Not Delete Recipient Copies

Revoking an API token stops subsequent requests but does not automatically handle already-downloaded data. Separate **blocking new access** from **handling stored data**.

### 19.4. Deleting at Source Does Not Stop Queue Retries

A system may delete a database record while a retry job later sends stale data. Require restriction flags/signals and anti-recreation workflows synchronized across applicable systems.

### 19.5. Backups Require Separate Governance

Do not promise all backups vanish immediately or assume all backups may be kept indefinitely. Examine the law, backup purpose, duration, access permissions, restore procedures, and mechanisms preventing deleted data from reactivating.

### 19.6. Minimal Sharing Reduces Downstream Burden

If a recipient only receives an "eligible" flag instead of full learning history, protection, rectification, deletion, and investigation remain far less invasive. **Minimizing sharing by design is usually more effective than creating widespread copies and trying to delete them later.**

## 20. Managing Changes to Recipients and Processing Activities

### 20.1. What Triggers a Re-Review?

- Adding a vendor or subprocessor.
- Vendor changing processing regions or enabling remote support access.
- API/event adding new fields, especially sensitive data.
- Changing purpose or lawful basis/processing conditions.
- Enabling a new SDK or tag manager.
- Increasing sync frequency or record volume.
- Adding export permissions for users/contractors.
- Shifting from aggregate reports to identified profiles.
- Enabling public features or unauthenticated link sharing.
- Changing retention, backup, AI processing, or data-use terms.
- Incidents, complaints, or discrepancies found during audits.

### 20.2. Review by Data, Not Just by Code

An API change that "adds a field" can result in new sharing even if it causes no direct UX change. A remote config update can initialize an advertising SDK before a user makes a choice. Inspect **actual flows** via network/payload tests and data catalog entries, not just commit lists.

### 20.3. Release Gate

Before enabling:

1. Identify the recipient and actual role.
2. Document the purpose and required fields/records.
3. Review lawful basis/processing conditions and transparency.
4. Complete contracts and vendor/transfer requirements where needed.
5. Assess risks and conduct PIA/DPIA as applicable.
6. Test permissions, payloads, default states, data retention, and kill switches.
7. Obtain proper authorized approval and retain evidence.
8. Set review triggers when the recipient or activity changes.

### 20.4. Rollback Does Not Retract Already-Sent Data

When improper sharing is discovered and an integration is disabled, data may already have reached the recipient, logs, analytics, or backups. Remediation plans must address **already-emitted data flows**, not just current code state.

## 21. Privacy Risk Assessment for Sharing

### 21.1. Write Individual-Centered Scenarios

A risk entry should not merely say "data leak leads to fines." Describe it concretely:

> "When the certificate board is published with real names, people outside the program can view learning progress, causing individuals to lose control over disclosure of their learning activities and potentially face pressure or reputational harm depending on context."

### 21.2. Likelihood and Impact Are Two Separate Dimensions

- **Likelihood:** How likely is the scenario within the assessed scope and timeframe, based on configuration, permissions, frequency, exposure, and evidence?
- **Impact:** How severe and irreversible could the consequences for individuals be, and are vulnerable groups affected?
- **Uncertainty:** Do we clearly know the APIs, recipients, subprocessors, and copies?

An event that is **public by default** can have very high likelihood because it occurs by design, even without a vulnerability. A health data file sent to the wrong person may happen less often, yet carry severe impact.

### 21.3. Illustrative Risk Matrix

| Scenario | Likelihood Factors | Impact Factors | Mitigation Direction |
| --- | --- | --- | --- |
| Staff views profiles outside duties | Broad permissions, no audit, easy lookup | Privacy, reputation, abuse risk | Task-scoped permissions, appropriate monitoring |
| CSV sent to wrong email | Manual export, no recipient verification | Scale, data type, spreadability | Replace with portal, reduce fields, expiring links |
| SDK sends IDs for ads | Initializes before conditions, runs across sessions | Behavioral linkage, unexpected inference | Condition checks, gate SDK, minimize payload |
| API returns cross-tenant data | Weak object-level authorization | Exposure of other customers' profiles | Server-side authorization, cross-tenant testing |
| Vendor uses data for model training | Vague contract, lack of purpose checks | Unexpected disclosure and secondary use | Purpose limits, substitute data, vendor controls |
| Small-group report | Unrestricted filters, rare data points | Inference of health/personal circumstances | Group thresholds, restrict drill-down |
| Public data-package link | Long-lived link, unverified downloads | Multi-source data, hard to retract | Authentication, TTL, job-scoped permissions |

### 21.4. When Is PIA/DPIA Screening Needed?

Activities warranting deeper legal and contextual review:

- Detailed behavioral/location tracking, combining multiple sources.
- Sharing sensitive information or data about vulnerable groups.
- Large scale, secondary purposes, or multiple recipients.
- Profiling and automated decisions with significant effects.
- Public sharing or undefined recipients.
- Novel technologies or difficulty monitoring downstream data use.
- Complex data transfers or subprocessor chains.

This is **not an exhaustive list of statutory criteria**. Under the GDPR, Article 35 establishes a DPIA framework for processing likely to result in high risk to individuals' rights and freedoms; other laws set different criteria. Do not treat an internal scoring threshold such as "L×I ≥ 12" as a legal definition.

### 21.5. Do Not Substitute Security Measures for Privacy Principles

Encryption or TLS can reduce unauthorized access risk, yet does not automatically resolve:

- Sending to a recipient without a valid purpose.
- Excessive or overly long data use.
- Lack of transparency or processing conditions.
- Exposing information by code design outside user expectations.
- Difficulty exercising rights at the recipient.

**Privacy by Design** requires choices about both **whether to share** and **how to share**.

## 22. Approval Process for New Sharing

### Phase A — Proposal

The proposer must document:

- Specific business need and purpose.
- Recipient, expected role, and accountable owner.
- Subject groups, data categories, records, and granularity.
- Alternatives with no sharing or less sharing.
- Channel, frequency, storage locations, and duration.
- Sub-activities or onward sharing.

A proposal stating only "partner wants all data for analytics" is insufficient for assessment.

### Phase B — Condition Review

Authorized reviewers examine:

- Original purpose and recipient purpose.
- Lawful basis/processing conditions under applicable law.
- Notice and choice obligations.
- Controller/processor roles and appropriate contracts.
- Data transfers, subprocessors, and access locations.
- Privacy risks and PIA/DPIA where required.
- Retention, rights, deletion capability, and incident response.

### Phase C — Technical Control Design

Engineering/Ops prepare:

- API/data contract with field allowlist.
- Authorization by account, tenant, object, and purpose where appropriate.
- Volume and rate limiting mechanisms.
- Dedicated credentials and revocation controls.
- Network/endpoint/vendor controls.
- Minimal auditing and alerting.
- Choice-state gating if the flow depends on that condition.
- Retention, deletion, and sync-termination plans.

### Phase D — Testing and Approval

Do not test only that "the vendor received the data"; verify:

- Unauthorized users/parties do not receive it.
- Unapproved fields do not appear.
- Users who refused/withdrew for the relevant purpose are not sent outside permitted conditions.
- APIs cannot read other tenants' data.
- Retries do not re-send restricted data.
- Kill switches and expirations work properly.
- Vendor data handling within contract scope is verified at an appropriate level.

### Phase E — Operation and Re-Evaluation

Upon release:

- Record owner, data contract version, and effective start time.
- Monitor access, exports, and recipient changes.
- Provide channels for user feedback.
- Review vendors and granted permissions on an appropriate schedule.
- Block or route for re-review when purpose, fields, region, or subprocessors change.

### Phase F — Termination

- Stop APIs/events/SDKs and revoke permissions.
- Dispose of copies per purpose/obligations.
- Reconcile open rights requests and vendors.
- Document outcomes, limitations, and justified exceptions.
- Update data maps, notices, and support documentation.

### 22.1. Approval Flowchart

~~~mermaid
flowchart TD
    A[Sharing Proposal] --> B[Identify subjects, data, purpose, and recipient]
    B --> C{Can goal be met without sharing personal data?}
    C -- Yes --> D[Do not share or use aggregate results]
    C -- No --> E[Assess necessity, roles, and processing conditions]
    E --> F{Deep assessment or data transfer obligations apply?}
    F -- Yes --> G[PIA/DPIA, legal review, and appropriate safeguards]
    F -- No --> H[Design data contract and controls]
    G --> H
    H --> I[Test API, permissions, payload, vendor, and individual rights]
    I --> J{All mandatory conditions met?}
    J -- Not yet --> K[Reduce scope, fix, or pause]
    K --> H
    J -- Yes --> L[Authorize with proper authority and activate]
    L --> M[Monitor and handle rights]
    M --> N[Re-review upon change in purpose, fields, recipient, or location]
    N --> E
    M --> O[Terminate, revoke access, delete/retain per conditions]
~~~

**A governance diagram does not replace statutory obligations**, nor does it mean every sharing event must execute strictly sequentially during emergency responses with specialized procedures; however, mandatory decisions must still be made by authorized personnel.

## 23. RACI Assignment for Data Sharing

### 23.1. Typical Participating Roles

- **Business/Product owner:** Defines business need, purpose, and scope.
- **Data owner:** Knows the source and access requirements; makes decisions within authority.
- **Engineering/Data team:** Designs schemas, permissions, APIs, and tests.
- **Operations/SRE:** Operates credentials, egress, retention, vendors, and flow termination.
- **Security:** Assesses controls, monitoring, investigation, and incident response.
- **Privacy/Legal:** Reviews lawful bases/processing conditions, information obligations, contracts, rights, and impact assessments.
- **Procurement/Vendor owner:** Manages vendors and contracts.
- **Support:** Handles feedback, rights requests, and verified communications.

Every enterprise need not have separate departments; what matters is **clear accountability**, even when one person wears multiple hats.

### 23.2. Illustrative RACI

R = Responsible (executes), A = Accountable (decision/accountability in internal workflow), C = Consulted, I = Informed. **RACI does not replace legal role definitions or statutory authority.**

| Activity | Product/Owner | Data/Engineering | Ops/Security | Privacy/Legal | Vendor owner |
| --- | --- | --- | --- | --- | --- |
| Define sharing purpose | **A/R** | C | I | C | I |
| Assess necessity and minimum fields | A | **R** | C | C | C |
| Determine legal conditions, rights, and notices | C | C | C | **A/R** per governance | C |
| Assess external roles/contracts | C | I | C | **A/R** on legal terms | **R** coordination |
| Implement API and data contract | A on business scope | **R** | **A** on ops controls per governance | C | I |
| Test cross-tenant, export, egress | I | R | **A/R** on security per governance | C | C |
| Activate flow per approved decision | **A** within authority | R | R | C/approve mandatory conditions | C |
| Handle rights requests at recipient | C | R | R | **A** on rights scope | R coordinate vendor |
| Investigate unauthorized access/sharing | I | R | **A/R** incident coordination | C/assess obligations | R contact partner |
| Terminate, delete, and verify | A on purpose | R | **R** | C | **R** coordinate recipient |

Organizations may assign A differently. Where a DPO or specialized independent function exists, do not assign all business risk or commercial decisions to them by default.

### 23.3. Three Boundaries to Maintain

1. Someone with **technical export permissions** does not automatically hold authority to decide purposes.
2. Someone performing **legal assessment** does not execute deletions across every system.
3. Someone sending **Support responses** cannot conclude a vendor deleted all copies without evidence.

### 23.4. When Small Organizations Cannot Separate People

Use proportionate controls: independent approval for sensitive fields/broad exports, tamper-evident logs, time-bound access, and post-task reviews. Still ensure executors know when to **stop and request properly authorized review**.

## 24. Handling Misdirected or Out-of-Scope Sharing

### 24.1. Incidents Often Start from Small Mistakes

Examples:

- Email autocomplete picks the wrong recipient address.
- An export package link is open to unauthenticated users.
- An API skips tenant verification.
- A vendor receives extra fields after an SDK update.
- An employee downloads a list to a laptop and syncs to personal cloud storage.
- A support file is sent to a group chat containing people outside the project.
- A portal exposes personal information publicly by default.

### 24.2. Initial Steps for the Discoverer

1. **Record minimal facts:** Flow/file ID, timestamp, recipient, symptoms, and signs of impact.
2. **Report via the designated incident channel** whenever data may have been accessed out of scope.
3. **Avoid further spread:** Do not screenshot or copy full profiles into multiple chat channels.
4. **Contain per runbook:** Restrict links/permissions/egress if authorized.
5. **Preserve appropriate evidence:** Do not wipe logs and claim the issue is resolved.
6. **Avoid premature conclusions:** If it is unknown what was downloaded or who viewed it, mark it as unverified.

### 24.3. Information Responders Must Determine

| Question | Example Verification Source |
| --- | --- |
| What data, belonging to whom? | Schema, scope logs, dataset owner |
| Which parties could view/download? | IAM, ACLs, link settings, audits |
| When did it start, and how long did it last? | Deploy/config history, access logs |
| Are there external copies? | Download logs, emails, vendor records |
| Is any source still sharing? | SDKs, batch jobs, queues, cron, APIs |
| What consequences could individuals face? | Data category, purpose, affected group |
| Are there notification obligations or legal actions? | Privacy/Legal evaluation under actual law |

### 24.4. Revoking a Link Does Not Guarantee Retracting Downloaded Files

Once a recipient has downloaded a file, evaluate whether deletion/confirmation can be requested or other obligations apply; a recipient's promise does not prove all copies were deleted. Consequences must be assessed with clear verification limits documented.

### 24.5. Notification Obligations Have No Universal Timeline

Incident notification deadlines, thresholds, recipients, and contents depend on applicable law and event specifics. Do not mechanically apply a timeframe from GDPR or another jurisdiction to every organization in Vietnam. Authorized teams must examine law, contracts, risk level, and data scope.

### 24.6. Closing an Incident Requires Addressing Root Cause

If the bug was a missing tenant check on an endpoint, rotating links or deleting records does not fix the root cause. Patch it, run cross-tenant tests, review exposed permissions and data, assess obligations, update runbooks, and protect affected individuals' rights.

## 25. YAML Template: Registering a Sharing Flow

This is a **hypothetical template for training purposes**, not an approved legal record. Values marked **pending** indicate that the corresponding condition **has not been verified**; do not use this record to enable a live data sharing flow.

~~~yaml
sharing_id: "PRIV-SHARE-EXAMPLE-001"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Data Sharing and Disclosure"
topic: "Internal Sharing and External Sharing"
source:
  system: "learning-service"
  data_owner: "learning-data-owner"
  data_subject_group: "Learners enrolled in courses"
  original_purpose: "Manage learning progress"
recipient:
  reference: "certificate-provider-demo"
  category: "external_organization"
  legal_role: "pending_activity_specific_assessment"
  subprocessor_review: "pending"
  processing_locations: "pending"
sharing_purpose:
  name: "Verify certificate eligibility"
  rationale: "Recipient only needs to verify course completion"
  prohibited_reuses:
    - "Independent marketing"
    - "Out-of-scope behavioral profiling"
    - "AI training on learner data"
data_scope:
  allowed_fields:
    - "certificateReference"
    - "courseReference"
    - "completionStatus"
  excluded_fields:
    - "homeAddress"
    - "phone"
    - "fullLearningHistory"
    - "supportChatContent"
    - "passwordHash"
    - "sessionToken"
  allowed_subjects: "Only records belonging to in-scope programs"
  transfer_frequency: "On verified event"
legal_and_privacy:
  purpose_compatibility_review: "pending"
  lawful_condition_review: "pending"
  privacy_notice_review: "pending"
  rights_and_objections_review: "pending"
  cross_border_review: "pending_if_applicable"
  pia_dpia_screening: "pending"
agreement:
  type: "pending_role_assessment"
  reference: null
technical_controls:
  transport: "Protected channel and approved endpoint"
  field_allowlist_enforced_server_side: true
  authenticated_recipient: true
  tenant_and_object_scope: "must_be_tested"
  live_payload_verified: false
  rate_and_export_limits: "must_be_defined"
  logging: "Metadata only, no raw personal-data payload"
  stop_and_revoke_mechanism: "must_be_tested"
lifecycle:
  retention_basis: "pending_purpose_and_law_review"
  deletion_or_return_on_end: "pending_agreement"
  downstream_copy_inventory: "pending"
  backup_handling: "pending_review"
  rights_request_contact: "pending"
incident:
  escalation_channel: "approved_incident_channel"
  recipient_notification_process: "pending_agreement"
governance:
  business_owner: "certificate-program-owner"
  technical_owner: "learning-integration-owner"
  privacy_reviewer: "designated-privacy-role"
  vendor_owner: "designated-vendor-role"
  authorized_decision: "not_approved"
  approval_reference: null
  change_triggers:
    - "Add field or consumer"
    - "Change purpose or recipient role"
    - "Change region or subprocessor"
    - "Change retention or deletion mechanism"
    - "Incident, complaint, or payload discrepancy detected"
status: "draft_do_not_activate"
~~~

### 25.1. Approval Status Must Have a Trusted Source

You cannot simply edit **authorized_decision** to **approved** manually and treat conditions as met. Operational systems must validate **who approved, the basis, version, scope, and effective period**, while preventing API configurators from spoofing authority.

### 25.2. The YAML Template Governs Both Internal and External Sharing

For **internal sharing**, the recipient field may describe an authorized team/role/service; external contracts may not apply, yet permissions, purpose, and retention are still required. For **external sharing**, review roles, contracts/conditions, recipients, subprocessors, and related obligations.

### 25.3. Do Not Store Raw Personal Data in the Register

A sharing record only needs **schema, data categories, contract references, purpose, owner, and evidence**—not attached learner lists, real emails, ID document photos, or export packages. Audit and governance records also require proper access controls and retention limits.

### 25.4. Rationale for Limiting to completionStatus

In the example, the certificate issuer only needs confirmation of completion eligibility. If a new integration requests **per-lesson scores and access timestamps**, explain why additional data is necessary, check notices, processing conditions, and contract updates before sending.

## 26. TypeScript Example: Constructing Sharing Payloads via Allowlist

The snippet below illustrates **not passing the entire user object to a recipient**, instead building a dedicated payload with required fields. This is not a production SDK, complete authorization system, or legal condition evaluator.

~~~ts
type LearningRecord = {
  subjectId: string;
  tenantId: string;
  certificateReference: string;
  courseReference: string;
  completionStatus: "completed" | "not_completed";
  email: string;
  phone?: string;
  homeAddress?: string;
  supportChatContent?: string;
  detailedLearningHistory?: unknown;
};

type RecipientScope = {
  recipientId: string;
  allowedTenantIds: ReadonlySet<string>;
  allowedCourseReferences: ReadonlySet<string>;
  active: boolean;
  technicalContractVersion: "certificate-v1";
  // This flag must be verified by a trusted authoritative service,
  // never accepted from the request body or user-submitted objects.
  approvedForCertificatePurpose: boolean;
};

type CertificatePayload = {
  certificateReference: string;
  courseReference: string;
  completionStatus: "completed" | "not_completed";
};

type SharingDecision =
  | { allowed: true; payload: CertificatePayload }
  | { allowed: false; reason: string };

function prepareCertificateDisclosure(
  record: LearningRecord,
  recipient: RecipientScope
): SharingDecision {
  if (!recipient.active || !recipient.approvedForCertificatePurpose) {
    return { allowed: false, reason: "Recipient does not meet conditions" };
  }

  if (!recipient.allowedTenantIds.has(record.tenantId)) {
    return { allowed: false, reason: "Out of tenant scope" };
  }

  if (!recipient.allowedCourseReferences.has(record.courseReference)) {
    return { allowed: false, reason: "Out of course scope" };
  }

  if (recipient.technicalContractVersion !== "certificate-v1") {
    return { allowed: false, reason: "Invalid data contract version" };
  }

  // Explicitly build payload from allowlist, DO NOT spread the whole record.
  const payload: CertificatePayload = {
    certificateReference: record.certificateReference,
    courseReference: record.courseReference,
    completionStatus: record.completionStatus
  };

  return { allowed: true, payload };
}

const exampleRecord: LearningRecord = {
  subjectId: "fake-student-001",
  tenantId: "fake-tenant-A",
  certificateReference: "CERT-EXAMPLE-1",
  courseReference: "COURSE-EXAMPLE-7",
  completionStatus: "completed",
  email: "learner@example.invalid",
  phone: "NOT-FOR-EXTERNAL-DISCLOSURE",
  homeAddress: "NOT-FOR-EXTERNAL-DISCLOSURE",
  detailedLearningHistory: [{ testOnly: true }]
};

const exampleRecipient: RecipientScope = {
  recipientId: "fake-cert-provider",
  allowedTenantIds: new Set(["fake-tenant-A"]),
  allowedCourseReferences: new Set(["COURSE-EXAMPLE-7"]),
  active: true,
  technicalContractVersion: "certificate-v1",
  approvedForCertificatePurpose: true
};

const exampleResult = prepareCertificateDisclosure(
  exampleRecord,
  exampleRecipient
);

// Valid demo output contains only:
// certificateReference, courseReference, and completionStatus.
// email/phone/address/learningHistory fields are not sent.
void exampleResult;
~~~

### 26.1. Code Assumptions Must Be Stated Explicitly

For real-world use, add:

- Caller authentication and fetching `RecipientScope` from a trusted service.
- Legal determinations and approved purposes, not just booleans.
- Subject/requester verification and choice status checks where relevant.
- Synchronizing permissions and states from the source to prevent stale data.
- Abuse prevention, bulk export limits, rate limiting, and replay protection.
- Transport security, secrets management, auditing, and environment isolation.
- Recipient retention/deletion policies and incident procedures.
- Integration tests proving actual requests contain no out-of-contract fields.

### 26.2. Why Not Use the Spread Operator?

A dangerous pattern is creating a new object by spreading **the entire record** and omitting a few remembered fields. When the source schema adds sensitive fields, the payload silently expands. **Purpose-based allowlists** mitigate this risk.

### 26.3. Avoid Sending Even Synthetic Data to Live Vendors

The snippet uses the **example.invalid** domain and synthetic data; use sandbox/mock endpoints when testing. Never send real customer lists just to verify that fields were stripped.

### 26.4. Limits of Field Removal Alone

A certificate code may allow outsiders to infer identity if linked with public profiles. Examine **query patterns, code guessability, publication locations, and linkability** beyond direct data fields.

## 27. TypeScript Example: Purpose and Status Sharing Gate

Secondary-purpose sharing may require verifying processing conditions or choices before sending. The snippet only illustrates **a technical blocking mechanism**; it does not infer legal decisions. It defaults "undetermined" states to **not sharing** for a flow that genuinely depends on the checked condition.

~~~ts
type SharingPurpose = "marketing" | "transactional";
type ChoiceStatus = "unknown" | "granted" | "denied" | "revoked";

type PurposeAuthorization = {
  purpose: SharingPurpose;
  recipientId: string;
  active: boolean;
  conditionVerifiedByTrustedService: boolean;
  noticeVersion: string;
  policyVersion: string;
};

type SubjectChoice = {
  purpose: "marketing";
  status: ChoiceStatus;
  verifiedAtEpochMs: number;
  choiceVersion: string;
};

type GateResult = { canShare: boolean; explanation: string };

function mayDiscloseForMarketing(
  authorization: PurposeAuthorization,
  choice: SubjectChoice | null,
  requiredChoiceVersion: string,
  nowEpochMs: number
): GateResult {
  if (authorization.purpose !== "marketing") {
    return { canShare: false, explanation: "Wrong purpose" };
  }
  if (!authorization.active ||
      !authorization.conditionVerifiedByTrustedService) {
    return { canShare: false, explanation: "Processing conditions unmet" };
  }
  if (!authorization.noticeVersion || !authorization.policyVersion) {
    return { canShare: false, explanation: "Missing condition version" };
  }
  if (!choice ||
      choice.purpose !== "marketing" ||
      choice.choiceVersion !== requiredChoiceVersion ||
      choice.status !== "granted") {
    return { canShare: false, explanation: "No adequately scoped choice" };
  }
  if (choice.verifiedAtEpochMs > nowEpochMs) {
    return { canShare: false, explanation: "Anomalous timestamp" };
  }
  return { canShare: true, explanation: "Passed illustrative choice gate" };
}

// This function DOES NOT determine whether a specific marketing activity
// legally requires consent. It only illustrates a flow where the organization
// has determined this state must be checked.
// Servers, batches, queues, and vendors must enforce corresponding gating.
// Never rely on untrusted client-supplied states.
~~~

### 27.1. Do Not Use the Same Gate for Every Activity

Transactional emails genuinely needed for the core service fall under different activities and conditions than promotional emails. Never use a marketing gate result to block essential transactions, nor use "transactional" as a label to disguise a marketing campaign.

### 27.2. Race Conditions and Queues

If a marketing job is queued while status is valid, but the user withdraws before delivery, determine **when to re-check status, how to cancel/suppress jobs, and how to coordinate with providers** per applicable obligations. Do not check only at button click and let subsequent batches run unchecked.

### 27.3. Data Shared Prior to Withdrawal

A choice change may require halting future sharing and handling previously transferred data within applicable rights/conditions. Do not claim "all data has been deleted at every recipient" simply because the function returns **canShare: false**.

### 27.4. Verify Exact Purpose and Version

A choice for **purpose A** does not automatically carry over to **purpose B**. When purposes or notices change significantly, evaluate the scope of current choices/conditions and update UI, state records, and processing gates accordingly.

## 28. Testing Internal and External Sharing

### 28.1. Authorization Tests

| Scenario | Expected Outcome |
| --- | --- |
| Support agent views profile on an assigned ticket | Only necessary fields within permitted scope |
| Employee attempts to access a profile outside duties | Denied or appropriately controlled at backend |
| Tenant A account requests Tenant B data | No cross-tenant data returned |
| Expired-contract vendor calls legacy API | Credentials/permissions revoked |
| User with view permission lacks export permission | Export API denies request |
| Break-glass account expires | Elevated permissions no longer active |
| Contractor switches teams | Does not retain legacy project permissions indefinitely |

### 28.2. Data Contract Tests

- Call the API and record the **field list** of the actual response in a test environment, without needing to store real values.
- Confirm no out-of-allowlist fields appear when the source schema updates.
- Verify allowed record counts, tenants, courses, programs, and timeframes.
- Verify event retries/dead-letter queues do not attach full personal objects.
- Confirm no tokens/OTPs/passwordHashes appear in logs or payloads.
- Verify handling of null records, history, representatives, and third-party data.

### 28.3. Choice State Tests

1. No choice recorded for a choice-dependent purpose.
2. User declines.
3. User grants sufficient scope.
4. User withdraws.
5. Choice changes on one device while a batch runs on another device/server.
6. Notice version or purpose changes.
7. SDK loads before UI renders choice prompt.
8. Vendor holds historical data and receives stop/deletion signals per valid request.

### 28.4. Vendor and Channel Tests

| Channel | Check |
| --- | --- |
| Email/CSV | Correct recipient, minimized fields, download permissions, file expiry |
| API | Permission scope, rate limit, credentials, and endpoint |
| SDK | Network requests before/after conditions, data fields, and recipients |
| Dashboard | Drill-down, export, and small-group filter permissions |
| Webhook | Subscribers, proper signatures, payloads, retries, and stop mechanism |
| Cloud bucket | ACLs, download permissions, storage region, copies, and TTL |
| Remote support | Who can view, duration, and recording per procedure |
| AI | Prompts, logs, destinations, retention, and out-of-purpose reuse |

### 28.5. Post-Change Release Tests

When adding new fields to events or upgrading SDKs, run **before-and-after payload comparisons**, check destinations/hosts, notices, and related conditions. Do not rely solely on functional integration unit tests.

### 28.6. Do Not Use Real Data to Test Non-Leakage

Prioritize synthetic data, test accounts, scenario records, and sandbox environments; using real personal data in testing creates new risks requiring separate review. Never send thousands of real customer profiles to a vendor just to prove the API filters fields.

## 29. Eight Practical Scenarios

The following scenarios are **hypothetical for practice**; they do not make conclusions about real companies or determine legality under a specific country's laws.

### Scenario A — Internal Team Wants to View All Learner Profiles

The Product team wants a dashboard of learning data for all employees to "understand users." The dashboard contains real names, viewed lessons, access timestamps, grades, and complaint contents. Most employees only need overall completion rates.

**Analysis:** Being in the same organization does not create a need to view detailed individual profiles. The overall analytics goal can be met with aggregate reports or data processed to appropriately reduce identifiability.

**Remediation:**

1. Separate statistical reports from detailed profiles.
2. Restrict drill-down by role, task, and learner group.
3. Evaluate small-group inference risks.
4. Enforce export permissions at the backend.
5. Review BI/data warehouse purposes and retention.
6. Grant time-bound access and audit anomalous queries.

**Lesson:** **Overly broad internal sharing can still violate privacy.**

### Scenario B — Transactional Email Reused for Advertising

Customers enter their email when enrolling. The system uses a provider to send verification codes. Later, Marketing asks the provider to send a new-course campaign to all addresses, arguing "the email was already shared with the vendor."

**Analysis:** Data reaching an email provider for transactional purposes does not automatically authorize marketing purposes. Distinguish message types, lawful bases/processing conditions, related choices/conditions, and vendor reuse.

**Remediation:**

1. Identify approved purposes and scopes.
2. Check notices/conditions for marketing under applicable law.
3. Separate lists and sending flows by purpose.
4. Gate processing status at source and provider where required.
5. Check batches/queues when individuals change choices.
6. Do not label all emails as "transactional" to bypass controls.

**Lesson:** **Same vendor, same email field, yet sharing purposes can differ.**

### Scenario C — CSV Misdirected to a Partner

An employee exports a CSV with full names, addresses, emails, and payment history to help a partner resolve a transaction. Autocomplete selects a similar-looking external address; the file is sent. The recipient reports opening the file but promises to delete it.

**Analysis:** Unauthorized disclosure may have occurred; impact depends on data types, number of individuals, download/copy capability, and context. A recipient's promise to delete does not by itself prove all copies were handled.

**Remediation:**

1. Report the incident through proper channels immediately upon discovery.
2. Identify the file, recipient scope, data categories, and timestamp.
3. Restrict access or revoke links where feasible without destroying evidence.
4. Designated team assesses notification and remediation obligations.
5. Migrate workflow to a permissioned portal/transfer where appropriate.
6. Reduce fields and verify recipients before subsequent sends.

**Lesson:** **Excess fields in a file magnify the impact of a simple address-selection error.**

### Scenario D — Certification Partner Requests Full Learning History

A partner needs to confirm certificate eligibility, yet requests lesson-by-lesson history, access timestamps, home addresses, and support contents "for a holistic view."

**Analysis:** Certificate issuance may only require pass status, certificate details, and relevant course code. Deeper sharing requires demonstrating necessity and separate conditions; "partner wants it" cannot substitute for assessment.

**Remediation:**

1. Identify true certificate issuance conditions.
2. Design a data contract sending minimal results.
3. Verify the partner's role and data-use purpose.
4. Review notices, lawful bases/conditions, and individual rights.
5. Test API with fixtures, blocking out-of-allowlist fields.
6. Define retention and post-issuance data handling.

**Lesson:** **Send only the evidence required for the business function, not full user behavior.**

### Scenario E — CRM Vendor Adds AI Tool and Subprocessor

A CRM provider announces AI integration to summarize all tickets and opens support access from a new region. Product says it is merely "service improvement" requiring no re-review because the contract is active.

**Analysis:** Ticket data may contain sensitive content or third-party information. New AI flows and support locations can change recipients, reuse purposes, access rights, retention, and cross-border transfer conditions under applicable law.

**Remediation:**

1. Identify which payloads enter AI and whether minimized summaries can be used.
2. Review roles and contracts for AI/subprocessors.
3. Assess access countries/regions and related conditions.
4. Check permissions, retention, opt-out/disable controls, and deletion.
5. Update notices/impact assessments if required.
6. Do not enable automatically just because the vendor introduced a feature.

**Lesson:** **Vendor-side feature changes can constitute significant data-sharing changes even when the organization's UI stays unchanged.**

### Scenario F — Cross-Tenant API Access

A support API uses `/student/{id}`. A logged-in user in Tenant A can change the ID in the URL to read Tenant B profiles because the backend only checks login state.

**Analysis:** This is an object/tenant authorization flaw causing potential out-of-scope disclosure. It cannot be fixed merely by hiding links in the UI.

**Remediation:**

1. Contain per incident runbook; assess exploited permissions.
2. Enforce backend authorization against tenant and resource.
3. Audit other endpoints using the same authorization pattern.
4. Run cross-tenant tests with synthetic data for both read and export permissions.
5. Assess accessed data and related obligations.
6. Update audits and regression tests.

**Lesson:** **Account authentication does not equate to authorization to view every data object.**

### Scenario G — Learner Withdraws Choice While Queue Keeps Sending

A learner declines a personalization purpose based on data shared with a vendor. The UI shows declined, yet queued events and retry jobs continue sending device ID, study timestamps, and recently viewed courses to the recipient.

**Analysis:** UI choice state alone is insufficient; processing conditions must be checked at event emission and enforced at queues/batches/vendors. Previously sent records may require separate handling per law/conditions.

**Remediation:**

1. Identify the exact purpose and requested condition.
2. Stop ongoing out-of-scope flows where appropriate.
3. Implement state re-evaluation before dispatching from queues.
4. Distinguish halting ongoing activity from data already at the vendor.
5. Coordinate with the recipient to fulfill resulting obligations.
6. Test multi-device flows, withdrawal, and retries—not just UI button clicks.

**Lesson:** **Choice controls are meaningful only when the entire sharing pipeline enforces that state.**

### Scenario H — Leaderboard Published by Default

A learning app launches a leaderboard showing real names, per-assignment scores, and rankings, viewable by anyone with the link. After complaints, developers turn off the public page, yet results were already screenshotted and reshared by others.

**Analysis:** Public disclosure can cause hard-to-reverse consequences; factors to review include purpose, expectations, necessity of real names, choice and display controls, and affected groups. Turning off the source page does not retract already-spread copies.

**Remediation:**

1. Assess and stop/restrict visibility per procedure as needed.
2. Determine exposed scope and impact on individuals.
3. Review notification/remediation duties and handle rights requests.
4. Apply privacy by default where appropriate and reduce fields.
5. Enforce server-side authorization rather than secret links.
6. Explain what can be retracted and the limits regarding external copies.

**Lesson:** **Publication is a form of sharing with an exceptionally high risk of losing control over data.**

## 30. Pre-, During-, and Post-Sharing Checklists

### 30.1. Before Internal Sharing

| Question | Indicator Met |
| --- | --- |
| Does the requester have a specific duty and purpose? | Clear ticket/work source or business justification |
| Can aggregate, pseudonymous, or fewer fields be used? | Data-reduction alternatives evaluated |
| Does the account/recipient hold appropriate permissions? | RBAC/ABAC, object, tenant, duration |
| Is access limited to the active task? | Need-to-know, no arbitrary org-wide grants |
| Do sensitive data/vulnerable groups require review? | Controls, authority, and risks reviewed |
| Does the UI display only what is needed? | Both UI and backend enforce limits |
| Is bulk export or screen capture/download possible? | Separate export permissions and proper monitoring |
| Are copies created via email, chat, BI, or logs? | Data flow and retention managed |
| Can permissions expire/be revoked? | Owner and access-review triggers defined |
| Are audits accountable without recording excess data? | Reference IDs, actor, purpose, and action only |

### 30.2. Before External Sharing

| Question | Evidence or Action |
| --- | --- |
| Who is the recipient and in what role? | Activity-specific role record |
| Is there a specific and necessary purpose? | Business description, rationale, and low-data options |
| For what purpose was user data initially collected? | Data catalog, previously provided notices |
| Are appropriate lawful bases/processing conditions met? | Review against law and activity |
| Are related notices/choices required and met? | Notice text, state records, and technical gates |
| Are sensitive data or vulnerable groups involved? | Impact screening and controls |
| Are necessary contracts/agreements or legal mechanisms in place? | Documents matching role and law |
| Does the recipient use data for its own purposes? | Purpose boundaries and reuse restrictions |
| Are there subprocessors or cross-border/remote access? | Vendor map and transfer conditions |
| Are fields and records restricted at source? | Data contract, allowlist, and scope |
| Are stop, revocation, or rectification/deletion mechanisms ready? | Runbook, endpoints, contacts, and policies |
| Are recipient retention and copies known? | Commitments, mechanisms, and appropriate evidence |
| Are incident reporting and coordination channels set? | Contacts, responsibilities, reporting content, procedures |
| Is a PIA/DPIA or specialist review needed? | Screening and determination per law |
| Who approves and who verifies post-release? | Owner, review, date, conditions, and tests |

### 30.3. Technical Pre-Activation Checks

| Test | Expected Outcome |
| --- | --- |
| Call from an unlisted client | Denied before returning data |
| Access wrong tenant or wrong object | Blocked at server |
| Export request without permission | Denied |
| Payload contains unapproved field | Does not appear at destination |
| Source schema adds sensitive field | Contract does not auto-emit it |
| SDK runs before purpose conditions are met | Does not transmit outside permitted scope |
| User declines/withdraws relevant purpose | Flow controlled across API, batch, queue, vendor |
| Vendor changes endpoint against config | Egress/policy blocks or routes to review |
| Token/contract expires | Permissions revoked |
| Incorrect data in shared package | Appropriate rectification/update path exists |
| Purpose ends | Stop flow, dispose of copies, and audit |
| Owner changes | New owner assigned and permissions reviewed |

### 30.4. During Ongoing Operation

Monitor:

- Are unexpected recipients or accounts appearing?
- Do actual payloads carry more fields than the data contract?
- Are unusually large exports or off-hours exports occurring?
- Did an SDK/tag manager change endpoints or data categories?
- Did the recipient change purpose, subprocessors, processing regions, or retention policies?
- Are there rights requests awaiting confirmation from the recipient?
- Are there user complaints about ads, public exposure, or inaccurate info?
- Are old permissions reviewed after project completion?
- Are there incidents or near-misses requiring risk register updates?

Do not use "no incident reports" as sole proof that all sharing is compliant. Monitoring may be insufficient, or users may not know where their data went.

### 30.5. When Stopping Sharing

1. Confirm the purpose has ended or a stop decision was made per procedure.
2. Revoke IAM permissions, API keys, webhooks, SDKs/subscriptions in scope.
3. Check batches, queues, retries, and expected copies.
4. Identify data to delete/return/retain per obligations.
5. Coordinate with relevant recipients and subprocessors.
6. Verify results within practical scope; never promise beyond evidence.
7. Update data catalogs, rights records, and notices as needed.
8. Review risks, individual rights, and open requests.

### 30.6. Checklist for Authority or External Requests

- Has the requester been properly authenticated with verified authority?
- What is the legal basis, data scope, and conditions for disclosure?
- Is there a preservation order, legal obligation, or non-disclosure/gag restriction?
- Who has decision authority and who executes?
- Is there unrelated third-party data to strip?
- Are there deadlines or protective measures for transfer?
- How is auditing handled without exposing additional records?
- Are review, objection, or statutory notification procedures applicable?

**Frontline Support must not validate a request based solely on a letterhead or self-claimed identity.** Neither should valid legally compelled requests be blocked automatically; escalate to authorized personnel for verification and handling.

### 30.7. Individual Communication Channels

If a user asks "Who has my data been shared with?", a responsible answer relies on **actual recipient records, purposes, and rights under applicable law**, rather than naming only major vendors while omitting secondary services. If unverified, intake the request and escalate to the appropriate contact; do not guess or make absolute claims.

## 31. Common Misconceptions

**"Internal sharing carries no privacy risk."** False. Employees with access but no valid purpose can still misuse data outside their duties.

**"Same corporate group means the same controller."** Not automatic. Roles depend on entities and activities; multiple legal entities and purposes may exist.

**"Every recipient is a processor."** No. A recipient may be an independent controller, joint controller, competent authority, individual, or internal team.

**"With a signed NDA, all sharing is permitted."** An NDA does not replace processing conditions, necessity, transparency, retention, or rights.

**"A service contract creates a lawful basis to send any data."** Inter-organizational contracts do not automatically satisfy obligations toward individuals.

**"Only downloading counts as sharing; viewing a dashboard doesn't."** Viewing access can also constitute a processing activity requiring control.

**"Removing names from a dataset makes it anonymous."** Re-identification may remain possible via locations, event sequences, IDs, or external linkage.

**"Hashed emails are definitely safe to send to ad networks."** Hashes allow matching or linkage; purpose and processing conditions still require review.

**"Encryption guarantees recipients cannot misuse data."** Recipients authorized to decrypt can still reuse data out of purpose without proper controls.

**"API sharing is always safer than sending files."** APIs can sync continuously, return wrong tenants, or transmit excess fields; design and frequency matter.

**"Since the recipient already has the email, they can use it for any campaign."** Same data field, yet transactional and advertising purposes differ.

**"A public leaderboard isn't disclosure because users have accounts."** Public exposure outside scope/expectations still requires purpose, condition, and impact review.

**"An unguessable link sufficiently authenticates viewers."** Links can be forwarded or leaked via logs and history; design proportionate access controls.

**"Once public access is turned off, all copies vanish."** Others may have downloaded or screenshotted it; assess consequences and limits.

**"If a vendor isn't on the contract list, they aren't receiving data."** SDKs, tag managers, or sub-SaaS tools can create undocumented flows.

**"Updating the privacy policy suffices for new data sharing."** Legal conditions and technical behavior must both be addressed, not just policy text.

**"User consent for one purpose covers all other purposes."** Purposes and choice scopes must be assessed under applicable conditions.

**"All sharing must rely on consent."** Not automatic; other bases/conditions may apply depending on law and activity.

**"If a user withdraws consent, all previously processed data must be erased."** Distinguish purposes, data, retention duties, and statutory rights.

**"The API stopped sending new data, so the recipient has no data left."** Historical data may remain in databases, backups, logs, or subprocessors.

**"Sharing via servers in Vietnam has no cross-border issues."** Remote access or SDK/vendor routes may involve processing elsewhere under applicable law.

**"Cross-border data transfers follow one identical procedure everywhere."** Conditions vary by jurisdiction, role, and activity.

**"Vendor states deleted means all subprocessors deleted too."** Check commitment scope and evidence; do not extrapolate beyond verification.

**"More staff with view access means faster support."** Broad permissions increase abuse, misdelivery, and traceability risks.

**"Hiding the export button prevents data export."** If the export API remains callable, UI controls are insufficient.

**"An internal API needs no authentication."** Private networks do not replace service/object/tenant and purpose checks.

**"No hackers means no data incidents."** Misdirected emails, mis-scoped public-by-design features, and out-of-purpose use still cause harm.

**"Low risk on a matrix automatically authorizes sharing."** Governance scores do not replace legal conditions and specific obligations.

**"No recipient logs means they haven't accessed it."** Monitoring may be incomplete; record uncertainty and check other sources.

**"Accountability requires logging full payloads in audits."** Audits with raw PII create new stores to protect; metadata and reference IDs usually suffice.

**"Only large vendors need review."** A small contractor reading sensitive profiles can still pose severe risks.

**"Privacy is Legal's job, not Engineering/Ops'."** Actual data flows, permissions, SDKs, queues, logs, and deletions depend on daily engineering execution.

## 32. Self-Check Questions and Exercises

### 32.1. Concept Check Questions

1. Distinguish **access**, **sharing**, **disclosure**, and **publication** using four different examples.
2. Why does an employee within the same legal entity not automatically have the right to read others' profiles without an assigned task?
3. How does internal dashboard sharing differ from emailing CSVs regarding copies and retraction?
4. Give three scenarios where a processor differs from an independent controller based on actual activity.
5. Why are labels like "partner", "vendor", or "subsidiary" insufficient to determine legal roles?
6. Why does a commercial contract or NDA not automatically create a lawful basis/processing condition?
7. A learner provides an email at registration. Can the organization automatically pass it to an ad network simply because it was provided?
8. Which fields does a **CourseCompleted** event need to issue certificates, and which can be removed?
9. Why is backend object/tenant authorization required even when a system uses only internal APIs?
10. An SDK automatically sends IP/device ID upon page load. Why might merely reading the vendor contract be insufficient?
11. Why should export permissions be separated from view permissions?
12. How do real-time webhooks differ from one-time CSV exports in terms of risk?
13. When a user withdraws a relevant choice, why must batches, queues, and vendors be checked?
14. Does closing an account automatically force every recipient to delete every category of data?
15. When a vendor adds a subprocessor in a new region, what legal and technical questions must be reviewed?
16. Why can a small-department aggregate report still expose private data?
17. For an email sent to the wrong recipient, what facts must be verified before concluding the scope of impact?
18. What does RACI help with, and where can it not replace legal roles/controller-processor status?
19. Why does updating a privacy notice not automatically make a new sharing system compliant?
20. Name three cases where a business goal can be achieved **without sharing personal data**.

### 32.2. Exercise A — Designing Internal Data Permissions

**Hypothetical scenario:** A learning platform has Support, Billing, Marketing, Product Analytics, and Learning Operations teams. Currently, all staff can view the full user table containing email, phone, date of birth, learning history, invoices, and ticket contents.

**Requirements:**

1. Create a **team – purpose – needed fields – view/edit/export permissions** matrix.
2. Identify fields or actions that should not be open organization-wide.
3. Propose aggregate reports or reduced-identifiability data for analytics.
4. Design tenant/object permissions and grant durations.
5. Build tests for two users in different tenants and an off-task employee.
6. Specify how to monitor anomalous access without storing full payloads in audits.
7. Propose a revocation workflow when staff switch teams or leave.

**Passing criteria:** Do not rely solely on team names; distinguish real needs, field limits, records, and technical permissions.

### 32.3. Exercise B — Sharing with a Certification Partner

**Hypothetical scenario:** A partner requests a list of course-completing learners with real names, addresses, phones, grades, per-lesson timestamps, and support contents. They propose retaining data indefinitely for "future support."

**Requirements:**

1. Write one clear purpose statement.
2. Analyze each field: needed, replaceable, or unnecessary for the stated purpose.
3. Propose a model sharing only certificate status.
4. Identify roles, contracts, and processing conditions to evaluate.
5. Design a data contract and record limits.
6. Propose retention, rectification/deletion rights, and dispute handling workflows.
7. Write three test cases proving no out-of-allowlist data is sent.

**Passing criteria:** Export only data necessary for the purpose; do not treat the partner's maximal request as a default baseline.

### 32.4. Exercise C — SDK Sending Out-of-Scope Data

**Hypothetical scenario:** After an SDK update, app requests begin including hashed emails and device IDs, sent to two new endpoints. The user previously declined personalization. The data catalog does not list the two endpoints.

**Requirements:**

1. Map the path from app/tag manager to vendor and likely subprocessors.
2. Explain why hashed emails may still allow individual linkage.
3. Check processing conditions and purposes without assuming all SDKs need identical consent.
4. List network checks before/after refusal and after withdrawal.
5. Propose ways to block requests and govern remote configs.
6. Review obligations regarding already-sent data and user communication if needed.
7. Build a change gate so new schemas/vendors do not auto-open flows next time.

**Passing criteria:** Do not merely update the policy or hide a UI toggle; prove the actual flow is controlled.

### 32.5. Exercise D — Cross-Border Data Transfers

**Hypothetical scenario:** An organization in Vietnam uses a cloud CRM. Data is stored in Region A, while vendor support in Region B has remote access. The vendor proposes adding an AI service in Region C.

**Requirements:**

1. Map all recipients, storage locations, and access locations.
2. Classify processing purposes for CRM, remote support, and AI.
3. Identify applicable legal questions and transfer conditions to verify, **without applying a single generic procedure**.
4. Assess roles of the CRM vendor and subprocessors per activity.
5. List ticket fields that may need stripping before passing to AI.
6. Set conditions for approval or pausing integration.
7. Design a mechanism for changing regions/subprocessors without losing control.

**Passing criteria:** Recognize that remote access may also require review; base conclusions on actual law and evidence, not cloud region names.

### 32.6. Exercise E — Misdirected CSV with Personal Data

**Hypothetical scenario:** An employee sends a CSV containing names, emails, phone numbers, and learning data of multiple learners to an external address selected mistakenly via autocomplete.

**Requirements:**

1. Write an internal incident record with only necessary information.
2. Outline containment steps, evidence preservation, and escalation paths.
3. Distinguish sent, opened, and downloaded data when evidence is incomplete.
4. Identify who assesses notification obligations and to whom.
5. Propose ways to reduce volume and replace files with a permission-limited portal/API.
6. Explain the limits of revoking links or a recipient's promise to delete.
7. Design checks preventing similar errors without creating a new PII store in audits.

**Passing criteria:** Avoid premature conclusions, avoid further spread, coordinate technical/legal teams, and fix the root cause.

### 32.7. Exercise F — Data Rights Across Multiple Recipients

**Hypothetical scenario:** A user requests stopping a marketing purpose and deleting data within permitted scope. Data resides in the account service, CRM, email provider, queues, analytics, support vendor, and backups.

**Requirements:**

1. Classify processing purposes and data categories at each location.
2. Identify rights and exceptions to evaluate under law.
3. Design an intake–verify–assess–execute–verify–respond workflow.
4. Describe how to stop/suppress queued jobs and handle vendors.
5. List verification evidence confirming what each location did or did not do.
6. Set triggers when backup restores or event replays cause data to reappear.
7. Draft a response that does not promise all copies are deleted prior to verification.

**Passing criteria:** Accurate, scope-bound responses distinguishing halting future flows from handling data already at recipients.

### 32.8. Group Exercise — Pre-Release Debate

Divide into groups:

- **Product:** Wants to use data to improve certification and marketing.
- **Engineering/Data:** Describes payloads, API permissions, SDKs, and copies.
- **Security/Ops:** Controls permissions, egress, credentials, incidents, and retention.
- **Privacy/Legal:** Reviews purposes, roles, processing conditions, notices, and data transfers.
- **Vendor owner:** Confirms contracts, subprocessors, deletion capability, and support channels.
- **Support:** Raises user questions and rights-handling workflows.

Collaboratively create:

1. A **data sharing register** with sources, recipients, and purposes.
2. A field needed/not-needed matrix per party.
3. A technical diagram and sharing-termination conditions.
4. A list of unknowns and verification methods.
5. Mandatory preconditions before enabling the flow.
6. Workflows for handling rights requests or incidents.
7. A decision: release, reduce scope, or pause, with an accountable owner.

### 32.9. Guiding Rubric

No single contract, checklist, or org chart fits every case. A submission is satisfactory when it is:

- **Accurate in nature:** Distinguishes internal access, external sharing, publication, and each party's actual role.
- **Purpose-bound:** Each flow has a demonstrated need, without treating technical permissions as a processing basis.
- **Data-minimized:** Reduces fields, granularity, records, duration, recipients, and reuse capability.
- **Condition-compliant:** Identifies applicable law, notices, choices, and contracts/mechanisms.
- **Sound by design:** Server-side authorization, allowlist data contracts, and aligned SDK/queue/vendor gating.
- **Lifecycle-complete:** Includes retention, rectification/erasure, flow termination, access revocation, and copy management.
- **Evidence-backed:** Tests, audits, contracts, owners, and verification statuses without creating extra personal data stores in governance records.
- **Responsive:** Provides complaint channels, handles missharing, assesses obligations, and fixes root causes.
- **True to Privacy by Design:** Prioritizes not sharing or sharing less personal data while still achieving the goal.

## Conclusion

**Both internal sharing and external sharing** can cause personal data to be accessed, copied, combined, or used for new purposes. The difference lies in **who receives, their roles, authority, and governance mechanisms**—not that being "inside the company" is automatically safe or having a "signed contract" automatically permits everything. Even dashboard viewing rights, internal events, or auto-running SDKs must be assessed by purpose, data, recipient, and impact on individuals.

A sound process starts with **"Is it necessary to share personal data, and what is the minimum we must share?"**. The organization must then determine lawful bases/processing conditions under law, transparent notices and choices where applicable, each party's role and responsibilities, appropriate contracts or mechanisms, real server-side authorization, API/SDK/CSV/AI controls, onward-sharing management, and data transfers where relevant. Equally critical are **retention, data subject rights, ability to stop sharing, and verifying deletion or copy handling**.

When embedded into data maps, data contracts, release gates, IAM, vendor reviews, audits, and incident response processes, **Privacy by Design** enables organizations to collaborate effectively while reducing the risk of data being used out of purpose, accessed by the wrong party, or retained beyond need. The ultimate goal is not to share as much as possible, but to **share the right data, with the right party, for the right purpose, under the right conditions, and across the right lifecycle to protect individual privacy**.
