# Right to Be Informed and Provided with Information

In the **Data Subject Rights** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, an individual can only make meaningful choices or exercise their rights if they know **what data is being processed, for what purpose, by whom, to which parties it is transferred, and what they can ask or request**.

That is why the **right to be informed and provided with information** is the starting point of privacy governance. It is not merely a "privacy policy" paragraph sitting at the bottom of a website: information must match actual processing activities, be easy to find, easy to understand, reach the right person at the appropriate time, and provide a channel to answer questions when requests arise.

For example, a learner enters an email address to create an account. The platform then records lesson completion progress, generates a completion rate, receives class rosters from an affiliated school, and uses an email provider to send notifications. If the learner is only told "we use email to improve the experience", they do not yet understand the key data flows. If the learner asks "where does data about me come from and what is it used for?", the answer must be grounded in the systems actually operating, not merely copied from a generic text template.

This lesson clarifies **proactive provision of information** and **providing information when an authorized person requests it**, distinguishes them from the right of access/receiving a copy of data, presents an execution workflow, and outlines a control model using **Privacy by Design**. Determining the exact conditions, timing, scope, exceptions, and procedures must follow **the applicable law in the specific context**; the examples below are educational guidance and do not assert a uniform legal rule for all countries.

> **Principle:** The right to be informed is only meaningful when the person concerned **receives truthful, relevant, understandable, and actionable information**. A well-written notice while the system processes data differently from what was disclosed is a gap that must be fixed in the **processing activity**, not just by editing the wording.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the **right to be informed and provided with information** in personal data governance.
2. Distinguish between **proactively provided information**, **information upon request**, **the right of access to specific data**, and **the right to receive a copy/data portability** where applicable.
3. Identify the categories of information to consider: the processing entity, purposes, data categories, sources, methods, legal bases/conditions for processing, recipients, retention, rights, choices, and contact channels.
4. Explain how to implement transparency when data is collected **directly, indirectly, automatically, or inferred**.
5. Design a workflow for receiving and handling information requests with **proportionate verification, access control, tracking, response delivery, and controls against disclosing others' data**.
6. Use **data inventory, data flow maps, and data lineage** to produce evidence-based answers.
7. Recognize limits, exceptions, and situations requiring separate assessment such as children, representatives, sensitive data, partners, and automated decisions.
8. Build notice templates, response templates, and an implementation checklist for exercising the right in a system.

## 2. What Is the Right to Be Informed and Provided with Information?

At a practical level, this is the right or group of rights that enables individuals to be **informed about personal data processing activities related to them** in the manner and scope prescribed by applicable law.

Two actions commonly appear in practice:

- **Proactively providing information:** the organization explains data processing through privacy notices, just-in-time notices at collection points, feature-specific notices, or other suitable channels.
- **Providing information in response to a valid request:** when an authorized person asks about the processing of their data, the organization verifies the scope and provides an answer aligned with applicable rights, obligations, and exceptions.

This can be visualized as:

**Organization clearly knows what it processes → communicates publicly and promptly → concerned individuals understand and ask further → organization looks up evidence-based facts → responds safely within scope → records and improves the system.**

### 2.1. Why Does "Being Informed" Not Mean "Having Read"?

Posting a notice on a website does not by itself prove that every individual has read or understood it. In some contexts, the law may require **specific timing, channels, presentation, or content**. Organizations must evaluate how individuals can actually access the information, especially when:

- Data is collected via mandatory forms.
- A new feature tracks or infers information.
- Data is supplied by a school or partner rather than entered by the individual.
- Users do not yet have an account or cannot access the primary channel.
- Children, individuals needing accessibility support, or authorized representatives are involved.

One must not equate **posting on a page** with **fulfilling all notification obligations**.

### 2.2. The Right to Be Informed Is Not a Veto Over All Processing

The right to information helps individuals understand and exercise appropriate choices/rights; it does not automatically mean the right to demand stopping all processing activities regardless of other legal bases and obligations. Some activities may be processed under conditions not relying on consent; some requests may be subject to statutory exceptions.

However, **the absence of a right to opt out of an activity in certain circumstances is not a reason to conceal the purpose or fail to explain how data is used** when information obligations apply.

## 3. Distinguishing Closely Related Rights and Mechanisms

Systems may call every data request a "DSAR" or "data subject rights request", but clear classification helps ensure the right response.

| Mechanism / Right | Question a user might ask | Typical output | Key distinction |
| --- | --- | --- | --- |
| **To be informed / provided with information** | "What does the app use my data for?" | Explanation of processing activities, purposes, sources, recipients, rights, and related details. | Not necessarily an export of all personal data records. |
| **Access to data** | "What information does the system currently hold about me?" | Information on processing and/or personal data within the applicable scope of the right. | Requires checking identity, scope, exceptions, and others' data. |
| **Receive a copy / data portability** | "Give me a dataset in a usable format." | A copy or data package in the requested format and under applicable conditions. | Scope and format depend on the specific right; not automatically identical to a general notice. |
| **Rectification** | "My lesson completion status is wrong." | Correcting, supplementing, or handling a request regarding accuracy. | Requires checking the source and derived data. |
| **Erasure / restriction of processing** | "I want my data no longer used for this purpose." | Decision and action according to applicable rights, legal bases, and exceptions. | Does not always mean immediate deletion of every copy. |
| **Objection / withdrawal of consent** | "I no longer want to receive newsletters." | Updating preference state and controlling related processing flows. | Does not automatically mean deleting all operational data. |
| **Incident notification** | "Was my data compromised and what should I do?" | Information about the incident under applicable obligations. | Has its own workflow, conditions, and timing; does not replace routine processing notices. |

**Terminology note:** some legal frameworks group the right to know, the right to be provided with information, and the right of access differently. When building workflows, map them to **the applicable regulations** rather than assuming terms in two countries have the same scope.

## 4. What Information Should Be Considered So Users Truly Understand?

Do not draft notices from overly generic boilerplate sentences. Base the categories of information to communicate and the level of detail on actual activities.

### 4.1. Who Processes and Who Is Accountable?

Help users find the organization or organizations responsible for the purpose in question, along with an appropriate contact channel. Details of a representative or data protection point of contact may be needed depending on obligations.

**Avoid:** "Our learning app processes data" without organization details, a contact person, or a channel to exercise rights.

**Better:** state the verified organization name, relevant roles, and a channel staffed by real people; do not invent a non-existent email address.

### 4.2. What Data Is Collected or Generated?

Data must be described at an understandable category level, including:

- **User-provided:** name, email, answers, support submissions.
- **Observed / automatically recorded:** login sessions, lesson status, usage events within actual scope.
- **Received from other sources:** class information from schools or authentication results from providers.
- **Computed:** completion rates, lesson totals, academic terms.
- **Inferred / profiled:** labels such as "may need support" or recommendation scores computed from other data.
- **Operational / security:** information necessary to detect errors or unauthorized access.

Do not state "we only process data you enter" if the system also collects SDK telemetry, events, or inferred data linked to a person.

### 4.3. Why and Under What Conditions?

Purposes should be specific enough to explain **what outcome the data is used to achieve**:

- Creating accounts, authenticating, and granting learning access.
- Recording progress and issuing certificates.
- Supporting learners and resolving requests.
- Protecting accounts and systems.
- Sending optional newsletters.
- Recommending learning materials or conducting analytics within an assessed scope and conditions.

The legal basis or applicable condition **must be determined for each activity** under the law. Do not assume all purposes rely on consent, nor use a single phrase "to improve our services" to cover advertising, partner sharing, and individual scoring.

### 4.4. Data Sources and Processing Methods

A person may know they entered an email, but not know that progress data was sent by an affiliated school or that the system generates predictive labels. Communicate **direct/indirect sources**, key processing methods, and new outputs where relevant.

It is not necessary to describe every line of code or disclose security secrets; what matters is that users understand **the nature, purpose, and primary consequences of the processing**.

### 4.5. Who Receives It and Where Does Data Go?

Distinguish:

- Internal departments authorized according to their duties.
- Service providers processing or storing data to deliver the service.
- Other organizations receiving data for a defined purpose.
- Instructors, affiliated schools, or authorized persons where scope is appropriate.
- Competent authorities in valid cases.

Information on recipients, processing regions, and transfers must be verified against **the data flow map, integration configurations, and contracts**, then described according to applicable obligations. Never claim "we never share data" when using an external email or analytics provider.

### 4.6. For How Long and When Is It Deleted?

A person needs to understand retention periods or criteria by purpose: account data, progress, logs, inferred results, exports, backups, and rights request records may have different retention schedules.

Do not write "stored indefinitely until no longer needed" if necessity cannot be established. Likewise, do not promise "all copies are deleted immediately" when statutory retention obligations or separate recovery mechanisms remain unverified.

### 4.7. Rights, Choices, and Where to Contact

State **applicable** rights and choice mechanisms; provide instructions on request channels, proportionate verification, and how responses are delivered. If processing relies on consent, explain how to change or withdraw it where that right applies.

When required by law, information on complaint channels or competent supervisory authorities may be needed. Do not cite an authority name or statutory deadline based on guesswork.

### 4.8. Significant Consequences and Special Conditions

When data is used for profiling, inferring sensitive attributes, or making automated decisions with significant effects, assess the additional information level and rights required by law, and accurately explain **the purpose, input data, and meaningful consequences for the individual**.

### 4.9. Summary Table of Information Categories

| Information Category | Question the user wants answered | Verification source in the organization |
| --- | --- | --- |
| Organization & contact | "Who is responsible? Who do I ask?" | Processing owner, official contact directory. |
| Data categories | "What do you know about me?" | Data inventory, schemas, field catalogs. |
| Data sources | "Where did this information come from?" | Forms, partner APIs, lineage, event sources. |
| Purposes / conditions | "Why is it processed? On what basis?" | Purpose register and processing condition assessments. |
| Methods / inference | "Is data combined or predicted?" | Pipelines, models, business and QA docs. |
| Recipients | "Who else gets access?" | Data flow map, integration catalog, contracts. |
| Location / transfers | "Where is data processed?" | Infrastructure config, providers, transfer assessments. |
| Retention / deletion | "How long do you keep it? When is it deleted?" | Retention schedules, lifecycle policies, backup systems. |
| Rights & choices | "What can I do?" | Rights workflows, consent/preference management. |
| Changes | "How do I know when processing changes?" | Notice versioning and release processes. |

**This list is a review checklist**, not an assertion that every country requires identical items in every case.

## 5. Proactive Information Provision: Right Place, Right Time

### 5.1. Layered Notices

A commonly useful design pattern:

1. **Short notice at collection or feature use:** explains the purpose and key related data.
2. **Easily accessible full explanation:** required information categories and channels to exercise rights.
3. **Specialized details:** cookies/SDKs, partners, inferred data, or specific audience groups when needed.
4. **Update information:** new purposes, material changes, version, and effective date under applicable conditions.

For example, below an email field:

> "We use your email to create your account and send notifications serving your learning within the assessed scope. You can view information about the data used and your rights in the Privacy Notice."

This is an **illustrative sentence**. If the email is actually also used for advertising or external sharing, that must be accurately explained and meet separate conditions; do not copy the sentence above as a complete statement.

### 5.2. When Data Is Collected Directly

The point of collection is the ideal opportunity to explain **which data is required, which is optional, for what purpose, and the consequences of not providing it**. Specific requirements on timing and format of notices must follow applicable regulations.

Do not show the notice only after the form has already submitted the data.

### 5.3. When Data Is Collected Indirectly

A school might transfer a learner roster to the platform before the learner logs in for the first time. In this case, the organization must assess:

- Who determines the purpose and who has the obligation to notify?
- Through which channel can the individual receive the information?
- Is it necessary to specify the source or category of data sources?
- How are notification timing and exceptions prescribed by law?
- Is the data used for a purpose different from the original collection purpose?

**Do not assume** a public footer page alone satisfies all obligations, or that because the school provided a notice the platform has no remaining responsibility.

### 5.4. When the Purpose Changes

If the platform shifts from recording progress to generating predictive scores to rank learners, quietly adding a line to the notice is not enough. The new purpose, necessity, legal basis, appropriateness, consequences, rights, and choices must be assessed before deployment.

Notices need to be updated/communicated under applicable conditions, but **a new notice does not automatically create consent or legitimize a new purpose**.

## 6. Transparency for Generated and Inferred Data

Users usually know the data they typed in, but have difficulty seeing data **generated by the system itself**. This is a critical gap for the right to be informed.

### 6.1. How Does Computation Differ from Inference?

**Direct computation:** 8 completed lessons out of 10 produces an 80% rate. The result can still be personal data if linked to a learner.

**Inference:** from study frequency, time spent on exercises, and scores, a model predicts "likelihood of needing support". This result carries uncertainty, can be wrong, and can affect how the learner is treated.

### 6.2. What Needs to Be Explained?

- What categories of input data are used and from what sources.
- The purpose of generating the result and who will use it.
- Whether the result is shared with instructors or partners.
- Possible consequences, especially if used to restrict benefits or opportunities.
- Until when the data is kept and how it is updated.
- Rights or mechanisms to review, complain, or rectify source data within the applicable scope.

Users do not always have a right to receive full model code, parameters, or trade secrets. The level of information must balance transparency obligations, rights, and lawful restrictions under applicable law.

### 6.3. Avoid Turning Inferred Assessments into Certain Facts

Do not say "we determined you lack motivation to learn" when that is only an uncertain predictive score. The explanation should accurately state its nature: "the system may suggest support based on certain learning signals".

If the result is used to make important decisions, accuracy, fairness, explainability, and legal conditions must also be assessed before implementation.

## 7. How Does the Right to Information Relate to Consent and Choice?

**Notice** and **consent** are two distinct things.

Notice: the organization explains a processing activity.

Consent: where consent is an appropriate legal basis, an authorized person expresses a choice for a specific scope/purpose under applicable conditions.

Examples:

- Learners need to know that progress data is processed to display courses, even when the activity relies on a non-consent basis under applicable law.
- Learners may be given a choice to receive marketing newsletters if corresponding conditions apply.
- Agreeing to receive newsletters **does not automatically constitute consent** to sharing progress with employers.
- Withdrawing consent for marketing purposes does not automatically delete progress data that must be validly retained for another purpose.

**Do not use an "I have read" button as proof of consent to all activities.** Conversely, having proof of consent does not guarantee that complete, understandable, and timely information was provided.

## 8. Providing Information Upon Request: Classify Before Answering

A person sends a message: "I want to know what you are doing with my information." That could be a request for a general explanation, a personal data access request, or a request for another specific right depending on the content and applicable law.

### 8.1. Triage Questions

1. Does the requester want a **general explanation** or **their own specific data**?
2. Are they requesting a copy, an export format, or processing history?
3. Does the request involve multiple purposes/systems or a specific timeframe?
4. Is the requester the data subject, a representative, or someone else?
5. What are the applicable legal scope, deadlines, and exceptions to assess?
6. Is there third-party information or sensitive system data that needs protection?
7. Is there an urgent issue that should be escalated to incident response or another right?

**Do not force users to know exact legal terminology.** An everyday question can still be a rights request; the intake team must guide and classify based on actual intent.

### 8.2. General Responses and Individual Responses Differ

| Case | Example | Approach |
| --- | --- | --- |
| General product question | "Does the app record location?" | Provide verified activity descriptions and appropriate notice; do not disclose anyone's account. |
| Question about own data | "Is my account tagged with a predictive label?" | Assess whether this is an access/information request under applicable rights; verify identity and scope. |
| Question about another's data | "Give me my classmate's learning progress." | Do not disclose just because the requester has an account; require authority and legal basis. |
| Representative request | "I am a parent wanting to know my child's data." | Assess representation authority, age, scope, and the concerned individual's interests. |
| Question during an incident | "Was my email exposed?" | Check the event and route to the appropriate incident/notification workflow; do not speculate. |

## 9. A Verifiable Workflow for Handling Information Requests

A practical workflow can be divided into eight steps.

### Step 1 — Intake Through Appropriate Channels

Provide easy-to-find contact points: account portal, official email, web form, or other channels under applicable law. Record the request ID, time of receipt, channel, and minimum content.

If a user asks through a standard support channel, the support team must know how to **route the rights request** without losing or ignoring it.

### Step 2 — Determine Applicable Scope of Rights and Deadlines

Check whether the request falls under information, access, copy, or another right; cross-check applicable rules on scope, exceptions, deadlines, response methods, and cases needing clarification.

**Do not hardcode a single deadline for every country or every request type.** Systems may set internal milestones shorter than statutory obligations for management, but must clearly mark them as operational targets.

### Step 3 — Proportionate Verification

If only providing public information, do not force the requester to submit identity documents. If the response will disclose personal account data, verify identity and authority commensurate with the risk.

Prefer existing mechanisms such as an **authenticated login session** or proportionate verification methods, rather than defaulting to requesting ID card photos, biometrics, or excessive sensitive data.

### Step 4 — Consult the Sources of Truth

Check verified records: data inventory, data flow map, source systems, approved purposes, effective notices, recipient lists, retention schedules, and derived outputs.

If any information is unverified, log the gap and responsible owner. **Do not fill in speculation** in an answer to an individual as if it were fact.

### Step 5 — Determine What to Provide and Protect Third Parties

Identify content within the scope of the right, presentation method, and exceptions under applicable law. Check for others' data, security-sensitive system details, valid secrets, and the rights of concerned individuals.

If redaction, separation, or partial explanation is required, there must be a governed decision; do not use "for security reasons we cannot say anything" to refuse all information when parts can be lawfully provided.

### Step 6 — Draft a Clear Response

Answer the question the user actually asked, in appropriate language. Distinguish:

- What activities are currently being performed.
- Which data and sources are involved.
- Purposes, recipients, and retention periods/criteria.
- Generated data or outputs if within the scope to be provided.
- Next-step rights and handling channels.
- What cannot yet be provided, based on an applicable decision and basis if needed.

### Step 7 — Deliver Through a Secure Channel to the Right Person

Do not send a file containing an entire personal profile to an unverified email address. Consider an authenticated portal, time-limited links, restricted access, encryption, or security measures suitable for the content.

Guard against **sending to the wrong recipient** when handling multiple requests concurrently.

### Step 8 — Close the Request and Learn from Gaps

Record status, processing milestones, decisions, minimal evidence, and the response; manage record retention periods. If multiple people repeatedly ask "why does the system know this?", the notice may be missing details or data may be processed beyond expectations; turn this into a design change.

~~~mermaid
flowchart TD
    A["User requests information"] --> B["Intake and triage"]
    B --> C["Determine rights, scope, deadlines under applicable law"]
    C --> D{"Does it disclose account-linked data?"}
    D -- "Yes" --> E["Verify identity and authority proportionately"]
    D -- "No" --> F["Cross-check verified public information"]
    E --> G["Look up sources, data flows, purposes, and systems"]
    F --> G
    G --> H["Check scope, rights of others, and exceptions"]
    H --> I["Draft understandable response"]
    I --> J["Send to right person via suitable channel"]
    J --> K["Record minimal log and improve notice/workflow"]
~~~

The diagram does not dictate legal conclusions; each step must be configured according to actual law and organizational context.

## 10. Identity Verification While Maintaining Data Minimization

### 10.1. Two Opposing Risks

**Under-verification** can leak personal data to an impersonator. **Over-verification** collects unnecessary identity documents and sensitive data.

For example, a person logged into their account requesting a description of processing purposes may already have sufficient authentication assurance for certain information; however, requesting that a full sensitive profile be sent to a newly changed email may require additional risk-based checks.

### 10.2. Design Principles

- Start from **the existing assurance level** rather than demanding documents by default.
- Only ask for additional information when truly needed for the response type or request scope.
- Do not collect passwords or OTP codes through support staff or inappropriate channels.
- Ensure requesters can use alternative methods when lacking an app or special accessibility capabilities.
- Verify representative authority **by scope and timing**, rather than inferring it from family relationship or knowledge of account details.
- Maintain a deletion/access-restriction schedule for verification evidence once its purpose is fulfilled.

### 10.3. Representatives and Children

A parent may have certain rights and responsibilities in specific circumstances, but having paid tuition fees **does not automatically grant the right to receive all learning logs, counseling records, or inferred profiles** of the learner.

Consider age, capacity, representation rights, scope of authorization, applicable law, and the data subject's interests. For children, information should have a child-friendly language version and appropriate channels, not just lengthy legal text written for adults.

## 11. From Data Inventory to Reliable Answers

It is impossible to answer well if the support team only knows website copy without knowing what the systems actually record.

### 11.1. Data Inventory

A data inventory should record:

- Data categories; subject categories and sources.
- Defined purposes and accountable owner.
- Data stores, retention periods, access permissions.
- Whether collected directly, imported from another source, or inferred.
- Recipients and dependent systems.
- How to review, correct, restrict, or delete when rights apply.

### 11.2. Data Flow Map

A flow map shows data moving from browser via API to storage, then to analytics jobs, dashboards, logs, backups, or providers. It helps evaluate **information on recipients, processing locations, and copies**.

### 11.3. Data Lineage

If an output is generated from raw events, lineage identifies which sources were used and the impact when source data is corrected. Thus, answering "which data categories generated the support score?" can be grounded in actual system structure.

### 11.4. Sample Traceability Table

| Learner question | Systems to inspect | Verifiable information |
| --- | --- | --- |
| "Why do you have my email?" | Registration form or class roster import source. | Source, purpose, conditions, and related timestamps. |
| "Who can see my progress?" | Access control rules, reporting portal. | Authorized groups and class/course scope. |
| "Is there a predictive profile about me?" | Inference jobs, feature store, recommendation service. | Output type, purpose, where used, and applicable rights. |
| "Is data sent externally?" | Email/analytics integrations, contracts. | Recipient categories and data types per flow. |
| "How long do you keep information?" | Retention schedules and store configurations. | Period or criteria, assessed exceptions. |
| "I withdrew consent—why is data still there?" | Preference state, source flows, copies. | Which activities stopped, which data remains on another valid basis. |

**Not all data in every store must be directly provided in every request.** The scope of rights and exceptions must be determined; this table is a tool for finding evidence.

## 12. Technical Example: Registration and Learning Progress

### 12.1. Illustrative Flow Model

~~~mermaid
flowchart LR
    U["Learner"] -->|"Registration data"| WEB["Web/mobile"]
    S["Affiliated school"] -->|"Class roster if applicable"| IMPORT["Data ingestion point"]
    WEB --> API["Learning API"]
    IMPORT --> API
    API --> ACC[("Account store")]
    API --> PROG[("Progress store")]
    PROG --> JOB["Assessed rate & recommendation computation"]
    JOB --> WH[("Reporting/results store")]
    API --> LOG[("Minimal operational logs")]
    API --> MAIL["External email service"]
    WH --> VIEW["Authorized instructor portal"]
    U --> RIGHT["Information request portal"]
    RIGHT --> SERVICE["Rights handling team"]
    SERVICE --> ACC
    SERVICE --> PROG
    SERVICE --> WH
~~~

This is a **hypothetical architecture**. When writing real notices and building real workflows, verify whether nodes actually exist, what fields they receive, which party determines the purpose, and whether any backups/exports were overlooked.

### 12.2. An Information Table for Learners

| Activity | Data | Purpose | Viewers / Recipients | Conditions and rights to explain |
| --- | --- | --- | --- | --- |
| Account creation | Email and account ID. | Authentication, account management. | Account service, properly authorized support. | Processing basis, contact channel, retention schedule. |
| Recording progress | Lesson ID, status, necessary timestamps. | Displaying progress and assessing certificate eligibility. | Learner; authorized instructors where appropriate. | View/rectification rights, computed data. |
| Computing completion rate | Number of completed lessons and percentage result. | Summarizing progress. | Reporting store and authorized UI. | Derived from source data; verify updates when source is wrong. |
| Sending email | Address and minimal content. | Assessed notifications. | Email delivery provider. | Purpose, recipients, retention, and choices if any. |
| Personalized recommendations | Necessary learning data and inferred results. | Suggesting materials/support if deployed. | Recommendation system, authorized personnel. | Basis/conditions, reliability, consequences, and rights. |
| Security | Restricted operational events. | Detecting errors and abuse. | Relevant security/operations teams. | Minimal data collected, retention period, safeguards. |

Content must be **tailored to actual systems and law**; the table does not by itself establish legal bases or retention periods.

### 12.3. Case: Asking About an Inferred Label

A learner asks: "Why did the system suggest I contact an advisor? Are you rating me as a weak learner?"

A good answer must first verify the facts: whether a recommendation system exists, from what data the label is computed, whether it is stored or computed transiently, who receives the output, and what consequences the feature has. In responding, do not present a prediction as certainty, do not disclose other learners' data, and explain relevant rights/mechanisms.

If the team realizes the system used a label without a defined purpose or proper notice, they must **assess and fix the activity itself**, rather than inventing an explanation to justify it.

## 13. Technical Design to Support the Right to Information

A system can implement a **source-of-truth catalog and controlled response templates** instead of asking each staff member to improvise explanations from scratch.

### 13.1. Metadata per Processing Activity

~~~yaml
processing_activity:
  id: learner_progress
  title_vi: "Theo dõi tiến độ học tập"
  subject_categories:
    - learner
  data_categories:
    - learner_internal_id
    - lesson_id
    - completion_status
    - required_completion_time
    - derived_progress_summary
  sources:
    - authenticated_learning_application
    - verified_school_import_if_applicable
  purpose: display_progress_and_support_certificate_eligibility
  legal_basis_review: approved_basis_reference_required
  data_recipients:
    - learner
    - authorized_instructor_with_scoped_access
  retention: approved_retention_reference_required
  rights_information:
    contact_channel: verified_privacy_request_channel
    identity_assurance: risk_based
    correction_dependency: review_derived_progress
  owner: assigned_learning_product_owner
  last_verified_at: null
  verification_status: pending
~~~

The template above illustrates **the metadata fields that should be managed**, not an approved real-world record. Values marked `pending` or `required` must be verified by an accountable person. Do not fabricate processing bases or retention periods just to fill out the template.

### 13.2. Sample Request Record

~~~yaml
rights_request:
  request_id: DSR-00042
  category: information_request
  received_at: "2026-11-30T02:00:00Z"
  channel: authenticated_portal
  subject_reference: learner_internal_reference
  requester_role: data_subject
  identity_verification:
    required_level: determine_from_disclosure_risk
    status: pending_or_verified
  scope:
    processing_activities:
      - learner_progress
      - account_management
  applicable_law_review: required
  owner: assigned_rights_team
  status: received
  evidence_references: []
  response_delivery:
    method: determine_safe_channel
    completed_at: null
  retention_ref: approved_rights_case_schedule
~~~

This is an **illustrative** record. In practice, verification status must be unambiguous; never grant access to personal data based on a `"pending"` configuration.

### 13.3. Access Checks When Preparing a Response

~~~text
function prepareInformationResponse(request):
    rules = determineApplicableRightsRules(request)
    classification = classifyRequestedInformation(request)

    if classification.disclosesAccountPersonalData:
        identity = verifyRequesterAndAuthority(request)
        if identity is not sufficient:
            return REQUEST_PROPORTIONATE_VERIFICATION

    activities = lookUpVerifiedProcessingActivities(request.scope)
    if activities contain unresolvedFacts:
        escalateToResponsibleOwners()

    result = selectInformationWithinApplicableScope(activities, rules)
    result = reviewThirdPartyDataAndLawfulExceptions(result, rules)
    result = composeClearResponse(result, request.language)

    return deliverThroughApprovedSecureChannel(result)
~~~

This is pseudocode illustrating workflow structure, not a legal algorithm. The function `determineApplicableRightsRules` must be built from evaluated rules; do not infer a right or exception solely from the request name.

### 13.4. Workflow States and Error Handling

Requests can be managed through states:

**Received → Classified → Verification needed/Verified → Gathering → Review → Ready → Delivered → Closed**, with branches for clarification needed, insufficient authority, or explained exceptions.

Technical controls needed:

- Role-based access control for request handlers and access logging.
- Filtering third-party information in mixed datasets.
- Preventing sending to the wrong recipient or via public links.
- Not logging full sensitive profile contents into support tool logs.
- Mechanisms to review deadlines under applicable law, holidays, or special cases.
- Automatic expiration for downloadable data packages and unneeded working copies.
- Minimal traceability of responses and decisions for accountability.

## 14. Transparency Without Unauthorized Disclosure

The right to information and data protection do not conflict: **providing the right scope to the right person** achieves both goals.

### 14.1. Requests Containing Others' Data

For example, a small-group report includes progress for several learners. Person A asks for metrics related to themselves. Do not send the entire table containing B, C, and D's names and scores merely because the report is easy to export as CSV.

Separate the data, redact others' portions, or evaluate appropriate exceptions/measures under applicable law.

### 14.2. Security Secrets and Anti-Fraud

Explaining that the system uses logs to detect unauthorized access can be appropriate; however, it is not necessary to disclose security keys, detailed attack detection rule lists, or information that aids intrusion. Assess the level of information individuals have a right to know alongside valid restrictions, without hiding all processing under the excuse of "confidentiality".

### 14.3. Partners with Separate Obligations and Rights

If data is transferred to a provider, know their role, data types, purposes, contractual terms, and actual access permissions. **Do not assume** a recipient has deleted data or holds no auxiliary records without verification.

An information request may require coordinating across multiple teams, but responsibility for responding must not fall into a gap because data resides in an external system.

### 14.4. Overly Broad or Repetitive Requests

Legal frameworks may include specific conditions on scope clarification, exceptions, or handling unreasonable requests. Staff should not unilaterally refuse simply because a request takes time; nor should they dump all data without triage. Use a workflow reviewed by Legal/Privacy.

## 15. Timing, Versioning, and Language Considerations

### 15.1. When Were Users Informed?

Proactive information may need to appear at collection; indirect information may carry different timing obligations; material changes may need to be communicated before the new activity starts. **There is no single fixed day-count formula valid for all laws and all activities.**

Governance should separate:

- Date content was approved.
- Date the notice was actually published.
- Effective date for a specific scope.
- Date the processing activity is permitted to start.
- Time when the individual had a relevant choice, if applicable.

These milestones **do not automatically coincide**.

### 15.2. Storing and Retrieving Previous Versions

If a user asks about last year's activity, the current notice may not reflect past content. Maintain **notice snapshots by scope and time** along with proper change history, and keep them distinct from consent records.

An old notice is evidence of what was published; it does not by itself prove the user read or agreed to it, nor does it replace inspecting what data was actually processed.

### 15.3. Multilingual Support and Accessibility

Information should be presented in language suitable for users, supporting screen readers, mobile devices, keyboards, and other channels where needed. Translations must not drop important purposes, rights, exceptions, or recipient names.

For children, a version suited to their comprehension level may be needed; **the easy-to-read version must not contradict the full version**.

## 16. Practice Information and Response Templates

**All templates below are for practice only.** Square brackets indicate information that must be verified and replaced before use; never publish drafts containing placeholders.

### 16.1. Short Notice Template at Point of Collection

> **Information About Learning Data**
>
> When you create an account and join a course, [name of accountable organization] may process [verified information categories] to [verified purposes]. The system records [appropriate events] and may compute [verified metrics] to display progress. Data may be processed by [actual system/recipient categories] within the scope of applicable conditions. See [link to the correct version of the privacy notice] for data sources, retention periods, rights, and how to contact us via [official channel].

The template should only be applied after verifying **data categories, recipients, purposes, and rights**; if computed data or recipients mentioned above do not exist, edit to match the actual situation.

### 16.2. Template Response to a Purpose Inquiry

> **Regarding your question: "What is my progress data used for?"**
>
> We received your request on [verified date]. Within the verified scope, progress data is used for [verified purposes] and may generate [verified metrics/outputs]. The data categories involved include [appropriate categories]; the data sources are [corresponding sources]. The data is accessed by [authorized personnel/recipients within scope] and retained according to [approved period/criteria].
>
> For applicable rights, you may contact [staffed channel] to request additional information, inspect, or correct inaccurate data. [Explain scope, exceptions, or parts that cannot yet be provided under a reviewed decision, if relevant.]

This template **does not replace an individualized response when the requester actually wants to know their specific personal data**. When sensitive content or data copies are involved, ensure identity, authority, and a secure channel.

### 16.3. Template When Clarification Is Needed

> "To provide information within the right scope, would you like to know about data processing activities across your entire account, or specifically your progress data and recommendation outputs? You do not need to explain the reason for your request. We will handle it in accordance with applicable rights and procedures, and will only ask for additional verification information if truly necessary to protect your data."

Asking for clarification **must not be used to create barriers or automatically extend deadlines** beyond applicable conditions. If the request is already clear enough, proceed immediately.

## 17. Measuring Quality of Right-to-Information Implementation

Do not evaluate solely by the number of emails sent. Measure whether information is **accurate, complete, accessible, and reflects real processing flows**.

| Metric | Reference measurement | What to avoid |
| --- | --- | --- |
| **Processing activity coverage** | Activities with verified descriptions / identified activities in scope. | Treating uninventoried activities as non-existent. |
| **Notice accuracy** | Cases where text mismatches data flows and configurations. | Checking only for typos. |
| **Contact channel findability** | User journey testing and link functionality checks. | Assuming a footer link suffices for every group. |
| **Correct request triage** | Requests classified with the right type and verification level. | Answering every request with one generic form letter. |
| **Timeliness** | Requests handled within deadlines under applicable rules. | Using one fixed number across all regions. |
| **Secure responses** | Cases delivered to the right person, right authority, no third-party leaks. | Optimizing speed by skipping necessary verification. |
| **Source data discrepancy** | Questions uncovering unannounced data or flows. | Masking gaps with vague wording. |
| **Follow-on rights execution** | Rectification/erasure/contact requests routed and processed properly. | Closing a request after merely sending a link. |

Median turnaround time, requests returned for missing info, or broken link counts can be tracked, provided denominators and scope are clearly defined. **Do not collect excessive personal behavioral histories just to measure privacy center performance.**

## 18. Right to Be Informed in Privacy Impact Assessments

An activity can be high-risk because users **do not realize data is being used to evaluate them**. When considering a PIA/DPIA or privacy review, check:

- Does the activity already have a specific, necessary purpose?
- Do users understand the key data sources and inferred outputs?
- Are there unexpected recipients, combined datasets, or new processing locations?
- Are there sensitive groups, children, or dependents with specific information needs?
- Are there automated decisions or profiling affecting rights or interests?
- Are notices delivered at the right time and through the right channel?
- If an individual asks further, does the organization have the data and workflow to answer?
- Are there ways to report errors, rectify, or restrict processing when rights apply?
- Which data can be **left uncollected, unshared, or un-inferred** instead of merely explained further?

**Transparency is an essential safeguard, but it does not eliminate risk by itself.** Excessive data collection or an inappropriate purpose does not become acceptable simply because it is detailed in a notice.

## 19. Common Mistakes

| Mistake | Consequence | Better practice |
| --- | --- | --- |
| **"We value your privacy."** without explaining activities. | Users do not know what data is processed. | State specific purposes, data categories, sources, recipients, and rights. |
| Mentioning only user-entered email and name. | Misses auto-collected, analytics, and inferred data. | Inventory SDKs, events, jobs, and generated data. |
| Conflating the right to information with consent. | Misunderstands legal bases and choices. | Separate transparency, processing conditions, and consent where applicable. |
| Showing a policy page only after collecting data. | May fail timely notification requirements. | Design contextual notices and check timing requirements. |
| Answering individual requests with only a generic link. | Fails to address the specific data/scope asked about. | Classify the request, query systems, and answer within scope. |
| Demanding ID documents for every general question. | Collects unnecessary sensitive data. | Verify proportionately to the information to be disclosed. |
| Sending reports containing others' information. | Unauthorized disclosure of data. | Filter by subject/resource and inspect output before sending. |
| Automatically granting data to any family member who asks. | Ignores capacity/representation and subject rights. | Verify authority by purpose and applicable law. |
| Claiming "we do not share data" while using partners. | Misleading disclosure about recipients. | Review data flows and contracts before publishing. |
| Stating "data is deleted immediately on request" unconditionally. | Fails to reflect retention duties and dependent systems. | Explain rights, scope, exceptions, and actual workflows. |
| Omitting information about predictive scores. | Users do not know they are being profiled. | Review sources, purposes, consequences, and appropriate explanations. |
| Updating the notice while leaving pipelines unchanged. | Gap between statements and actual processing behavior. | Fix the processing activity and verify deployment. |
| Failing to keep prior effective notice versions. | Difficult to account for information given in the past. | Manage versioning/snapshots and change history. |
| Logging full requests into public/broadly accessible support logs. | The rights workflow itself becomes a data leak source. | Keep minimal logs and enforce access controls. |

## 20. Practice Scenarios

### Scenario A — Learner Asks Where Data Came From

A learner discovers they were automatically enrolled in a course despite never filling out a form on the platform. Support replies: "Because you have an account, the system has your data."

**Question:** What information is missing?

**Hint:** Check the roster source from a school or partner, accountable organization, purpose, basis/conditions, source and timing of notice, recipients, rights, and resolution channel. Do not guess the source if unverified.

### Scenario B — Parent Asks for Learner's Data

Someone calls claiming to be a parent and wants to see their child's login history and private exchanges with an advisor.

**Question:** Can it be provided immediately?

**Hint:** No. Verify the requester and representation authority based on age, context, and law; classify what information may be provided, sensitive data, and rights of concerned individuals. Knowing a date of birth or school name does not by itself prove authority.

### Scenario C — Generic Answer Hides Inferred Data

A learner asks: "Does the system rate whether I might drop out?" Support only sends a notice saying "we analyze data to improve services", while a scoring model actually exists.

**Question:** Where does improvement need to happen?

**Hint:** Check whether the model exists, source/output data, purpose, recipients, impact, and applicable rights; answer accurately within the verified scope. Also assess updating the notice, purpose, and risks; do not assume predictive scores are non-personal data.

### Scenario D — A Request Arrives at the Wrong Channel

A learner sends a personal data question to an instructor's inbox. The instructor does not know the workflow and forwards it to multiple people with an account screenshot attached.

**Question:** What does the workflow need?

**Hint:** Train staff to recognize/route requests, establish official channels, minimize data sharing, enforce access control in handling, and control logs/evidence. Do not tell the learner to keep emailing multiple departments to find the right person.

### Scenario E — Inaccurate Retention Notice

The notice states "progress only exists during the course", yet the warehouse retains detailed history for years, and backups and exports lack schedules.

**Question:** Can we just edit the sentence in the notice?

**Hint:** No. Assess retention needs, processing conditions, dependent stores, backups, deletion schedules, and rights; fix the flow/retention if needed before communicating truthfully. Publishing a broader sentence does not by itself create a basis for indefinite retention.

### Scenario F — Right to Information and Scholarship Decisions

The platform uses progress data to generate an inferred score that automatically excludes learners from scholarship consideration. Learners only find out when seeing "ineligible".

**Question:** What needs to be examined?

**Hint:** Processing purpose, legal basis, necessity, score reliability, automated decision-making with significant impact, required level of information, rights, and review mechanisms under applicable law; consider a PIA/DPIA. Do not treat a generic line in a notice as sufficient.

### Scenario G — Request to View Others' Data

An instructor has access to reports for Class A. They request an export of the full learning history of learners in Class B to "compare teaching effectiveness".

**Question:** Can it be granted immediately based on the instructor role?

**Hint:** No. Check purpose and authority for each resource/group, rights of Class B learners, aggregated statistics options if appropriate, and sharing rules. Access to Class A does not automatically grant access to Class B.

## 21. Self-Check Questions

**Question 1.** Does a notice posted on a website prove that all users have been properly informed?

**Hint:** Not necessarily. Examine content, findability, timing, channels, target audience, direct/indirect data collection, and applicable obligations.

**Question 2.** If a user asks "What do you know about me?", is sending a link to the general policy sufficient?

**Hint:** Cannot assume so. Determine whether this is a personal access/information request under applicable rights, verify proportionately, and respond within the right scope.

**Question 3.** Why must inferred data be included in transparency reviews?

**Hint:** Because system-generated outputs can still be linked to individuals and affect how they are treated, even though they did not enter those values.

**Question 4.** Should support demand an ID photo for a general question about data retention periods?

**Hint:** Not by default. Check what level of information will be disclosed; apply proportionate verification and avoid over-collection.

**Question 5.** If a user withdraws consent for marketing, must all account and progress data be deleted immediately?

**Hint:** Cannot generalize. Separate activities/purposes, legal bases, erasure rights, exceptions, and applicable retention obligations. Stopping marketing does not automatically mean deleting all data serving other valid purposes.

**Question 6.** Can a privacy notice by itself make out-of-purpose processing valid?

**Hint:** No. Transparency is one component; purpose, legal basis, minimization, security, rights, retention, and other conditions must still be met.

## 22. Implementation Checklist

- [ ] Defined the scope of the **right to be informed / provided with information** under the applicable legal system.
- [ ] Assigned accountable owners and an easy-to-find, working channel for exercising rights.
- [ ] Inventoried subject categories, data categories, direct/indirect sources, observed data, and inferred data.
- [ ] Described each processing purpose specifically; reviewed legal bases/conditions appropriately.
- [ ] Verified lists of recipients, systems, partners, and relevant processing regions.
- [ ] Established suitable retention periods or criteria, checking derived data, logs, exports, and backups.
- [ ] Kept notices distinct from consent and avoided claiming all processing relies on consent.
- [ ] Provided short just-in-time notices at collection, accessible full versions, and updates as required.
- [ ] Reviewed indirect collection, users without accounts, and purpose changes.
- [ ] Checked disclosures regarding profiling, inference, and consequential automated decisions.
- [ ] Established intake, triage, proportionate verification, and routing to the right team.
- [ ] Built workflows to assess representatives, children, third-party rights, and relevant exceptions.
- [ ] Ensured staff do not demand excessive verification data or broadcast requests widely across groups.
- [ ] Enabled lookup of data inventory, data flow map, lineage, and versioned notices.
- [ ] Checked responses for accuracy, scope, recipient correctness, and secure delivery channels.
- [ ] Implemented deadline tracking under applicable law and tracking for exceptions/missing info.
- [ ] Kept minimal processing records sufficient for accountability; protected, retained, and deleted them on schedule.
- [ ] Linked response channels to rectification, erasure, restriction, choices, or complaints under applicable rights.
- [ ] Treated mismatches between notices and systems as **processing activity** issues, not just editorial bugs.
- [ ] Conducted privacy impact assessments or additional checks if data types/risks require.
- [ ] Established periodic reviews of channels, content, translations, and data changes before/after release.

## 23. Summary

**The right to be informed and provided with information** helps individuals understand in what scope data related to them is collected, received, generated, used, shared, retained, and deleted; who is accountable; and what rights or choices they can exercise.

Two tasks must be done well: **proactively communicating transparently and at the right time**, and **answering requests appropriately, securely, and with evidence**. Distinguish general information from requests to access specific personal data, distinguish notice from consent, and protect third-party data when responding.

In **SECURITY_DATA_PROTECTION_PRIVACY**, the right to information is a link in **Privacy by Design** and the entire data lifecycle: defining clear purposes, minimizing collection, explaining observed/inferred data, governing sharing, retention and deletion, supporting other rights, and assessing impact when needed.

**An organization must not only be able to say "we protect privacy"; it must be able to explain where data goes, why, for how long, and actual processing must match what was explained.**
