# Confidentiality, Integrity, Availability, and Control

In the **SECURITY_DATA_PROTECTION_PRIVACY** module of the **Security and Privacy** chapter, we examine four core questions when processing personal data: **Who is allowed to view the data? Is the data accurate and protected from unauthorized modification? Can authorized users access the data when needed? Is the data subject informed and able to exercise appropriate control over the processing of their data?**

The first three questions correspond to **Confidentiality**, **Integrity**, and **Availability**, commonly referred to as the **CIA** triad in information security. The fourth question belongs to **Privacy**. Combining them protects personal data across its entire lifecycle: defining purpose, minimizing collection, providing transparent notice, use, sharing, retention, fulfilling data subject requests, and deletion. This is also the **Privacy by Design** approach: building privacy requirements into the design from the start.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish confidentiality, integrity, and availability from control over personal data.
- Identify incidents and controls appropriate to each property.
- Explain why a technically secure system can still violate privacy.
- Design privacy checkpoints across the data lifecycle, including sharing, retention, and deletion.
- Formulate design review questions and criteria before launching features involving personal data.

## 1. Four Properties Viewed from the Same Data

Suppose an online learning platform stores a person's email address, enrolled courses, and learning progress.

| Property | Question to Answer | Example Violation | Typical Controls |
| --- | --- | --- | --- |
| **Confidentiality (C)** | Who is permitted to know the information? | An unassigned employee can view every learner's progress. | Least-privilege access control, authentication, encryption, masking sensitive data. |
| **Integrity (I)** | Is the information accurate, complete, and altered only through valid workflows? | Course completion scores are tampered with or mis-synchronized. | Input validation, data constraints, change logs, transaction controls. |
| **Availability (A)** | Can authorized users access the service and data on time? | Learners cannot view their certificates due to a system outage. | Redundancy, backups, recovery, monitoring, resilience testing. |
| **Privacy control** | What is the data processed for, who receives it, and what rights do the individuals concerned have? | Learning progress is used for advertising without clear notice to the learner. | Purpose limitation, data minimization, transparency, rights-fulfillment mechanisms, sharing and retention governance. |

**Key distinction:** CIA describes objectives for protecting information and services. Privacy adds questions about **the appropriateness, transparency, and legitimacy of personal data processing**. Encryption, backups, or access control do not by themselves prove that an organization is permitted to collect or use data for every purpose.

In this lesson, **control** primarily refers to the **data subject's** ability to be informed, make choices, and exercise appropriate rights over their personal data. It differs from **access control** managed by operations (which decides which accounts can read or modify data), even though the two must work together.

## 2. Confidentiality: Disclose Only to the Right People, for the Right Purpose

**Confidentiality** ensures that information is accessed by or disclosed only to authorized parties. "Having an internal account" does not mean "allowed to view all data." A support agent should only see the information genuinely needed to resolve a specific request.

Common risks:

- An API checks that a user is logged in but fails to check **record-level authorization**, allowing User A to read User B's profile.
- Data export files are placed at a public URL, sent to the wrong recipient, or include more columns than necessary.
- Application logs accidentally capture ID document numbers, access tokens, or support request contents.
- Authorized personnel use data beyond their assigned duties or defined purpose.
- Vendors or partners receive data without limits on scope, purpose, and accountability.

Layers of defense should work together:

1. **Data classification and access-flow mapping:** identify what personal data is stored where, and which flows read, write, or share it.
2. **Authentication and least-privilege access control:** verify identity, enforce role-based and resource-level authorization; service accounts also need narrow permissions.
3. **Encryption in transit and at rest:** protect data over networks and on storage media; manage keys, access secrets, and key lifecycles properly.
4. **Reducing exposure risk:** mask data in the UI, limit fields returned by APIs, avoid putting personal data into logs/URLs, and use synthetic data in test environments where possible.
5. **Monitoring access and sharing:** log sensitive access events within a necessary scope, protect the logs themselves, and periodically review permissions.

Example: a support screen only needs the account identifier and the status of a request. Returning the entire learning history and personal address from the API, and only "hiding them in the UI," can still expose data. Controls must be enforced on the server side and at the data source.

**Confidentiality is not synonymous with privacy:** data may never leak externally, yet an organization using that data for an undisclosed purpose or without an appropriate basis can still violate privacy.

## 3. Integrity: Accurate, Consistent, and Controlled Changes

**Integrity** requires that data remain intact or change only through authorized operations following valid business logic. It covers protection against unauthorized modification **and** preventing corruption from data-entry errors, synchronization bugs, software defects, or process flaws.

On a learning platform, changing a "completed" status to "incomplete" can deprive a learner of their certificate. Conversely, inflating scores due to duplicate event processing is also a loss of integrity even without an attacker.

Key measures:

- **Validate data at intake and before writing:** data types, formats, value ranges, and business rules.
- **Restrict write permissions:** prevent users or services from modifying fields, records, or states outside their authority.
- **Maintain consistency:** database transactions, locking/versioning during concurrent updates, and idempotent handling of repeated events.
- **Detect and trace changes:** appropriate audit logs, historical versioning where needed, and signatures or hashes to detect unexpected alterations.
- **Provide a correction path:** allow reporting errors and rectifying data, synchronizing corrections to related systems where appropriate.

Distinguish **technical integrity** from **factual accuracy**. A hash can confirm a file has not changed since creation, but it does not prove the original content was accurate. An address entered incorrectly and stored securely is still inaccurate personal data; data subject rectification workflows help address this problem.

Integrity also matters for privacy: the status of a withdrawn choice, deletion request, or sharing restriction must be recorded and applied accurately. If a downstream system retains an outdated state, the user may continue to have their data processed contrary to their valid choice.

## 4. Availability: Serving the Right People When Needed

**Availability** means services and data can be used by authorized parties when needed at the committed service level. Hardware failures, deployment errors, denial-of-service attacks, or lost connectivity to a downstream system can all degrade availability.

Common protections include:

- Monitoring service health, capacity, errors, and latency; alerting based on real user impact.
- Reducing single points of failure via redundancy, failover mechanisms, and blast-radius isolation between components.
- Backing up data with appropriate access controls and encryption.
- **Testing recovery** from backups; a backup that has never been test-restored is not enough to prove recoverability.
- Defining **RPO** (maximum acceptable data loss after an incident) and **RTO** (target recovery time), then designing and rehearsing accordingly.

Illustrative example: if a system sets an RPO of 15 minutes and an RTO of 2 hours, the recovery plan should aim for no more than 15 minutes of data loss and service restoration within 2 hours. These are **hypothetical targets to explain the concepts**, not universal baselines for every product.

Availability directly connects to privacy. If an individual has the right to view, correct, or request deletion of data, but the request intake channel repeatedly fails, exercising that right becomes difficult. Conversely, keeping infinite copies of data "to always be able to recover" can conflict with retention limits. Therefore, **backups also require retention policies, access protection, and mechanisms to handle expiration or restoring restricted/deleted data**.

## 5. Privacy Control: Know, Choose, and Exercise Rights

Privacy is not merely keeping strangers away from data. For personal data, an organization must explain and govern **the entire processing activity**: what is collected, for what purpose, on what basis, how it is used, with whom it is shared, how long it is kept, and how data subject requests are resolved.

Requirements can be grouped into six capabilities:

| Capability | Design Question | How It Appears in the System |
| --- | --- | --- |
| **Clear purpose** | What does each data field serve? | Purpose catalog, mapping data fields to features/workflows. |
| **Minimization** | Can the purpose be achieved with less data? | Optional fields, input limits, aggregation/anonymization where appropriate. |
| **Transparency** | Do users understand the processing before deciding? | Easy-to-find, plain notices consistent with actual operations; updated when purposes change. |
| **Appropriate choice** | When can users make or withdraw a choice? | Preferences stored, propagated across relevant services, notice versions recorded where needed. |
| **Data subject rights** | Can they request access, rectification, erasure, restriction, objection, or data portability where those rights apply? | Request channel, proportional verification, processing workflow, response, and outcome logging. |
| **Accountability** | Who is accountable and how is compliance verified? | Data/process owners, retention schedules, impact assessments where needed, periodic audits, partner management. |

Specific rights, processing bases, applicability conditions, and exceptions **depend on applicable laws, context, and valid organizational policies**. Do not assume every activity must rely on consent, or that every deletion request can be fulfilled immediately and unconditionally. Some data may need limited retention to meet legal obligations or resolve disputes; in such cases, clearly explain the basis, scope, and duration.

**Control is meaningful when it is enforceable:** a preferences screen is insufficient if analytics services, data-receiving partners, or backup systems keep using outdated state. Valid changes must propagate across relevant processing flows, allow outcome verification, and include a path for exceptions.

## 6. End-to-End Example: Designing a Learning Progress Feature

A product team wants to build a "Learning Progress" page so learners can see which lessons they have completed and earn certificates. The system must protect CIA **and** design privacy in from the moment data is defined.

### 6.1. Starting from Purpose and Minimal Data

| Data | Illustrative Purpose | Design Decision |
| --- | --- | --- |
| Learner ID | Link the correct account to progress | Use an internal ID instead of national ID numbers where possible. |
| Course ID, completion status | Display progress and check certificate eligibility | Store only fields sufficient for the feature; avoid collecting out-of-purpose data. |
| Email | Sign in or send course-related notifications per product design | Distinguish essential notifications from marketing content; apply appropriate processing basis and choices for each purpose. |
| Phone number | Not needed for the progress page if no feature depends on it | Do not require it merely to complete a profile. |
| Technical access data | Operations, troubleshooting, and system protection | Limit content, viewers, and retention period; avoid logging unnecessary information. |

After defining needs, the team can describe the policy in an **illustrative** configuration format—not yet a directly deployable system configuration:

~~~yaml
dataset: learning_progress
purpose: hien_thi_tien_do_va_xet_chung_chi
fields:
  - learner_id
  - course_id
  - completion_status
  - updated_at
read_access:
  learner: own_records
  assigned_instructor: scoped_records
  support: only_when_handling_authorized_case
sharing: only_approved_purposes_and_recipients
retention: follow_approved_retention_schedule
deletion: apply_when_eligible_and_propagate_to_related_systems
~~~

Values such as **actual retention periods, data recipients, sharing conditions, and processing bases** must be determined based on product requirements, privacy assessments, and applicable regulations, not inferred from the example.

### 6.2. Applying the Four Properties to the Business Flow

~~~mermaid
flowchart TD
    A["Define purpose and minimal data"] --> B["Provide notice and collect appropriately"]
    B --> C["Store: access control, encryption, data validation"]
    C --> D["Use: enforce per-record authorization"]
    D --> E["Limited sharing and logging"]
    E --> F["Review retention limits"]
    F --> G["Delete/anonymize when eligible"]
    D --> H["Receive data subject request"]
    H --> I["Verify appropriately and process"]
    I --> C
    I --> G
~~~

- **Confidentiality:** Learner A views only A's records; instructors view only their assigned classes; support staff view only within the scope of an authorized ticket.
- **Integrity:** Progress changes only via valid completion events or authorized edits; duplicate events do not falsely inflate completion counts.
- **Availability:** Learners can still view progress or see clear service status when one component fails; data is backed up with tested recovery procedures.
- **Privacy:** Purpose, display/sharing scope, retention period, and how to request access or rectification are clearly disclosed; any new secondary purpose must be reviewed before reusing data.

If a manager proposes sending progress data to an advertising partner, the first question is not "Is the API connection encrypted?", but rather "**Is this new purpose permitted, disclosed, and supported by an appropriate basis; what level of data is needed; and what choices do the individuals have?**" Only after a valid assessment are confidentiality, integrity, and availability controls designed for the approved sharing flow.

## 7. Checkpoints Across the Personal Data Lifecycle

To practice **Privacy by Design**, embed privacy requirements into each step rather than merely adding a policy page at the end of development.

| Stage | Privacy Decisions Needed | How CIA Supports It |
| --- | --- | --- |
| **Design** | Define purpose, minimal data, recipients, processing basis, risks, and whether an impact assessment is needed. | Build threat models, access-control requirements, data correctness, and resilience. |
| **Collection** | Provide transparent notice, collect only necessary fields, handle choices appropriately. | Protect forms, transmission sessions, and defend against tampering and invalid input. |
| **Storage** | Classify data, define storage locations and retention limits; limit unnecessary duplication. | Encryption, access controls, data constraints, and secure backups. |
| **Use** | Process only within the defined purpose and scope; review any reuse. | Per-operation authorization checks, change logging, service continuity. |
| **Sharing** | Verify recipient, purpose, minimal data, partner responsibilities, and transfer conditions. | Secure channels, permission limits, access monitoring, data reconciliation. |
| **Retention and review** | Set limits by data category/purpose, update when conditions change. | Prevent unauthorized modification of retention schedules, govern copies, test recoverability. |
| **Rights fulfillment** | Receive, proportionally verify, evaluate conditions, execute, and respond to requests. | Protect the requester, preserve processing-state integrity, keep the channel operational. |
| **Deletion or anonymization** | Handle eligible data in primary systems, copies, and receiving systems; document valid exceptions. | Controlled deletion, prevent restoration of deleted data, maintain minimal proof logs where needed. |

**Privacy impact assessments** (PIA/DPIA depending on the applicable framework) should be considered early when processing flows carry significant risk: sensitive data, large scale, systematic monitoring, vulnerable groups, multi-source combination, or complex sharing. The assessment should state the purpose, necessity and proportionality, risks to individuals, mitigations, accountable owners, and remaining open decisions.

### Retention, Deletion, and Backups Must Align

A valid deletion request can involve primary databases, caches, search indexes, analytics systems, exports, and partners. Each location needs an accountable owner, an execution or confirmation mechanism, and approved exception rules.

For backups, not every system can safely delete individual records immediately. It may be necessary to apply the shortest appropriate retention lifetime, restrict backup usage, protect access, and **reapply deletion/restriction states upon restoration**. The specific approach must be evaluated alongside technical requirements and applicable obligations; do not promise immediate deletion across every backup unless execution is guaranteed.

## 8. Easily Confused Scenarios

| Scenario | Related Properties | Lesson |
| --- | --- | --- |
| Database is well encrypted, yet continuously collects location history when the feature does not need it. | Confidentiality may be strong; privacy still has issues. | Encryption does not replace purpose limitation and minimization requirements. |
| User opts out of marketing, but the system sends data to the marketing tool using stale state. | Privacy control and integrity. | Choices must synchronize accurately and be verifiable in application. |
| Support staff use a shared account to edit customer profiles. | Confidentiality and integrity. | Individual authentication, access control, and proper traceability are required. |
| After an incident, backups restore information that had previously been validly deleted. | Availability and privacy. | Technically successful recovery also requires reconciling deletion/restriction requests. |
| To troubleshoot errors, the app logs full personal profile contents. | Availability, confidentiality, and privacy. | Observability should collect only truly needed data, with separate permissions and retention limits. |
| A person tries to view their own data but hits errors for several days. | Availability and ability to exercise rights. | An alternative channel or appropriate incident-handling process is needed. |

No property should be optimized in isolation. For instance, increasing copy counts may improve availability but expands the surface area of data to protect and delete; keeping detailed logs aids traceability but can also increase the amount of personal data processed. The solution is to **choose measures sufficient for the purpose, measure residual risk, and evaluate impact across the entire lifecycle**.

## 9. Pre-Release Design Review Questions

During a review of a product involving personal data, product, engineering, operations, and privacy owners can jointly answer:

1. **Purpose:** What data does the feature genuinely need? Can any field be removed, retention shortened, or replaced with aggregated data?
2. **Transparency:** Does the user notice accurately reflect actual processing flows and data recipients?
3. **Basis and choice:** Has each purpose been reviewed for its processing basis and appropriate user choices?
4. **Confidentiality:** Who has read/export/share access? Are permissions checked server-side per resource? Are logs, exports, and service accounts protected?
5. **Integrity:** Who can modify data? How are erroneous edits detected, concurrency handled, reconciled, and rectified?
6. **Availability:** When a component fails, how are users affected? Are backups, restore tests, and recovery targets in place?
7. **Sharing:** What minimal data goes to each partner? Are there governance mechanisms for onward use, retention, deletion requests, and incidents?
8. **Retention/deletion:** What are the retention schedules and start triggers? Do they cover caches, logs, indexes, analytics, and backups?
9. **Rights fulfillment:** Are there channels for intake, proportional verification, exception decisions, execution, and response? Does state propagate to related systems?
10. **Risk:** Is a PIA/DPIA or additional review required before launch? Who accepts residual risk and tracks remediation actions?

To verify in operations, you can track **policy-enforced access denial rates**, detected out-of-scope access attempts, successful recovery test rates, data discrepancy errors, turnaround times for valid data subject requests, overdue unprocessed data past retention, and deletion completion across related systems. Metrics must be carefully defined to avoid turning metric collection into an unnecessary new source of personal data.

## 10. Self-Check Comprehension

**Scenario 1.** An app encrypts personal data at rest and in transit. The product team wants to use learning history to advertise another service, a purpose not previously defined.

**Question:** Is encryption already enough to guarantee privacy?

**Answer hint:** No. Encryption supports **confidentiality**, but the new use purpose still needs evaluation for appropriateness, processing basis, transparency, necessary data level, and data subject rights before deployment.

**Scenario 2.** A learner submits a request to fix misrecorded progress. The system updates the value in the primary database, but certificate reports still use an old replica.

**Question:** Which properties are affected?

**Answer hint:** **Integrity** is affected because systems are inconsistent; **privacy control** is also affected if a valid rectification request has not been fully executed. Data sources, synchronization flows, reconciliation, and outcome notifications must be reviewed.

**Scenario 3.** An operations team keeps all backups forever to guard against incidents. Users can log in and request account deletion, yet their data remains intact in numerous historical backups.

**Question:** Does increasing availability justify this retention practice?

**Answer hint:** It cannot automatically justify it. **Availability** must be balanced against valid purposes and retention limits. The team needs backup expiration schedules, protective measures, a workflow to handle deletion requests within applicable bounds, and a way to prevent deleted data from reappearing after restoration.

## Takeaways

- **Confidentiality:** only authorized parties can know the data.
- **Integrity:** data is accurate, consistent, and changes only validly.
- **Availability:** authorized users can access data and services when needed.
- **Privacy and control:** personal data is processed purposefully, minimally, transparently, and on an appropriate basis; data subject rights and requests are fulfilled within applicable bounds.

**A trustworthy system requires both CIA and privacy, designed and verified throughout the personal data lifecycle.**
