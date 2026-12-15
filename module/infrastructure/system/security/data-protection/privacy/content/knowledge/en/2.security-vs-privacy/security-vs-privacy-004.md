# Why Good Security Is Not Enough to Protect Privacy

> **Chapter:** Security and Privacy  
> **Learning Scope:** Protecting personal data across its processing lifecycle, focusing on distinguishing information security measures from specific privacy requirements.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **security (information security and safety)** from **privacy (privacy and personal data protection)** using concrete questions, goals, and examples.
2. Explain why encryption, multi-factor authentication, access control, monitoring, and security testing—though necessary—**do not by themselves prove that data collection, use, and sharing are appropriate**.
3. Identify privacy risks even when there is no attack or data leak: overcollection, purpose misuse, excessive tracking, lack of transparency, inappropriate sharing, and over-retention.
4. Apply **Privacy by Design**, **Privacy by Default**, and data-lifecycle questions to the design of a software feature.
5. Understand how Product, Engineering, Security, and Privacy/Legal collaborate on privacy impact assessments and data subject rights fulfillment.

## 1. Opening Scenario: A Secure System Where Users' Privacy Is Still Violated

An online learning platform implements:

- HTTPS/TLS for all connections and encryption of stored data.
- Multi-factor authentication for administrators; APIs that enforce per-account authorization.
- Access logs, anomaly alerts, and periodic penetration testing.
- Tested backup and recovery infrastructure.

There are no signs of attack or database exposure. However, the product team quietly collects every lesson open, login timestamp, IP address, device information, and search query; combines them into a "dropout likelihood" profile; transfers the profile to a marketing partner; and stores it indefinitely. Learners do not know the scale of tracking, receive no clear explanation of the purpose, and have no convenient channel to control their data.

**What went wrong?** Security controls may be functioning properly, yet the data processing still affects privacy. Users are observed, profiled via inference, and have their information shared beyond expectations or appropriate boundaries. No hacker is needed for this risk to arise.

That is the central thesis of this lesson:

> **Security helps prevent unauthorized access, modification, or loss of data. Privacy also governs which data may be collected, for what purpose, who may use it, for how long, and what rights individuals can exercise.**

A system focused solely on security can tightly guard **a processing activity that was inappropriate to begin with**. Conversely, a valid processing purpose does not exempt an organization from protecting data against attacks and unauthorized access. The two domains support each other, yet cannot replace each other.

## 2. Security and Privacy Answer Different Questions

### 2.1. Security Looks at How Data Is Protected

Objectives are commonly expressed through the **CIA** triad:

- **Confidentiality:** unauthorized parties cannot read the data.
- **Integrity:** data cannot be altered or corrupted without authorization.
- **Availability:** authorized users and services can access it when needed.

To achieve these goals, engineers apply authentication, authorization, encryption, key management, API protection, network segmentation, event monitoring, backups, intrusion detection, and vulnerability remediation.

A typical security question is: **"Is this actor permitted to access this resource in this way, and can the system withstand technical threats?"**

### 2.2. Privacy Looks at the Appropriateness of the Entire Processing Activity

Privacy asks additional questions before and after the moment of access:

- **Should this data be collected at all?** Can the goal be achieved with less data?
- **Why process it?** What are the specific, necessary purpose and valid processing basis?
- **What is the data subject told?** Is the notice clear, timely, and accurate?
- **Who uses it and with whom is it shared?** Does it exceed the defined purpose?
- **How long does it exist?** Are there conditions to stop storing it and delete copies?
- **What rights can individuals exercise?** How do access, rectification, erasure, objection/restriction of processing, withdrawal of consent, or other rights work where applicable?
- **If data is used to infer, classify, or make decisions**, are the consequences reasonable, transparent, and controlled?

Specific legal requirements regarding processing bases, consent, data subject rights, response timelines, and cross-border transfers depend on jurisdiction, data category, and organizational role. Examples in this lesson are design principles; implementation must be checked against applicable laws and approved policies.

### 2.3. Comparison Table

| Perspective | Security | Privacy |
| --- | --- | --- |
| Core objective | Protect assets, data, and services from unauthorized access, alteration, or disruption | Ensure personal data processing is appropriate, limited, and respects individual rights |
| Starting question | "Who can access and do what?" | "Why does this data need to exist in the system?" |
| Evaluation focus | Assets, accounts, weaknesses, threats, access permissions | Data subjects, purposes, usage context, expectations, impact, and data lifecycle |
| Common controls | MFA, TLS, encryption, RBAC/ABAC, audit logs, backups | Purpose limitation, minimization, notice, sharing controls, retention limits, rights fulfillment |
| A sign of failure | Account A unauthorizedly reads B's data | An authorized team analyzes B's data for an inappropriate purpose |
| Outcome evaluation question | "Were incidents or unauthorized access prevented?" | "Is the entire processing behavior legitimate, proportionate, and accountable?" |

Security is an **essential component** of privacy protection; privacy encompasses policy, product, business, and human-impact decisions that cybersecurity tools cannot answer on their own.

## 3. Why Is "Not Getting Hacked" Still Not Enough?

### 3.1. Overcollection from the Start

Suppose a course registration form asks for full name, email, full date of birth, home address, phone number, and GPS location. Engineering encrypts every field and blocks unauthorized access. Yet if the core learning experience only needs an email and display name, the remaining fields create unnecessary privacy risk.

Every additional field collected creates additional responsibilities: explaining purpose, controlling use, granting permissions, handling individual requests, limiting retention, and reducing impact if an incident occurs.

**Data minimization is a preventive control for both privacy and security.** Data not collected does not need protection in the organization's storage, cannot be misused by staff from that storage, and does not need to be hunted down for deletion later.

### 3.2. Technically Authorized Access Used for the Wrong Purpose

Analytics staff have read access to a learning dataset. The permission system allows them to run queries; there is no unauthorized login. They combine scores, activity, and access schedules to compile a list of "low-focus" individuals to send to recruiting teams or advertising partners.

The issue lies in **usage purpose, permitted scope, and impact**, not merely a permission bug. You must control who may use data for which **tasks, purposes, and contexts**, rather than only checking whether a role has read access to a table.

### 3.3. Strong Encryption Yet Lack of Transparency

An app collects behavioral data via a third-party SDK and encrypts all traffic in transit. That protects data during transmission, but does not indicate whether users were clearly informed about the SDK, data types, recipients, purposes, or how to exercise choices.

**TLS does not replace a privacy notice.** Nor does encryption prove that the recipient is entitled to use the data for all of their own purposes.

### 3.4. No Leaks, Yet Indefinite Retention

A system retains every IP address, access log, and identifier for years simply "in case reconciliation is needed." The database is carefully permissioned and backed up, yet lacks an expiration limit, owner, or cleanup job.

Risk grows over time because copy counts and authorized personnel can change; old data is easily repurposed in ways individuals never anticipated. Retention policies must be grounded in real purposes and obligations, with clear end points/conditions and valid exceptions.

### 3.5. Logging for Security, Turning Logs into a Personal Data Store

Security needs logs to detect anomalous behavior. However, if middleware logs the **entire request body**, passwords, tokens, private answers, message contents, or sensitive data can enter logs. A well-secured logging system can still collect far more data than monitoring requires.

The fix is to design minimal monitoring events, filter/mask sensitive data, restrict log permissions, and set retention limits while preserving enough information for investigation.

### 3.6. Harmful Analysis and Inference Even Without Raw Data Exposure

Models can infer personal status, preferences, or risks from usage history. Secure raw data does not mean assigning labels or acting on predictive scores is appropriate. Risks can include discrimination, unfounded decisions, excessive surveillance, or lack of a way to correct inaccurate information.

Privacy protection must examine **inferred data**, who can view results, rationale for use, accuracy, contestability, and retention period.

## 4. Matrix: A System Can Be Both Secure and Privacy-Violating

| | **Privacy-Appropriate Processing** | **Privacy-Inappropriate Processing** |
| --- | --- | --- |
| **Strong Security** | Minimal data, valid purpose, notice and rights in place; fully protected technically. **The target state.** | No attacks, yet excessive tracking, out-of-purpose sharing, or indefinite retention. **Security cannot compensate for privacy failures.** |
| **Weak Security** | Collection purpose may be valid, yet data is easily read/altered/exposed. **Still a serious risk.** | Overcollection paired with weak protection, creating risks on both fronts. **Must address simultaneously.** |

An action may violate both domains, or become evident primarily from a privacy perspective. Passing a penetration test should never be equated with completing a privacy review.

### Two Distinct Assessment Flows That Must Converge

~~~mermaid
flowchart TD
    F["Feature intending to process personal data"] --> S["Security Assessment"]
    F --> P["Privacy Assessment"]
    S --> S1["Threats, authentication, authorization,<br/>encryption, monitoring, recovery"]
    P --> P1["Purpose, necessity, basis,<br/>transparency, rights, retention, sharing"]
    S1 --> G{"Residual risks<br/>controlled?"}
    P1 --> G
    G -->|No| R["Revise design or reduce scope"]
    R --> F
    G -->|Yes| D["Informed launch decision<br/>and operational monitoring"]
~~~

The diagram highlights two independent lines of questioning that must feed into **one accountable product decision**.

## 5. Architectural Difference: "Authorized to Access" Does Not Mean "Authorized to Process"

In an RBAC system, a service may have permission to read the `learner_events` table to serve multiple features. Checking `role=analyst` only answers whether the service has system-level permission. It does not answer whether that data read aligns with the purpose currently being executed.

**Purpose-based** controls must be added in architecture and business logic, for example:

- Separate data used for course operations from data used for marketing or optional analytics.
- Separate service accounts and data scopes by purpose, using least privilege.
- Do not return every field of a user object simply because a screen has access rights.
- Maintain traceability of collection purposes and usage conditions for each dataset.
- Automatically enforce valid user choices across relevant processing flows when the processing basis requires them.
- Check recipients and contracts/conditions before enabling an SDK or transmitting data.

Example of a **data contract** (documentation template, not a configuration to deploy as-is):

~~~yaml
data_asset: learner_progress
data_subject: learner
primary_purpose: resume_learning_and_show_completion
required_fields:
  - learner_id
  - course_id
  - completion_state
optional_fields: []
authorized_consumers:
  - learning_service
  - learner_self_service
marketing_use: requires_separate_assessment
data_sharing: none_by_default
retention_policy: approved_policy_for_learning_progress
deletion_workflow: learner_data_request_workflow
accountable_owner: learning_product_owner
~~~

This document helps security define least privilege, product confirm purpose, and privacy verify appropriateness. In real implementations, a single blanket "consent flag" for all data is insufficient: **processing bases can vary by purpose**, and not every activity relies on consent.

## 6. Privacy Is a Full Data Lifecycle Issue

Security tools often control data **once data is already inside the system**. Privacy must be evaluated from the decision to create data, through third-party transfers, until it must no longer be retained.

| Stage | Primary Security Controls | Additional Privacy Questions |
| --- | --- | --- |
| Design and purpose definition | Threats, trust boundaries, protective architecture | Does personal data need to be processed? What are the purpose and basis? |
| Collection | Transport channel, authentication, and input validation | Is collection strictly sufficient? Are notice and choices appropriate? |
| Storage | Encryption, access control, backups, durability | How long will data exist? Can data be separated or linkability reduced? |
| Use / Analysis | Access control, auditing, anti-privilege-abuse | Is it used beyond purpose? Do inferred results adversely affect individuals? |
| Sharing | Connection security, API key management, partner controls | Which fields can the recipient use, for what purpose, and under what obligations/conditions? |
| Rights fulfillment | Request verification, preventing cross-account access | Can individuals access/correct/delete/control applicable processing activities? |
| Retention and deletion | Secure deletion, backup controls | What are retention limits and exceptions? Have caches, analytics, search, and recipients been handled? |

Illustrative lifecycle diagram:

~~~mermaid
flowchart LR
    A["Purpose and Processing Basis"] --> B["Minimal Collection"]
    B --> C["Storage and Protection"]
    C --> D["In-Scope Use"]
    D --> E["Controlled Sharing"]
    D --> F["Purpose Ended / Retention Expired"]
    E --> F
    F --> G["Appropriate Deletion or Anonymization"]
    H["Data Subject Rights"] -.-> C
    H -.-> D
    H -.-> E
    H -.-> G
~~~

Privacy protection cannot be proven solely with a checklist stating "TLS enabled, data encrypted." That checklist covers only **one part** of the lifecycle above.

## 7. Analyzing a Scenario: "Smart Lesson Recommendations" Feature

The product team wants to recommend relevant lessons to each learner. Both options can be implemented on a system with strong authentication, encryption, and authorization.

**Option A: Collect as much as possible**

The SDK records every screen opened, detailed IP, device fingerprint, search history, watch duration, and study choices. Raw data is sent to an analytics vendor and retained long-term to train multiple future models. Learners see only a generic notice: "we improve your experience."

**Option B: Select data by purpose**

The system starts from learning progress and topics the user actively expressed interest in; it tests simple methods first. New signals are added only after reviewing necessity, processing basis, and impact. Recommendation data has restricted access, retention criteria, accurate notice, and a workflow for learner rights. If a third party is needed, the team evaluates transfer scope and processing conditions beforehand.

| Comparison Question | Option A | Option B |
| --- | --- | --- |
| Can it be protected by TLS/encryption? | Yes | Yes |
| Can unauthorized access be blocked? | Yes | Yes |
| Is data minimal for the purpose? | Unprovable; many fields exceed initial need | Process exists to verify each field |
| Will future data uses expand? | Broad, vague, easily altered | Re-assessed when purpose changes |
| Do individuals understand and appropriately control processing? | Unclear | Designed as a product requirement |
| Can copies be properly deleted/restricted? | Difficult due to multiple locations and long retention | Designed from the start |

**Scenario conclusion:** strong security configuration does not make Option A privacy-appropriate. Option B must still implement full security; data minimization alone does not stop every attack.

### Turning the Problem into Testable Requirements

Instead of vague requirements like "must be secure and protect privacy," write acceptance criteria:

1. The recommendation service reads only fields approved for the recommendation purpose.
2. The analytics SDK does not automatically send unassessed personal data; any vendor change requires review.
3. Learners are informed how learning data is used for recommendations and have mechanisms to exercise applicable rights.
4. The system has an approved retention policy capable of handling copies and failed deletion tasks.
5. Security tests access control, logging, encryption, and recoverability on **the exact data flow that passed privacy review**.

## 8. Technical Measures That Easily Create a Sense of "Good Enough"

### 8.1. Encryption and Hashing

**Encryption** reduces eavesdropping risk, yet the party holding the key can still decrypt and use the data. Encrypted data can still be personal data if it can be tied to an individual during processing.

**Hashing** also does not automatically make data anonymous. Emails hashed with common functions can be guessed and matched; hashed identifiers can still link the same person's behavior across multiple tables or visits.

**Pseudonymization** replaces direct identifiers with codes while keeping mapping data separate, reducing certain risks. If the organization can still link back to a real person, that data still needs protection under applicable requirements.

**True anonymization** requires evaluating re-identification likelihood using means reasonably likely to be used, including combination with other sources. Dropping a `name` column or swapping `user_id` is insufficient to declare data anonymous.

### 8.2. Access Control

RBAC/ABAC restricts who can access data and under what conditions. However, if marketing is granted access to learning data **without an appropriate purpose**, access can conform to technical configuration while still violating purpose limitation.

Therefore, access provisioning workflows should require **business justification, minimal data, and permission duration**, and re-verify when purposes change.

### 8.3. Audit Logs

Audit logs aid accountability and investigation, yet logs themselves can contain identifiers, behaviors, and locations. Do not log everything by default. Store only needed fields, restrict log viewers, protect confidentiality, and set retention periods.

### 8.4. Backups

Backups reduce data-loss risk, but can preserve more copies of personal data than designers realize. A deletion process must account for backup expiration cycles and reapply deletion requests if data is restored; do not claim data is deleted everywhere without evidence.

### 8.5. Security "Compliance" Scores

A penetration test finding no vulnerabilities, or certification of a security management system, does not replace assessing processing purpose, legal basis, necessity, transparency, and impact. These are **supporting evidence**, not comprehensive proof that every data processing activity is appropriate.

## 9. Privacy by Design Turns Privacy Requirements into System Behavior

**Privacy by Design** means considering and reducing privacy risks during requirements, design, coding, testing, and operations. **Privacy by Default** means that in its default configuration, the system processes only the data volume and scope necessary; additional activities do not turn on automatically until applicable requirements are satisfied.

A design sequence you can follow:

1. **Define the product outcome:** how does the user benefit, and why is personal data needed?
2. **Check lower-data options:** are aggregate metrics, on-device processing, or synthetic data enough?
3. **Determine processing basis and notice:** which purpose relies on which basis, and where is consent required if applicable?
4. **Map the data:** sources, APIs, databases, logs, queues, caches, analytics, SDKs, partners, backups.
5. **Design permissions and scope:** who needs which fields, for what purpose, and for how long?
6. **Design data subject rights:** access, rectification, erasure, objection/restriction, or consent withdrawal under applicable conditions.
7. **Retention and end of processing:** deletion conditions, retention exceptions, completion verification, and backup restoration handling.
8. **Assess residual risk:** likelihood and severity of impact on individuals; revise design if disproportionate.

### Example: Minimizing Data at the API

The UI only requires display name and learning progress. Returning the full profile containing email, last IP, payment history, and internal role both increases security risk if the API is abused and violates minimization when the client has no need for those fields.

~~~json
{
  "displayName": "Học viên A",
  "courseProgress": {
    "courseId": "course-17",
    "completedLessons": 5
  }
}
~~~

The payload above is an example of **returning only the data needed for the screen**. The backend must still authenticate and authorize the account/resource, never trusting an arbitrary `user_id` sent by the client. Payload minimization and server-side authorization are two complementary controls.

## 10. Data Subject Rights: Features Security Does Not Automatically Provide

Being able to log into an account does not necessarily mean a person can access all personal data about them; a "change password" feature is not a "rectify/delete data" feature.

Depending on applicable laws and context, individuals may have rights to be informed, access, rectify, erase, restrict/object to processing, withdraw consent, or request data portability. Product and operational workflows are needed to:

- Provide an appropriate intake channel.
- Properly verify the requester, avoiding data exposure while handling rights.
- Determine the data scope and which rights genuinely apply, checking exceptions or retention obligations.
- Locate data across primary systems, relevant logs, caches, indexes, analytics stores, and processors where needed.
- Execute, monitor errors, and respond within applicable deadlines.
- Retain minimal evidence of request handling for accountability without creating excessive new personal profiles.

Example: a learner withdraws consent for marketing notifications. Security can ensure only that person changes their settings, while privacy also requires the marketing pipeline to stop using data per that valid choice and propagate the update to relevant recipients. This does not automatically mean deleting learning data still processed under an independent valid basis.

### Handling a Deletion Request Across Multiple Systems

~~~text
Intake → Verify request
       → Identify data, bases, and retention exceptions
       → Delete/anonymize eligible portion in primary source
       → Sync to caches, search, analytics, processors
       → Track each job, retry failed tasks
       → Apply backup expiration rules and post-restore handling
       → Respond with outcome and reasons for non-deletable portions
~~~

A deletion process cannot be evaluated merely by an API returning HTTP 200. Subsequent jobs, related copies, and documented exceptions must be verified.

## 11. Data Sharing: A Secure Channel Does Not Prove the Recipient Is Appropriate

When a system calls a partner API over TLS, security can verify the channel, API key, and access rights. Privacy must additionally check:

| Question Before Sharing | Why It Matters |
| --- | --- |
| Who is the actual recipient? What is their role in data processing? | Defines responsibilities, usage scope, and contractual requirements. |
| Which data is necessary for the receiving service? | Avoids transferring excessive records and unnecessary inferences. |
| Is the recipient's purpose compatible with the defined purpose? | Prevents operational data from turning into advertising or other uses. |
| Are appropriate notice, processing basis, and choices in place? | Ensures sharing has a valid basis and transparency. |
| How long is data kept; can subprocessors or cross-region transfers occur? | Controls lifecycle and obligations under applicable law. |
| When an individual corrects/deletes data, how will the recipient execute it? | Prevents rights fulfillment from stopping at the primary system. |

Example: a provider sending study reminder emails usually needs only the recipient address, notification content/template, and data needed for reasonable personalization. They do not by default need access history, evaluation scores, or the full profile. Appropriate processing agreements and vendor risk assessments must accompany technical controls.

## 12. Privacy Impact Assessment: Checking Harms Threat Modeling Often Misses

Security threat modeling typically examines assets, trust boundaries, threat actors, attack surfaces, and confidentiality/integrity/availability loss scenarios. A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** in applicable contexts further checks necessity, proportionality, and the impact of processing on individuals.

Early assessment should be considered when a feature processes sensitive data, combines multiple data sources, performs large-scale behavioral tracking, builds predictive profiles, makes decisions with significant effects, expands sharing scope, or onboard new vendors. Mandatory thresholds, forms, and legal procedures vary by jurisdiction.

A preliminary assessment table for a "predict learner dropout" feature:

| Risk Scenario | What Security Can Address | What Privacy Must Assess Further |
| --- | --- | --- |
| Hacker steals prediction results | Encryption, access control, monitoring, testing | Consequences if individuals' labels are exposed and result retention limits |
| Advisors granted permission to view labels | Advisor account controls | Do advisors genuinely need to see it? Is the purpose transparent and appropriate? |
| Model makes inaccurate inferences | Protect pipeline from unauthorized tampering | Risk of unfair labeling, explainability, accuracy checks, right to rectify info |
| Marketing team uses prediction scores | Can block via permissions and access policies | Is the new purpose appropriate? Are required basis and notice present? |
| Results retained indefinitely | Secure the storage repository | Is retention reasonable? When must it be deleted or anonymized? |

A practical PIA/DPIA typically covers: processing description and data map; purpose/basis and necessity checks; identification of affected individuals/groups; assessment of harm likelihood and severity; mitigations; residual risk; accountable owners; and deployment conditions. If significant risks remain unmitigated, the product team must change scope or escalate according to organizational procedures and applicable law.

## 13. Cross-Functional Collaboration to Avoid "Responsibility Gaps"

No single group can complete privacy protection alone:

| Role | Core Contribution |
| --- | --- |
| **Product / Business** | Define purposes, user benefits, data requirements, sharing scenarios, and transparent experiences. |
| **Engineering / Architecture** | Design data flows, field restrictions, purpose-based access control, rights execution, and deletion lifecycles. |
| **Security / Operations** | Threat modeling, encryption, authentication, monitoring, secret management, testing, and incident response. |
| **Privacy / Legal / Compliance** | Identify applicable requirements, processing bases, notice content, impact assessments, and valid exceptions. |
| **Data / Analytics** | Govern derived datasets, limit analysis purposes, reduce re-identification risk, and track copies. |
| **Support** | Receive and route data subject requests; perform reasonable verification and respond per process. |

Example of a new feature review meeting:

- Product: "Why do we need exact location instead of just knowing the time zone?"
- Privacy: "What basis supports this processing purpose, and where is the learner informed?"
- Engineering: "Which fields will the SDK send, to which destinations, and how does deletion work?"
- Security: "Who has access, what are the data exposure risks, and what are the protection measures?"
- Data: "Does this data enter the analytics warehouse, dashboards, or training datasets?"

If any critical question cannot be answered, more information must be gathered before a launch decision. A "security review passed" status does not represent the remaining assessments.

## 14. Quick Pre-Release Check for a Feature

Use the checklist below alongside existing security processes:

- [ ] Stated **specific purposes** for each personal data category and identified the processing owner.
- [ ] Verified **necessity** of every field, telemetry event, and inferred data item.
- [ ] Identified the **processing basis** under applicable law; consent is used only where appropriate and implemented properly.
- [ ] Provided **transparent notice**, choices, and realistic default behaviors.
- [ ] Mapped data from collection source to APIs, databases, logs, caches, analytics warehouses, backups, and partners.
- [ ] Designed **technical access controls** tied to business need and usage purpose.
- [ ] Evaluated data recipients, shared fields, processing conditions, and ability to execute rights.
- [ ] Established **retention limits/criteria**, deletion processes, and copy handling.
- [ ] Designed paths to exercise **data subject rights** where applicable, including verification and task tracking.
- [ ] Conducted threat modeling/security testing and privacy impact assessment commensurate with risk level.
- [ ] Assigned an accountable owner to review changes in purpose, vendors, data categories, and residual risk.

### Self-Check Exercise

**Scenario:** An application has no known vulnerabilities, all connections are encrypted, and only authorized employees can view profiles. Operations wants to retain full scans of learners' ID documents indefinitely "for convenience when complaints arise."

Answer the following:

1. Which risks are the security measures addressing?
2. Is the purpose of storing the scans described specifically enough? Is it necessary to keep the **full image** or only verification results or partial info?
3. Are there any legal obligations requiring keeping the images, and if so, what are the scope and duration?
4. What notice and rights can learners exercise?
5. When the retention basis ends, how are images handled across primary systems, copies, support tools, and vendors?

**Answer hint:** Encryption and access control protect images from improper access, but do not prove images need to be kept indefinitely. The team must verify purpose, basis, necessity, scope, and retention duration; consider data minimization; design transparency, appropriate rights, and a verifiable deletion process. Exceptions must rely on actual obligations, never assumptions.

## Takeaways

**Good security is an essential condition for protecting personal data, yet it is not enough to protect privacy.** A system can successfully block hackers while still collecting too much, misusing data outside its purpose, tracking non-transparently, sharing inappropriately, or never deleting. To protect privacy, security measures must be combined with decisions on **purpose, minimization, transparency, individual rights, sharing, retention/deletion, and impact assessment** right from product design.
