# Information Required in a Notice

In the **Privacy Notices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, an effective notice does not merely say “we value your privacy.” It must help a person understand **who is processing their personal data, what data is collected or generated, why and how it is used, where it goes, how long it is kept, and what rights or choices the person can exercise**.

For example, a learning platform may collect an email when opening an account, log lesson completion events, calculate progress metrics, and use an external email service to send notifications. If the notice only says “we collect your name and email to provide the service,” learners will not fully understand progress tracking, generation of new data, or sharing with providers. Conversely, a text that lists every technology, clause, and jargon term without explaining purposes is not truly transparent either.

This lesson guides how to **identify, structure, express, and verify the information needed in a privacy notice** using a Privacy by Design approach. The items listed form a **practical review framework**, not an identical set of mandatory legal clauses across every jurisdiction. Specific content, timing, level of detail, legal bases, and rights must be verified against applicable laws, processing types, and relevant subjects.

> **Principle:** A notice must describe **actual operations** at a level readers can understand and use to make appropriate decisions. Polished wording cannot replace data minimization, access control, sharing management, retention limits, and fulfilling data subject rights.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what a **privacy notice** is and distinguish it from internal policies, terms of service, data processing agreements, and consent forms.
2. Identify key information categories to consider: **responsible party, contact details, data categories, sources, purposes, processing basis, recipients, retention periods, rights, and choices**.
3. Articulate activities easily overlooked such as **automated tracking, inferred data, behavioral analytics, automated decisions, vendor sharing, and processing in other regions**.
4. Write readable notices using a **layered model**, presenting relevant information right at the point of collection while providing a full explanation for reference.
5. Use a **data inventory**, **data flow map**, and **data lineage** to reconcile notice text against actual processing flows.
6. Distinguish giving notice from **obtaining consent**, and design explanations for choices, opt-outs, withdrawals, or exercising rights where applicable.
7. Organize versioning and update notices when purposes, recipients, data, or retention periods change.
8. Verify notice quality using user scenarios, checklists, and operational evidence.

## 2. What Is a Privacy Notice?

A **privacy notice** is information an organization provides to individuals about processing activities involving their personal data. The goal is to make processing **transparent**, so readers understand the context, know how to control their information, and can contact the responsible unit.

A notice may be placed at:

- An account sign-up screen or form submission screen.
- A screen for using a feature that collects additional data categories.
- A product’s centralized privacy explanation page.
- Notifications to users before or upon rolling out a new purpose, depending on applicable conditions.
- Documentation tailored for learners, employees, parents, instructors, or a specific group of data subjects.
- An appropriate channel when data is received **indirectly from another source**, subject to timing and notice requirements.

### 2.1. Distinguishing Commonly Confused Documents

| Document / Mechanism | Primary Function | Should Not Be Confused With |
| --- | --- | --- |
| **Privacy notice** | Explains data processing activities to data subjects. | Proof that users consented to all activities. |
| **Internal privacy policy** | Guides employees and systems to process data under organizational rules. | Information communicated to each affected individual. |
| **Terms of use** | Governs rights and obligations when using a service. | Valid consent for all personal data processing purposes. |
| **Consent / choice form** | Records choice for a specific activity when consent is the appropriate basis. | All transparency disclosures required. |
| **Vendor contract** | Establishes roles, instructions, and responsibilities between organizations. | Clear notice directed to data subjects. |
| **Impact assessment** | Analyzes necessity, impacts, and risk mitigation measures. | Public text meant to be read directly by users. |
| **Rights guide** | Instructs how to submit and track requests about data. | Full notice covering purposes, sources, and processing flows. |

An organization may use the title “Privacy Policy” for a public document aimed at users. **What matters is the actual function and content**, not just the document title.

### 2.2. Transparency Does Not Equal Requesting Consent

A notice may need to be provided **even when an activity does not rely on consent**. Conversely, an “I agree” checkbox is insufficient if users do not understand the related data and purposes.

For example, recording lesson completion status may need to be explained to learners under transparency obligations, while the activity’s processing basis must be determined separately under applicable law. If the platform wants to send optional promotional newsletters, separate choice or consent conditions must be evaluated.

**Do not use “By continuing to use, you agree to all activities described” as a substitute for determining the basis and rights for each purpose.**

## 3. Start From Real Data Flows, Not From a Text Template

A common mistake is downloading a notice template, swapping in the company name, and publishing without checking what the product actually does. That easily misses SDKs, analytics tools, inferred data, and new vendors.

Preparation should begin with:

1. **Inventory data subjects:** learners, parents/representatives, instructors, support contacts, visitors.
2. **Inventory sources and data categories:** forms, observed events, partner APIs, imported files, logs, computed/inferred information.
3. **Identify specific purposes:** sign-in, displaying progress, issuing certificates, security, support, notifications, optional analytics.
4. **Determine the processing basis for each activity** under the applicable legal framework.
5. **Draw a data flow map:** collection systems, source stores, jobs, reports, SDKs, caches, exports, and recipients.
6. **Determine retention, rights, and choices:** duration or retention criteria, correction/deletion paths, restrictions, and exceptions.
7. **Only then write the notice:** express verified findings accurately and flag gaps needing clarification.

### 3.1. Comparing an Illustrative Learning Flow

~~~mermaid
flowchart LR
    U["Learner"] -->|"Register, complete lessons"| WEB["Application"]
    WEB -->|"Necessary data"| API["Learning API"]
    API --> DB[("Account & progress store")]
    DB -->|"Compute"| REPORT[("Reporting store")]
    DB -->|"Backup"| BACKUP[("Recovery store")]
    API -->|"Notifications to send"| MAIL["Email provider"]
    WEB -->|"Events if permitted"| ANALYTICS["Optional analytics tool"]
    U -->|"Data requests"| RIGHTS["Rights support portal"]
    RIGHTS --> DB
    RIGHTS --> REPORT
~~~

From the diagram, the notice author must ask: what is the email used for? Is progress shared with instructors? Which analytics tools actually run? How does the email recipient retain data? What data arises from computations? When a learner requests correction/deletion, which systems are affected?

A line appearing on a diagram **does not automatically validate it**. If a flow has not been evaluated, the team must resolve it before publishing a description as if the activity were already permitted.

## 4. Information Group 1: Who Is Responsible for Processing?

A reader needs to know **which organization or organizations are involved in deciding and carrying out the processing of their data**, and how to contact them appropriately.

Information to consider:

- Official legal name of the organization responsible for the described purpose.
- Identifying details or contact address required under the applicable legal framework.
- Dedicated contact channel for privacy or exercising rights.
- Details of a representative, data protection point of contact, or mandatory contact person if required by law and designated by the organization.
- How roles are distinguished when **multiple organizations participate in processing** or service providers are involved.

### 4.1. Do Not List Only the Product Name

“Learning App X” may not be a legal entity or responsible party. If users submit a rights request, they need to know **which contact point can receive and process the request**.

Example wording with placeholders:

> “The entity responsible for the described activity is [verified legal entity name]. You may contact us regarding personal data via [confirmed official channel].”

**Do not publish square-bracket placeholders** or fictional addresses. Content owners must verify the information and provide a request channel staffed by real handlers.

### 4.2. When Multiple Organizations Are Involved

A platform may be operated by entity A, school B decides certain purposes for processing student data, and vendor C processes data to send emails. Roles and obligations must be evaluated **per activity**, not inferred merely from system names or contracts.

The text must avoid misleading readers into thinking A always decides all purposes or C can freely use data for all activities. Necessary distinctions under applicable law must be presented clearly at an appropriate level for users.

## 5. Information Group 2: What Personal Data Is Processed?

Describe **data categories** in reader-friendly language with honest illustrative examples. There is no need to put every technical column name into a general notice, nor should everything be lumped into an overly vague “service usage data.”

### 5.1. Grouping by Source and Origin

| Data Category | Examples in a Learning Platform | What Needs Explanation |
| --- | --- | --- |
| **User-provided** | Email, display name, answers, support inquiry content. | Which fields are required or optional, and for what purposes. |
| **Automatically observed** | Login timestamps, lesson completions, session state, necessary interaction events. | What the system records beyond user-entered content. |
| **Received from other sources** | Student rosters from schools, authentication data from linked services. | Source or source category, data types, and how used. |
| **Computed / derived** | Completion rate, remaining lessons count, learning statistics. | New values formed from source data and usage purposes. |
| **Inferred / profiled** | Support-need scores, topic interest segments, model assessments. | Usage, uncertainty, significant consequences, and recipients. |
| **Operational / security data** | Minimized error logs, authentication history, anti-abuse events. | Service protection purpose, scope collected, and appropriate retention. |
| **Rights request evidence** | Appropriate verification records, request status, response history. | Why needed, who views it, retention period, and avoiding over-collection. |

**Data generated by a system can still be personal data** if it relates to an identifiable person. A “likely needs support” label does not become non-personal data simply because a model predicted it rather than a learner typing it.

### 5.2. Addressing Sensitive Data Appropriately

If the system processes data categories deemed sensitive or requiring special protection under law, evaluate corresponding disclosure requirements, conditions, and safeguards.

Do not casually write “we never process sensitive data” when a support tool allows users to upload files or free-form text that might contain such data. Instead, inspect the actual product, place collection limits, and instruct users not to send unnecessary information.

### 5.3. Do Not Turn the Notice Into an Overbroad Catalog

A text listing “full name, address, facial image, location, biometrics, device, and any other data” when the product only needs email and progress **cannot replace identifying real needs**. Listing too many data types can mislead users about processing scope or mask a lack of control.

Any data category listed in the notice should have a **verifiable** source, purpose, and deployment status.

## 6. Information Group 3: Where Does the Data Come From?

A user may know they entered an email, yet not know the app logs learning events, receives info from a partner school, or generates an inferred profile. Therefore, explain **direct and indirect sources** at an appropriate level.

Questions to ask:

1. When is data provided directly by the user?
2. What data is automatically recorded during service use, via which device or SDK?
3. Is data received from schools, partners, identity platforms, or public sources?
4. Are multiple sources combined to create new attributes?
5. If users did not provide data directly, how and when are they informed?

**Publicly available data is not automatically free to use for any purpose.** Receiving data from a partner does not shift all transparency responsibility onto the partner either. Determine roles, notice duties, and exceptions under applicable law.

### 6.1. Direct and Indirect Sources May Require Different Notice Handling

Legal frameworks may set different rules on **timing and notice content** when data is obtained directly from individuals versus indirectly. When designing, do not assume publishing a public policy page after bulk-importing data is sufficient.

For instance, a school transfers a student roster to the platform to create accounts. One must know who decides the processing, who has the obligation to inform, when, via which channel, and whether learners can learn the source of that data.

## 7. Information Group 4: Purposes and Processing Basis

**Purpose** answers “to achieve what”; **processing basis** answers “what legal condition/ground permits processing under the applicable legal framework.” The two are related but not identical.

### 7.1. Presenting Specific Purposes

Purposes should tie to actual features and outcomes. For example:

- Create accounts, authenticate, and manage access sessions.
- Record completion status to display progress and evaluate certificate eligibility.
- Receive and resolve support tickets and correct inaccurate information.
- Detect unauthorized access and protect system integrity.
- Send course-related notifications.
- Send newsletters about new courses if permitted within appropriate choice scope.
- Analyze certain events to improve features or recommend content, once corresponding processing conditions are met.

Do not use a single phrase “improve user experience” to cover sign-in, marketing, behavioral profiling, partner sharing, and automated decisions.

### 7.2. Linking Purposes to Data Types and Recipient Groups

| Illustrative Purpose | Potentially Related Data | Potentially Related Systems/Recipients |
| --- | --- | --- |
| Authentication and account operations | Account ID, email/necessary auth attributes. | Auth service, authorized support staff. |
| Displaying progress | Learner ID, lesson ID, completion status, computed metrics. | Learner, progress service, authorized instructors where appropriate. |
| Security and anti-abuse | Login events, error codes, necessary security signals. | Security team and authorized operational vendors. |
| Optional newsletters | Email, preference state, subscription content. | Notification provider within assessed scope. |
| Learning material recommendations | Relevant learning events, metrics, or model outputs. | Recommendation system, users/support units per purpose and access rights. |

This table is an **analytical example**, not a claim that a specific system processes those categories or that a processing basis has been confirmed.

### 7.3. Do Not Attribute Every Purpose to Consent

Some activities may rely on consent where appropriate; others may be subject to different bases and conditions under law. The notice must reflect actual assessment results, avoiding claims like “all processing is based on consent” or “using the service means no choices are needed.”

When **consent** is used, provide enough information for users to understand the scope and how to consent/refuse or withdraw under applicable law. However, notice text **does not replace mechanisms to record and enforce consent**.

### 7.4. Consequences of Not Providing Information

If required by applicable rules, or for meaningful transparency, explain **which data is needed to provide a feature or meet a requirement**, which is optional, and what happens if the individual does not provide it.

For example:

- If contact information needed for account creation under the evaluated design is not provided, certain login functions may not work.
- If optional newsletters are not enabled, users can still use learning parts independent of newsletters within valid scope.
- If an optional camera feature is declined, that feature may not operate, without claiming the entire service must be locked.

Consequences must describe **actual functionality and conditions**, without threatening or misleading users into consenting.

## 8. Information Group 5: Processing Activities, Generated Data, and Automated Decisions

A notice stating only “data is collected” is incomplete if the organization also **computes, combines, classifies, and infers**.

### 8.1. Describing Processing Behavior Through Recognizable Outcomes

Instead of “we use analytics and machine learning techniques,” explain:

> “We count completed lessons to display progress. If the support recommendation feature is deployed under defined processing conditions, the system may use certain learning signals to suggest materials or support invitations.”

If prediction scores exist, clarify **usage purpose, who may view them, significant consequences, and review rights or mechanisms** per applicable regulations. Avoid turning an uncertain prediction into a definitive statement about an individual.

### 8.2. Profiling and Automated Decisions

Distinguish:

- **Aggregation:** counting completed lessons or creating course statistics.
- **Profiling:** processing data to evaluate or predict aspects relating to an individual.
- **Supportive recommendations:** the system surfaces information and humans choose whether to use it.
- **Automated decision-making:** the system determines an outcome itself; impact level and transparency/rights duties may differ.

For example, a system merely **suggesting supplemental materials** differs from one automatically **denying a scholarship** based on behavioral scores. Cases with significant effects may require explanations and additional rights mechanisms under applicable law; evaluate before deployment.

### 8.3. Do Not Disclose Technical Details That Create Security Risk

Transparency does not necessarily require exposing system secrets, security keys, or detailed attack-detection rules. The goal is helping individuals understand **data categories, purposes, impacts, and related rights** without revealing details that could weaken protective controls.

## 9. Information Group 6: Who Receives and Accesses the Data?

Do not merely write “we may share data with trusted partners.” Readers need to understand **which recipient categories, the purpose of receiving, and related protections or conditions** at the level required by applicable law.

### 9.1. Distinguishing Internal Recipients, Vendors, and Independent Parties

- **Internal people/groups:** support staff, authorized instructors, security team per role.
- **Service-processing vendors:** email, hosting, customer support, analytics; clarify legal role based on activity and contract.
- **Other organizations receiving data for their own purposes:** may require separate assessment of purpose, basis, rights, and sharing conditions.
- **Competent authorities:** upon valid request or obligation, depending on scope and applicable law.
- **Represented individuals or authorized representatives:** only within valid legal scope; family relationship or title does not inherently grant data access rights.

An entity may participate in multiple activities under different roles. Do not infer legal role merely because it is called a “vendor” or “partner.”

### 9.2. Appropriate Level of Specificity

Depending on applicable requirements, a notice may need specific recipient names or sufficiently clear recipient categories. Either way, the responsible team must know the **actual inventory** of systems and partners so they neither make vague promises nor under-disclose.

Example:

> “We use an email delivery provider to transmit the described notifications. This provider receives the email address and content to be sent within the evaluated scope.”

Publish this sentence only if it matches real configuration, contracts, and data flows. If the provider also receives tracking identifiers, logs, or other data, review disclosures and data minimization.

## 10. Information Group 7: Processing or Transferring Data Across Regions

Some operations result in data being stored or accessed from multiple countries/regions. Review:

1. In which regions is data stored, and who has remote access?
2. Are there vendors, sub-services, or personnel in other regions?
3. Which data categories are transferred or accessed?
4. What transfer mechanisms and conditions are required under applicable law?
5. What information about transfers or safeguards must be provided to users?
6. Does anything change when a vendor changes data regions or adds onward processors?

**Cross-border transfer and technical trust boundaries are two different concepts.** Do not claim “data always stays in-country” if remote access, administrative services, or copies exist in other regions without verification.

When actual processing regions have not been verified, log this as a **governance gap** and resolve it before making claims in the notice.

## 11. Information Group 8: How Long Is Data Kept?

A useful notice should explain **retention periods or criteria used to determine them**, per applicable requirements. “We store data as long as necessary” is too generic if readers cannot understand what factors decide retention.

### 11.1. Retention by Data Type and Purpose

| Data Type | Retention Principle to Describe | Points to Check |
| --- | --- | --- |
| Account and contact info | During the period needed to operate the account and handle related obligations under applicable conditions. | Account state, legal hold duties, dependent records. |
| Progress and certificates | Per delivery, reconciliation, and valid retention requirements. | Does granular status really need to be kept forever? |
| Optional analytics data | Per defined analytics purpose and processing conditions. | Can aggregated statistics be used while keeping raw events shorter? |
| Security logs | For the period needed for appropriate prevention, detection, and investigation. | Do logs contain excessive personal payloads? |
| Rights requests and consent evidence | Enough to process/demonstrate accountability within valid scope. | Do not retain ID documents or choice histories indefinitely without need. |
| Exports, caches, backups | Per function, retention schedule, and approved recovery capability. | Does deleted data reappear after restoration? |

This table does not dictate numbers of days or years because **periods must be determined from specific activities, obligations, and regulations**. Once an approved retention schedule exists, explain it clearly rather than substituting guessed numbers.

### 11.2. When Data Is Deleted or Anonymized

Explain at an appropriate level:

- When records are deleted or expire on schedule.
- Circumstances where data must be kept longer due to valid obligations/exceptions.
- When data is transformed so it no longer links to an individual, if substantive anonymization is demonstrated.
- How backups or receiving systems handle appropriate retention and limitations.

**Pseudonymization is not inherently anonymization.** Replacing an email with a code can still be personal data if the code can be linked back to a person.

## 12. Information Group 9: Data Subject Rights and Choices

The notice must help readers know **which rights apply in the processing context** and **how to exercise them**, rather than writing only “you have full rights under the law.”

Right groups that may need consideration depending on each legal framework include:

- Accessing or obtaining information about data being processed.
- Requesting correction of inaccurate data.
- Requesting deletion or restriction of processing under applicable conditions.
- Objecting to certain processing activities.
- Changing or withdrawing consent when consent is the basis used.
- Rights relating to data portability or automated decision-making where provided.
- Lodging complaints or seeking remedies through applicable authorities/mechanisms.

**Do not make unconditional promises:** “You have the right to delete all information immediately” if valid retention duties or exceptions exist. Conversely, do not nullify rights with a blanket phrase like “we make the final decision in all cases.”

### 12.1. Channels to Exercise Rights

The notice should specify:

1. Intake channels: account portal, official contact address, or appropriate mechanism.
2. Information needed to verify the requester properly, avoiding collecting excessive documents.
3. How requests from **representatives/authorized agents** are handled when validly grounded.
4. How scope, exceptions, and responses are determined.
5. Mechanisms to track or contact regarding questions.
6. Handling timeframes and procedures when law requires notice.

**Contact addresses must actually work.** An unmonitored email or broken link destroys the practical value of the notice.

### 12.2. Rights Over Derived Data

Requests to view, correct, or delete may cover source data and computed/inferred results, depending on law and processing conditions. If a “likely to drop out” prediction was computed from faulty events, fixing the source without reviewing stored outputs can leave subsequent processing inaccurate.

The notice need not explain every algorithm, but must honestly reflect the processing type and related rights.

## 13. Information Group 10: Consent and Optional Choices

The notice should distinguish **purposes required to deliver the service under evaluated conditions** from **optional** activities where users have a choice under applicable law.

For example:

- New-course newsletters can have an opt-in/opt-out toggle and a path to change choices.
- A recommendation system may need an explanation of learning-data use, choices, or appropriate rights.
- Marketing systems or tracking SDKs require separate assessment of processing basis, choices, and device-access rules if applicable.

When consent is the appropriate basis, provide information on the **consented purpose**, how to withdraw or change it, and related consequences. Consent is never inferred merely because a user opened the notice page.

### 13.1. Notice and Choice State Must Match

If the notice says users can turn off optional analytics, yet the SDK still logs events after turning it off, the issue **is not solved by editing text**. Fix the processing flow or align information and choices with the evaluated behavior.

Test states: undecided, declined, consented, changed, withdrawn, and system recovery, ensuring data is processed only within valid scope and timing.

## 14. Additional Contextual Disclosures

Not every activity requires the same number of paragraphs. Depending on data types, people involved, and applicable law, a notice may need supplemental content.

### 14.1. Children and People Needing Special Protection

Language should match the audience’s comprehension level. Where parents/guardians or representatives are involved, clearly explain **who may exercise choices or rights, on what basis**, and how verification works appropriately.

Do not hardcode a single age threshold for all countries. Family relationship, tuition payment, or account admin roles **do not automatically grant access to all of a child’s data**.

### 14.2. Personal Data Provided by Others

If an organization receives learner records from schools, parents, or partners, clarify the source and notice responsibilities under the applicable legal framework. Do not assume someone submitting data on another’s behalf has authority to accept all processing purposes.

### 14.3. Cookies and Device Technologies

If a website or app uses cookies, SDKs, pixels, local storage, or related technologies, explain **purposes, information types, recipients, and choices** at an appropriate level. Some legal frameworks have separate rules on accessing or storing information on devices, not wholly identical to personal data processing bases.

An SDK named “statistics” does not prove all its activity is essential or exempt from choice. Check the real configuration.

### 14.4. Decisions With Significant Impact

If data is used to make automated decisions about access, opportunities, or significant benefits, explanation duties and additional rights may arise. Users need to understand **the nature and significant consequences of how data is used**, not merely that the organization “uses AI.”

### 14.5. Security Measures

Describe protection types at a reasonable level, such as access control, secure transport, vendor controls, or incident response processes. Do not disclose technical secrets that could aid attacks, nor promise “absolute security,” “never breached,” or “100% encrypted everywhere” unless provable.

## 15. Designing a Layered Notice

A notice that is both **substantive** and **usable** can be organized in layers instead of packing everything onto one long page.

### 15.1. Layer 1: Short Notice at Point of Collection

When a user enters an email to sign up:

> “We use your email to create and protect your learning account and send learning-related notifications within applicable scope. View how we process data and your rights in the Privacy Notice.”

This text must be tailored to actual operations. If the system also uses email for advertising or transfers it to providers, describe that fully at the appropriate layer and apply separate choices/conditions when needed.

### 15.2. Layer 2: Feature-Specific Information

When a user turns on the recommendation feature:

> “This feature uses certain progress and topic information you have studied to suggest related content. If behavioral analytics or other inferred data is involved, we explain data types, purposes, retention, and choices in the feature’s details section.”

Do not use sample wording if the feature actually shares data with partners or has other consequences not reflected in the snippet.

### 15.3. Layer 3: Structured Full Notice

The full version should use easy-to-scan headings: **Who processes? What data? Why? From where? Shared with whom? Kept how long? Rights and choices? How to contact?** Special cases such as cookies, children, or inferred data can have subsections or direct links.

### 15.4. Layer 4: Referenceable Supplemental Details

Provide vendor lists, cookie category explanations, retention schedules by category, rights guides, or changelogs when helpful. However, **never use supplemental layers to hide critical information that must be displayed timely**.

### 15.5. Timing Flow Diagram

~~~~mermaid
flowchart TD
    A["User opens or uses feature"] --> B{"Collection or processing point needing explanation?"}
    B -- "Yes" --> C["Short contextual notice"]
    C --> D["Link to easily accessible full info"]
    B -- "No" --> D
    D --> E{"Choice / consent applicable?"}
    E -- "Yes" --> F["Clear, non-coercive choice mechanism"]
    E -- "No" --> G["Proceed under evaluated processing conditions"]
    F --> H["Record and enforce choice"]
    G --> I["Processing operates within scope"]
    H --> I
    I --> J["Rights, contact, retention, and notice updates"]
~~~~

The diagram above illustrates an experience design approach; specific timing, bases, and notice delivery requirements must be determined per activity and applicable law.

## 16. Illustrative Notice Template for a Learning Platform

**The entire section below is a drafting exercise, not an approved legal document.** Square brackets mark information **mandatory to verify and replace** before use. If an activity does not actually occur, delete the corresponding description; if other activities exist, add complete disclosures and processing conditions.

### 16.1. Illustrative Text Skeleton

> **Privacy Notice — [product name]**
>
> **Responsible entity and contact:** [legal entity name], [official address/contact channel], [data protection contact if applicable].
>
> **Data we process:** Account information you provide, lesson and completion data, necessary operational/security information, information you submit when requesting support, and metrics computed from progress. [Accurately describe automatically collected, inferred, or third-party data if any.]
>
> **Purposes:** Create and protect accounts; deliver learning features and certificates; resolve support requests; protect systems. [Clearly list analytics, recommendation, marketing, or other sharing purposes if present and evaluated.]
>
> **Processing basis/conditions:** [List assessment outcomes for each purpose group under applicable law; explain consent or choice conditions where relevant.]
>
> **Data sources:** Information from you, in-service activity, and [other verified sources if any]. We may compute progress metrics from completion status. [State inference/decision activities if any.]
>
> **Recipients:** Authorized personnel per role and [actual vendor/recipient categories requiring disclosure]. [Describe sharing with other entities and applicable conditions if any.]
>
> **Retention:** [Retention period or criteria by data category and purpose; handling of deletion, copies, retention obligations, and exceptions where applicable.]
>
> **Rights and choices:** You can learn about applicable rights, submit access/correction/deletion or other requests via [real channel]. If an activity relies on consent, [how to change/withdraw under applicable conditions]. [State complaint/supervisory mechanism if required.]
>
> **Data transfers and safeguards:** [Information on processing locations, transfers, recipients, and safeguards required under regulations; do not assert unverified facts.]
>
> **Changes:** [Effective date, version, how material changes are communicated, and how to access the current version.]

### 16.2. Why Is This Only a Skeleton?

A template cannot determine for an organization:

- Exact legal entity name, legal role, and valid contact address.
- Which data fields and SDK events are truly collected.
- Which activities rely on consent versus other processing bases.
- Which providers, recipients, or cross-region transfers exist.
- Permitted retention periods and exceptions.
- Specific rights, deadlines, and procedures in applicable jurisdictions.

**Do not replace every blank with “as required by law”** and consider the document complete. Details that can be stated concretely must be verified with process and system owners.

## 17. Traceability Table: From Processing Activity to Notice Content

One way to avoid drift between operations and text is maintaining a **traceability matrix** connecting data flows, purposes, responsibilities, and notice sections.

| Activity ID | Data Category | Purpose | Processing Point / Recipient | Required Notice Section | How to Verify |
| --- | --- | --- | --- | --- | --- |
| P01 — Registration | Email, account ID. | Create and protect account. | Auth API, account store. | Who processes, data, purpose, conditions, and retention. | Form, API schema, business owner. |
| P02 — Progress | Lesson status, computed percentage. | Track learning and issue certificates. | Progress service, reporting store. | Auto-collected and generated data, access/edit rights. | Event schema, jobs, reporting page. |
| P03 — Support | Inquiry content, handling status. | Resolve questions. | Support tool, authorized staff. | Data in correspondence, recipients, retention schedule. | Ticket config and access controls. |
| P04 — Email | Email, notification content. | Send permitted information. | Email provider. | Recipient category, purpose, choices, and retention. | Integration config, contract, flow testing. |
| P05 — Optional analytics | Events and identifiers within real scope. | Reviewed analytics/recommendations. | SDK, analytics service. | Observed data, purpose, choice, new outputs. | Pre/post-choice testing and recipient checks. |
| P06 — Backup | Copies of operational information. | System recovery. | Backup store. | Retention criteria and copy handling at necessary level. | Lifecycle policy, recovery testing. |

The matrix must be **tailored to the real system**. A row should only be marked “verified” when appropriate evidence exists; uncertain items must never become definitive claims in the notice.

### 17.1. Content Source Governance Metadata

~~~yaml
notice_section:
  id: progress_data_purpose
  audience:
    - learner
  processing_activity_ids:
    - P02
  content_topic:
    - observed_completion_events
    - derived_progress_metrics
    - learning_progress_purpose
    - correction_and_access_rights
  source_evidence:
    - verified_progress_data_inventory
    - verified_progress_data_flow_map
    - approved_purpose_assessment
  accountable_owner: assigned_learning_product_owner
  legal_privacy_review: required
  notice_version: draft_v1
  verified_at: null
  change_triggers:
    - new_event_field
    - new_inferred_profile
    - new_recipient
    - changed_retention
    - changed_processing_purpose
~~~

This is only an **illustrative metadata model**, not an approval. Values like `required` and `null` must be resolved through workflow before publication.

## 18. Writing Quality and Accessibility

A notice is only useful if readers can **find it, understand it, and use it**.

### 18.1. Six Editorial Principles

1. **Use concrete wording:** “record lesson completion status to show progress” is better than “process data to optimize solutions.”
2. **Explain technical terms:** if using “profiling”, “pseudonymization”, or “processor”, provide an appropriate brief explanation.
3. **Group information:** headings, tables, short paragraphs, and clear links help readers find answers.
4. **State exceptions honestly:** do not promise instant deletion of all data when valid retention duties apply; explain relevant conditions.
5. **Avoid exaggerated claims:** “absolute security” or “never shared with anyone” when external providers are used are claims requiring strict scrutiny.
6. **Ensure consistency:** sign-up screens, privacy centers, emails, and full notices must not contradict each other.

### 18.2. Readable Across Devices and Assistive Technologies

Text should support small screens, keyboard navigation, screen readers, legible fonts, contrast, and language tailored to users. Do not put important explanations solely inside inaccessible tooltips or hard-to-see links.

For children or groups with special accessibility needs, consider phrasing and contact channels accordingly rather than assuming a long legal document in specialist jargon suffices.

### 18.3. Avoiding “Notice Fatigue”

Showing a massive popup every time a page loads can cause users to dismiss it without reading. A layered model allows **short information at critical moments, an easy-to-find full version, and separate choices when needed**. However, reducing annoyance must not turn into hiding information or skipping timely disclosure requirements.

## 19. Timing of Delivery and How to Update Notices

A notice should not be treated as a file published once and left untouched forever. It must change when processing activities change.

### 19.1. Choosing Appropriate Timing

Consider:

- Before or at the point of direct collection when requirements apply.
- When using a new feature collecting new data types or generating new outputs.
- When data is received indirectly from another source and a notice duty arises.
- When expanding purposes, recipients, sharing, or data-driven decisions.
- When materially changing rights or choice options.
- When applicable regulations specify particular content, communication methods, or timing.

Do not invent a universal notification day-count across all countries. Specific timing and exceptions must be checked against applicable law.

### 19.2. Triggers for Review Upon Change

| Change | What Content Needs Review? |
| --- | --- |
| Adding form field or SDK event | Data categories, sources, purpose, minimization, and transparency at collection point. |
| Using data for a new purpose | Purpose, basis, choices, consequences, retention, and rights. |
| Adding an inference model | Input data, outputs, recipients/users, and risks. |
| Changing a vendor | Recipients, roles, processing regions, contracts, safeguards, retention schedule. |
| Increasing retention duration | Whether purpose still needs it, retention criteria, and notice text. |
| Creating a new sharing flow | Recipient categories, data types, conditions, and rights. |
| Changing rights request mechanism | Contact channel, instructions, scope, and response approach. |
| Changing applicable law/conditions | Mandatory disclosures, procedures, and rights to reflect. |

### 19.3. Version Control and Publication Evidence

Retain at an appropriate level:

- Version, effective date, and language of the notice.
- Exact wording at the time a relevant choice was recorded, if needed as proof.
- Business/technical evidence sources and version approvers.
- History of meaningful changes and how users were informed of changes.
- Controls ensuring old content is not mistakenly kept visible.
- Post-release verification plan: links, rights, data flows, and consent states.

**Do not assume a notice change means users consented to a new purpose.** If a new activity requires new choices or conditions, handle that separately before executing.

## 20. Pre-Publication Notice Testing Process

A notice may read well yet still be wrong if owners have not checked actual flows. Establish a process covering **comprehension, technical verification, and legal/privacy condition review**.

### 20.1. Testing From a Reader’s Perspective

Ask someone uninvolved in the design to answer:

1. Who is processing my data and whom do I contact?
2. What does the system know about me beyond what I entered?
3. Which purposes are required for the features I use, and which offer a choice?
4. Does the system generate results or evaluations about me?
5. Who else can receive data and for what purpose?
6. By what criteria is data kept?
7. How can I request access, correction, deletion, or change choices?
8. If I omit a field or decline an option, what happens?

If readers cannot answer despite reading the notice, improve structure, clarity, or content.

### 20.2. Technical Checks

- Verify form schemas, APIs, and SDKs against disclosed data categories.
- Trace data paths to analytics stores, reports, logs, exports, and providers.
- Check access permissions and actual sharing capabilities.
- Verify retention schedules and data cleanup across stores, caches, and backups.
- Test not-consented / rejected / withdrawn scenarios when an activity uses consent.
- Test submitting a rights request via published channels and verify someone receives it.
- Check disclosures on inferred data and automated decisions if present.
- Check displays on web/mobile and across supported languages.

### 20.3. Legal / Privacy Assessment

Accountable owners must confirm:

- Which legal frameworks, jurisdictions, and subject groups apply.
- Mandatory disclosures, exceptions, timing, and notice delivery methods.
- Processing bases by purpose and related rights.
- Obligations regarding children, sensitive data, indirect data, behavioral profiles, and transfers.
- Whether the activity requires a PIA/DPIA or specialized review.
- Whether retention, recipient, and rights descriptions match assessment outcomes.

Do not treat a learning checklist as **legal advice** or assume all obligations are met merely because boxes were checked.

## 21. Common Mistakes and How to Fix Them

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| **Opening only with “we value your privacy.”** | Readers do not know what data the organization processes. | State data types, purposes, recipients, and rights understandably. |
| **Copying another organization’s template.** | Text describes nonexistent activities or misses real flows. | Write from inventory, data flows, and processing owners. |
| **Equating notice with consent.** | Misunderstands choice rights and processing bases. | Separate transparency info, bases, and consent mechanisms. |
| **Listing “all data for all purposes.”** | Unclear scope and necessity. | Use a specific purpose–data category–action table. |
| **Describing only user-entered info.** | Misses events, SDKs, logs, inferred data. | Inventory both automatic collection and generated data. |
| **Calling all recipients “partners.”** | Users do not know who receives data and why. | Categorize recipients and describe clearly per applicable duties. |
| **Claiming no cross-border transfers without checking.** | Incorrect info on processing regions and vendors. | Verify storage locations, remote access, and sub-services. |
| **Saying “kept as long as needed.”** | Unclear retention and deletion criteria. | Link purposes to approved durations/criteria. |
| **Promising all deletion requests are honored unconditionally.** | May conflict with retention duties or right limits. | Explain rights, conditions, and appropriate exceptions. |
| **Broken contact paths.** | Users struggle to exercise rights. | Test channels, handlers, forms, and responses. |
| **Notice buried in a hard-to-find footer.** | Users miss info at necessary collection points. | Add contextual notices and prominent links. |
| **SDK changes while notice stays unchanged.** | Actual behavior diverges from text. | Tie engineering change review to notice review. |
| **Not distinguishing direct vs. indirect sources.** | Users do not know data came from a partner. | Review sources and corresponding notice duties. |
| **Promising absolute security.** | Creates unrealistic expectations of protection. | Describe appropriate measures and avoid over-claiming. |

## 22. Practice Scenarios

### Scenario A — Notice Lists Only Name and Email

An app logs sign-in events, progress, lesson viewing frequency, and a support-recommendation score. Yet the notice says “we only process the name and email you provide.”

**Question:** What information needs review?

**Guidance:** Automatically observed data, metrics/analytics, and inferred results linked to learners must also be described; explain purposes, recipients, retention schedules, and rights/conditions. Also evaluate whether data collection should be reduced rather than simply adding text.

### Scenario B — Learner Data From a Partner School

A partner school sends a student list for the platform to create accounts, so learners never see the platform’s sign-up page.

**Question:** Can the platform rely solely on a notice page in the footer?

**Guidance:** Determine party roles and notice duties for indirectly received data under applicable frameworks, including source, purpose, timing, and channels. Do not assume a rarely seen footer page fulfills responsibility.

### Scenario C — Sending Data to a New Provider

Marketing integrates an external analytics service, sending emails and learning events; the current notice describes only an email provider for course notifications.

**Question:** Can the team add one sentence “we share with partners” and turn on the integration?

**Guidance:** Insufficient. Evaluate the **new purpose, data categories, recipients, processing basis, choices, security, locations, and retention**, then update the notice appropriately and verify conditions before deployment. Data minimization or withholding deployment may be needed.

### Scenario D — Promising Immediate Deletion While Backups Exist

The privacy page promises “immediately delete all copies of data when a user clicks delete,” while recovery backups have a separate retention schedule and exports have not been inventoried.

**Question:** Is this a technical or content issue?

**Guidance:** Both. Verify deletion scope and capability against rights, obligations, and architecture; address deletion paths/copies, retention schedules, and restore workflows; revise promises to stay honest with assessed policy. Do not just tweak wording to hide technical gaps.

### Scenario E — Bundling Consent With Notice

Users must click “I agree to all processing in the policy” to view their certificate, including receiving partner ads unrelated to certificates.

**Question:** Can that count as full transparency and consent?

**Guidance:** No. Separate notice from choice, assess the basis and conditions of each purpose, avoid bundling optional activities with essential features, and check voluntariness plus opt-out/withdrawal enforcement.

### Scenario F — System Generates Labels Affecting Benefits

Progress data is used to assign a “low completion likelihood” label, which automatically reduces access to learning programs. The notice states only “we use data to improve experience.”

**Question:** What are the notice and system missing?

**Guidance:** Evaluate purpose and significant impact, reliability, fairness, conditions for automated decision-making, transparency on nature/consequences, related rights, and mitigations. If conditions are not met, modify or stop the processing; adding a generic sentence is not enough.

### Scenario G — Notice Updated Without Informing Users

A policy update adds an advertising profiling purpose, effective immediately, yet users only see the change if they seek out the new document.

**Question:** Are conditions met to launch the new purpose?

**Guidance:** Not enough basis to conclude so. Assess compatibility, processing basis, timely notice, choices/consent if needed, and sharing conditions. Publishing a new version does not automatically establish acceptance for a new purpose.

## 23. Pre-Publication Checklist

Use this checklist once a data inventory and corresponding flow map exist:

- [ ] Identified the **responsible organization**, contact info, and party roles per activity.
- [ ] Described data subject groups and data categories **provided, observed, received from other sources, computed, or inferred**.
- [ ] Included direct/indirect source details and appropriate notice delivery methods.
- [ ] Articulated each significant purpose concretely, tied to data categories and recipients.
- [ ] Assessed processing bases/conditions under applicable law, without assuming all purposes rely on consent.
- [ ] Described choices, changes, or withdrawal for optional purposes where needed.
- [ ] Disclosed relevant profiling or automated decisions and significant consequences/rights.
- [ ] Reviewed internal recipients, vendors, partners, and third-party sharing.
- [ ] Verified processing/transfer locations and required transfer disclosures if applicable.
- [ ] Established appropriate retention periods or criteria per data group; no unverified promises.
- [ ] Explained data subject rights with appropriate **conditions, exceptions, and exercise channels**.
- [ ] Tested contact channels and rights verification to ensure they work in practice.
- [ ] Separately reviewed children, representatives, sensitive data, cookies/SDKs, and high-impact cases.
- [ ] Included short contextual notices and an easy-to-find, readable, accessible full notice.
- [ ] Reconciled every claim against data flows, schemas, configs, contracts, or owners.
- [ ] Resolved “unverified” gaps before publishing them as fact.
- [ ] Established version, effective date, owner, approval workflow, and update triggers when purposes or systems change.
- [ ] Tested user experience, web/mobile notices, and required supported languages.
- [ ] Evaluated PIA/DPIA or in-depth privacy review if scale, risk, and applicable law require.
- [ ] Put post-release checks in place ensuring the system **continues processing as noticed**.

## 24. Summary

A privacy notice must enable a person to answer: **who processes my data; what data comes from where; for what purpose and under what conditions; what is it transformed into; who receives it; how long is it kept; what rights/choices do I have and how do I contact you**.

Disclosures on recipients, processing in other regions, automated decisions, children, cookies/SDKs, consequences of not providing data, and purpose changes must be evaluated for the specific context. **Not every legal framework requires the exact same list of items**, but transparency must rest on sufficient factual basis for readers to understand the activities involved.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, notices are part of **Privacy by Design**, linked to purpose specification, data minimization, choice design, sharing flow protection, retention/deletion management, and fulfilling data subject rights. **A good notice is not only written clearly; it is built from verified data and processes, updated on time, and faithfully executed by the system itself.**
