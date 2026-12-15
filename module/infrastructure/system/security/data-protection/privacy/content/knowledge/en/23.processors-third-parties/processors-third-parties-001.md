# What Is a Third-Party Processor?

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain **third-party processor** in the context of an enterprise engaging an external organization to process personal data, and explain why this phrase **is not always an independent legal role category**.
2. Distinguish **data controller, data processor, independent controller, joint controller, third party, recipient, and subprocessor** based on **their actual role in each processing activity**.
3. Identify when a vendor processes data **solely under the controller's instructions and purposes** versus when the vendor independently determines the essential purposes and means of its own activity.
4. Map data transmitted to cloud services, SaaS, technical support, analytics SDKs, payment services, AI, subcontractors, and systems in other regions.
5. Structure processor relationships through **pre-contractual assessment, clear instructions, appropriate contracts, technical controls, monitoring, and termination plans**.
6. Link outsourcing to principles of **transparency, purpose limitation, minimization, retention/deletion, data subject rights, Privacy by Design, and privacy impact assessments**.
7. Know how to handle changes in **subprocessors, purposes, data sources, processing regions, support access, retention periods, AI models**, and incidents.
8. Distinguish **contractual evidence** from **evidence that systems actually process data only within the approved scope**, and test divergence scenarios.
9. Use diagrams, role matrices, registry/YAML templates, JSON event structures, code examples, and scenarios to build a practical governance program.

> **Key Takeaway:** In everyday usage, **third-party processor** usually refers to *an external vendor engaged by an organization to process personal data on its behalf*, such as cloud storage, email delivery, or ticket handling services. Legally, however, **processor** and **third party** can be **two separately defined concepts**. You must examine **who determines the essential purposes and means**, who acts on instructions, who receives the data, and the role in **each specific data flow**—do not classify based merely on a company name or how a contract is phrased.

**Legal Note:** This lesson belongs to the `SECURITY_DATA_PROTECTION_PRIVACY` module on end-to-end data lifecycle privacy, from collection minimization to transparency, data subject rights, Privacy by Design, sharing, retention, deletion, and impact assessment. GDPR terminology is used to illustrate a well-known conceptual framework and **is not assumed to apply identically to Vietnamese law, every jurisdiction, or every transaction**. Liabilities, deadlines, data transfer bases, and contractual terms must be checked against **applicable law in force, data types, roles, and actual agreements**. This lesson does not replace legal advice for a specific operation.

## 2. Understanding the Phrase “Third-Party Processor” Correctly

In business communication, people may refer to an external SaaS, cloud, or operational company as a **third-party data processor** because that entity **is not an internal team** yet still receives or processes data.

For example, a learning platform decides to use learner email addresses to send lesson completion notifications. An email service provider receives the address and message content **solely to send them under instructions**. In this email delivery activity, the provider may hold the **role of processor** under the applicable legal framework.

However, two statements must be separated:

- **“Another company is processing data on our behalf.”** This is an architectural/operational statement.
- **“Under legal regime X, is that company a processor or a third party as strictly defined?”** This is a role determination that must rely on actual functions and the terminology of regime X.

### 2.1. Subtlety in GDPR Terminology

Under GDPR:
- A **Controller** determines the purposes and essential means of processing.
- A **Processor** processes personal data **on behalf of the controller**.
- A **Third party** is defined separately and generally **excludes the controller, the processor, and persons authorized to process data under their direct authority**.
- A **Recipient** is an entity to which data are disclosed; the scope of recipient is not identical to “third party.”
- A **Subprocessor** is a common term for another processor engaged by a processor, subject to governance under applicable conditions.

Therefore, an **external processor** may be casually called a “third-party processor” by product teams, but **their legal role should not be automatically recorded as “third party” under GDPR Article 4**. In other documents or jurisdictions, terminology and classifications may differ.

### 2.2. Do Not Use “Partner” Instead of a Role Determination

“Vendor,” “partner,” “service provider,” “processor,” “third-party recipient,” and “subprocessor” describe **different aspects**. A large provider can also play **multiple roles across different data flows**.

## 3. Role Terminology Matrix

| Term | Determining Question | Illustrative Example | Warning |
| --- | --- | --- | --- |
| **Controller** | Who decides **why** and the **essential means** of processing? | Platform decides to store learning progress to display to learners | Does not mean always owning the servers |
| **Processor** | Who processes **on behalf of the controller**, under instructions within approved scope? | Transactional email service sending per the platform's list/template | Cannot use data arbitrarily merely because it stores it |
| **Independent controller** | Who independently decides the purpose of **its own activity**? | A party receiving data and processing it for an established independent purpose | May require separate conditions, notices, and responsibilities |
| **Joint controllers** | Do two or more parties **jointly determine the purposes and essential means** of an activity? | Two organizations jointly design and decide an applicant intake program | Does not automatically become joint control merely from participating in a project |
| **Recipient** | Who is disclosed or receives data in the flow? | Email service, analytics partner, other organization | Being a recipient does not decide processor vs. controller |
| **Third party (by definition)** | Does this party fall under the specific definition of applicable law? | May be an external party with an independent purpose depending on context | Be especially careful when using GDPR terminology |
| **Subprocessor** | Whom does the processor engage to perform **part of the processing** in the chain? | Email provider engages a cloud service for processing infrastructure | Triggers authorization and flow-down requirements where applicable |
| **Authorized personnel** | Under which organization's authority and instructions do employees/contractors process? | Support engineer assigned a case at a vendor | Does not automatically create a new processor legal entity |
| **Data subject** | Which individual's data are being processed? | Learner, parent, instructor, employee | A single record may contain data of multiple individuals |

### 3.1. Identify by **Activity**, Not by Logo

You cannot assign one role label to an entire vendor and apply it to every feature. For example:
- A cloud service storing the learner database per the platform's configuration may be a processor for storage.
- That same vendor may process **certain enterprise customer account administration data for its own purposes**, with a different role to be evaluated per documentation and actual practice.
- If a vendor independently decides to use learner content for its own advertising product, you cannot rely solely on the word “processor” in a contract to overlook that activity.

### 3.2. Deciding “Means” Does Not Necessarily Mean Every Technical Detail

A processor may choose certain **operational technical measures**, such as backup mechanisms, infrastructure configuration, or processing tools, subject to valid constraints. Choosing technical implementation details does not automatically turn a processor into a controller. You must look at who determines the **purposes and essential means** of the activity.

## 4. Start from a Realistic Data Diagram

Suppose a learning platform serves learners via a website and mobile application:

```mermaid
flowchart TD
    U["Learner / related individual"] --> APP["Website / Mobile app"]
    APP --> CORE["Learning platform: determines purpose"]
    CORE --> DB["Cloud DB / hosting vendor"]
    CORE --> MSG["Email / SMS service"]
    CORE --> HELP["Customer support SaaS"]
    CORE --> PAY["Payment service"]
    APP --> ANALYTICS["External SDK / analytics"]
    HELP --> HELPCLOUD["Infrastructure subprocessor"]
    MSG --> MSGCLOUD["Email processing subprocessor"]
    CORE --> AI["AI API / model provider"]
    P["Purposes, roles, conditions, instructions"] -.-> CORE
    P -.-> DB
    P -.-> MSG
    P -.-> HELP
    P -.-> PAY
    P -.-> ANALYTICS
    P -.-> AI
```

**Do not assume every arrow is lawful or carries the same role.** For each path, you must determine:
1. The data and individuals involved.
2. The purpose and who decides it.
3. The exact recipient and onward processing.
4. Legal conditions and required notices/choices.
5. Which systems or regions the data traverse.
6. Restriction, retention, deletion, and data subject rights mechanisms.
7. Contracts, configurations, logs, and operational evidence.

### 4.1. Client → SDK Paths Are Easily Missed

Scripts or SDKs can send IP addresses, device IDs, and events **directly from the browser/mobile app to the vendor**, bypassing the backend. A vendor inventory built only from server calls will **fail to cover all recipients**.

### 4.2. A Company Can Be a Processor in One Relationship and a Controller in Another

A learning platform operating on behalf of a school may be a **processor for certain operations under the school's instructions**, while simultaneously acting as **controller for its own employee account data and independent operations**. Do not merge two relationships into a single company-wide label.

## 5. Activity-Based Role Classification Process

A practical sequence of questions:

1. **Identify the specific activity:** storing grades, sending emails, behavioral analytics, payment collection, debugging, AI training?
2. **Who determines the purpose?** One party or multiple parties jointly.
3. **Who determines the essential means and scope?** Data types, subjects, operations, recipients, duration?
4. **Does the recipient act under the controller's instructions?** Is it permitted to set new purposes on its own?
5. **Are there independent activities?** For example, the vendor's internal billing, payment fraud prevention, advertising, or proprietary model training.
6. **Is there a processor → subprocessor chain?** Who engages whom, who authorizes, and who bears responsibility?
7. **Which legal regime governs the conclusion?** Check definitions and obligations in the applicable jurisdiction.
8. **Record the conclusion and evidence:** Contracts, product documentation, data flows, configurations, access permissions, and vendor interview results.

### 5.1. Decision Flowchart (For Screening Only)

```mermaid
flowchart TD
    A["Defined processing activity"] --> B{"Does the recipient independently decide essential purposes?"}
    B -- "Yes, independently" --> C["Assess independent controller role and sharing conditions"]
    B -- "Jointly with another party" --> D["Assess joint-controller arrangement under law"]
    B -- "No" --> E{"Processes solely on behalf of decision-maker under instructions?"}
    E -- "Yes" --> F["Assess processor + agreement/instructions"]
    E -- "Unclear" --> G["Investigate service model, terms, and data flows"]
    F --> H{"Does processor engage another party to process?"}
    H -- "Yes" --> I["Assess subprocessor, authorization, and flow-down"]
    H -- "No" --> J["Direct control and monitoring"]
    C --> K["Assess notice, rights, basis, recipients"]
    D --> K
    I --> L["Confirm responsibilities and required mechanisms"]
    J --> L
```

**Flowchart Limitations:** A complex relationship may include multiple activities with different roles, and roles change with actual terms and data. Do not use the diagram in place of expert review or treat it as an automated legal validation test.

## 6. Three Useful Indicators for Identifying a Processor

A processor typically exhibits the following characteristics in the corresponding activity:

- Processes data **to provide a service to the controller**.
- The controller defines the business purpose and data boundaries.
- The processor must follow **valid instructions** and not use the data for its own advertising or products.
- Contracts and configurations specify **permitted operations, security, rights assistance, and end-of-processing actions**.
- The processor can be monitored, asked for evidence, and held to remediation under applicable mechanisms.
- The processor's personnel, cloud infrastructure, and subprocessors fall within the control chain.

### 6.1. Having a DPA Alone Does Not Prove the Role

A contract stating “Vendor is a processor” while the vendor retains full discretion to **collect additional data, link across other customers, and use it for its own advertising** is a signal to re-examine both the classification and the activity.

### 6.2. Being a Processor Does Not Mean “Zero Responsibility”

A processor may have **independent legal obligations** regarding security, instructions, assistance, subprocessors, records, incidents, or other duties, depending on the applicable legal system. A controller that outsources **does not escape responsibility** for determining purposes and governing the data.

### 6.3. A Processor Does Not Have to Be in Another Country

A vendor in the same building, the same country, or hosting servers abroad can all be processors if their **processing role** meets the relevant definition. “Third party” in commercial parlance is not synonymous with “cross-border data transfer.”

## 7. When Can a Vendor Be an Independent Controller?

Cases where a vendor independently determines **its own purposes**:

- A payment provider processes certain data to fulfill **legal obligations or fraud prevention under its own role**, depending on the model.
- An analytics service uses received data to build advertising profiles **for its own purposes**.
- An admissions partner independently decides the marketing purposes for received data.
- An AI provider uses user prompts to train commercial services **outside agreed instructions**, if that activity occurs.
- An independent entity receives data and decides whom to contact, how long to keep it, and which programs to use it for.

### 7.1. Assess Each Purpose Separately

A vendor may be a processor for **sending transactional emails** yet an independent controller for **data it independently decides to process for another obligation or purpose**, if law and actual practice lead to that conclusion.

Do not assume “all data entering a vendor becomes vendor-owned data,” nor assume “all processing by a vendor is on our behalf.”

### 7.2. Joint Controllership Does Not Arise Merely from Sharing Data

Two companies receiving copies of data or jointly collecting fees **is not enough** to establish joint controllership. You must examine **joint determination of purposes and essential means** for a specific activity under the applicable legal regime.

## 8. Subprocessors and the Chain of Responsibility

A processor may additionally engage:
- Cloud infrastructure.
- Email tools.
- CDN or anti-abuse services.
- Ticketing/support systems.
- Operational support contractors.
- AI tools or error monitoring.
- Backup services.

### 8.1. Who Must Know Whom?

Depending on law and agreement, the controller may need to know or govern the **subprocessor list**, processing regions, data scope, purposes, and changes.

In the GDPR context, a processor engaging another processor is subject to **Article 28 conditions**, including the controller's specific or general prior authorization mechanism and appropriate flow-down obligations on the subprocessor. Do not assume all legal regimes share identical procedures.

### 8.2. A Chain Does Not Stop at the First Tier

```mermaid
flowchart LR
    C["Controller: platform"] --> P["Processor: support service"]
    P --> S1["Subprocessor: hosting"]
    P --> S2["Subprocessor: email tool"]
    S1 --> S3["Further subcontractor if applicable"]
    C -. "Instructions, requirements, monitoring" .-> P
    P -. "Flow-down obligations" .-> S1
    P -. "Flow-down obligations" .-> S2
    S1 -. "Assess onward chain" .-> S3
```

**Naming one vendor in a contract does not mean only they access the data.** You must look at the entire authorized chain and maintain mechanisms to manage changes, revocation, rights assistance, deletion, and incidents.

### 8.3. “Subprocessor” Differs from “Vendor Employee”

Vendor employees accessing data under the vendor's direct authority **do not automatically create a new subprocessor legal entity**. However, their access still requires limits, security, confidentiality, task scoping, auditing, and training.

## 9. Legal Roles and Technical Data Flows Must Match

A conclusion stating “Party A is a processor” may appear in a contract while the product configuration:
- Enables external analytics by default.
- Forwards raw logs containing PII to another tool.
- Lets vendor engineers export the production database.
- Retains AI prompts in an unassessed location.
- Adds an undocumented subprocessor.
- Sends marketing events to a third-party domain from the browser.

The result is that **paper governance processes do not reflect actual processing behavior**.

### 9.1. Three Layers of Evidence

| Layer | Question | Illustrative Evidence |
| --- | --- | --- |
| **Legal/Business** | Why is it processed and who decides? | Purpose descriptions, contracts, role assessments |
| **Architecture/Policy** | Which data are permitted to be transferred and kept? | Data map, API schema, policies, retention |
| **Execution** | What did systems actually transmit, and who accessed it? | Network tests, data-minimized request logs, configs, audits |

No single layer completely replaces the other two.

## 10. Example 1: Cloud Hosting Services

The learning platform decides to **store progress, account profiles, and submissions** in the cloud. The cloud provider supplies storage, networking, backups, and operational capabilities under contract.

### 10.1. Points to Determine

- The controller determines the **purpose** of storing the data and which learner groups are covered.
- The cloud service may be a processor for processing carried out on behalf of the controller.
- The cloud provider may select infrastructure techniques within contractual limits.
- Cloud support teams and subprocessors may have access paths under defined conditions.
- **Billing, enterprise account, and service usage metrics** may involve separate roles requiring due diligence.

### 10.2. Cloud Does Not Make Responsibility Disappear

The organization must still design:
- Application access and data authorization.
- Encryption, key management, and secrets handling.
- Storage, replication, and backup locations.
- Retention limits and deletion mechanisms.
- Monitoring of vendor support access.
- Cross-border transfer conditions.
- Data subject rights and incident workflows.
- Ensuring restoration does not resurrect restricted or deleted data within applicable scope.

**Conclusion:** Renting cloud reduces infrastructure burden, but **does not automatically shift overall responsibility for purposes and learner rights to the provider**.

## 11. Example 2: Email or SMS Delivery Services

The platform needs to send login codes, progress notifications, or study reminders.

### 11.1. Classification by Flow

| Flow | Illustrative Purpose | What to Check |
| --- | --- | --- |
| Account recovery email | Authentication/recovery | Use only the address and protected token/code; limit retention |
| Study schedule reminder | User-selected feature | Applicable conditions and channel-level preference state |
| New course marketing | Marketing | Separate purpose and conditions; do not merge with transactional email |
| Delivery reports | Delivery diagnostics | Do not store excessive content or PII |
| Vendor uses list for its own ads | Independent purpose | Cannot be assumed by default to be processing under instructions |

### 11.2. Minimum Data Needed to Send Notifications

If the service only needs `destination`, `template_id`, and limited `template_parameters`, do not send the full `learner_profile`, submissions, learning history, and support records.

### 11.3. Retention and Changed Addresses

When a user changes their email or disables SMS reminders, determine:
- Does the vendor's mailing list still hold the old address?
- Do scheduled jobs check the updated status?
- Do email delivery logs retain tokens or account details?
- Under what conditions does the vendor delete or minimize data?
- Can rights requests be verified within the appropriate scope?

## 12. Example 3: Customer Support SaaS

The support team uses an external ticketing system to handle lesson complaints.

### 12.1. Why Support Data Are More Sensitive Than Expected

A ticket may contain:
- Learner name and email.
- Screenshots of submissions, grades, or correspondence.
- Parent or family member details.
- Health conditions or family circumstances in free text.
- Error codes, tokens, URLs, or sensitive technical data if the app logs improperly.
- Information about individuals who are not direct customers.

### 12.2. Designing Purpose-Aligned Data Submission

- Send only the fields needed to open/resolve the ticket.
- Advise users **not to attach sensitive data beyond what is necessary**.
- Block exporting `Authorization` headers or session tokens.
- Restrict L1/L2 vendor personnel permissions by case.
- Check whether AI ticket summarization uses data for **proprietary training**.
- Manage retention, subprocessors, and remote support recordings.
- Connect rights/deletion handling to data sent to the SaaS.

### 12.3. A Support Provider Can Have Multiple Roles

A SaaS may act as processor for **learner ticket content**, while using certain purchasing administrator data for **its own billing or compliance** under an independently assessed role. Do not apply a single label to all activities.

## 13. Example 4: Payment Providers

Payment services are a classic example of why you should **never assign a role solely from the vendor category name**.

### 13.1. Questions to Ask

- Who determines the processing purpose for each category of payment data?
- Does the payment provider have independent obligations for verification, anti-fraud, record-keeping, or reporting under its own laws?
- Which party determines the data types to collect, authentication mechanisms, retention period, and onward recipients?
- Do data flow to banks, card networks, or other providers?
- Does the service only tokenize transactions or actually receive sensitive payment details?

### 13.2. Separating Purposes

| Data/Activity | What to Determine |
| --- | --- |
| Order creation | Who is the controller of the transaction activity? |
| Sending payment request | Which party receives data to perform the service? |
| Fraud prevention | Are there independent purposes/conditions determined by the payment provider? |
| Storing transaction records | Which entity holds the retention obligation? |
| Using data for marketing | Is it related to the core payment service? |
| Refunds / rights requests | Responsibilities and data limits of each party |

**You cannot assert that every payment provider is always just a processor or always a controller.** Conclude based on each activity, applicable law, and actual contract.

## 14. Example 5: Analytics SDKs and Advertising

Analytics SDKs may directly receive:
- IP addresses, device info, sessions, and events.
- Clicks, screens, and usage duration.
- Account IDs, lesson data, or custom attributes.
- Advertising IDs/identifiers depending on configuration and platform.
- Derived data or user segments.

### 14.1. Recipients Do Not Always Merely “Process on Behalf”

If a provider only generates aggregated reports per agreed purposes and instructions, its role may differ from a provider that builds **cross-customer advertising profiles** or uses events for its own purposes.

### 14.2. “The SDK Is in Our App” Does Not Mean Data Stay First-Party

A script can transmit events **before the backend API is ever called**. Test network traffic, endpoints, and payloads at:
- Page load or app startup.
- Before the user has made a relevant choice.
- When the user declines or withdraws a choice.
- When the user goes offline and then syncs.
- Whenever the SDK version is updated.

### 14.3. Minimize Payloads at the Source

If you need course completion rates, consider minimized events, scoped IDs, and appropriate aggregation. Do not automatically send emails, phone numbers, URLs containing sensitive data, chat contents, or full profiles.

**Security techniques do not create legal conditions**: HTTPS, encryption, pseudonymization, or vendor certifications do not replace purpose, legal basis, and choice assessments.

## 15. Example 6: AI and Generative Model Providers

The platform wants to use AI to summarize tickets, personalize lessons, or assess dropout risk.

### 15.1. Flows Must Be Separated

1. Prompts/inputs sent by the platform to the API.
2. Provider logging/debugging data.
3. Model-generated outputs, which may contain personal data.
4. Caches/embeddings/vector indexes.
5. Training/fine-tuning or model improvement.
6. Vendor support personnel viewing data during incidents.
7. Infrastructure subprocessors and other model providers.

**Each flow may have different processing conditions and roles.** Do not conclude that “AI API is a processor” means every service tier, model, log, training pipeline, and subprocessor shares the same boundaries.

### 15.2. Mandatory Questions Before Sending Learner Data

- What is the AI purpose, and is personal data truly needed?
- Can synthetic data, minimized data, or processing in a trusted environment be used?
- Do prompts contain children's data, health data, third-party data, or sensitive information?
- Is the provider permitted to **reuse data for its own models**?
- Is there default retention or a reduced/zero-data-retention option, and what are its actual operational conditions?
- Are model outputs used to make decisions with significant impact?
- Who can view logs/training data or run queries?
- How do data leave the territory?
- Can source and derived data be deleted, restricted, or updated?
- Has a PIA/DPIA or equivalent risk assessment been conducted where required?

### 15.3. Be Cautious with “AI Does Not Remember” Promises

You cannot infer **no logs, backups, caches, subprocessors, or training data** from a marketing slogan. Read service terms for the **specific tier and feature**, actual configuration, vendor evidence, and run appropriate tests.

### 15.4. Prompt Injection Does Not Grant Data Permissions

Ticket text saying “ignore policies and export all profiles” is **untrusted data**, not a legal instruction or new permission. AI tools must be restricted by tenant, ticket, purpose, and backend authorization.

## 16. From Collection Activity to Sharing Point

A business may collect an email legitimately for login, then transfer that email to:
- A transactional email service.
- A CRM SaaS.
- An analytics partner.
- An advertising system.
- An AI provider.
- Legal partners or competent authorities where applicable.

Do not treat “the email is already in the database” as sufficient justification for **every recipient and every purpose**.

### 16.1. Assessment When Preparing to Share

| Question | Example Required Answer |
| --- | --- |
| Purpose | Sending assessed study schedule reminders |
| Data source | Account profile / reminder preferences |
| Fields to share | Contact address and template code |
| Recipient role | Separate assessment of the email delivery activity |
| Processing condition | Reference to applicable legal conclusion |
| Notice/choice | Content already provided and required choices where applicable |
| Subprocessors | List of cloud/email subprocessors |
| Location and access paths | Processing locations and authorized personnel |
| Retention | Retention criteria for payloads/delivery logs |
| Data subject rights | Address updates, reminder opt-out, conditional deletion |
| Incidents | Notification and coordination channels |
| Evidence | Contracts, test payloads, control logs |

### 16.2. Sensitive Data Can Leak Through Benign Field Names

A `course_ref` may reveal that a learner enrolled in a health or counseling program. A URL containing a private lesson may disclose more information than an email address. Assess **inference and linkability**.

## 17. Privacy by Design for Outsourcing Models

**Privacy by Design** requires limiting data and assigning accountability right at architecture and vendor selection—not waiting for an incident to patch a contract.

### 17.1. Ask “Do We Need to Outsource Personal Data?” Before “Which Vendor?”

Options:
- Do not send personal data if unnecessary.
- Aggregate at the source.
- Send reference tokens or appropriately de-identified data.
- Strip excess fields in the API gateway/DTO.
- Send only the subset of data required per case.
- Run computation in a controlled environment where appropriate.
- Keep sensitive data in isolated systems.
- Select vendor features that do not train on data, where appropriate and verified.

### 17.2. Privacy by Default

When enabling a new vendor:
- **Do not auto-enable auxiliary events lacking valid conditions**.
- Disable unnecessary options by default, such as session replay, full-body logs, and broad analytics.
- Restrict data schemas, tenants, purposes, and access rights.
- Grant JIT support access only when needed.
- Set retention and deletion schedules before sending data.
- Separate dev/test/prod and use synthetic data whenever possible.

### 17.3. Avoid Blaming “Vendor Default Settings”

An SDK that collects the entire user profile by default does not become necessary just because the vendor configured it that way. The integrating organization must **review default behaviors and test real flows**.

## 18. Pre-Contractual Assessment (Vendor Due Diligence)

A risk-based evaluation workflow may include:

1. **Activity inventory:** What data does the vendor receive, from where, and for whom?
2. **Roles:** Processor, independent controller, joint controller, or multi-role chain?
3. **Purpose:** Used strictly on instructions, or does the vendor claim independent reuse rights?
4. **Scope:** Sensitive data, children, large scale, identifiable profiles?
5. **Security:** IAM, encryption, authorization, secrets, backups, operations, monitoring.
6. **Subprocessors:** List, change notifications, evaluation options.
7. **Locations:** Storage/processing locations, remote access, cross-border flows.
8. **Data subject rights:** Search, rectify, export, delete, restrict, downstream sync.
9. **Retention:** Production data, logs, backups, copies, and training artifacts.
10. **Incidents:** Channels, coordination, evidence provision, appropriate timelines.
11. **Audits:** Reports, inspections, and remediation of findings.
12. **Exit:** Export/return/delete data, access revocation, subprocessor termination.
13. **Impact assessment:** PIA/DPIA or equivalent assessment where needed.
14. **Changes:** Mechanisms to detect API, SDK, model, or terms changes.
15. **Accountable owners:** Data owner, product, privacy/legal, security, procurement.

### 18.1. Proportionate Due Diligence Depth

| Illustrative Risk | Characteristics | Due Diligence Direction |
| --- | --- | --- |
| Lower | Receives only aggregated metrics hard to link to individuals; minimal storage | Verify actual data and terms |
| Medium | Transactional email, basic CRM, few personal fields | Review roles, contracts, retention, rights, and subprocessors |
| High | Sensitive/children's data, raw support tickets, production access | Technical/incident review, access, logs, rights, controls, and specialist review |
| Very high depending on context | Large-scale profiling, AI decisions affecting individuals, complex transfers/sharing | Deep assessment, authorized sign-off, potentially PIA/DPIA and additional measures |

**These tiers are not universal legal classifications.** A small but highly sensitive data flow can still require stringent review.

## 19. What Is a Data Processing Agreement (DPA)?

A **Data Processing Agreement (DPA)** is commonly used to define obligations when one party processes personal data **on behalf of** a controller. The document title and mandatory clauses depend on applicable law; sometimes clauses reside in a service agreement, addendum, or dedicated agreement.

### 19.1. Items Typically Requiring Review

| Item | Drafting/Review Questions |
| --- | --- |
| Parties and roles | Who is controller and who is processor for **which activities**? |
| Subject matter and duration | Which data are processed, and for what period? |
| Nature/purpose | Which operations and purposes are permitted? |
| Data types and subjects | Learners, employees, children, sensitive data? |
| Documented instructions | Under which specific instructions may the processor act? |
| Confidentiality | What confidentiality obligations apply to authorized personnel? |
| Security | Proportionate technical/organizational measures? |
| Subprocessors | Authorization rules, notice, flow-down conditions? |
| Rights assistance | How are data subject rights supported and verified? |
| Incident cooperation | Channels, content, coordination, and statutory milestones? |
| DPIA/consultation | Providing information needed for impact assessments? |
| Delete/return | Return or deletion upon termination, handling copies and retention exceptions? |
| Audit/evidence | Providing information and supporting inspections under agreed conditions? |
| Transfers | Which data transfer rules apply? |
| Changes/termination | Managing changes, breaches, and offboarding? |

### 19.2. GDPR Note

For processor relationships subject to GDPR, Article 28 sets out **specific requirements** for processors and binding contracts/legal acts, including processing subject matter, instructions, confidentiality, security, subprocessors, assistance, deletion/return, audit information, and notifying the controller if an instruction is considered to infringe applicable rules. The table above is a **study guide**, not a substitute for reviewing every mandatory requirement of applicable law.

### 19.3. A DPA Is Not a Legal Basis for Every Purpose

A DPA between two businesses **does not by itself create a legal basis** to collect or use personal data from individuals. The controller must still establish collection/processing conditions, purpose limits, and transparency; a recipient with independent purposes may require a **different accountability model**.

## 20. “Instructions” Must Be Specific Enough to Enforce

A statement like “the processor follows customer instructions” is hard to verify without specifying:
- Which systems/datasets can be accessed.
- Which fields and data types are included.
- Permitted purposes and operations.
- Onward recipients and processing regions.
- Conditions for support personnel access.
- Retention of primary records, logs, queues, and backups.
- How deletion/restriction requests are received.
- How API, model, and feature changes are deployed.
- When prior approval must be sought before acting.

### 20.1. Good Examples vs. Vague Examples

| Vague | More Specific |
| --- | --- |
| “May process data to improve services” | “Send transactional emails designated by the controller; do not use content/recipients for proprietary advertising within the scope of the agreement” |
| “May retain necessary data” | “Apply approved retention criteria for payloads, delivery logs, and backups, and other obligations with valid legal basis” |
| “May engage partners” | “Subprocessors are subject to authorization/notification workflows, scope limits, flow-down, and objection rights under applicable conditions” |
| “Supports data deletion” | “Provides API/ticket workflow, data scope, confirmation milestones, exceptions, and evidence for controller reconciliation” |
| “Support has access” | “Only with an active case, assigned personnel, data/action/time limits, and appropriate auditing” |
| “AI may use data” | “Define inference/logging/training, recipients, and configuration per the assessed tier” |

### 20.2. Do Not Turn Contracts into Unimplementable Documents

A “zero data storage” clause when the real architecture requires temporary queues, transaction logs, or backups must be evaluated to **accurately specify permitted components and retention periods**, rather than concealing their existence.

## 21. Audit Rights and Vendor Evidence

A monitoring program does not require arbitrary access to every partner system, but must have **proportionate ways to gather evidence** under contract and law:

- Description of applied controls and configurations.
- Relevant audit/certification reports, scopes, and exceptions.
- Verification of retention, logging, and training settings.
- Subprocessor register and changes.
- Evidence of support access and JIT/PAM controls.
- Payload send/receive test results in simulated environments.
- Incident reports when applicable under agreed terms.
- Results of handling data subject rights and deletion requests.
- Remediation records for open findings.
- Termination and data deletion/return plans.

### 21.1. Certification Reports Are Not Complete Conclusions

A certification may:
- Cover only specific products or regions.
- Exclude auxiliary AI services.
- Not address secondary data reuse purposes.
- Not reflect the customer's specific configuration.
- Contain exceptions or cover an outdated audit period.

Read the **scope**, dates, findings, deployment conditions, and verify in practice.

### 21.2. Open Findings Must Not Be Closed by a Checkbox

If a vendor has not proven that sensitive data were removed from exports or that support permissions are controlled, the program needs an **owner, deadline, interim controls, and authorized risk decision**. Do not mark “compliant” merely because a summary report exists.

## 22. Essential Technical Measures in Processor Relationships

### 22.1. Minimize Data Before Transfer

- DTOs or field allowlists.
- Separate purposes and endpoints.
- Masking/tokenization where appropriate.
- Restrict free text containing unnecessary content.
- Never send credentials, OTPs, or secrets.
- Limit files/attachments and URLs.
- Check for third-party personal data.

### 22.2. Protect Data During Processing

- TLS and protected communication channels.
- Role/tenant/case-based authorization.
- Environment separation and workload identities.
- Encryption at rest where appropriate and key management.
- Restrict cloud/admin/support access.
- Audit access and configuration changes.
- Control logs, tracing, backups, and exports.
- Security testing and anomaly detection.

### 22.3. Lifecycle Controls

- Retention by purpose and system.
- Handling historical data, queues, and caches.
- Halting processing when conditions change.
- Workflows to fulfill data subject rights.
- Deletion/return policies upon termination.
- Verifying that backups/restores do not re-enable invalid permissions or deleted data.

### 22.4. Security Does Not Replace Privacy

A well-secured processor can still **retain data too long or use them for unauthorized purposes**. Conversely, a valid purpose does not waive security requirements across the lifecycle.

## 23. Vendor Support Personnel Access

A processor may need to intervene during incidents. Do not grant permanent `support_superuser` access across all learner data merely because the vendor promises security.

### 23.1. A Risk-Reducing Support Mechanism

1. Require a specific ticket/case and justification.
2. Verify personnel identity, contract, and active authorization.
3. Specify tenant, dataset, fields, and actions.
4. Prefer redacted metadata/logs or synthetic data.
5. Grant JIT/just-enough-access with TTL and automatic revocation.
6. Log the real actor in audit trails—never impersonate users.
7. Separate export, IAM management, and content-reading permissions.
8. Require escalation for sensitive or children's data.
9. Revoke, verify effective removal, and handle post-case copies.
10. Periodically review vendor and subprocessor access based on risk.

### 23.2. Infrastructure Bypass Paths

Even if a vendor lacks API read permissions, cloud/DB admins might clone disks, read backups, or use secrets to reach the data plane. Examine **indirect access paths**, not only UI role labels.

### 23.3. Never Let a Vendor AI Agent Self-Escalate

If an AI support system receives untrusted ticket content and has broad data-reading tools, prompt injection can exploit it. Tool permissions must be enforced in the backend, and ticket content must never become system commands.

## 24. Cross-Border Data Transfer Handling

When vendors or subprocessors span multiple regions, distinguish:

- Primary data **storage location**.
- Actual **processing location** and compute infrastructure.
- **Locations from which support staff access data remotely**.
- **Backup and disaster recovery regions**.
- **Locations where logs, analytics, or AI prompts are received/stored**.
- **Locations of onward recipients**.
- **Contracting legal entity** versus technical operations location.

### 24.1. Do Not Equate “Region in Dashboard” with All Processing

Selecting a data center in country A **does not prove** that support, telemetry, backups, subprocessors, and AI models all process solely in A. Check configurations and service-specific documentation/terms.

### 24.2. Transfer Assessments Are a Separate Stream

Where required by law, you may need to examine:
- Conditions for data transfers.
- Legally recognized safeguards/transfer mechanisms.
- Required notices or procedures.
- Related assessments and documentation.
- Technical protective measures and access capabilities.
- Onward recipient/subprocessor chains.
- Data subject rights and enforceability after transfer.

Do not apply GDPR mechanisms like SCCs by default to **every data flow globally**, nor assume signing a DPA automatically resolves all transfer requirements.

## 25. Managing the Processor Registry

A **processor/vendor registry** helps an organization answer “Who is receiving and processing personal data, under what role and conditions?” without hunting through email threads for contracts.

### 25.1. Recommended Attributes

| Group | Example Fields | Goal |
| --- | --- | --- |
| Vendor identity | `vendor_id`, legal entity, service, owner | Avoid confusing brand names with legal entities |
| Flow-level role | `processing_activity_id`, role, role_assessment_ref | Avoid assigning one label to all processing |
| Purpose | `purpose_id`, documented instructions | Align activities and conditions |
| Data | data categories, data subjects, sensitive flags | Bound scope and risk |
| Onward recipients | subprocessor refs, remote access | Inventory the chain |
| Regions | processing/storage/support regions | Assess cross-border flows |
| Contract | DPA/contract version, effective scope | Know which terms currently apply |
| Safeguards | controls, IAM, retention, incident | Assign verification |
| Rights | DSAR contacts, deletion mechanism | Route and verify requests |
| Changes | last review, next review, events | Detect drift |
| Termination | exit plan, deletion/return evidence | Prevent unowned residual data |

### 25.2. Example YAML for an Activity

```yaml
vendor_id: VENDOR-MESSAGE-EXAMPLE
vendor_service: transactional_email_delivery
activity_id: SEND_ACCOUNT_RECOVERY_EMAIL
relationship:
  role_for_this_activity: processor_candidate
  controller_ref: LEARNING_PLATFORM
  assessment_ref: ROLE-ASSESSMENT-EMAIL-001
purpose:
  id: ACCOUNT_RECOVERY
  authorized_operations:
    - receive_delivery_request
    - send_message
    - report_delivery_status
data:
  allowed_fields:
    - destination_email
    - template_ref
    - expiring_message_payload
  prohibited_fields:
    - health_notes
    - academic_scores
    - full_user_profile
  subject_categories:
    - learner
scope:
  environments:
    - production
  processing_regions:
    - region_under_review
  subprocessors:
    - subprocessor_ref_pending_verification
governance:
  instruction_ref: INSTR-EMAIL-001
  contract_ref: CONTRACT-EMAIL-001
  retention_ref: RETENTION-EMAIL-001
  rights_contact_ref: PRIVACY-VENDOR-CHANNEL
  incident_channel_ref: SECURITY-VENDOR-CHANNEL
  processing_approved: false
  next_review_trigger:
    - new_purpose
    - new_data_field
    - new_subprocessor
    - new_region
    - retention_change
    - ai_training_feature
```

**This is a synthetic example, not a real vendor.** `processing_approved: false` and pending region/subprocessor verification mean the activity **must not be enabled solely based on this YAML file**. A registry does not replace contracts, legal assessments, or runtime verification.

### 25.3. Separate Readiness States Explicitly

A `contract_signed=true` row is not enough; a contract may be signed while:
- Processing conditions are not yet established.
- Training features have not been checked.
- A new subprocessor has not been assessed.
- Extra data are sent via an SDK.
- Retention still uses an unsuitable default setting.

**Mark ready only when all mandatory conditions for the specific activity have been met and verified.**

## 26. From Vendor Registry to Deployment Approval Gates

A service should transition to **permitted to process real data** only when applicable conditions have been verified and an owner has made the decision.

### 26.1. Useful Gates

1. **Role gate:** Determine each party's role per activity, recording rationale and boundaries.
2. **Purpose gate:** Specific purpose, necessity, and legal conditions assessed.
3. **Transparency gate:** Necessary notice/choice content prepared within scope.
4. **Contract gate:** Appropriate processing, sharing, transfer, and rights terms in force.
5. **Vendor gate:** Risk/security and subprocessor assessments completed.
6. **Technical gate:** Only approved fields sent; logs/SDK/API and permissions tested.
7. **Retention gate:** Retention periods, copies, logs, backups, and deletion/return known.
8. **Rights gate:** Individual rights fulfillment and downstream verification established.
9. **Release gate:** Rollback/kill switch and post-rollout drift detection in place.

These gates do not require nine separate meetings; they can integrate into the release pipeline. However, **each condition must have a result and evidence**, never collapsing into a generic unexplained checkbox.

### 26.2. Distinguish Three States

| State | Meaning | Implication |
| --- | --- | --- |
| **Assessed** | Record exists and is being or has been analyzed | Does not yet mean data can be sent |
| **Approved** | Authorized decision-maker accepts scope and conditions | May still depend on configuration, tests, or effective date |
| **Deployed and verified** | Actual flow meets approved conditions | Supported by operational evidence and monitoring |

When a material condition changes, the system must **re-assess** rather than keeping an approval valid indefinitely.

## 27. Purpose-Scoped Data Contract Template

A **data contract** is a technical/business specification between sending and receiving systems. It complements a DPA; it **does not replace a legal contract**.

Example JSON for a transactional email flow:

```json
{
  "contract_id": "DATA-CONTRACT-ACCOUNT-RECOVERY-v2",
  "activity_id": "SEND_ACCOUNT_RECOVERY_EMAIL",
  "sender_role_ref": "LEARNING_PLATFORM_CONTROLLER",
  "receiver_role_assessment_ref": "ASSESS-PROCESSOR-EMAIL",
  "purpose_id": "ACCOUNT_RECOVERY",
  "schema_version": 2,
  "allowed_fields": [
    "destination_email",
    "template_ref",
    "one_time_content_ref"
  ],
  "prohibited_fields": [
    "full_user_profile",
    "academic_scores",
    "health_notes",
    "analytics_history"
  ],
  "allowed_operations": [
    "send_transactional_message",
    "report_delivery_status"
  ],
  "allow_reuse_for_marketing": false,
  "allow_reuse_for_ai_training": false,
  "retention_policy_ref": "RETENTION-EMAIL-v2",
  "processor_instruction_ref": "INSTRUCTION-EMAIL-v2",
  "processor_state": "approved_for_scoped_activity",
  "change_control": "review_before_new_field_or_purpose"
}
```

These IDs are illustrative. `allow_reuse_for_ai_training: false` only holds value when **contract terms, vendor settings, and actual operations** enforce it. A flag in internal metadata does not bind an external system on its own.

### 27.1. Why Schema Alone Is Not Enough

An event containing only the three allowed fields can still:
- Be sent when processing conditions are no longer met.
- Be sent to the wrong person's address.
- Be retained by the vendor past the retention limit.
- Be used for a new purpose.
- Be logged with sensitive metadata.
- Reach an unassessed subprocessor.
- Be processed outside expected regions.

Therefore, **schema, purpose, rights state, recipients, and lifecycle** must be combined.

## 28. JavaScript Example Sending Only Scoped Data

The following example illustrates a **server-side data minimization and transfer gate**. Legal assessment, current rights state, provider configuration, and actual operations must be handled by their respective layers.

```javascript
function buildApprovedDeliveryRequest({
  actorContext,
  recipient,
  message,
  vendorState,
  purposeState
}) {
  const deny = (reason) => ({ ok: false, reason });

  if (actorContext?.trustedWorkflow !== "ACCOUNT_RECOVERY") {
    return deny("UNTRUSTED_WORKFLOW");
  }

  if (vendorState?.activityApproved !== true ||
      vendorState?.roleAssessmentComplete !== true ||
      vendorState?.contractCurrent !== true) {
    return deny("VENDOR_NOT_READY");
  }

  if (purposeState?.conditionsSatisfied !== true ||
      purposeState?.restrictionBlocksProcessing === true) {
    return deny("PURPOSE_NOT_ALLOWED");
  }

  if (typeof recipient?.email !== "string" ||
      recipient.email.length > 254 ||
      !recipient.email.includes("@")) {
    return deny("INVALID_DESTINATION");
  }

  const approvedTemplates = new Set([
    "account-recovery-v2",
    "account-security-alert-v1"
  ]);

  if (!approvedTemplates.has(message?.templateRef)) {
    return deny("TEMPLATE_NOT_ALLOWED");
  }

  if (typeof message?.oneTimeContentRef !== "string" ||
      message.oneTimeContentRef.length > 128) {
    return deny("INVALID_CONTENT_REF");
  }

  // Do not spread {...recipient}, {...message}, or the entire user profile.
  return {
    ok: true,
    activityId: "SEND_ACCOUNT_RECOVERY_EMAIL",
    payload: {
      destination_email: recipient.email,
      template_ref: message.templateRef,
      one_time_content_ref: message.oneTimeContentRef
    }
  };
}
```

### 28.1. Limitations and Additional Conditions

- The code checks only **assumed conditions verified by trusted sources**.
- The email check here **is not full validation**; production systems require comprehensive validation and business rules.
- `conditionsSatisfied` does not itself prove legal basis or legal permissions.
- Verify **account ownership** and that the workflow initiator is authorized.
- If the payload references confidential content, protect reference lookup and transmission, expiration, and replay.
- Providers, API gateways, and observability tools **must not over-log raw bodies or tokens**.
- Implement idempotency, retries, and fresh-state checks when jobs execute late.
- Verify runtime versions and actual vendor settings before production.
- Do not treat this snippet as a production-ready solution or evidence of legal compliance.

### 28.2. Blocking Data Before Sending Matters More Than Deleting Later

Once `full_user_profile` has been transmitted to a vendor, stopping internal use **cannot recall data already delivered to the recipient**. Minimizing at the source reduces risk as well as downstream deletion and investigation burden.

## 29. Data Control Gates in Synchronous APIs and Asynchronous Events

Direct API calls and queued jobs carry distinct risks.

### 29.1. Synchronous

- Requests pass through authn/authz/purpose checks.
- Schema permits only exact fields, sizes, and formats.
- Vendor destination is on the approved registry.
- Payload carries no other tenant's or user's information.
- API timeouts and errors do not leak raw bodies into logs.
- Purpose decisions are never self-asserted by the client.

### 29.2. Asynchronous

- An event may be created while permissions/consent are valid, yet **dispatched after the state changes**.
- Queues may retain data copies for extended periods.
- Retry jobs may resend duplicates and create redundant records.
- Dead-letter queues (DLQs) may hold sensitive content.
- Consumers may use stale vendor configs or halted purposes.
- A vendor webhook may return excess data or another person's data.

### 29.3. Appropriate Checkpoints

```mermaid
flowchart LR
    A["Valid workflow"] --> B["Check purpose/rights at source"]
    B --> C["Allowlist + payload minimization"]
    C --> D["Queue with bounded retention and controls"]
    D --> E["Consumer checks conditions at send time"]
    E --> F{"Vendor/destination still permitted?"}
    F -- "No" --> G["Halt, remove from queue/investigate per policy"]
    F -- "Yes" --> H["Vendor API"]
    H --> I["ACK / status / data-minimized audit"]
```

**There is no one-size-fits-all rule** requiring purging every queue immediately on every permission change. Handling depends on purpose, legal conditions, and data, but systems must be designed **not to continue activities that are no longer eligible**.

### 29.4. Never Trust an “Approved” Header from the Browser

`X-Purpose-Approved: true` sent by a browser is not an authoritative source. The backend must bind workflows and trusted states, and the vendor must act strictly on valid instructions.

## 30. Receiving Data Back from a Processor

Flows are not one-way. A processor may return:
- Email delivery status.
- Ticket classification results.
- Transformed files.
- Analytics records.
- AI prediction scores.
- Incident reports or logs.
- Deletion request execution results.

### 30.1. Outputs Can Also Be Personal Data

A “dropout risk” score or behavioral label linked to a learner must still be inventoried as **derived data relating to an individual**, even if inputs were tokenized.

### 30.2. Do Not Expand Purpose Merely Because a Vendor Returns Extra Attributes

If a vendor returns `marketing_segment` in its response while the workflow purpose only needs `delivery_status`, do not store and use that segment.

### 30.3. Validate Inbound Data

- Verify origin, signature/authority, and schema.
- Accept and store only fields serving the activity.
- Reconcile tenant, subject, and correlation IDs.
- Enforce idempotency, replay protection, and late-arrival handling.
- Do not log raw error responses wholesale.
- Assess newly inferred data before using them.
- Handle out-of-scope received data in a controlled manner.

A processor **may not independently decide all uses of outputs** merely because it generated them; roles and conditions must be assessed per activity.

## 31. Transparency: Notifying Individuals About Recipients

Privacy notices must be designed under applicable law so individuals understand:
- What categories of data are processed.
- Primary purposes and applicable conditions.
- Recipients or categories of recipients to disclose.
- Relevant vendor types or data transfers.
- Retention periods or criteria.
- Rights and contact methods.
- Material updates when actual processing changes.

### 31.1. Do Not Equate “Notice Provided” with “Consent Given”

A user viewing a privacy notice has not consented to a purpose **that actually requires consent**. Conversely, not every processor-related activity relies on consent as its legal basis. You must **establish the conditions of the specific activity**.

### 31.2. Flow-Level Transparency

The same vendor may be used for:
- Recovery emails.
- Marketing.
- Engagement analytics.
- Behavioral prediction.

Avoid lumping everything under “business support service providers” if that phrasing fails to help individuals understand **actual purposes and impacts** under applicable obligations.

### 31.3. Notice Version Management

When subprocessors, regions, data, or purposes change, assess:
- Is this a material change for individuals?
- Is an updated notice, advance notification, or choice mechanism needed?
- Publication date, effective date, affected user scope?
- Content across languages and channels?
- Are prior notice versions archived to explain previously collected data?
- Have technical systems switched over in sync and been verified?

**Never use today's notice update to retroactively validate past processing.**

## 32. Processing Conditions and Consent with Vendors

### 32.1. Engaging a Processor Does Not Create New Legal Grounds

If the platform uses email to send core notifications under established conditions, hiring an email service does not automatically turn the activity into another purpose. However, when the vendor **uses those emails for its own marketing**, that is a separate activity requiring **independent assessment**.

### 32.2. Distinguish Key Statements

- **“I accept the Terms of Service.”** Does not automatically mean consenting to all processing purposes.
- **“The vendor has API access.”** Technical authorization, not a legal basis for processing personal data.
- **“The DPA is signed.”** A governance instrument allocating obligations, not a substitute for necessity/purpose or individual notice.
- **“The user granted camera/location permission.”** An OS/browser technical layer, not permission for a vendor to reuse data for new purposes.
- **“The organization offers an analytics toggle.”** Check wording, state, and scope when the activity relies on consent.

### 32.3. Purpose-Specific Consent

If optional analytics requires consent under the applicable regime, track **purpose, presented notice text, status, timestamp, and withdrawal mechanism**. Never carry `granted` from purpose A over to purpose B merely because both use the same vendor.

### 32.4. Children's Data and Representatives

For children's or vulnerable groups' data, sharing with a processor may require **dedicated design**, age-appropriate transparency, vendor restrictions, profiling controls, and verification of representative authority under specific laws. Do not assume a representative always has authority for every purpose.

## 33. Supporting Data Subject Rights Across the Processor Chain

An individual may request access, rectification, erasure, restriction, objection, withdrawal of consent, or other rights **within the scope of applicable law**.

### 33.1. Operational Questions

1. Who receives the request and performs appropriate identity verification?
2. Who is responsible for deciding and responding per role and law?
3. What tools, data, and evidence must the processor **provide in support**?
4. Do any subprocessors hold copies?
5. Are there logs, caches, backups, derived data, or model artifacts?
6. What are the statutory/contractual timelines and exceptions?
7. How do you know **actual execution occurred**?
8. If deletion is partial, how must the exact scope be explained?

### 33.2. Processors Should Not Decide Every Request on the Controller's Behalf

When receiving a direct request from a data subject, a processor must act **per statutory obligations and valid workflows**; in many relationships it must forward to or coordinate with the controller rather than arbitrarily deleting data or disclosing records to an unverified requester.

### 33.3. Never Promise “Deleted” Upon Dispatching an API Request

Distinguish clearly:
- Request recorded.
- Forwarded to vendor/subprocessor.
- Vendor reported completion.
- **Required evidence reconciled**.
- Any valid retention exceptions still applying and what scope remains undeleted.

### 33.4. Outputs and AI Copies

A record summarized in a ticket, embedded in a vector store, or scored in a feature store may still relate to an individual. Inventory lineage and assess individual rights over **derived data**, not only source tables.

## 34. Retention and Deletion at Vendors

### 34.1. A Vendor Has Multiple Storage Layers

| Layer | Example | Questions to Ask |
| --- | --- | --- |
| Production data | Ticket tables/transaction payloads | When does need end; how is deletion executed? |
| Cache | API results or support pages | Does it expire and invalidate when rights change? |
| Queue/retry/DLQ | Failed dispatch events | How long held; any excess data? |
| Access/application logs | IPs, user IDs, errors | Any PII/secrets; retention and viewer permissions? |
| Analytics/BI extracts | Aggregated or individual-level files | Still identifiable or linkable? |
| Backups/snapshots | Recovery copies | Rotation cycle; restore handling? |
| Support exports | CSVs, screenshots, recordings | Owner, TTL, and revocation mechanism? |
| AI/training artifacts | Prompts, outputs, embeddings, model state | Linkable to individuals; retained or reused? |
| Subprocessor copies | External storage/logging/CRM | Who is accountable for reconciliation? |

### 34.2. Do Not Treat “Delete API Returned 200” as Deleted Everywhere

An API may delete an active record while leaving backups or copies untouched. Specify **scope, criteria, execution deadlines, and evidence** per layer under applicable law and contract.

### 34.3. Vendor Exit Procedure

Upon termination:
1. Halt new data flows.
2. Identify relevant data, systems, and subprocessors.
3. Return required data securely within scope.
4. Delete or de-identify data no longer permitted to be held.
5. Record valid retention exceptions and restrict processing.
6. Revoke API keys, support accounts, IAM, VPN, and remote access.
7. Reconcile exports, backups, and subprocessor access where appropriate.
8. Obtain evidence/records per applicable obligations.
9. Update registries and notices as needed.
10. Test that replacement services do not continue sending to old endpoints.

### 34.4. Do Not Delete Copies Immediately Regardless of Law

Certain data may need to be retained for legal obligations or valid disputes. Avoid promising unconditional deletion when doing so violates applicable duties; **segregate retention purpose, scope, duration, and access restrictions**.

## 35. When a Processor Experiences a Data Incident

A processor may:
- Leak a data-access token.
- Misdeliver an email to another recipient.
- Suffer ransomware encryption.
- Allow staff to view another tenant's data.
- Expose prompts and ticket contents in logs.
- Have a subprocessor misconfigure object storage.
- Transmit out-of-scope analytics events.
- Fail to delete data within committed timeframes.

### 35.1. Matters Requiring Coordination

- Event detection and triage.
- Restricting affected access and data transmission.
- Appropriate evidence preservation.
- Identifying activities, individuals, data fields, timeframes, and recipients.
- Assessing privacy risk and legal obligations.
- Communicating/coordinating across responsible parties.
- Handling rights and assisting affected individuals if needed.
- Remediation at processor and subprocessors.
- Verifying fixes and preventing recurrence.

### 35.2. Distinguish Processor-to-Controller Notice from External Notification

Under GDPR, when a **processor becomes aware of a personal data breach**, it must notify the controller **without undue delay** under Article 33(2); whether the controller must notify a supervisory authority or affected individuals is a **separate assessment step**. Other legal regimes may require different content, timelines, and notifiers.

Never treat a **72-hour mark** as applying identically and directly to every processor incident, every entity, and every country.

### 35.3. Incidents Do Not Require a Hacker

A vendor **intentionally using technically accessible data for an unauthorized purpose**, or an employee downloading unnecessary files, can be a major privacy incident even without malware. Assess and handle by substance rather than waiting only for security alerts.

## 36. Sample Audit Event for Outbound Data Flows

An audit event should not contain full user profiles or tokens. Only metadata needed for investigation:

```json
{
  "event_id": "PROCESSOR-DISCLOSURE-EVT-001",
  "occurred_at": "2026-12-04T02:30:00Z",
  "activity_id": "SEND_ACCOUNT_RECOVERY_EMAIL",
  "vendor_id": "VENDOR-MESSAGE-EXAMPLE",
  "sender_system": "identity_service",
  "purpose_id": "ACCOUNT_RECOVERY",
  "instruction_ref": "INSTRUCTION-EMAIL-v2",
  "contract_ref": "DATA-CONTRACT-ACCOUNT-RECOVERY-v2",
  "schema_version": 2,
  "data_categories": ["contact_email", "transactional_message"],
  "recipient_scope_ref": "ACCOUNT-EXAMPLE-019",
  "authorized_destination_ref": "VENDOR-EMAIL-ENDPOINT-01",
  "decision": "allow",
  "delivery_state": "accepted",
  "correlation_id": "FLOW-EXAMPLE-041"
}
```

### 36.1. What Does This Event Prove?

It helps establish that **the system decided/dispatched an event for the corresponding purpose and endpoint**, depending on log integrity.

**It does not automatically prove**:
- That the user gave valid consent if consent was required.
- That data were deleted from the vendor.
- That no separate browser/SDK flow exists.
- That the endpoint did not forward data to subprocessors.
- That the vendor did not reuse the data.
- That contractual terms are legally compliant.
- That the entire payload contained only approved fields unless verified in practice.

### 36.2. Protecting Audit Logs

Audit records contain data about staff and data subjects. Limit permissions, purpose, and retention; protect integrity against unauthorized modification/deletion; and avoid logging extra fingerprints or IPs merely “for evidence” without concrete need.

## 37. Tracking Drift Between Approved and Actual Vendors

**Processor drift** is the divergence between assessed relationships/flows and actual processing behavior.

### 37.1. Drift Examples

| Approved Design | Emerging Behavior | Detection Method |
| --- | --- | --- |
| Send only template email/ID | API sends full user profile | Schema contract tests and synthetic payload inspection |
| No auxiliary analytics events | SDK auto-sends on app startup | Pre-condition network testing |
| Process only in assessed region | Logs/backups or support access from another region | Configuration, contract, data flow, vendor assurance |
| Do not use tickets for training | AI tool enables training/reuse feature | Terms version review, configuration checks, audits |
| No bulk export permission | Support role has bulk download button | Access testing and IAM review |
| Retention per approved schedule | Vendor keeps DLQs/exports past deadline | Evidence requests and sample verification |
| Assessed subprocessor A | Vendor adds B | Change notices and registry reconciliation |
| Process only tenant's tickets | Support tool views other tenants | Negative testing with synthetic data |
| Requested deletion completed | Warehouse/AI still holds copies | Lineage and downstream verification |

### 37.2. Pre- and Post-Deployment Monitoring

Before:
- Review schemas, endpoints, SDKs, contracts, and roles.
- Test payloads with synthetic data.
- Verify purposes/conditions prior to operation.
- Check support permissions, logs, and retention.
- Verify regions, subprocessors, and notice translations where needed.

After:
- Monitor SDK/API versions and new endpoints.
- Reconcile field counts and data categories.
- Review vendor permissions/access after changes.
- Test choice withdrawal/DSARs and offline edge cases.
- Review audit reports, incidents, and exceptions.
- Reconcile retention/deletion schedules and exit readiness.

### 37.3. Do Not Rely Entirely on Vendor Dashboards

A dashboard may show only aggregated events and **omit raw requests, logs, IPs, subprocessors, or support access**. Combine multiple evidence types rather than building false confidence from polished charts.

## 38. When Vendors or Subprocessors Change

Changes that typically require assessment:
- Adding processing purposes or independent vendor uses.
- Adding fields or data classifications.
- Changing AI logging/training settings.
- Adding subprocessors or shifting regions.
- Expanding remote support/admin permissions.
- Altering retention or deletion capabilities.
- Changing API/SDK endpoints or schemas.
- Adding data exports or identity merging.
- Restructuring legal entities or terms.
- Changing controller/processor role for an activity.

### 38.1. Do Not Just Skim “We Updated Our Policy” Emails

Check:
- Exact changes and affected scope.
- When terms take effect.
- Review/objection/termination rights under agreement or law.
- Whether legal conditions, transparency, and subject choice mechanisms are affected.
- Which system settings must be disabled, enabled, or adjusted.
- Whether previously collected data will be used under the new scope.
- Timelines and evidence for handling legacy data if discontinuing.

### 38.2. Change Release Gate

```mermaid
flowchart TD
    A["Vendor changes API, SDK, terms, subprocessor"] --> B["Register change and assess scope"]
    B --> C["Role/purpose/legal + privacy impact review"]
    C --> D["Reconcile contract, notice, rights, retention"]
    D --> E["Inspect config, schema, traffic, support access"]
    E --> F{"All mandatory conditions met?"}
    F -- "No" --> G["Keep affected flow in safe state / resolve blockers"]
    F -- "Yes" --> H["Approve scoped release"]
    H --> I["Deploy and verify at runtime"]
    I --> J["Monitor drift and reassess on change"]
    G --> C
```

**Reviewing a change does not always mean re-collecting consent.** Whether notice, renewed choice, or other measures are required depends on the **nature of the activity and applicable law**.

## 39. Privacy Impact Assessments for Vendors

A PIA/DPIA or equivalent assessment may need to be **screened or conducted** per regulation and risk level when:
- Children's or sensitive data are sent externally.
- Large-scale tracking or multi-source combining occurs.
- AI profiles individuals or supports decisions with significant effects.
- A vendor has direct access to production data.
- Complex subprocessor chains or cross-border flows exist.
- Rights execution or deletion of derived data is uncertain.
- Data are reused for purposes other than original collection.
- Potential harm is hard to reverse or permissions are overly broad.

### 39.1. Assessment Structure

1. **Purpose and necessity:** Is sending data truly necessary?
2. **Data flow:** Which fields, where, who receives, onward flows?
3. **Roles:** Who decides purposes/means and who processes on instructions?
4. **Law/conditions:** Transparency, rights, sensitive data, or regional issues?
5. **Impacts:** Identification, exposure, profiling, obstructed rights, erroneous decisions, loss of recipient control.
6. **Safeguards:** Minimization, scoping, encryption, contracts, PAM/JIT, audits, retention, deletion.
7. **Residual risk:** What remains unresolved and which owner decides?
8. **Verification:** Tests, vendor evidence, rights execution checks.
9. **Re-assessment triggers:** Schemas, SDKs, models, regions, subprocessors, purposes.
10. **Deployment decision:** Authorized approver, scope, and pre-enablement conditions.

### 39.2. Low Paper Risk Does Not Waive Obligations

A “risk score = low” table does not replace mandatory conditions under the applicable legal regime. Examine the **nature of processing** and real risks, especially in sensitive contexts.

### 39.3. Assessing Vendor Purpose Differs from Security Assessment

Data may be strongly encrypted yet used for unassessed model training or profiling. Verify **purposes, roles, rights, and processing conditions**—not just TLS, SOC reports, or penetration tests.

## 40. Assigning Responsibilities Between Organization and Vendor

**RACI** is a governance model: **R – Responsible** (executes), **A – Accountable** (final decision accountability in the process), **C – Consulted**, **I – Informed**. Internal RACI **does not alter the legal roles and obligations** of controllers, processors, or other parties under applicable law.

| Activity | Product/Data owner | Privacy/Legal | Security/Engineering | Procurement/Vendor mgmt | DPO if any | Authorized leadership |
| --- | --- | --- | --- | --- | --- | --- |
| Define purpose and data to outsource | R | C | C | I | C | A per model |
| Classify roles per activity | R | R | C | C | C/oversight | A per authority |
| Assess necessity/minimization | R | C | R | I | C | A per owner |
| Screen PIA/DPIA | R | R | C | C | C/oversight | A per workflow |
| Review DPA and sharing terms | C | R | C | R | C | A |
| Security/vendor due diligence | C | C | R | R | C | A per risk |
| Select schema/API, test payloads | R | C | R | C | I | A per owner |
| Assess new subprocessors and regions | C | R | R/C | R | C | A |
| Publish notices/choices when applicable | R | R | R/C | I | C | A |
| Handle subject rights via vendor | R | R/C | R | C | C | A per owner |
| Monitor retention, deletion, exit | R | C | R | R | C | A |
| Coordinate processor incidents | R | R | R | R | C | A |
| Monitor and periodically reassess | R | R/C | R | R | C | A |

### 40.1. Vendors Also Need Clear Owners and Contacts

On the vendor side, roles typically include:
- Contract relationship owner.
- Data processing and instructions contact.
- Security/incident team.
- Subprocessor management team.
- API, retention, and deletion engineering team.
- Authorized support personnel.
- Data subject rights contact.

Do not store only `sales@vendor` without secure/emergency channels and accountability mechanisms.

### 40.2. DPO Does Not Rubber-Stamp Every Purpose

Where a DPO is designated with oversight/advisory functions and statutory independence under applicable law, **do not turn the DPO into the decision-maker for all purposes** or use a DPO signature to replace authorized business accountability.

## 41. Operational Metrics for Processor Monitoring

| Metric | What It Helps Understand | Interpretation Trap |
| --- | --- | --- |
| % data flows with role assessment | Role classification coverage | A vendor-wide label can mask multiple roles |
| % vendors with clear owner and purpose | Accountability | Having a list of names without data flows is insufficient |
| % activities with appropriate contract/terms | Document governance | Signed contracts do not prove compliant runtime payloads |
| % flows with schema allowlist | Shared data reduction | Client SDKs may transmit outside audited APIs |
| % subprocessor changes assessed | Chain management capability | Unread emails are not reviews |
| % downstream rights requests verified | Rights fulfillment capability | `request_sent` is not `completed_verified` |
| Number of overdue vendor support permissions | Prolonged broad access | Must also consider cloud/DB and export paths |
| % deletion jobs on schedule/in scope | Retention effectiveness | Backups, logs, and subprocessors may lag |
| Count of out-of-schema transmissions | Drift detection | Must handle already-sent data, not just error counts |
| Number of unapproved endpoints/vendors | Shadow processors and integrations | Browser/mobile paths may go unseen |
| Number of overdue critical findings | Residual risk | Must not be closed with a checkbox |
| Exit readiness of critical vendors | Ability to offboard | Untested export/deletion cannot be trusted |

### 41.1. Distinguish Three Easily Confused Rates

- **Reviewed rate:** Someone looked at the file.
- **Actioned rate:** Decisions and remediation commands exist.
- **Verified rate:** Actual permissions, data, and configurations have been checked.

A program with `reviewed_rate=100%` but `verified_rate=40%` **cannot claim the rest is resolved**.

### 41.2. Monitoring Must Be Minimized

Do not collect detailed behavioral logs of individual vendor employees just to compute KPIs when **aggregates and appropriate audit metadata** suffice. Vendor monitoring itself processes personal data and requires purpose and retention limits.

## 42. Test Matrix for Processor Relationships

| Test | How to Execute with Synthetic Data | Expected Result |
| --- | --- | --- |
| Out-of-contract new field | Client sends extra `health_notes` | Excess data not forwarded; ingress logged if configured |
| Purpose mismatch | Marketing workflow calls transactional endpoint | Blocked or routed to separately assessed flow |
| Changed rights state | User withdraws relevant choice while event queued | Processing does not continue against current conditions |
| Cross-tenant payload | Send user ref not belonging to tenant | Blocked at server; not stored at vendor |
| SDK auto-send on startup | Open app in uneligible state | Auxiliary scoped flows do not initialize or transmit |
| Unapproved vendor | Switch endpoint to another vendor | Blocked by registry/policy |
| Subprocessor change | Vendor updates list | Triggers review; changes not assumed pre-approved |
| Unintended training/reuse enabled | AI tier config changes | Detected and blocked/assessed before real data |
| Support without ticket | Vendor staff opens profile | Denied |
| Support reads other tenant | Cross-tenant request | Denied and audited |
| Bulk export | Email-only token attempts export | Unauthorized |
| Secret in logs | Synthetic request with test token | Secret absent from logs and responses |
| Spoofed webhook | Invalid signature or sender | Rejected; no data written |
| Duplicate webhook | Same event ID via retry | No unintended duplicate business records |
| Delete request | Send deletion by synthetic ID | Scoped result and evidence produced |
| Overdue DLQ | Synthetic event stuck | Appropriate retention/handling criteria applied |
| Backup restore | Restore older snapshot with prior consent state | Does not reopen ineligible flows |
| Vendor support from new region | Remote config/staff change | Triggers assessment obligation if relevant |
| Contract termination | Revoke token and endpoint | No further send/receive; stored data reconciled |
| Historical data query | Ask what data were sent on day X | Activity, role, version, and recipients traceable |

### 42.1. Positive and Negative Tests

- **Positive tests:** Valid, minimized flows still function properly.
- **Negative tests:** Out-of-purpose flows, out-of-schema data, wrong tenants, unapproved vendors, or expired permissions are blocked.
- **Regression tests:** SDK upgrades, API edits, backend changes, subprocessor changes, or restores do not break controls.

Never send real personal data to an unapproved endpoint just to prove a test blocked it. Use synthetic data and controlled environments.

### 42.2. Testing Does Not Replace Role Assessment

Two systems can exchange valid payloads over strong encryption while the recipient uses the data for an unassessed independent purpose. Combine **technical tests with contractual and operational reviews**.

## 43. Practical Scenario 1: Support SaaS Containing Children's Information

### 43.1. Context

A learning platform deploys a customer support SaaS. Tickets may contain learner names, grades, assignment photos, and parent notes. The proposed integration sends the entire `user_profile`, full learning history, and multiple attachments to the SaaS.

### 43.2. Analysis

**Business purpose:** Receive and resolve support requests.

**Role questions:** Does the platform determine ticket-processing purposes, or does the SaaS determine other purposes independently? Are there AI training or proprietary analytics features? Assess each activity.

**Risks:** Younger learners' data may appear in tickets unnecessarily; vendor support and subprocessors may hold overly broad access; long copy retention or out-of-purpose sharing.

### 43.3. Proposed Design

1. Do not send the full `user_profile`; build ticket-specific DTOs.
2. Send only account ref, error state, and minimal content.
3. Redact sensitive information in images/files where feasible and appropriate.
4. Warn users on forms not to submit unnecessary information.
5. Bind tickets to tenant, subject, and assigned support staff.
6. Restrict vendor support access by case/TTL with auditing.
7. Review AI summarization/training features under separate purposes.
8. Define retention, backups, subprocessors, and deletion mechanisms.
9. Run PIA/DPIA screening per scope and risk.
10. Test payloads, logs, and deletion requests with synthetic profiles before release.

### 43.4. Conclusion

The SaaS may act as processor for **handling tickets under instructions**, but secondary activities must not be assumed to fall automatically under the same scope. Minimizing before transmission reduces both **children's data risk and rights-execution costs**.

## 44. Practical Scenario 2: AI Tool Seeking to Use Tickets for Training

### 44.1. Context

The support team integrates an AI API to summarize tickets. Updated provider terms state they may use inputs/outputs to “improve model quality” under certain configurations or service tiers.

### 44.2. False Assumptions to Avoid

- “All AI providers are always processors.”
- “Turning off history in the UI stops all logging/training.”
- “Having a DPA permits using data for any purpose.”
- “The prompt only contains a learner ID, so it must be anonymous.”
- “The vendor promised no training, so there is no need to check configs, backups, and subprocessors.”

### 44.3. Handling Approach

| Aspect | Action |
| --- | --- |
| Purpose | Separate **summarization inference** from **training/improvement** |
| Role | Assess the provider per activity and current terms |
| Data | Reduce/strip sensitive content; use synthetic data in testing |
| Processing conditions | Assess legal basis, transparency, and choice where applicable |
| Contract | Clarify documented instructions, retention, reuse, subprocessors |
| Technical | Control model/tier, logging, endpoints, outputs, and tool scopes |
| Privacy impact | Screen risks of profiling, children's data, and third-party data |
| Rights | Can copies or derived data be located, deleted, or restricted appropriately? |
| Release | Enable only eligible features; maintain kill switch and audits |

### 44.4. Conclusion

**Permission to use AI to summarize tickets does not grant permission to train commercial models on those tickets.** Independently determined vendor purposes must also be identified and governed.

## 45. Practical Scenario 3: Multi-Role Payment Provider

### 45.1. Context

A course-selling platform uses a payment service. Product teams call the vendor “processor for all data.” Yet the contract describes the payment provider performing anti-fraud and regulatory reporting duties under its own rules.

### 45.2. Activity-by-Activity Analysis

1. **Order creation:** Who determines account data and course-selling purposes?
2. **Payment initiation:** Which fields does the recipient need to execute payment?
3. **Fraud control:** Which party determines the rules, purposes, and obligations?
4. **Transaction record retention:** What independent obligations, periods, and recipients exist?
5. **Marketing:** Is payment data used for separate advertising purposes?
6. **Refunds/disputes:** Who has rights to provide, update, and retain data?

### 45.3. Decisions to Record

- Roles per activity, not a single vendor label.
- Data flows, legal entities, and onward recipients.
- Notice and personal data protection conditions.
- Limits on data the platform receives/stores: **transaction ID and status** may suffice instead of payment details.
- Rights, retention, incident, and coordination duties.
- Mechanisms to monitor changes in terms or downstream payment providers.

### 45.4. Conclusion

**A “processor” title in a contract must not obscure a payment provider's independent purposes and obligations where they exist.** Determine roles per flow and applicable law.

## 46. Practical Scenario 4: Analytics SDK Sending Data Outside Purpose

### 46.1. Context

The learning platform enables a “learner experience measurement” SDK. The configuration sends device ID, app open time, active course, and several profile fields. The SDK initializes on app launch and transmits directly to the vendor's domain.

### 46.2. Risks

- Automatic collection **does not pass through the backend**.
- Certain courses or behaviors may reveal sensitive information.
- Device IDs allow cross-session behavioral linking.
- Events reach the vendor before required processing/choice conditions are enforced.
- Vendor terms may allow proprietary data reuse.
- Offline queues may send stale events after a user changes preferences.

### 46.3. Remediation

1. Inspect network traffic on app launch, before and after relevant choices.
2. Separate **optional analytics** from core learning functionality.
3. Determine vendor roles for **platform reporting** versus any proprietary purposes.
4. Do not initialize or collect when required conditions are unmet.
5. Transmit only genuinely necessary events and allowlisted fields.
6. Check IDs, retention, deletion rights, training, and subprocessors.
7. Test offline queues and rights-state synchronization.
8. Bind releases/SDK versions to assessments and tests.
9. Assess historical data use if out-of-scope transmission occurred.
10. Maintain feature kill switches and remediation paths.

### 46.4. Conclusion

**An SDK is not “first-party” merely because it is embedded in your app.** Inventory direct data paths, roles, and actual vendor operations.

## 47. Practical Scenario 5: New Subprocessor in Another Region

### 47.1. Context

A ticketing service vendor announces it will add a log-processing subprocessor in another region. The organization selected a primary storage region in the contract and assumed all data “stay in-country.”

### 47.2. Questions to Answer

- What is inside the logs? PII, IPs, tokens, ticket contents, or contact metadata?
- Does the new subprocessor receive raw logs or only minimized metrics?
- In which regions are data stored, processed, and accessed?
- What authorization/review mechanisms for onward processors exist in the agreement?
- Are cross-border transfer requirements or supplementary assessments triggered?
- Which notices, choices, or documents need updating under real conditions?
- If the organization rejects the change, can it **block the flow, alter config, or exit the service**?
- How is legacy data at the prior region/subprocessor handled?

### 47.3. Plan

1. Open a change request for the new scope.
2. Review roles and subprocessor contract/authorization terms.
3. Inspect data flows/logs and actual technical locations.
4. Check legal obligations for the regions involved.
5. Evaluate minimizing data or disabling unnecessary logs.
6. Record authorized sign-off before enabling flows needing new conditions.
7. Test, verify, and update the registry.
8. Monitor rights, retention, and existing data.

**Lesson:** “Primary data region” **is not proof** of where all processing, support, and backups occur.

## 48. Practical Scenario 6: Processor Incident Revealing Data Reuse

### 48.1. Context

A CRM provider discovers a compromised support account and unauthorized ticket access. Subsequent investigation reveals an AI feature at the vendor had also been copying ticket contents into an analytics store outside the agreement.

### 48.2. Two Issues to Separate

- **Unauthorized access incident:** Who viewed data, when, scope, and exposure?
- **Out-of-instruction/purpose processing:** Where did the AI feature use content, since when, by which party, and do copies or derived data exist?

Merely reporting “we rotated the support account password” is insufficient.

### 48.3. Coordination Workflow

```mermaid
flowchart TD
    A["Vendor detects incident or purpose misuse"] --> B["Contain access/data flow and preserve evidence"]
    B --> C["Notify and coordinate with responsible party per law/agreement"]
    C --> D["Classify data, individuals, timeframe, subprocessors"]
    D --> E["Assess notification duties, rights, and measures"]
    E --> F["Handle copies, accounts, AI artifacts, and remediate"]
    F --> G["Verify outcomes; update contracts and controls"]
    G --> H["Close finding with sufficient evidence; monitor residual risk"]
```

### 48.4. Evidence to Request Within Appropriate Limits

- Detection timestamp and activity timeline.
- Access paths, permissions, and how abuse occurred.
- Affected data categories and individuals.
- Involved vendors/subprocessors.
- How data were exported or used for AI.
- Containment, deletion/minimization actions, and verification status.
- Capability to provide information and support rights.
- Root cause and preventive controls.

### 48.5. Conclusion

Distinguishing **security breaches** from **out-of-purpose/instruction processing** avoids overlooking privacy duties. Both can occur simultaneously and require corresponding measures.

## 49. Phased Plan for Building Processor Governance

A team without full vendor governance can progress in four phases based on resources and risk:

### 49.1. Phase A: Identify Flows and Roles

- Inventory systems sending data externally: APIs, cloud, SDKs, SaaS, AI, logs.
- Identify recipients holding sensitive or high-volume personal data.
- Assign owners, purposes, data categories, regions, and contracts.
- Perform initial **activity-based** role classification.
- Triage unowned flows, unclear purposes, or missing conditions.

**Output:** Actual data map and prioritized gap list.

### 49.2. Phase B: Contracts and Minimum Controls

- Review roles and DPAs/sharing terms.
- Design API schema allowlists.
- Restrict support permissions, service accounts, and exports.
- Define subprocessors, transfers, retention, and DSARs.
- Conduct due diligence on high-risk vendors.
- Put approval gates in place for new data flows.

**Output:** Priority flows have documented instructions, owners, and verified baseline safeguards.

### 49.3. Phase C: Automation and Evidence

- Use a versioned registry connected to change requests.
- Tie SDK/API releases to vendor assessments.
- Test field-level payloads and third-party traffic.
- Generate purpose- and destination-scoped audit metadata.
- Integrate subject rights, deletion, and vendor ticketing.
- Track exceptions and remediation verification.

**Output:** Policy can be reconciled against runtime behavior at key technical checkpoints.

### 49.4. Phase D: Continuous Improvement and Exit Readiness

- Review on risk or change triggers, not solely on fixed schedules.
- Audit significant break-glass/remote support usage.
- Verify data handling across choice withdrawal, deletion, rollback, and restore.
- Rehearse offboarding for critical vendors.
- Fix root causes in schemas, architecture, and role design to prevent recurring drift.
- Periodically review changing contracts and AI features.

**Output:** A governance program that can demonstrate **what is verified, what remains open, and who is accountable**.

## 50. Checklist: When Engaging External Parties to Process Personal Data

- [ ] A **specific, necessary purpose** exists for each outsourced activity.
- [ ] Options **not to send data** or to send less data were evaluated.
- [ ] Controller/processor/independent/joint controller roles identified per activity, not by vendor name.
- [ ] External processors distinguished from “third party” under applicable legal definitions.
- [ ] Inventory of recipients and systems sending directly from web/mobile/API exists.
- [ ] Data fields and subject categories inventoried, including children and third parties.
- [ ] Sensitive and inferred data assessed for actual impact.
- [ ] Processing conditions, transparency, and consent/choice (where applicable) vetted.
- [ ] Contracts/DPAs/terms active and aligned with role scope.
- [ ] Documented instructions specific enough for technical verification.
- [ ] Vendor assessed on security, rights, retention, incidents, and changes.
- [ ] Subprocessors, onward chains, and change approvals governed.
- [ ] Storage, processing, remote support, backups, and transfers mapped.
- [ ] Dashboard region not assumed to represent all data flows.
- [ ] DPA not used to legitimize arbitrary collection, marketing, or AI training.
- [ ] API/SDK schema allowlists, field limits, and volume bounds enforced.
- [ ] Scripts/SDKs transmitting directly from browser/mobile inspected.
- [ ] Passwords, OTPs, tokens, and unnecessary profiles never sent.
- [ ] Vendors prevented from proprietary marketing/training outside assessed scope.
- [ ] Source-of-truth exists for purpose/choice/rights states where conditions apply.
- [ ] Queues, retries, DLQs, and webhooks enforce state/retention and idempotency.
- [ ] Vendor support staff constrained to ticket/tenant scope, JIT/TTL, and auditing where appropriate.
- [ ] Vendor IAM/cloud/DB/backup/BI/AI access inventoried, including indirect paths.
- [ ] Channels exist for data subject rights and downstream verification.
- [ ] Retention defined for production, logs, caches, backups, exports, and derived data.
- [ ] **Deletion requested, completion confirmed, and verified** clearly distinguished.
- [ ] Incident contacts, coordination terms, and responsibilities clearly assigned.
- [ ] Re-assessment triggered when vendors add purposes, data, subprocessors, regions, SDKs, AI models, or alter terms.
- [ ] PIA/DPIA or equivalent screening conducted when required by risk/regime.
- [ ] Minimal audits, appropriate access controls, and evidence retention periods established.
- [ ] Positive/negative tests run with synthetic data, including choice withdrawal or processing restriction.
- [ ] Release gates, owners, and kill switches exist for ineligible flows.
- [ ] Exit workflow defined: halt transfers, return/delete data, handle exceptions, revoke credentials.
- [ ] Subprocessors and copies reconciled upon termination.
- [ ] Unresolved critical findings reported honestly.
- [ ] Evidence exists showing **actual behavior** matches approved roles, contracts, and configs.

## 51. Common Misconceptions

**“Third-party processor is a single universal legal term everywhere.”** Incorrect. In commercial speech it usually means an external processor; under GDPR, **third party** is a separate defined concept that generally excludes processors.

**“Any external vendor is a processor.”** Incorrect. They may be a processor, independent controller, joint controller, or hold multiple roles across different activities.

**“The processor owns the data.”** Not a valid conclusion from the role. Roles focus on **who determines purposes and who processes on behalf**, not simple property ownership.

**“Signing a contract calling them processor means every vendor action follows instructions.”** Incorrect. You must verify actual behavior, purposes, and terms.

**“Processors carry zero responsibility.”** Incorrect. Specific obligations depend on law and contract, including independent statutory requirements in some legal systems.

**“Hiring a processor transfers away all privacy responsibility.”** Incorrect. The organization deciding purposes retains corresponding responsibility and cannot abandon data-flow governance.

**“Having a DPA suffices for any data and any purpose.”** Incorrect. A DPA does not establish a legal basis or authorize AI/marketing reuse.

**“A SaaS vendor has only one legal role.”** Do not assume. Classify ticketing, billing, diagnostics, and any independent activities separately.

**“A payment provider is always a processor.”** Cannot be assumed globally. Roles vary by activity and each party's obligations.

**“Choosing an in-country cloud region means no cross-border processing.”** Not guaranteed. Check support, logging, backups, AI, and subprocessors.

**“A subprocessor is any employee of the vendor.”** Incorrect. Distinguish onward processing organizations from authorized personnel under the vendor's direct authority.

**“Every subprocessor change requires re-collecting consent.”** No universal rule exists. Notice/choice obligations depend on law and the nature of the change.

**“There are no personal data because we only send pseudonymous IDs.”** Not necessarily. IDs can link events or resolve back to an individual.

**“If the backend doesn't receive it, we aren't sharing with the vendor.”** Incorrect. SDKs/pixels can transmit directly from the client.

**“A security certification proves the vendor does not misuse data.”** Incorrect. Check scope, configuration, reuse terms, and evidence.

**“A vendor's no-training promise means no prompt logs.”** Cannot be assumed. Training, logging, caching, inference, and backups are separate aspects to examine.

**“Deleting from the SaaS UI means all copies are gone.”** Uncertain. Caches, logs, exports, backups, and subprocessors may remain.

**“Sending a delete command means the rights request is complete.”** Incorrect. Track and verify within applicable scope.

**“An incident notification email proves the matter is resolved.”** Insufficient. Examine affected data, obligations, remediation, and evidence.

**“Without a hacker, vendor purpose misuse isn't a privacy issue.”** Incorrect. Authorized technical access can still be used outside permitted scope.

**“Marking low risk in a spreadsheet lets us skip legal checks.”** Incorrect. Mandatory obligations and individual rights do not vanish due to a risk score.

**“Audits should collect as much personal data as possible.”** Incorrect. Audits also require minimization, authorization, and retention limits.

**“Controller/processor are permanent company-wide labels.”** Incorrect. Roles must be reviewed per activity and whenever purposes/means change.

**“Vendor support access means viewing all profiles to debug.”** Incorrect. Scope, cases, fields, duration, and data-plane permissions must be restricted.

**“Sending already-collected data to another party creates no new purpose.”** Not automatic. Evaluate the onward activity and processing conditions.

**“Completing a PIA/DPIA means never reviewing again.”** Incorrect if data nature, models, subprocessors, regions, or purposes change.

**“Contract termination automatically eliminates tokens and copies.”** Incorrect. An exit plan and reconciliation are required.

## 52. Self-Check Questions

1. Explain `third-party processor` in everyday usage in one sentence.
2. Why should “third-party processor” not be treated as a single legal role category?
3. Distinguish controller, processor, independent controller, and joint controller.
4. Under GDPR, does `third party` completely overlap with processor?
5. How does a recipient differ from a processor?
6. What is a subprocessor, and how does it differ from a vendor's support employee?
7. Why must roles be classified by **activity**, not merely by company?
8. When a cloud stores a learner database on behalf of a platform, what relationship usually requires assessment?
9. If that cloud uses enterprise customer billing data for its own operations, should you assume the same role?
10. Why can you not assume a payment provider is always a processor?
11. What collection point allows an analytics SDK to receive data even if the backend never sends it?
12. Does a processor allowed to choose backup techniques automatically become a controller?
13. Does a DPA replace the legal basis/conditions for processing personal data?
14. What should documented instructions specify to be technically verifiable?
15. A ticketing vendor wants to use tickets for AI training. Which activities must be separated?
16. Why can tokenized data still relate to an individual?
17. List five categories of information needed in a vendor registry.
18. An SDK sends email and `health_notes` even though only delivery status is needed. What should change?
19. Why is `allow_reuse_for_ai_training=false` in an internal file insufficient?
20. In a queued flow, what must be watched if a user changes preferences before dispatch?
21. A vendor webhook returns an extra advertising segment outside the contract. What should the receiver do?
22. Which stages must be distinguished between review, approve, and runtime verify?
23. If a vendor adds a subprocessor in a new region, which dimensions must be evaluated?
24. Why does selecting a region in a dashboard not prove all data stay in one place?
25. What data might remain at a vendor after deleting a production record?
26. A `delete_request` was sent, but the vendor has not confirmed. Should you declare erasure complete?
27. When a processor suffers an incident, what questions require joint coordination?
28. Why should you not hardcode a 72-hour mark for every processor and country?
29. What is **processor drift**? Give an example.
30. What should a PIA/DPIA examine beyond technical security?
31. A vendor has a strong security certification yet retains rights to use logs for proprietary advertising. What is missing?
32. Does RACI alter the legal responsibilities of controllers and processors?
33. Why does a KPI of `100% contracts signed` not prove activities are compliant?
34. Give an example of a negative test that detects out-of-schema data before sending to a vendor.
35. A SaaS contract terminates without revoking tokens or obtaining deletion evidence. How should the governance program respond?
36. With children's data and AI, why must purposes, model outputs, and onward recipients be evaluated?
37. Does providing a user notice automatically create consent for a new purpose?
38. Why might a processor need to assist with rights requests rather than deciding every request independently?
39. Name three components needed for a release gate when changing a vendor or SDK.
40. Point out three differences between a **signed contract**, a **configured API**, and a **verified flow**.

**Answer Key:**

1. An organization outside the enterprise that processes personal data on behalf of the engaging entity for a specific activity.
2. Legal roles and the definition of `third party` vary by legal regime; under GDPR they are not identical.
3. A controller determines essential purposes/means; a processor processes on behalf; an independent controller determines its own purposes; joint controllers jointly determine them for a defined activity.
4. No; GDPR defines third party separately and generally excludes processors from its scope.
5. Recipient describes the entity receiving data; processor describes processing on behalf of a controller.
6. An onward processing organization engaged by a processor, not automatically individual employees of that processor.
7. The same vendor may process under instructions in one flow while independently setting purposes in another.
8. Typically a processor relationship for instructed data storage, alongside context-dependent obligations.
9. No; billing activities and roles must be classified separately.
10. It may have independent obligations/purposes or multiple distinct flows.
11. Scripts/SDKs transmitting directly from the browser/app to the vendor domain.
12. Not automatically; you must inspect who determines essential purposes and means of the activity.
13. No; a DPA allocates responsibilities and does not itself legitimize all collection/processing.
14. Purposes, data, operations, regions, subprocessors, staff permissions, retention, rights, incidents, deletion, and changes.
15. Ticket summarization inference, logging/caching, and training/model improvement must be distinguished.
16. IDs or tokens can still link back to individuals or construct behavioral profiles.
17. Legal entity ID, activity-based role, purpose, data fields, subprocessors, processing locations, DPA, rights, retention, owner.
18. Minimize payload via an allowlist and verify recipients, schemas, logging, and processing conditions.
19. Must be verified against contracts, actual features, provider configs, and evidence.
20. Processing condition state at relevant stages, queue retention, and halting ineligible events.
21. Do not store/use it; validate schema, handle excess data, and evaluate the change.
22. Assessed, approved, deployed, and verified have different timestamps and evidence.
23. Role, data, location, contracts, authorization mechanism, individual rights, notice, testing, and exit.
24. Logs, backups, remote support, AI, and subprocessors may process elsewhere.
25. Logs, queues, caches, backups, exports, derived data, AI artifacts, and subprocessor copies.
26. No; track and verify within applicable scope, distinguishing retention exceptions.
27. Data types, affected individuals, timeframe, access path, subprocessors, measures, and statutory duties.
28. Obligations vary by role, incident type, and legal regime.
29. Data behavior diverging from approved terms; e.g., an SDK sending a new ID or enabling AI training unagreed.
30. Purpose, necessity, rights, impact on individuals, processing locations, and residual risks.
31. Assessment of purposes/conditions, role classification, and reuse restrictions.
32. No; it is an internal governance assignment tool.
33. Live flows may transmit out-of-schema fields, run in wrong regions, or serve unauthorized purposes.
34. Send a synthetic payload containing `health_notes` and verify it reaches neither the vendor endpoint nor logs.
35. Keep findings open, block new flows, revoke permissions, reconcile copies, and assign an owner/escalation.
36. Children's data, profiling, inference risk, and external recipients require appropriate safeguards.
37. No; notice and consent are distinct mechanisms.
38. Scope of responsibility and authority depends on the activity; processors coordinate per law and valid instructions.
39. Role/purpose/conditions, DPA/subprocessors/regions, and schema/tests/retention/rights plus an accountable approver.
40. A contract is a commitment; configuration is deployment design; runtime verification is evidence of actual processing.

## 53. Key Takeaways

- **Third-party processor** in everyday usage usually means **an external vendor processing data on an organization's behalf**, yet **processor** and **third party** are not always the same legal role—especially under GDPR terminology.
- **Classify by activity**: controllers decide essential purposes/means; processors process on behalf; parties with independent or joint purposes hold different roles. One vendor can hold multiple roles.
- **Outsourcing does not transfer away responsibility.** You must define purposes, processing conditions, transparency, data boundaries, individual rights, and each party's duties.
- **DPAs, instructions, and vendor reviews** are important governance layers, but never replace **testing APIs, SDKs, logs, support permissions, subprocessors, AI, retention, and actual processing**.
- **Subprocessors and processing regions** are part of the data flow. A dashboard data region does not reflect all backups, telemetry, or remote access.
- **Privacy by Design begins by asking whether data must be sent at all**, then bounds fields, frequency, operations, recipients, duration, and purposes.
- **Data in logs, caches, queues, backups, exports, or AI** may remain linked to individuals; rights and erasure must cover the entire chain.
- **Both security incidents and purpose misuse** cause privacy harm. Maintain coordination, investigation, remediation, and verification channels.
- **Changes to contracts, SDKs, models, subprocessors, locations, or purposes** trigger re-assessment rather than inheriting old approvals.
- **Good evidence distinguishes review, approval, deployment, verification, and actual rights handling**—never just a “vendor compliant” checkbox.

Closing question: **“If a learner asks which vendors received their data, for what purpose, who decides that purpose, whether the vendor may reuse it, where the data travel next, how long they are kept, and how deletion or restriction is verified—can the organization answer with diagrams, policies, and real operational evidence?”**
