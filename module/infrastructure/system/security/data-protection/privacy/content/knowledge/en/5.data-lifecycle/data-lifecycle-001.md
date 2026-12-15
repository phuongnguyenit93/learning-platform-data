# Stages of the Data Lifecycle

> **Chapter:** Data Lifecycle  
> **Scope:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from defining purpose and minimizing collection to transparency, exercising data subject rights, managing sharing, retention, deletion, and conducting privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Describe the main stages of the **data lifecycle** and explain why early-stage decisions affect later stages.
2. Distinguish between **collection**, **storage**, **use**, **sharing**, **retention**, and **end of processing**, including when data flows across multiple systems.
3. Identify appropriate privacy questions and safeguards for each stage following the **Privacy by Design** approach.
4. Recognize personal data in primary databases, logs, caches, backups, analytics stores, third-party providers, and inferred outputs.
5. Design a verifiable data flow inventory, retention rules, and workflows for fulfilling data subject rights.
6. Perform a preliminary privacy impact assessment when purposes, partners, or data processing methods change.

## 1. Why View Data as a Lifecycle?

A learner creates an account on a training platform. They enter their email and display name, choose a study reminder time slot, and begin completing lessons. Services store progress, the notification system sends reminders, the analytics team generates completion rate reports, and operations tools record logs for incident troubleshooting.

Six months later, the learner wants to close their account and requests processing of their related data. If the engineering team only knows about the account profile table, they may overlook:

- Progress in the learning data store.
- Event history in the analytics warehouse.
- Contact data at the notification provider.
- Cookies or identifiers in analytics tools.
- Logs and export files used for customer support.
- Caches, backups, and inferred data about learning support needs.

The **data lifecycle** is a way of viewing the entire journey of data from the moment a processing need arises until processing ends. It helps an organization know **what data exists, why it exists, where it resides, who uses it, how long it is kept, and how it ends**.

For personal data, the lifecycle is not merely a storage problem. Each step can affect privacy, safety, autonomy, and individual rights.

## 2. Overall Map: Stages of the Data Lifecycle

There is no single stage-naming convention that applies to every organization. In this lesson, we use a practical model consisting of:

1. **Purpose definition and design** (*plan/design*).
2. **Collection or acquisition** (*collect/acquire*).
3. **Classification, validation, and storage** (*classify/validate/store*).
4. **Access, use, and transformation** (*access/use/process*).
5. **Controlled sharing or transfer** (*share/disclose/transfer*).
6. **Retention, review, and operational protection** (*retain/maintain*).
7. **End of processing: deletion, appropriate anonymization, or retention under justified exceptions** (*dispose/erase/anonymize*).

~~~mermaid
flowchart TD
    A[1. Purpose definition and design] --> B[2. Collection or acquisition]
    B --> C[3. Classification, validation, and storage]
    C --> D[4. Use, processing, transformation]
    D --> E[5. Sharing or transfer]
    D --> F[6. Retention and review]
    E --> F
    F --> D
    F --> G[7. Deletion / anonymization / end of processing]
    D -. New purpose requires re-evaluation .-> A
    E -. Recipient changes .-> A
~~~

This model is a **map of responsibilities**, not a straight line that passes through each stage only once. Data may be used multiple times, generate new data, pass through other systems, or return to the design stage when needs change.

### 2.1. Generated Data Has Its Own Lifecycle

For example, a learner submits quiz answers (**input data**), the system calculates scores (**derived data**), and a model predicts "needs support" (**inferred data**). Each new record may require its own purpose, access limits, and retention rules.

One should not assume that deleting the source data automatically causes all derived outputs to disappear. Artifacts such as exported reports, search indexes, or scores must be inventoried and have appropriate handling procedures.

### 2.2. The Role of Privacy by Design

**Privacy by Design** embeds privacy requirements directly into product development, data models, APIs, processing flows, and operations. This matters because decisions at the beginning of the lifecycle affect the end:

- Collecting less data means fewer copies and less data to delete.
- Separating data by purpose makes it easier to restrict access permissions and retention periods.
- Designing end-of-processing points from the start reduces the risk of data being forgotten in secondary stores.
- Recording where data is shared enables sending update or deletion requests to recipients.

## 3. Stage 1 — Purpose Definition and Design

This is the critical stage **before** a new data field exists in the system.

**Core question:** *Why do we need to process this data, and can we achieve the same purpose with less information?*

### 3.1. Turning Product Requirements into Processing Purposes

Vague requirement: "Collect more learner information to improve the experience."

Specific requirement: "Save completed lesson IDs per account so learners can resume from their previous position when logging in on another device."

The second purpose helps identify data that may be needed (account ID, lesson ID, completion status), data whose necessity is unclear (precise GPS coordinates, phone contacts), and when the data is no longer needed for the function.

### 3.2. Initial Design Decisions

| Decision | Question to Answer | Expected Outcome |
| --- | --- | --- |
| **Purpose** | What need does the processing activity serve? | A specific, explainable, and verifiable purpose. |
| **Basis for processing** | What valid basis exists under applicable regulations? | Grounds reviewed for each activity and context. |
| **Data categories** | Which fields or events are genuinely needed? | A minimal data list and justification of necessity. |
| **Data subjects** | Whose data is processed, including non-registered individuals? | Identification of affected groups and special circumstances. |
| **Notice and rights** | What do users need to know, choose, and request? | Notice content and a feasible rights-fulfillment workflow. |
| **Flows and recipients** | Where does data go, and who views or further processes it? | Flow diagrams and responsible parties. |
| **Retention/end of life** | When is it no longer needed, and how does processing end? | Retention rules and deletion design from the outset. |
| **Risks/impacts** | If used for the wrong purpose, inaccurate, or abused, who suffers harm? | Risk assessment and mitigation measures before release. |

**Consent** should not be treated as the sole basis for all processing, nor should user input of information be treated as permission to use it for every purpose. The basis for processing, notice conditions, rights, and exceptions must be determined according to applicable law and the specific context.

### 3.3. Privacy by Default

Default settings should restrict collection, use, and sharing to what is necessary for the function. If a study reminder feature only needs the learner's chosen time zone, precise GPS should not be enabled by default. If an individual learning feature does not require publicizing progress, profiles should start with an appropriate visibility scope.

**Stage 1 output:** design requirements clearly stating purpose, necessary data, reviewed processing basis, responsible owner, data flows, notice, risks, retention period, and end-of-processing criteria.

## 4. Stage 2 — Data Collection or Acquisition

Data enters the system through many paths, not only via forms:

- **User-provided:** email, display name, answers, uploaded files, preference selections.
- **System-observed:** button clicks, access timestamps, IP address, session ID, learning events, error logs.
- **System-inferred/generated:** scores, learner segments, support need predictions.
- **Transferred by third parties:** data sent by a support service or partner within a defined scope.

### 4.1. Minimal Collection

Data minimization operates across multiple levels:

1. **Fewer fields:** do not ask for a home address for learners reading articles online when there is no valid need.
2. **Sufficient precision:** choose a region or time zone instead of GPS if the feature does not need exact location.
3. **Sufficient frequency:** record completion status instead of every mouse movement if only progress calculation is needed.
4. **Fewer linkages:** do not pass the same persistent identifier to multiple providers when unnecessary.
5. **Just in time:** only collect additional information when the feature requires it, with appropriate conditions and notice.

**Example:** a personal progress-saving feature may need an account ID and lesson ID. A content improvement report may only need appropriately aggregated completion counts. The same identifying dataset does not necessarily have to be used for both purposes.

### 4.2. Transparency at the Point of Collection

Before or at the appropriate time, individuals whose data is collected need to be informed in accordance with applicable requirements regarding data types, purposes, processors, recipients, retention periods or criteria, and related rights. Short in-interface notices can be combined with easily accessible detailed information.

For automatically collected data, development teams need to inspect SDKs, cookies, logs, and telemetry. A field "not appearing on a form" does not mean it is not collected or does not require a transparency assessment.

### 4.3. Typical Risks at the Point of Collection

| Risk | Scenario | Mitigation Measure |
| --- | --- | --- |
| Over-collection | Requiring identity documents to view content that needs no identity verification | Remove unnecessary fields or design a less data-intensive verification method. |
| Sensitive data in URLs | Private search keywords appearing in query strings and logs | Avoid placing sensitive content in URLs or logs. |
| Unclear collection sources | SDK automatically sends device IDs and events to partners | Inspect actual network traffic and adjust integrations. |
| Other people's data | Users upload photos or documents containing third-party data | Minimal upload guidance, processing controls, and access restrictions. |
| Notice mismatched with reality | Policy only mentions email, while the system tracks detailed behavior | Fix processing flows or update notice content and grounds accordingly. |

**Stage 2 output:** data received within the defined scope, with provenance traceable to the required extent, appropriately notified, and without "hidden" collection outside the design.

## 5. Stage 3 — Classification, Validation, and Storage

Immediately upon intake, data must be governed according to its identifiability, content, purpose, and protection requirements.

### 5.1. Classification Beyond Field Names

| Characteristic | Example | Design Implication |
| --- | --- | --- |
| Direct identifier | Email tied to an account, national ID number | Must restrict viewers, sharing, and copying. |
| Indirect identifier | Cookie ID, device ID, IP combined with history | Can identify when linked; do not assume anonymous by default. |
| Behavioral data | Articles read, access times, service usage frequency | Can reveal habits and support unexpected inferences. |
| Sensitive data | Health information, biometrics used for identification, data specially categorized by law | May require additional measures under applicable regulations. |
| Derived data | Risk scores, progress predictions, interest profiles | Can be personal data even when generated by algorithms. |

### 5.2. Quality and Reliability

Inaccurate data can lead to wrong decisions. Appropriate measures may include:

- Validating format and minimal constraints at the point of entry.
- Distinguishing self-declared user information from verified information if the purpose requires it.
- Allowing users to correct updatable data in accordance with applicable rights.
- Detecting synchronization errors, duplicate data, or lost events due to network drops.
- Avoiding drawing firm conclusions from weak signals, such as treating page open duration as a direct measure of concentration.

Do not collect additional verification data merely because it is technically possible; the verification level must serve a specific need and basis.

### 5.3. Secure Storage and Access Control

Engineering teams typically need to combine encryption, authentication, duty-based authorization, key management, appropriate logging, copy control, and incident monitoring. A secure system still requires assessing the processing purpose: **information security and privacy protection are related, but do not replace each other**.

For example, a support agent validly authorized to handle billing inquiries does not necessarily need to view full lesson history, predicted scores, or counseling notes.

### 5.4. Separating Data by Purpose

You can design:

- **Account store:** contact data, authentication, and account status.
- **Progress store:** lesson status per account.
- **Content reporting store:** statistics with reduced granularity, limiting identification risk.
- **Operational log store:** logs needed for security/troubleshooting with separate permissions and lifecycle.

These stores do not necessarily have to be separate physical databases, but logical separation, permissions, purposes, retention periods, and access paths must be clear enough for governance.

**Stage 3 output:** data classified, quality-checked proportionally, and stored in an environment with specific permissions, safeguards, and governance rules.

## 6. Stage 4 — Access, Use, and Transformation

This is the stage where data generates value for users and the organization. It is also when data is most prone to being used beyond its intended purpose or combined to create new information.

### 6.1. Purpose Limitation

If email addresses were collected to send class notifications, reusing that list for a marketing campaign or providing it to partners is a different purpose. Appropriateness, processing basis, and related obligations must be evaluated before expanding use.

One technical control is binding datasets and APIs to specific purposes in documentation and authorization systems. Administrators should not be granted query access to all data merely for convenience.

### 6.2. Source Data, Derived Data, and Conclusions

| Artifact | Origin | Risks to Identify |
| --- | --- | --- |
| Learner clicks **Complete Lesson A** | Interaction event | Attaching to the wrong account or sending excessive extra fields. |
| Learner completed 4/10 lessons | Computed from lesson statuses | Inaccurate or out-of-sync progress data. |
| System labels "at risk of dropping out" | Prediction rules/model | Wrong prediction, interpreted as fact, or used for adverse decisions. |

Inferred outputs can be personal data if they relate to an identifiable person; they must be controlled throughout their lifecycle and reviewed for updates when inputs change. Do not assume model outputs are anonymous by default.

### 6.3. Pseudonymization, Anonymization, and Aggregation

- **Pseudonymization:** replacing direct identifiers with another code. If cross-referencing or re-identification remains possible, the data generally still needs to be governed as personal data.
- **Anonymization:** processing so individuals cannot be identified under applicable standards and context; re-identification risk from remaining data and supplementary sources must be evaluated.
- **Aggregation:** computing group-level metrics. Aggregation can reduce risk, but groups that are too small or overly granular filters can still expose an individual.

Data should not be called "anonymous" merely because names were removed, IDs were swapped, emails were hashed, or an aggregated chart was built.

### 6.4. Checking Access Permissions and Accuracy of Use

Control points typically include checks at both API and UI levels, least privilege, separation of duties, monitoring data exports, and impact testing when outputs are used to support or evaluate people.

**Stage 4 output:** all uses and transformations can be explained; significant generated data is governed; access limits and inaccuracy handling have practical procedures.

## 7. Stage 5 — Sharing and Transfer

Sharing can occur via APIs, file exports, email, SDKs, service providers, internal teams, or transferring data to another system. One should not count only external partners; **excessive internal access beyond job duties is also a privacy risk**.

### 7.1. Pre-Sharing Checklist Questions

| Question | Why It Matters |
| --- | --- |
| Who is the recipient and for what purpose are they receiving it? | Defines accountability and limits further use. |
| Which fields or events are shared? | Prevents sending excess data or unnecessary identifiers. |
| Is the recipient allowed to combine it with other data? | Linking can increase identifiability and inference capability. |
| Are there subprocessors or onward transfers to other systems? | The data lifecycle may extend beyond the original system. |
| Is it transferred across geographical/legal jurisdictions? | Data transfer obligations may arise under applicable regulations. |
| How is data retained, protected, returned, or deleted? | Individual rights and end-of-processing workflows must be feasible. |
| Who handles access/correction/deletion requests and incidents? | Avoids having no accountable point of contact. |

### 7.2. Example: Integrating a Study Reminder Service

To send study reminders via email, a provider may only need the recipient address, message content, and a necessary transaction ID. Sending the entire quiz score history or list of articles read is generally unnecessary if it does not serve notification delivery.

Design measures include server-side payload restriction, automated field checks in SDKs, appropriate purpose and retention bindings, access controls at the provider, and a notification flow when learners change contact details or request data handling.

**Stage 5 output:** knowing where data has gone, what recipients are permitted to do, corresponding obligations and measures, and how to handle updates, restrictions, or termination of sharing.

## 8. Stage 6 — Retention, Maintenance, and Review

**Retention** is the decision about how long data exists and based on what need. Data remaining in a system, even if never opened, still poses a risk of future access, reuse, or exposure.

### 8.1. There Is No Single Retention Period for All Data

Retention periods or criteria should be tied to **data categories and purposes**:

| Data Type | Example Purpose | Retention Review Criteria |
| --- | --- | --- |
| Account profile | Provide and administer account | Is it still needed to maintain the service and meet applicable obligations? |
| Progress status | Allow learner to resume course | Does it still serve learner progress and expectations? |
| Raw analytics events | Generate lesson effectiveness metrics | After aggregation, is raw individual-level data still needed? |
| Operational/security logs | Troubleshoot errors, detect incidents, and conduct appropriate investigations | How long is sufficient for operational/security needs and related obligations? |
| Data at notification provider | Deliver and verify notifications | Once delivery is complete, which records can be deleted/restricted? |
| Records proving request fulfillment | Demonstrate resolution of requests | What minimal evidence is needed and under what basis? |

The same retention period should not be set merely because data resides in the same database. Some data needs short retention, while other data may have to be kept under justified obligations; practical rules must be determined by activity and applicable law.

### 8.2. "Cold Storage" Does Not Automatically Solve Privacy

Moving data to infrequently accessed storage may reduce costs and access surface, but **does not automatically make prolonged retention necessary**. Archival storage still requires permission limits, appropriate encryption, deletion criteria, and the ability to fulfill justified requests.

### 8.3. How Can a Data Retention Policy Be Represented?

Configuration example **illustrating structure**, not prescribing legal timeframes:

~~~yaml
dataset: learning_events_raw
purpose: "Compute content effectiveness reports"
data_subject: "Learner"
owner: "Data team"
identifiability: "Linkable to account"
retention:
  criterion: "End after aggregation and verification needs expire"
  legal_exception: "Review under applicable obligations if any"
storage_locations:
  - "event_store"
  - "analytics_staging"
downstream:
  - "content_metrics_aggregated"
end_of_life:
  action: "Delete raw events when eligible"
  verification: "Reconcile primary store, staging store, and providers"
~~~

This configuration illustrates **fields requiring governance**, not a complete policy or executable enforcement script. For a real system, clear durations/conditions, approvers, enforcement methods, exception workflows, and appropriate execution evidence are required.

### 8.4. Review Is Continuous Work

Retention periods and safeguards must be reviewed when processing purposes change, new user groups or sensitive data are added, new providers are connected, pipelines are added, or applicable regulations change.

**Stage 6 output:** data and copies have an owner, purpose, basis for retention, processing deadline, and review evidence.

## 9. Stage 7 — End of Processing: Deletion, Anonymization, or Retention Under Justified Exceptions

This is not merely deleting an account record. Data can exist across many layers with dependencies:

~~~mermaid
flowchart TD
    U[Learner profile] --> A[(Primary database)]
    U --> B[(Learning progress)]
    U --> C[(Event store and reports)]
    U --> D[(Logs / Cache / Index)]
    U --> E[(Backups)]
    U --> F[Providers]
    B --> G[Inferred outputs]
    A -. Evaluate rights / exceptions .-> X[End-of-processing workflow]
    B -. Request scope .-> X
    C -. Retention / conditions .-> X
    D -. Purge cycle .-> X
    E -. Recovery policy .-> X
    F -. Contractual obligations .-> X
    G -. Generated data .-> X
~~~

### 9.1. Distinguishing End-of-Lifecycle Options

| Measure | Meaning | Points of Caution |
| --- | --- | --- |
| **Data deletion** | Removing data from retention/processing scope per applicable workflow | Must account for copies, indexes, secondary systems, and recipients. |
| **Appropriate anonymization** | Processing so individuals can no longer be identified under applicable standards and context | Removing names or swapping IDs alone does not prove anonymization; re-identification risk must be checked. |
| **Restriction of processing** | Continuing to store while limiting permitted operations when justified | Requires technical controls and monitoring to prevent out-of-scope use. |
| **Retention under valid exception** | Part of the data must or may still be kept under applicable obligations/grounds | Retained data must not be used by default for other purposes. |

Fulfilling deletion or end-of-processing requests depends on applicable regulations, conditions, and exceptions. One should not promise immediate deletion of everything when systems or legal obligations do not permit it, nor use backups as an excuse to retain data indefinitely.

### 9.2. Deletion Request Fulfillment Workflow

1. **Intake and appropriate verification:** know who is making the request and rights over which data, without collecting excessive extra information.
2. **Assess scope and grounds:** determine how far the request applies and which exceptions or retention obligations are relevant.
3. **Locate where data exists:** databases, event stores, logs, caches, search indexes, export files, support systems, partners, inferred data, and backups.
4. **Execute appropriate actions:** delete, restrict, genuinely anonymize, or retain within justified scope; coordinate with recipients.
5. **Prevent unintended recreation:** check synchronization systems, queued jobs, and recovery procedures.
6. **Verify and respond:** reconcile results, retain minimal evidence, and respond according to applicable procedures and timelines.

### 9.3. Backups and Recovery Incidents

Backup systems may not support deleting a single record across every snapshot immediately. In such cases, backup lifecycle rules, access limits, recovery governance, and measures to prevent reintroducing deleted data into normal operations are required. Solutions like **encryption key deletion** are only useful if the architecture truly ensures the corresponding data cannot be decrypted via other keys or copies; it should not be assumed by default to be complete erasure.

**Stage 7 output:** end of processing with clear scope, applied to relevant copies, with verification evidence and appropriate explanation to affected individuals.

## 10. Cross-Cutting Requirements Across All Stages

Certain responsibilities do not appear at just one stage:

| Requirement | Cross-Cutting Practice |
| --- | --- |
| **Purpose and processing basis** | Assess before collection; review when data is used for a new purpose. |
| **Minimization** | Reduce input fields, event granularity, number of viewers, recipients, and retention time. |
| **Transparency** | Provide notice at interaction points; update when processing activities change. |
| **Accuracy** | Fix input errors and check related derived/inferred outputs. |
| **Information security** | Proportionate authorization, transit/storage security, monitoring, and incident response. |
| **Data subject rights** | Have paths to locate data, evaluate requests, and execute across real systems. |
| **Accountability** | Have owners, processing activity descriptions, decisions, and verification evidence. |
| **Impact assessment** | Examine consequences for data subjects based on risk level and applicable requirements. |

### 10.1. Data Subject Rights Must Be Traced Across the Lifecycle

Depending on applicable regulations, individuals may have rights to be informed, access, rectify, request erasure, object, withdraw consent, or other rights. A request typically traverses multiple stages:

~~~mermaid
flowchart LR
    A[Receive request] --> B[Appropriate verification]
    B --> C[Locate data and recipients]
    C --> D[Assess rights and exceptions]
    D --> E[Execute across systems]
    E --> F[Verify, respond, retain minimal evidence]
~~~

**Example:** when a learner updates their email, beyond the account table one must check the notification service, authorized partner lists, and synchronized data. When a learner requests deletion, one must determine which generated data remains tied to the account and which data must be retained under appropriate obligations.

### 10.2. Privacy Impact Assessment

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)**, depending on the applicable framework, helps preview risks to individuals when processing data at a sensitivity level, scale, or form with significant impact. Naming, mandatory thresholds, procedures, and documentation obligations vary by regulation.

Questions to ask:

1. What activity is proposed and what is its specific purpose?
2. Who is affected, including those not directly registered for the service?
3. Are the data and processing flows necessary and proportionate?
4. Is data linked, inferred, monitored, or transferred to other parties?
5. Could consequences include loss of autonomy, exposure of private life, inaccurate evaluation, discrimination, or financial harm?
6. What verifiable mitigations exist, and who is accountable for residual risk?
7. When is reassessment needed, such as when adding AI models, SDKs, or new purposes?

Impact assessments must examine **affected people**, not just list security vulnerabilities.

## 11. Managing Data Flows in Real Systems

An application often has many data points outside the primary database. Example diagram:

~~~mermaid
flowchart TD
    S[Learner] -->|Email, preferences| W[Web application]
    W -->|Account data| A[(Account DB)]
    W -->|Lesson completion| P[(Progress DB)]
    W -->|Minimal events| Q[Event Queue]
    Q --> L[(Analytics Store)]
    L --> T[Aggregated reports]
    W -->|Necessary logs| O[(Operational Logs)]
    W -->|Notification requests| N[Notification Provider]
    A --> B[(Backup)]
    P --> B
    A -. Justified update / deletion .-> R[Rights and lifecycle workflow]
    P -. Justified update / deletion .-> R
    L -. Retention review .-> R
    O -. Retention review .-> R
    N -. Recipient coordination .-> R
    B -. Backup/restore policy .-> R
~~~

### 11.1. How to Map Data

Pick an event, such as `lesson_completed`, and record:

- **Source:** which action generates it, and does it include identifiers?
- **Transmission path:** which APIs, queues, services, SDKs, or partners does it pass through?
- **Storage locations:** which primary stores, logs, staging, warehouses, caches, or backups?
- **Purpose:** what does each party use the data for?
- **Access permissions:** who can view, edit, export, or combine it?
- **Generated data:** what reports, scores, predictions, or alerts?
- **Deadlines/criteria:** when must it be reviewed or processing ended?
- **Rights flow:** if an access/correction/deletion request arrives, which systems must participate?

Do not draw diagrams solely from API documentation. Compare against **actual live traffic and data**, especially fields automatically collected by SDKs, system logs, and analytics tools.

### 11.2. Purpose-Based Data Inventory Table

| Dataset | Purpose | Primary Store / Copies | Accessing Parties | End-of-Life Criteria |
| --- | --- | --- | --- | --- |
| Account information | Authentication, account maintenance | Account DB, backups; related services | Learner; account service; authorized support | When no longer needed to serve the account or upon valid request, considering retention obligations. |
| Learning state | Remember progress | Progress DB, backups | Learner; learning service; authorized advisors if needed | When progress storage need and other retention grounds expire. |
| Raw analytics events | Generate content metrics | Queue, analytics staging, necessary logs | Authorized analytics team | After purpose is fulfilled and valid verification needs end. |
| Content reports | Evaluate lessons | Reporting store | Content team | Review identifiability and need to maintain reports. |
| Notification delivery data | Send messages | Delivery service and related records | Provider within contract scope | Per delivery, support needs, and defined obligations. |

The criteria above are **examples of how to frame questions**, not a universal retention period. Real systems must agree on enforceable conditions and approval responsibilities.

## 12. Case Study: An Account Deletion Request Across the Data Lifecycle

### 12.1. Initial System

An online learning platform uses:

- Account DB storing login profiles.
- Progress DB storing completed lessons.
- Queue emitting lesson completion events.
- Analytics store saving raw events with account IDs.
- Notification service storing email addresses and delivery history.
- Monitoring tools potentially logging IP addresses and error requests.
- Periodic backups of critical systems.

A learner clicks **Close account and submit data deletion request**. The engineering team only deletes the record in Account DB and replies "all data has been deleted."

### 12.2. Diagnosis by Stage

| Stage | Gap | Remediation |
| --- | --- | --- |
| **Design** | No map of where related data is stored | Link sources, purposes, stores, copies, and recipients in an inventory. |
| **Collection** | Events contain account ID even though reports only need aggregated stats | Consider reducing raw data or separating purposes/identifiers. |
| **Storage** | Secondary stores lack lifecycle owners | Assign responsible owners and retention criteria for each dataset. |
| **Use** | Learning prediction labels are not linked to correction/deletion workflows | Identify which derived outputs depend on which data. |
| **Sharing** | Unknown how long the notification service retains information | Confirm sharing flows and recipient coordination workflows. |
| **Retention** | Event store and logs lack review schedules | Establish retention policies, enforcement mechanisms, and reconciliation evidence. |
| **End of life** | Only deleted Account DB | Process request scope across related stores; govern backup/restore and valid exceptions. |

### 12.3. Redesigning the Workflow

1. Receive request; verify and assess grounds, scope, and exceptions.
2. Consult the data inventory to identify relevant stores and recipients.
3. Dispatch controlled jobs to each system requiring processing, including derived data stores when appropriate.
4. Track outcomes, failures, and cases that cannot be processed immediately due to retention obligations or governed technical constraints.
5. Check against recreation of deleted data via synchronization or backup restoration.
6. Respond to the learner and retain minimal evidence per applicable requirements.

Illustrative state model:

~~~text
RECEIVED
  -> IDENTITY_CHECKED
  -> SCOPE_AND_EXCEPTIONS_REVIEWED
  -> PROCESSING_IN_SYSTEMS
  -> VERIFIED
  -> RESPONDED

In case of exceptions or technical issues:
  -> NEEDS_REVIEW / PARTIAL_WITH_JUSTIFICATION
  -> RESOLUTION
  -> VERIFIED
~~~

These are example state names; organizations must design workflows matching actual rights and obligations. **Do not mark as succeeded while secondary systems remain unverified**, unless outcomes and exceptions have been evaluated and accurately explained.

### 12.4. Post-Change Verification Method

The engineering team should maintain a test account with sample data across corresponding stores, execute the account closure flow, and verify:

- Source data has been properly processed.
- Derived outputs and related copies are processed within scope.
- Caches and indexes no longer expose or unintentionally recreate data.
- Recipients fulfill responsibilities per agreements and regulations.
- Backup restoration does not resurrect data whose processing has ended.
- Audit logs provide necessary evidence without storing excess personal data.
- The response sent to the requester accurately describes the actual outcome.

## 13. Special Scenarios Frequently Overlooked

### 13.1. Data in Logs

Error traces, URLs, IPs, user agents, or exception payloads can create personal data. Security and operational logs may need to be retained under separate criteria, but logged fields, access permissions, purposes, and retention periods must be restricted.

### 13.2. Data in Test Environments

Copying real production records to test environments can create unintended data lifecycles. Prefer synthetic or suitably anonymized data and govern any exceptions using real data.

### 13.3. Data in Caches and Search Indexes

Updates/deletions in the primary database do not automatically propagate to caches, search engines, or previously generated reports. Synchronization mechanisms, validity lifetimes, testing, and detection of lingering records are needed.

### 13.4. Data Used for Model Training

Source information may have been used to train models or generate features. Lifecycles of training sets, intermediate data, inference scores, and the impact of data processing requests must be assessed under corresponding laws and technical capabilities. One should not claim deleting a database row automatically removes all its influence from a trained model.

### 13.5. Data at Providers and Subcontractors

Data paths may continue across multiple parties. When changing providers or discontinuing a service, return, deletion, restriction of processing obligations, and execution evidence must be defined, including subcontractors within relevant scope.

### 13.6. Data Retained for Other Obligations

Some information may need to be kept to fulfill obligations or protect justified interests. Workflows must distinguish the reason for retention from the right of continued use: **being permitted to keep data for one purpose does not mean it may be used for all other purposes**.

## 14. Measuring Lifecycle Governance Effectiveness

Operational metrics can be tracked instead of merely reporting the number of written policies:

| Metric | Verification Question | Action When Issues Are Found |
| --- | --- | --- |
| **Percentage of datasets with owners** | Which personal datasets lack a designated accountable person? | Assign owners and governance metadata. |
| **Percentage of flows with clear purpose** | Are any events/SDKs missing a reviewed purpose or processing basis? | Review necessity and stop/restrict unclear flows. |
| **Percentage of datasets with retention rules** | Which stores lack deadlines or end-of-life criteria? | Establish enforceable rules. |
| **Rights fulfillment outcomes** | Did any requests fail to locate data or process the wrong scope? | Improve inventory and coordination. |
| **Deletion verification** | Does data reappear via caches, restores, or sync? | Fix recreation paths and add tests. |
| **Design-to-reality drift** | Do SDKs, logs, or partners collect beyond documentation? | Inspect payloads and adjust. |
| **Unassessed changes** | Are any new purposes or flows operating beyond approved scope? | Conduct impact assessment and decide before expanding. |

The goal is **verifiable evidence of action**, not merely completing paperwork.

## 15. Common Misconceptions

**"The data lifecycle begins when data is written to the database."**  
In practice, it begins when defining purpose and designing collection. Deciding not to collect unnecessary data is an effective safeguard.

**"The data lifecycle is the ETL (Extract–Transform–Load) pipeline."**  
ETL is a technique for moving and processing data that may sit within the lifecycle. The data lifecycle encompasses purpose, rights, sharing, retention, and end of processing.

**"If the system uses encryption, every stage is privacy-safe."**  
Encryption reduces certain security risks; it does not determine whether data genuinely needs to be collected, shared, or kept long-term.

**"Aggregated data is always anonymous data."**  
Group metrics that are too small or combined with filters can identify an individual; contextual evaluation is needed.

**"Deleting only the account table satisfies all deletion requests."**  
Progress stores, logs, event stores, reports, caches, recipients, and derived data may still exist; applicable scope and exceptions must be checked.

**"Backups are exempt from all rules because they are only for incidents."**  
Backups still require governance of retention periods, access permissions, restoration, and the risk of recreating deleted data.

**"Data already exists, so it can be used for a new purpose."**  
Technical availability does not replace assessing purpose, processing basis, notice, and related rights.

## 16. Practical Exercise

A language-learning platform wants to launch a **Smart Practice Reminder** feature. The development team proposes:

- Collecting phone number, GPS, display name, and user-chosen study time slot.
- Logging every app open, practice timestamp, and pronunciation audio uploaded by the user.
- Using an AI model to compute a "persistence score," sharing it with advisors and an external analytics provider.
- Keeping all raw events and audio indefinitely to "potentially improve models in the future."
- Allowing users to close accounts, but only deleting the record in Account DB.

**Tasks:**

1. Diagram or describe all seven lifecycle stages for this feature.
2. Identify at least five decisions that could pose privacy risks.
3. Propose minimal data if the core function is simply reminding users to study at their preferred time.
4. Identify systems and copies requiring governance when a user closes their account.
5. List three questions to clarify before sharing the "persistence score" externally.
6. Propose two pre-release checks and two periodic post-operation checks.

<details>
<summary>Reference Guide</summary>

- **Design:** the study reminder purpose is specific, but does not justify GPS, audio, or scoring. **Collection:** remove unnecessary information; prefer user-chosen reminder time/channel. **Storage:** classify audio, identifiers, and event data; apply appropriate access permissions. **Use:** limit data to the stated purpose and check consequences of AI scores. **Sharing:** evaluate recipients, data fields, onward purposes, and obligations. **Retention:** set separate criteria for reminder info, raw data, and inferred outputs. **End of life:** process related data across all systems and recipients, with exceptions on applicable grounds.
- Risks include unnecessary GPS collection, overly granular behavioral history, inaccurate inferences about learners, external sharing of labels, indefinite retention, lack of transparency, failure to fulfill rights on secondary systems, and audio exposure risks.
- If only reminding by time, contact channel, time slot, toggle status, and minimal technical delivery metadata may suffice; precise GPS or AI scores are not obviously needed.
- Must inventory account database, reminder schedules, event store, audio, model data, caches, logs, backups, exported reports, and providers.
- Must ask why the recipient needs individual scores, what purposes they are allowed to use them for, whether they can link/re-share them, and how they retain and delete them; also verify processing basis and impact on learners.
- Pre-release: inspect live traffic and API authorization; rehearse rights/deletion flows. Post-release: check for undocumented SDK events, reconcile retention/deletion policies, and assess impact if purposes change.

</details>

## 17. Checklist for New Features

- [ ] Specific processing purpose and basis for processing reviewed under applicable regulations.
- [ ] **Data subjects** identified, including indirectly affected individuals.
- [ ] Only genuinely necessary **fields, granularity, and frequency** collected.
- [ ] Notices, choices, and rights-fulfillment mechanisms reflect actual processing activities.
- [ ] Sources, systems, APIs, events, logs, SDKs, recipients, and derived data inventoried.
- [ ] Data classified, protected, authorized, and quality-controlled proportionately.
- [ ] All uses, transformations, or inferences reviewed and restricted.
- [ ] Sharing has clear purpose, scope, responsibilities, and request-handling paths.
- [ ] Each data category and copy has a **retention period or criteria** and an owner.
- [ ] End-of-processing workflow exists for source data, derived data, caches, logs, backups, and partners within applicable scope.
- [ ] Risks **to people** evaluated, especially monitoring, inference, and decisions with significant impact.
- [ ] Verified against live data flows; review schedule exists when purpose, architecture, or partners change.

## 18. Quick Summary and Glossary

| Term | Meaning |
| --- | --- |
| **Data lifecycle** | The complete journey of data from purpose definition/design to end of processing. |
| **Data inventory** | An inventory of data, systems, purposes, owners, recipients, and lifecycles. |
| **Data flow mapping** | A diagram showing where data originates, which systems it traverses, and which parties receive it. |
| **Data minimization** | Limiting data to what is necessary, relevant, and proportionate to the purpose. |
| **Purpose limitation** | Restricting processing within the scope of defined and permitted purposes. |
| **Retention** | Rules for durations or criteria to continue storing data. |
| **Deletion / erasure** | Ending retention/processing by deleting according to applicable procedures and scope. |
| **Anonymization** | Processing data so individuals cannot be identified under applicable standards and context. |
| **Pseudonymization** | Replacing identifiers with another code while linkage/re-identification capability may remain. |
| **Privacy by Design / Default** | Integrating privacy protection from design time, with default settings appropriate to the purpose. |
| **PIA / DPIA** | Methods for assessing privacy impacts/risks and control measures. |

**Closing question for every stage:** *What purpose is this data serving, who might be affected, who can use it, when is it no longer needed, and how do we verify that?*

### Guiding References

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — organizing privacy risk governance.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — privacy principles and personal data flow governance.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example of a personal data protection regulatory framework; applies only within its scope of validity and relevant conditions.

> **Application note:** this lesson describes principles and design practices, and does not prescribe processing bases, retention periods, or rights-fulfillment deadlines for all systems. In real implementations, check applicable laws, contracts, policies, data subjects, and specific processing contexts.
