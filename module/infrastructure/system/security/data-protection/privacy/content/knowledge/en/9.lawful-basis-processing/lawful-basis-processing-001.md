# Lawful Basis Concept

A learning platform needs an email address to create an account, payment details to process an order, login history to protect the account, and sometimes wants to use progress data to send course advertisements. These operations may all relate to the same person, yet **a single legal justification cannot be automatically applied to all of them**. Before collecting or using personal data, an organization must determine why that activity is permitted under **applicable law**.

This concept is commonly referred to in English as **lawful basis** (a legal ground/basis for processing personal data). This lesson belongs to the **Lawful Basis for Processing** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, providing the foundation to define purposes, minimize collection, provide transparent notices, fulfill data subject rights, and implement *Privacy by Design* across the entire lifecycle: collection, use, sharing, retention, deletion, and privacy impact assessment.

> **Key takeaway:** Lawful basis is not "a consent button," nor is it "it is encrypted so processing is allowed." It is a **specific legal ground** for a **processing activity with a defined purpose**, which must be evaluated under the legal system that actually applies. Having a lawful basis does not mean being allowed to collect any data, use it for any purpose, or retain it indefinitely.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain lawful basis and its relationship with **processing purpose**, **lawful ground**, **necessity**, **transparency**, and **accountability**.
2. Distinguish **consent** from cases where processing is permitted under another basis or exception.
3. Recognize the **six bases of GDPR Article 6(1)** as a reference framework while avoiding mechanical application of this framework to every country.
4. State the characteristics of current Vietnamese law regarding consent and **cases where consent is not required**, without equating them to the GDPR list of six bases.
5. Map each processing activity in a learning platform to **purpose, legal conditions to review, minimum data, recipients, and lifecycle**.
6. Identify situations requiring reassessment when the purpose, recipients, data types, or data subject choices change.
7. Propose product, API, and governance mechanisms to turn lawful basis conclusions into practical controls and verifiable evidence.

## 2. What Is a Lawful Basis?

A **lawful basis** is a legal ground or condition prescribed in an applicable legal framework that permits the responsible party to carry out a personal data processing activity within a specific scope.

For example, a learning system may have the following activities:

- Collecting email addresses to manage course enrollments.
- Storing tests and results for grading or issuing certificates.
- Recording authentication logs to detect anomalous logins.
- Retaining transaction records in accordance with relevant obligations.
- Sending newsletters promoting new courses.
- Transferring necessary data to an email or payment provider.

Each activity must be examined under **effective law**, data type, purpose, roles of the parties, and processing context. One should not set a single `lawfulBasis: consent` field for the entire system and consider it sufficient.

### 2.1. One Processing Activity Requires Different Types of Answers

| Question | Meaning | Example |
| --- | --- | --- |
| **Purpose** | What is the processing meant to achieve? | Sending course schedule notifications |
| **Lawful basis / legal condition** | Which rule permits this processing in this context? | Must be analyzed under applicable law, not inferred merely from the user having an account |
| **Necessity** | Is every single data field truly needed? | Sending schedule emails does not necessarily require location history |
| **Transparency** | What is the user informed of before and during processing? | Data types, purposes, recipients, contact details, and rights |
| **Rights and choices** | What can the data subject do, subject to which conditions/exceptions? | Changing marketing preferences; requesting access or erasure where applicable |
| **Data protection** | How is data kept secure and access restricted? | Access control, appropriate encryption, minimal audit logging |
| **Retention limits** | When must processing stop or remaining data be handled? | Upon expiry of purpose/retention period or when a valid request takes effect |

**Having a valid basis is an important condition, but it is not sufficient on its own to conclude full compliance.** A service with a legal justification for sending notifications can still violate the data minimization principle if it sends exam scores and ticket contents to an email provider.

### 2.2. Lawful Basis Is Not Another Name for Consent

Consent is **one mechanism** within many legal frameworks. Certain activities may be processed in cases where the law permits processing **without consent**. Conversely, if an activity requires valid consent, it cannot be replaced with a statement like "useful service" or a vague terms acceptance button.

Both opposite mistakes are dangerous:

1. "Every personal data processing activity must request consent under all circumstances."
2. "If an activity does not require consent, the organization can use the data however it wants."

In practice, it is necessary to analyze the **specific conditions** of each legal framework while still complying with requirements on purpose, necessity, security, data subject rights, retention, and accountability.

## 3. Identifying the Right Legal Framework Before Choosing a Basis

The first question is not "Which of the six bases should we pick?", but rather:

- Which party is processing or determining the purposes?
- Who are the data subjects and which jurisdictions are involved?
- Which products, services, activities, locations, and data flows fall within scope?
- Are there sector-specific laws, special categories of data, or specific rules on children, healthcare, finance, labor, advertising, or data transfers?
- Do multiple frameworks apply simultaneously to parts of the activity?

The European Union's **GDPR framework** and the **Vietnamese legal framework** may both be relevant to an international service, but their terminology or lists of bases cannot be used interchangeably.

### 3.1. Distinguishing Two Common Presentations

| Topic | GDPR (EU reference framework) | Vietnam (framework to verify at the time of application) |
| --- | --- | --- |
| Core provision on lawfulness | Article 6(1) lists six common processing bases | Personal Data Protection Law No. 91/2025/QH15 regulates consent and cases not requiring consent, along with related provisions |
| How to start the analysis | Check which Article 6 basis applies to the activity and its accompanying conditions | Determine consent requirements and examine whether any provision permits processing without consent or another mechanism under relevant law |
| Shifting to a new purpose | Review rules on further processing, compatibility, and related conditions | Assess the purpose and appropriate consent/exception, along with obligations under effective law |
| Children / special data | Has additional requirements beyond Article 6 | Has dedicated protection requirements under the law and guiding instruments |
| Evidence | Document the basis, decision, conditions, safeguards, and changes | Document consent or substantiate conditions for processing without consent, purpose, and corresponding obligations |

**Legal timing note:** In Vietnam, the Personal Data Protection Law No. **91/2025/QH15** and Decree **356/2025/NĐ-CP** take effect on **01/01/2026** per official announcement. Decree 356 replaces Decree 13/2023/NĐ-CP. During implementation, always verify against currently effective legal texts and sector-specific regulations rather than relying solely on outdated diagrams or training materials.

## 4. Six Lawful Bases in GDPR: An Important Reference Framework

Under **GDPR Article 6(1)**, a typical processing activity requires at least one appropriate basis from the following groups:

| GDPR Basis | Core Meaning | Example to Assess | Common Mistakes |
| --- | --- | --- | --- |
| **Consent** (a) | The data subject freely agrees to processing for a specific purpose under applicable conditions | A marketing activity based on valid consent | Pre-ticked consent boxes or bundling multiple purposes |
| **Contract** (b) | Processing is **necessary** to perform a contract with the data subject or pre-contractual steps at their request | Information needed for an account/course purchased by the learner | Treating every "product improvement" activity as necessary for the contract |
| **Legal obligation** (c) | Processing is necessary to comply with a legal obligation applicable to the controller | Retaining transaction records under a specific statutory obligation | Confusing contractual obligations with a partner for legal obligations |
| **Vital interests** (d) | Processing is necessary to protect an individual's life/vital interests | A life-threatening emergency situation | Using it as a basis for everyday convenience features |
| **Public task / official authority** (e) | Processing is necessary for a task in the public interest or exercise of official authority | Activities of a competent authority with an appropriate legal basis | A private company labeling its own operations "serving the community" |
| **Legitimate interests** (f) | There is a legitimate interest and processing is necessary, after balancing against the data subject's rights/interests | Certain anti-abuse/security activities depending on context | Assuming business interests automatically override user rights |

**Do not use this table as "the six bases of Vietnamese law."** This is an interpretation of the GDPR framework; one must analyze the limits of each basis, conditions for sensitive data, relevant national laws, and each actual activity.

### 4.1. Do Not "Pick Randomly" to Legitimize a Pre-Existing Decision

For example: the marketing team wants to use exam scores to send sales recommendations. If the processing is not yet appropriate, one should not simply change `basisId` from `consent` to `legitimate_interests` in configuration and proceed. It is necessary to verify whether the conditions of the basis are genuinely met, whether the purpose is compatible, and what safeguards and transparency/user rights requirements apply.

A basis must be responsibly determined **before** processing, with documented reasoning—not chosen as a label after a violation is discovered.

### 4.2. GDPR Bases and Special Categories of Data

GDPR also sets separate conditions for **special categories of personal data** in Article 9, and distinct rules for certain types of information/contexts. Having an Article 6 basis **is not sufficient on its own** to process special category data. Depending on the activity, additional conditions may need to be met.

For learning records, examine fields such as health information, special support needs, information about children, or free-text inputs that may contain highly sensitive data. Never assume "because that field is in the course registration form, it can be processed just like a regular email."

## 5. Vietnam: Consent and Cases Where Consent Is Not Required

Within the current Vietnamese legal framework, one must examine the **Personal Data Protection Law 91/2025/QH15** and **Decree 356/2025/NĐ-CP**, together with relevant sector-specific laws.

### 5.1. Consent Is Not a Generic Confirmation Statement

Under **Article 9** of Law 91/2025/QH15, consent includes requirements regarding voluntariness, awareness of relevant information, and clear, specific, verifiable expression. The law emphasizes **purpose-specific** consent and does not treat **silence/non-response** as consent.

For designing a learning platform, the questions to ask are:

- Which purposes genuinely require user consent?
- Is the user informed of data types, purposes, the controller, and related rights/obligations as required?
- Are different purposes improperly bundled into a single mandatory consent?
- Is there evidence of the notice version, timestamp, manner of expression, and scope of consent?
- When a user withdraws or modifies consent, which systems must be updated?

### 5.2. Not Requiring Consent Is Different from Having No Conditions

**Article 19** of Law 91/2025/QH15 prescribes cases of personal data processing **without the data subject's consent**. The groups covered by the provision include, subject to specific conditions:

- Urgent situations to protect life, health, and certain rights/interests; protecting rights/interests under statutorily prescribed conditions.
- Certain emergency situations, security, and prevention/combating of legal violations.
- Activities of state agencies and state management as prescribed.
- Performing an agreement of the data subject with relevant parties in accordance with the law.
- Other cases as prescribed by law.

This is a **structural summary for understanding**, not a substitute for the full text of Article 19. When invoking a case not requiring consent, one must specify the **exact point/clause and factual conditions**, the party responsible for proving them, the data scope, the purpose, and required monitoring/protective measures.

**Specifically:** Do not infer that "since GDPR has legitimate interests, an organization in Vietnam can automatically process all marketing activities under legitimate interests." Vietnamese law does not simply adopt the six-basis GDPR list to replace its own conditions.

### 5.3. Collection, Withdrawal of Consent, and Retention

Law 91/2025/QH15 contains specific provisions on collection/consent (Article 11), modifying or withdrawing consent and restricting processing (Article 10), deletion/destruction/de-identification (Article 14), transfer, and cases not requiring consent (Article 19). Processing under one permitted provision does not mean other obligations can be ignored.

For example, when a learner withdraws consent for advertising emails, the system must evaluate the **exact scope of the request and legal effect**, stop the activities that must stop, and check shared data. Information required to be retained or processed for another purpose under separate conditions may still exist, but the retained portion must not be used as a backdoor to continue out-of-scope marketing.

## 6. Six GDPR Bases Through Concrete Scenarios

### 6.1. Consent: When Agreement Is the Appropriate Basis

Consent is not merely having a checkbox. Under GDPR, when using consent, one must assess voluntariness, specificity, being fully informed, unambiguity, and related conditions such as the ability to withdraw consent. Certain cases involving an imbalance of power can make relying on consent difficult to ensure as freely given.

Example: a learner subscribes to a newsletter introducing new courses via a separate choice. The system must accurately record the **purpose and notice version**, without conflating it with operational notifications for an active course.

**Do not:**

- Pre-tick an option for a purpose requiring affirmative consent.
- Bundle advertising with unrelated conditions to force participation.
- Use "the user did not object" as evidence of consent.
- Remove the withdrawal option or quietly continue sending from another system.

### 6.2. Contract: Only What Is Necessary to Perform the Contract

Under GDPR Article 6(1)(b), "necessary for a contract" does not mean any feature written into the terms automatically requires every kind of data.

The right question is: **Without processing that data field, is it impossible to deliver the part of the service the user requested?**

Examples:

- An account requires login credentials or an appropriate authentication method.
- A course with assessments needs to process learner submissions to provide the committed feature.
- However, tracking precise location for months for ad analytics is not automatically "necessary" just because the learner has a learning contract.

One should evaluate **data-minimizing alternatives**: identifiers instead of full identity at certain steps, aggregate reports instead of individual profiles, daily event data instead of millisecond-level traces if the purpose does not require them.

### 6.3. Legal Obligation: A Statutory Obligation, Not a Business Preference

GDPR Article 6(1)(c) concerns processing necessary to comply with a **legal obligation** to which the controller is subject. The obligation from the relevant regulation must be specifically identified; "a contract with a partner requires us to store indefinitely" does not automatically become a statutory legal obligation.

Example: retaining a type of transaction record as required by law for a statutory period. Even when there is an obligation to retain records, that does not mean retaining all learning access behaviors or using those records for advertising.

### 6.4. Vital Interests: Life-and-Death Interests, Not Convenience

GDPR Article 6(1)(d) concerns situations necessary to protect the vital interests of the data subject or another natural person. It should be used very cautiously, strictly matching the circumstances and conditions.

Illustrative example: an emergency requiring transfer of essential information to an emergency response team to save a life. It is unreasonable to use "vital interests" as a general basis for sending newsletters or engagement analytics.

### 6.5. Public Task: Tied to an Official Task or Vested Authority

Under GDPR Article 6(1)(e), a properly established public-interest task or official authority basis must be identified. A private education company doing socially beneficial work **does not automatically** have a "public task" basis for any data.

### 6.6. Legitimate Interests: Not a Blank Check

GDPR Article 6(1)(f) requires examining **the interest, necessity, and balancing against the data subject's rights/interests**. This can be framed via three questions:

1. **Purpose test:** What is the specific, lawful, and real interest pursued?
2. **Necessity test:** Is the processing necessary for that interest; is there a less intrusive way?
3. **Balancing test:** How do the data subject's interests and fundamental rights, reasonable expectations, sensitivity, impact, and safeguards affect the conclusion?

Public authorities have specific restrictions on relying on point (f) in the performance of their tasks under GDPR.

In a learning system, for example, certain security/anti-abuse activities may need evaluation under this framework if GDPR applies. However, simply labeling `legitimateInterest = marketing` does not complete the balancing assessment; marketing activities may also be subject to other rules on electronic communications, cookies, or advertising.

## 7. How to Select a Processing Basis: An Accountable Workflow

Do not start by picking an easy-to-implement label in code. Move from **purpose and data** to **actual rules and conditions**, and only then translate into technical policy.

```mermaid
flowchart TD
    A["Describe specific activity and purpose"] --> B["Identify data subjects, data types, and parties"]
    B --> C["Identify applicable law and sector rules"]
    C --> D["List potentially suitable bases/conditions"]
    D --> E["Check conditions, necessity, and data-minimizing options"]
    E --> F{"Conditions met with evidence?"}
    F -->|"Not yet"| G["Do not deploy or adjust purpose/design"]
    G --> B
    F -->|"Yes"| H["Approve, record basis and version"]
    H --> I["Notice, rights, access control, retention, sharing"]
    I --> J["Test and reconcile at runtime"]
    J --> K["Review when purpose/data/law changes"]
```

### 7.1. Minimum Questions

| Question | Expected Evidence |
| --- | --- |
| Is the activity described narrowly enough? | Feature name, purpose, inputs, outputs, and data subject group |
| Which laws govern this activity? | Scope determination, relevant regulations/sector rules |
| Does it rely on consent or another legally permitted ground? | Consent notice version or specific cited provision/basis |
| Which data fields are genuinely needed? | Field allowlist and data-minimization options considered |
| Is the data sensitive or involving children? | Assessment of additional requirements |
| Who are the recipients/processors and what are their own purposes? | Flow diagram, recipient catalog, appropriate agreements |
| Which rights can users exercise? | UX, intake process, request handling, and exceptions |
| What happens when conditions change? | Withdrawal rules, purpose halt, job blocking, retention/deletion |
| Who confirms the conclusion? | Processing activity owner, appropriate privacy/legal reviewer |
| How to prove the system enforces it properly? | API/event tests, reconciliation results, minimal audit, and policy version |

### 7.2. Do Not Use a Basis as a Global User-Level Label

A single learner may simultaneously:

- Be enrolled in a course;
- Have withdrawn marketing opt-in;
- Have a record that must be kept under an obligation;
- Have an open support ticket.

The system should not set a single `user.lawful_basis = "consent"`. Processing decisions are a relationship among **activity + purpose + data + data subject + point in time + law + accountable party**.

## 8. Example Lawful Basis Matrix for a Learning Platform

The following matrix only illustrates **questions that need analysis**, without automatically concluding that a specific legal basis always applies.

| Activity | Purpose / Data | Considerations in a GDPR Framework | Additional Determinations Needed in Vietnam |
| --- | --- | --- | --- |
| Create course account | Login details, purchased courses | Can assess contractual necessity | Consent or non-consent case under applicable conditions; agreement with data subject |
| Send schedule reminder emails | Email, class schedule | Check service operations purpose, truly appropriate basis | Purpose scope, notice, sender, and processing conditions |
| Store grades and submissions | Learner ID, submissions, results | Necessity for committed service may be a factor to assess | Basis, consent/exception, retention limits, and data subject rights |
| Retain transaction records | Required transaction data | Check specific legal obligation | Check sector-specific statutory requirements and mandatory duration |
| Analyze anomalous logins | Auth logs at necessary level | May check obligation/legitimate interests depending on case | Processing conditions under Vietnamese law and relevant security requirements |
| Send new course ads | Email, opt-in choice | Consent or other suitable basis depending on law and communication type | Consent/exception conditions and advertising/electronic message laws |
| Share progress with sponsor | Grades, learner progress | Check who determines purpose, basis, expectations, and rights | Basis for sharing/transfer, recipient role, and transparency |
| Handle medical emergency | Minimum response-relevant info | May examine vital interests when conditions are met | Accurate assessment of non-consent case and urgency |

**Practical question:** If a learner does not want to receive ads but still wants to study, can the system distinguish **essential operational notifications for the course** from **marketing emails**? That boundary is very easily blurred if all emails are sent through a single `all_users` list.

## 9. Recording Consent Properly Without Turning It into a "Universal Agree Button"

A preference management system should know **who was informed of what, for which purpose, by which action, and at which version**.

Data model to govern:

| Field | Purpose |
| --- | --- |
| Subject or reference identifier | Links status to the right person, reducing excess data |
| Processing purpose | Distinguishes operational email, analytics, ads, research, etc. |
| Notice content and version | Enables verifying what the user was informed of |
| Status and timestamp | Tracks when consent, change, or withdrawal took effect |
| Source / affirmative action | Provides evidence of a specific action |
| Recipient scope | Distinguishes providers and sharing purposes |
| Enforcement rules | Which systems must stop, delete, restrict, or continue under another basis |
| Ledger retention and access control | Avoid keeping evidence indefinitely or allowing arbitrary access |

Example learner course registration journey:

1. The UI describes the information needed for learning and the related processing purposes.
2. If there is an advertising purpose requiring consent, present a clear choice under applicable conditions; do not bundle it with an unrelated mandatory action.
3. Store the outcome linked to the corresponding purpose/policy version.
4. When sending a campaign, the system checks the effective condition **at the time of use**.
5. Upon a valid change, update the relevant channels, queues, processors, and copies requiring action.

### 9.1. Consent Withdrawal Can Affect Multiple Systems

It is not enough for the frontend to just toggle a button from "On" to "Off." One must check:

- Already queued email jobs;
- Third-party messaging services;
- CRM and shared list data;
- Related tracking cookies/SDKs;
- Analytics warehouses or exported files containing data used for that purpose;
- Request response workflows and handling of retained data.

Effect and scope must follow applicable law; do not assume every withdrawal retroactively invalidates all prior processing. At the same time, retaining certain data under a separate basis does not permit continuing its use for the terminated purpose.

## 10. Lawful Basis, Purpose Limitation, and Purpose Changes

**A lawful basis assessed for activity A does not automatically "travel with the data" to activity B.**

Examples:

- Activity A: processing grades to issue certificates.
- Activity B: using grades to score recruitment potential.
- Activity C: combining grades with browsing behavior to personalize ads.

Even though all three use the `learning_progress` table, they have different purposes and impacts. Further use must be evaluated against effective regulations and corresponding conditions.

### 10.1. When Must Reassessment Happen?

- Adding a new purpose or changing a declared purpose.
- Increasing granularity or adding personal data fields.
- Combining two previously separate sources to infer new information.
- Transferring data to a new recipient/partner or changing a party's role.
- Feeding data into an AI model, training set, or individual decision dashboard.
- Changing a product to target children or sensitive data categories.
- Changing retention period, processing region, or deletion mechanism.
- Changes in legal basis, consent conditions, contract, or regulations.

Under GDPR, Article 6(4) provides for assessing **compatibility of further processing** in specific situations. This is not a universal procedure for every country. When context changes, do not infer "the new purpose is lawful" merely because there is a business link to the old purpose.

## 11. Lawful Basis and Data Subject Rights

The applicability of rights can depend on **the legal framework, the processing basis, and exceptions**. For example, under GDPR, rights regarding objection or erasure have differing scopes and conditions depending on circumstances; the right to object relates specifically to certain bases. Vietnamese law also has its own provisions and exceptions regarding withdrawal of consent, restriction, deletion, and provision of information.

| Situation | Questions to Ask |
| --- | --- |
| Learner asks to access their data | Which stores exist; who is accountable; which conditions/exceptions apply? |
| Learner withdraws marketing consent | Which flows rely on that consent and must stop once effective? |
| Learner wants to delete account | Which data is still needed for valid obligations/agreements, and which must be deleted/restricted? |
| Learner objects under applicable rights | Which handling obligations do the current purpose and basis trigger? |
| Learner asks to correct a grade | Who verifies accuracy, and is record integrity preserved? |
| Learner asks why data was shared | Can we describe the purpose, recipients, sharing conditions, and notices provided? |

**Do not automatically conclude:** "If processing is not based on consent, the subject has no rights" or "once consent is withdrawn, everything must be deleted immediately." Both conclusions lack contextual analysis and corresponding obligations.

### 11.1. Request Intake Workflows Must Know Purposes and Bases

A practical flow:

```mermaid
flowchart TD
    A["Receive valid request"] --> B["Verify identity/scope"]
    B --> C["Look up each processing activity and purpose"]
    C --> D["Cross-check basis/conditions, law, and exceptions"]
    D --> E["Determine required actions per store/recipient"]
    E --> F["Execute and reconcile"]
    F --> G["Respond within scope, keep minimal evidence"]
```

If processing bases only exist in a document disconnected from actual data and jobs, operations teams will struggle to know **which inputs need to stop when conditions change**.

## 12. How Does Lawful Basis Relate to Data Minimization and Retention?

Having a basis does not permit "collecting the maximum just in case it is needed." Each activity should have:

- A list of fields strictly needed for the exact purpose.
- Required granularity (day/month vs. detailed timestamp).
- User cohort and timing of processing.
- Rules for access, export, sharing, and recipients.
- Retention period/criteria and trigger point for counting retention.
- Action upon purpose end: stop collecting, restrict, delete, destroy, or anonymize after evaluation.
- A justified retention exception mechanism with restricted access.

Example: monthly progress reports can usually use aggregated data rather than retaining full clickstream history at the learner level. If records must be kept to issue certificates, that does not automatically allow reusing the same data for marketing or retaining every behavioral event indefinitely.

### 12.1. Deletion, Destruction, and Exceptions

In a scenario with a valid deletion request, the system must determine which activities have lost their basis/purpose and which activities have a basis to retain part of the data. The controller must coordinate across primary stores, caches, analytics, logs, backups, and processors according to applicable policies and obligations.

**Evidence of a processing basis can itself be personal data.** Storing a consent ledger, request handling history, or records proving a non-consent case must have its own purpose, access controls, minimization, and corresponding retention period.

## 13. Data Sharing and Involved Parties

A processing activity can involve multiple parties:

- A controller determining the essential purposes and means.
- A processor acting within scope/instructions.
- Two or more parties jointly determining parts of an activity.
- An independent recipient that may have its own purposes and legal conditions.

When sending learner emails to a notification provider, it is not enough to say "the vendor signed an NDA." One must determine:

1. Is the notification-sending purpose actually permitted?
2. Which data fields does the provider need?
3. What are the roles of the parties, processing locations, and usage restrictions?
4. Is the provider or subprocessor allowed to use the data for its own purposes?
5. Are there mechanisms to manage data subject rights requests, retention, and deletion properly?
6. If the recipient changes the purpose, who detects and approves it before proceeding?

Having a lawful basis **on the sender's side** does not automatically legitimize all independent purposes of the **recipient**. Bases, obligations, and roles must be distinguished per activity.

## 14. Privacy by Design: From Legal Basis to System Design

A strong privacy-protecting product does not leave architects or developers to "guess" the basis in the final lines of code. Business/legal decisions must be traceable down to schema, UI, API, and operational jobs.

```mermaid
flowchart LR
    B["Assess activity, purpose, applicable law"] --> P["Purpose & lawful-condition registry"]
    P --> UI["UI: notices and choices"]
    P --> AUTH["API: authorization and minimization"]
    P --> EVT["Event/ETL: field allowlist and purpose"]
    P --> V["Vendor: approved recipients"]
    P --> RET["Retention, data subject rights, deletion"]
    AUTH --> A["Testing and audit evidence"]
    EVT --> A
    UI --> A
    V --> A
    RET --> A
```

### 14.1. The Registry Must Hold Context Rather Than a Static Label

**Illustrative** declaration example, which does not prove lawfulness on its own:

```yaml
activityId: NOTIFY-COURSE-001
jurisdiction: REVIEW_REQUIRED
purpose: course_schedule_notification
controllerRole: learning_service_owner
dataSubjectGroup: enrolled_learners
fields:
  - email
  - courseId
recipients:
  - approved_notification_processor
legalAssessment:
  decision: reviewed_for_specific_scope
  legalReference: LEGAL_REVIEW_REFERENCE
  reviewOwner: privacy_and_legal
  reviewVersion: v1
  reviewDate: "YYYY-MM-DD"
consentRequiredForThisActivity: DETERMINED_BY_LEGAL_REVIEW
retentionRuleId: RET-NOTIFY-001
rightsWorkflowId: RIGHTS-LEARNING-001
changeTriggers:
  - purpose_change
  - new_data_field
  - recipient_change
  - jurisdiction_change
```

Placeholders must not be pushed to production with an "approved" status. A real solution needs to model multiple jurisdictions, validity conditions, versioning, trusted decision sources, data protection levels, and activity-specific processing permissions.

### 14.2. TypeScript Example: Purpose- and Approval-Based Control

The function below illustrates a **technical gate** preventing data usage when the activity does not yet have an approved policy for the stated purpose and scope. It is **not a system that determines the lawfulness of a basis**.

```ts
type Purpose = "course_notification" | "marketing" | "learning_analytics";
type DataField = "email" | "courseId" | "studentId" | "completion";

type ApprovedScope = {
  activityId: string;
  purpose: Purpose;
  allowedFields: readonly DataField[];
  allowedRecipients: readonly string[];
  reviewStatus: "approved" | "pending" | "suspended";
  policyVersion: string;
};

type ProcessingRequest = {
  activityId: string;
  purpose: Purpose;
  requestedFields: readonly DataField[];
  recipient: string;
};

function assertApprovedScope(
  request: ProcessingRequest,
  scopes: readonly ApprovedScope[],
): void {
  const scope = scopes.find(
    (item) =>
      item.activityId === request.activityId &&
      item.purpose === request.purpose &&
      item.reviewStatus === "approved",
  );

  if (!scope) {
    throw new Error("Processing scope not approved");
  }

  const allowed = new Set(scope.allowedFields);
  if (!request.requestedFields.every((field) => allowed.has(field))) {
    throw new Error("Data field outside approved purpose");
  }

  if (!scope.allowedRecipients.includes(request.recipient)) {
    throw new Error("Recipient outside approved scope");
  }
}
```

**Important limitations:** The snippet only verifies whether the **technical scope** matches a stored decision. In practice, there must be caller authentication/authorization, learner/tenant scoping, timing rules, consent conditions or relevant exceptions, legal verification, protection against policy tampering, actual query enforcement, control over derived data, and concurrency handling. Never accept `reviewStatus: "approved"` from the client; only a trusted governance system may approve.

### 14.3. Why Are Access Control and Encryption Not Enough?

- An administrator may have permission to read a table without having a valid purpose to use it for advertising.
- Encrypted data is still personal data if it can be decrypted and linked to an individual.
- A pseudonymized identifier can still link activity history.
- Transferring data over TLS to an unapproved recipient can still violate purpose limitation.
- Stripping email from a payload does not automatically make an inference model about individuals anonymous.

Data security protections support valid processing; **they do not replace a lawful basis**.

## 15. Privacy Testing Based on Lawful Basis

A design with legal documentation but without testing can still drift from reality as the system evolves.

| ID | Test Scenario | Expected Outcome |
| --- | --- | --- |
| LAW-01 | New feature processes data before a decision on purpose/basis exists | Not enabled or blocked by workflow |
| LAW-02 | Operational job runs under approved purpose and uses only required fields | Allowed within scope, no excess data sent |
| LAW-03 | Client self-changes `purpose` to `marketing` to read learner emails | Backend does not treat self-declared parameter as approval |
| LAW-04 | New email recipient added before registry/contract review | Blocked or requires review prior to deployment |
| LAW-05 | Analytics feature runs `SELECT *` from accounts table | Schema/contract test detects excess fields |
| LAW-06 | Consent-based purpose where user validly withdrew consent | New jobs and related queues stop processing beyond allowed effect |
| LAW-07 | System uses same email for two purposes where only one is allowed | Only halts flow in scope; does not corrupt data for remaining valid purpose |
| LAW-08 | Activity retention period expires but cleanup job fails to run | Alert triggered; remediation and deletion/restriction reconciliation |
| LAW-09 | Learner requests profile erasure but transaction records have valid retention exception | Retain only justified portion, restrict access, respond within scope |
| LAW-10 | User has age/data category requiring additional protection | Specific condition checks applied, not just one generic rule |
| LAW-11 | Partner receives data for service delivery but uses it for own ads | Out-of-scope use detected/investigated; handled per role and applicable terms |
| LAW-12 | Law/processing conditions change without policy update | Triggers review; blocks outdated rule when no longer appropriate |
| LAW-13 | Audit log stores full consent payload and sensitive data | Audit check detects over-logging, restricts log contents |
| LAW-14 | Approved purpose, yet API allows exporting individual records beyond need | Test rejects export or returns minimal output only |
| LAW-15 | Old event replayed after purpose has terminated | Does not regenerate out-of-scope processing; reconciled |
| LAW-16 | Tenant A data processed via tenant B task | Rejected; no improper sharing of basis/identifiers |

**Passing tests does not independently prove lawful processing.** Tests prove the system enforces a defined set of conditions; one must confirm those conditions were properly determined under the law.

## 16. Case Study: One Learner, Four Purposes

### 16.1. Context

Learner Minh signs up for an online course that includes quizzes and payment. The platform wants to:

1. Operate the account and course.
2. Send payment confirmations and keep required transaction records.
3. Store authentication logs to prevent unauthorized access.
4. Use learning history and quiz scores to send ads for advanced courses.

**Do not start by using a single shared checkbox "I agree to all terms" for all four activities.**

### 16.2. Analysis

| Activity | Lawful Basis / Condition Questions | Necessary Privacy Controls |
| --- | --- | --- |
| Account / course management | Which data is genuinely needed for the service; which processing conditions apply in the relevant region? | Data minimization, class/tenant authorization, notice, retention limit |
| Transactions / records | Are there sector-specific statutory requirements on retention and retrieval? | Retain only necessary records, retention limit, and restricted access |
| Account security | Which logs are needed to protect the system; under which legal conditions? | Bounded log collection, do not turn into lifestyle surveillance |
| Score-/history-based ads | Is the new purpose permitted, transparent, and compliant with specific conditions? | Do not auto-link data; assess consent/related conditions, minimize data, or do not deploy |

### 16.3. Recommended Design Decisions

- Create **four processing activities**, each with its own ID and assessment record.
- Separate **service notification** channels from **marketing**, avoiding shared mailing lists that ignore purpose distinction.
- Use minimal data for security, with clear retention and dedicated access control.
- For ads based on learning outcomes, assess data reuse for the new purpose beforehand; if required conditions are not met, **do not deploy** just because the data source already exists.
- Design data subject rights mechanisms so changing preferences, accessing, or requesting deletion does not wrongly affect other purposes.
- Check recipients, subprocessors, derived data, and copies; update whenever the product changes.

### 16.4. Acceptance Criteria

- [ ] Four activities have individually reviewed purposes and processing conditions.
- [ ] No field is collected merely because it "might be useful later."
- [ ] Learning functionality continues to work within valid scope even if the learner opts out of an independent marketing purpose.
- [ ] APIs, events, ETL, exports, and notification providers use data strictly within scope.
- [ ] Preference changes take effect across relevant queues and recipients.
- [ ] Transaction records and security logs have separate retention limits, access controls, and conditions.
- [ ] Evidence exists for decisions, notices, testing, and review before purposes change.

## 17. Privacy Impact Assessment and Accountability

An activity with an appropriate lawful basis can still pose high risk if it:

- Combines multiple sources to build sensitive profiles;
- Processes data of children or vulnerable groups;
- Uses health data or sensitive information in open-ended responses;
- Shares with multiple recipients or involves cross-border data transfers;
- Makes automated decisions significantly affecting individuals;
- Retains long-term behavioral history and tracks precise location.

Where necessary or legally required, conduct a **Privacy Impact Assessment** (PIA) or equivalent record. The assessment should state:

1. The processing activity and purpose.
2. Applicable law, analyzed basis/conditions, and limits.
3. Data, data subject groups, sources, and recipients.
4. Necessity and data-minimization alternatives.
5. Risks to individuals' rights, including inference and re-identification.
6. Safeguards, data subject rights, retention, deletion, and incident response.
7. Residual risks, approver, review milestones, and changes that trigger reassessment.

**A PIA does not replace a lawful basis, and a lawful basis does not replace a PIA when obligations or risks warrant assessment.**

## 18. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong or Incomplete | How to Fix |
| --- | --- | --- |
| "With consent, we can use data for anything" | Consent is tied to purpose and validity conditions | Separate purposes, track versions and scope |
| "All processing requires consent" | Laws provide other bases/exceptions with conditions | Identify applicable law and specific conditions |
| "Not needing consent means no data protection needed" | Other obligations may still apply | Purpose limitation, security, transparency, and rights |
| "GDPR's six bases apply in every country" | Legal systems differ | Analyze by jurisdiction and current effective law |
| "The contract mentions analytics so all analytics are necessary for the contract" | A clause does not prove necessity on its own | Assess actual purpose and data-minimizing options |
| "Legitimate interests = any revenue interest" | GDPR requires necessity and balancing tests | Document assessment; do not misapply concepts across frameworks |
| "With a valid basis, no notice is needed" | Transparency is a separate obligation | Design notices and rights channels |
| "Just change `basisId` after deployment" | Labels in code do not create legal compliance | Pre-processing review process, approval, and testing |
| "Encrypting data is enough for lawful processing" | Security does not replace a basis | Combine legal basis, purpose, and technical controls |
| "Data at a vendor is outside our responsibility" | Recipients and processing relationships must be governed | Assess roles, contracts, sharing, retention/deletion |
| "Withdrawing consent must delete all records immediately" | Must separate purposes, legal effect, and exceptions | Rights/retention workflow under applicable law |
| "Initial basis applies forever to all new products" | Purposes, data types, recipients, and laws can change | Reassessment triggers and registry updates |

## 19. Pre-Release Lawful Basis Review Checklist

- [ ] Identified data subjects, purposes, and specific processing activities.
- [ ] Identified applicable laws and sector-specific rules for each activity.
- [ ] Distinguished consent requirements from other conditional cases/bases.
- [ ] If referencing GDPR, properly reviewed the six Article 6 bases and related conditions, without mechanically applying them to Vietnam.
- [ ] If applying Vietnamese law, reviewed consent requirements and cases not requiring consent under effective law.
- [ ] Basis/condition has cited documentation, an owner, and a recorded decision prior to processing.
- [ ] Each data field has a necessity justification for the specific purpose.
- [ ] Checked additional protection requirements for sensitive data/children where relevant.
- [ ] User notices and choices accurately reflect purposes, data, and recipients.
- [ ] APIs, events, ETL, dashboards, service accounts, and exports enforce proper scope.
- [ ] Recipients, processors/subprocessors, and data transfer flows have been evaluated.
- [ ] Data subject rights workflow identifies purpose/basis per activity.
- [ ] Retention limits and mechanisms to halt, delete, destroy, or restrict processing are verifiable.
- [ ] Reassessment triggers exist when purpose, data, recipients, law, or conditions change.
- [ ] Positive/negative tests verify technical controls work; do not confuse test results with legal advice.
- [ ] Deviation handling, PIA where appropriate, and minimal evidence for accountability are in place.

## 20. Self-Check Questions

1. What question does lawful basis answer, and how does it differ from processing purpose?
2. Why can a well-encrypted activity still lack a valid processing basis?
3. What lawful basis groups does GDPR list in Article 6(1)? Why cannot that list be treated as automatically applicable in every country?
4. Under the current Vietnamese framework, where must processing without consent be examined, and why does it not mean doing whatever one wants?
5. Is every activity included in terms of service automatically "necessary for the performance of a contract" under GDPR?
6. When using legitimate interests under GDPR, what are the three typical assessment steps?
7. Why can the same email address belong to multiple processing activities with different conditions, retention periods, and rights handling?
8. If a user withdraws consent for marketing, how must email queues and processing providers be handled?
9. A team wants to feed test scores into a recruitment model. What factors must be reassessed before deployment?
10. Once a lawful basis exists, is that enough to share data with any partner?
11. Why does a registry entry with `status: approved` not prove actual processing is lawful on its own?
12. When should a privacy impact assessment be considered alongside determining a lawful basis?

### Practical Exercise

A learning platform processes: account email, submissions, grades, login logs, invoices, access events, and advertising mailing lists. A partner wants to combine grades and login history to market new courses.

Create a table for **at least five processing activities**, with each row containing:

1. Specific purpose, data subject group, and necessary data fields.
2. Legal framework to review, expected legal basis/condition, and missing information needed to conclude.
3. Transparency mechanism, choices/data subject rights if applicable.
4. Recipients, access restrictions, and retention period.
5. Events requiring reassessment and halt/deletion mechanisms when conditions change.
6. One *pass/fail* technical test case verifying data is not used outside the approved scope.

Specifically select the new marketing proposal and explain why **one cannot simply transfer the data to a CRM and pick a lawful basis label to legitimize the processing afterward**.

**Grading criteria:** A strong submission must clearly distinguish **purpose, legal basis/conditions, necessity, protection obligations, data subject rights, and technical evidence**; without conflating GDPR with Vietnamese law or consent with all types of processing.

## 21. Key Takeaways and References

- **Lawful basis** is the legal condition for processing personal data within a **specific purpose and context**.
- **Consent is not the only mechanism in every legal system**, yet when consent is required, it must satisfy the requirements of effective law.
- **GDPR has six common bases in Article 6(1)**; Vietnamese law has its own provisions on consent and cases not requiring consent. Do not transpose one table directly onto the other system.
- **Having a basis does not erase other obligations**: minimization, transparency, purpose limitation, data protection, sharing governance, retention/deletion, and data subject rights.
- **Start from purpose before writing code**, then record the decision, enforce scope at APIs/ETL/partners, and verify actual behavior.
- **Reassess upon changes** in purpose, data, recipients, consent conditions, law, or systems.

**Official legal sources to verify upon application:**

1. [GDPR — Regulation (EU) 2016/679, especially Articles 5, 6, 7, 9, and 13](https://eur-lex.europa.eu/eli/reg/2016/679) (EUR-Lex, European Union).
2. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) (Vietnamese Government Legal Portal; effective 01/01/2026).
3. [Decree No. 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) (implementing Decree for the Personal Data Protection Law; effective 01/01/2026).

The sources above are a starting point for checking provisions and updates; they do not replace full verification of sector-specific laws, extraterritorial laws, or qualified advice when needed. This lesson focuses on **concepts and design methodology**, and does not provide legal conclusions for a specific system or contract.

When encountering a new processing activity, ask: **"Who processes which data, for what purpose, under which legal condition of the jurisdiction that actually applies, and can we substantiate both the basis and its enforcement?"**
