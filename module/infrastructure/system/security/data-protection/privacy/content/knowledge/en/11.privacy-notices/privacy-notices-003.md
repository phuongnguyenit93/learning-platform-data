# Purpose, Data Categories, and Retention Periods

**Chapter:** Privacy Notices  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — learn privacy protection across the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, exercising data subject rights, Privacy by Design, sharing management, retention, deletion, and privacy impact assessment.

A learner reads an online learning platform’s notice: “We collect user information to provide, upgrade, and develop services; information is stored for as long as necessary.” Those sentences sound reasonable, yet the learner still does not know **which information** is used to **do what**, **until when it is kept**, and whether learning results are shared with employers. From that notice, engineering teams also struggle to decide which fields may be exported and when deletion must occur.

A useful **privacy notice** must establish a clear link among **processing purpose**, **personal data categories**, and **retention periods or criteria**. These are not three independent paragraphs: **purpose** explains **why data is needed**; **data categories** show **what is actually processed**; **retention** explains **when the need or appropriate ground to keep it ends**. These elements must also align with systems, recipients, individual rights, and deletion rules.

> **Legal Note:** Notice components, timing of delivery, bases, rights, exceptions, and retention periods depend on applicable law, relationships between organizations, and specific data types. Under regimes such as GDPR, stating retention periods or the criteria used to determine them is a key transparency element; one cannot assume the same checklist or retention figures apply in every country. This lesson teaches design and evaluation methodology, not a legal template ready to publish without verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **privacy notices**, **processing purposes**, **data categories**, **retention periods**, and related documents/processes.
2. Write a **concrete, understandable** purpose description sufficient for users to know which activities use their data.
3. Present **personal data categories and origins**, including observed data, inferred data, third-party data, and technical logs.
4. Articulate **retention periods or criteria for determining retention** by data category and purpose, avoiding promises of instant deletion or unjustified indefinite storage.
5. Build a **purpose × data × retention** mapping table tied to recipients, bases, rights, and lifecycle actions.
6. Use that table to review product changes, data flows, individual requests, and system-wide transparency.

## 2. What a Privacy Notice Is — and What It Is Not

A **privacy notice** is how an organization explains to individuals **who processes their data, what data, for which purposes, how within significant scope, for how long, and what rights/choices they have** under applicable regulations. It may be presented on sign-up screens, data collection points, app settings, HR forms, or an easily accessible document page.

A notice **differs** from the following concepts:

| Concept | Primary Function | Why It Cannot Replace a Notice |
|---|---|---|
| **Terms of use** | Governs the relationship of using a product or service. | Accepting terms does not mean individuals were fully informed of all data activities, nor does it create valid consent. |
| **Processing basis** | Answers why an activity is permitted under the applicable legal regime. | Having a basis does not exempt the duty to explain data, purposes, recipients, retention, and rights. |
| **Consent** | A choice/basis usable under specific validity conditions. | Clicking “Agree” does not turn a vague description into transparency or lawfulness. |
| **Internal security policy** | Guides staff on executing data protection, access control, and incident response. | Internal documents do not inform individuals of what is happening to their data. |
| **Records of processing / data catalog** | Helps the organization govern activities, flows, accountability, and evidence. | Usually too technical to publish directly, yet must serve as the source of truth for the notice. |
| **Retention schedule** | Sets duration rules, trigger milestones, and expiry actions. | Notices must express applicable rules understandably, not merely point to an internal policy code users cannot access. |

A good notice **is not a legal shield**. If the app actually collects data outside what the notice states, polished wording will not fix the processing behavior. Privacy by Design requires **consistency between documentation and system behavior**.

## 3. Three Components That Must Be Read Together

Look at three illustrative sentences:

- **Purpose:** “Save lesson progress so you can resume your course when logging back in.”
- **Data categories:** “Account ID, course ID, most recent lesson, and completion status.”
- **Period/criteria:** “Retained for the course usage lifecycle and the defined retention schedule for progress records; when deletion conditions are met, data is handled per the corresponding workflow.”

This is a linked information frame, yet **not a complete public disclosure** if concrete durations/criteria remain undefined in practice. The organization must finalize criteria so readers understand **what determines expiration** and which exceptions may apply.

### What Happens If One Component Is Missing?

| Missing Information | Consequence for Individuals | Consequence for Design |
|---|---|---|
| **Unclear purpose** | Do not know why info is used; hard to spot new uses. | Cannot verify if collection or sharing is excessive. |
| **Unclear data categories** | Do not know if logs, cookies, location, inferred info, or partner data are collected. | API testing and data audits struggle to spot gaps vs. disclosures. |
| **Unclear retention period** | Do not know how long data persists after closing an account or completing a transaction. | Lacks deletion triggers, copy-handling duties, and residual data controls. |

**Principle:** Document **by processing activity**, rather than writing “we collect name, email, IP, cookies, learning results, payment data and store as needed” and leaving readers to guess which data serves which purpose.

## 4. Describing Purpose: How Specific Should It Be?

Purpose answers **“to achieve what outcome?”**, not a technology name or overly broad business goal.

| Vague Description | Issue | Verifiable Wording |
|---|---|---|
| “Improve user experience.” | Unclear feature, data, output. | “Save your most recent lesson so you can resume when returning to your account.” |
| “Analyze user behavior.” | Could encompass broad tracking, profiling, or ads. | “Record errors on assignment submission, app version, and timestamp to detect and fix submission feature bugs.” |
| “Support business operations.” | Fails to bound further use. | “Store order details to process course purchases and support refund requests.” |
| “Contact when necessary.” | Unclear content, channel, frequency. | “Send emails regarding important account security changes.” |
| “Personalize services.” | Unclear if inferred profiles are used or shared with whom. | “Use completed courses and preferred topics to rank next-course suggestions inside the app.” |
| “Research and AI.” | Fails to separate technical testing from individual evaluation. | “Evaluate recommendation engine quality on data restricted within specific scope…”, then complete output and risk details. |

**Purpose description is not a processing basis.** A clear sentence does not by itself create authority to process. The organization must also assess basis, necessity, transparency, rights, specialized conditions, and party obligations under applicable law.

### Splitting Purposes Across Meaningful Boundaries

One email field might be used to:

1. Sign in and reset passwords.
2. Send transaction receipts.
3. Notify about security events related to the account.
4. Send optional promotional course newsletters.

Lumping all four into “communicating with users” makes it hard for individuals to separate service notices from ads, and hard for systems to handle consent withdrawal or marketing opt-outs. Still, there is **no need for one purpose per SQL statement**. Split activities when **purpose, recipients, conditions, consequences, or retention** differ meaningfully.

## 5. Categorizing Data So Individuals Understand

Notices must be specific enough for readers to know **what actual types of information are processed**, without requiring them to understand database column names or internal event codes.

| Data Category | Understandable Examples | Origins to Consider |
|---|---|---|
| **Identifiers and contact** | Name, email address, phone number, account ID. | User-provided, enterprise admin-provisioned, or partner-transferred. |
| **Profile and access rights** | Learner role, assigned courses, affiliated unit/organization. | User, organizational admin, access system. |
| **Transactions and billing** | Order ID, purchased product, payment status, necessary invoice info. | User, sales system, payment provider. |
| **Learning activity** | Courses, progress, opened lessons, quiz results, and certificates. | Learning system and learner actions. |
| **Support data** | Request content, attached files, ticket handling info. | Requester, support staff, and related systems. |
| **Technical and security data** | IP address, browser type, login logs, session IDs, app errors. | Device, website, app, security services. |
| **Preferences and marketing** | Communication choices, topic interests, opt-in/opt-out history. | User, email platform, and preference management system. |
| **Inferred data** | Recommended courses, dropout risk labels, predicted scores. | Statistical/AI models built from other data. |
| **Potentially sensitive data** | Fields subject to special protection under applicable rules. | Depends on feature; review conditions and safeguards if actually processed. |
| **Third-party individuals’ data** | Colleague names in tickets, invitee information. | May be uploaded or supplied by someone else. |

**Do not treat identifiers, cookies, or IPs as “non-personal data” merely because they lack a name.** Direct or indirect linkability to a person can bring them into personal data scope. Similarly, hashed, pseudonymized, or small-group aggregated data still needs re-identification assessment.

### Level of Detail in a Notice

**Too generic:** “We collect technical data.”  
**Clearer:** “When you access the service, we may record IP address, access time, browser type, and error codes to protect accounts and diagnose incidents.”

**Too generic:** “We process learning data.”  
**Clearer:** “We record assigned courses, completed lessons, quiz scores, and completion timestamps to display progress and issue program certificates.”

Clearer samples must still **match actual collection**; do not list broad categories like “may include everything” to cover all future activities.

## 6. Data Sources and Collection Methods Also Affect the Notice

Two learners can have the same email address in the system yet differ in how it entered:

- **Self-provided by learner:** filled directly into an account form.
- **Provided by enterprise client:** HR admin uploads an email list to provision training accounts.
- **Automatically observed by system:** creates IP logs, login timestamps, and app events.
- **Transferred by partners:** identity, payment, or integrated platforms supply fields within valid scope.
- **Inferred by system:** a model generates interest groups or risk scores from input data.

Notices may need to explain different sources and disclosures depending on **direct vs. indirect collection** and applicable regulations. For data supplied by another organization, clarify **which party is responsible for informing individuals, when, and by what method**; do not assume “the enterprise client uploaded it” means the platform has no transparency duties to consider.

### From Raw Data to Derived Data

Suppose LearnHub stores learning history so learners can resume lessons. Later, an analytics team creates a “high dropout risk” label. That label is **new inferred data potentially relating to an individual** and serves a different purpose than showing progress. The notice must be reviewed for purpose, generated data categories, recipients, and impacts if the activity has significant effects—not just describe fields learners typed directly.

## 7. Retention Periods: Fixed Numbers or Criteria?

Retention is not always “X days after collection.” Sometimes duration is defined by **a specific number**, sometimes by **criteria or event milestones**, and valid exceptions may exist. What matters is that readers understand **what determines how long data is kept**.

| Description Style | Example Wording | What Must Be Ensured |
|---|---|---|
| **Fixed period** | “Diagnostic logs are kept for up to [approved policy duration] from recording.” | Must have an actual period, deletion method, and scope. |
| **Start/end event-based** | “Progress data is kept while the course belongs to the account and for [period] after the defined completion event.” | Clarify which event, calculation method, and exceptions. |
| **Service relationship lifecycle** | “Account records are kept while the account is active, then handled under the retention schedule applicable to each data group.” | Do not leave “then” as an undecided indefinite duration. |
| **Appropriate legal obligation** | “Certain transaction records are kept under applicable recordkeeping duties for [confirmed specific scope and duration/criteria].” | Identify real obligations; avoid vaguely citing “all laws.” |
| **Limited exception** | “Where a dispute requires preserving valid evidence, relevant data scope may be kept longer while the exception remains in effect.” | Designated decision maker, basis, scope, and exception review cadence. |

**Do not write only:** “Retained as long as necessary for business purposes or at our discretion.” That sentence gives individuals almost no understanding of duration or criteria. If one universal number cannot be published because it varies by data category, describe **specific criteria per category**, milestones, and applicable exceptions.

### Why Not Fill In a “Standard” Number?

Payment records, recruiting files, security logs, training certificates, and marketing data may carry different purposes and obligations. There is no basis to assert all data must be kept “30 days,” “12 months,” or “7 years.” Published durations must come from **approved retention schedules and legal/business assessments**, then match technical configs. Any numbers in training examples must be labeled **hypothetical**, not legal requirements.

## 8. Start Triggers, End Criteria, and Retention Exceptions

A good rule can answer:

1. **Which data?** E.g., support tickets, login logs, learning progress, transaction records.
2. **Kept for what purpose?** Course delivery, transaction proof, information security, or another defined purpose.
3. **When does the clock start?** Record creation, ticket closure, course completion, contract termination, or approved milestone.
4. **When does it end?** By decided days/months/years or clear criteria.
5. **Is there a valid reason to retain longer?** E.g., recordkeeping duty or specific dispute; not all records are held because of a narrow exception.
6. **What happens upon expiry?** Delete, destroy, appropriately anonymize, or take other actions permitted by law and policy.
7. **Who executes and who verifies?** Data Owner, operations team, vendors, and privacy contact if needed.

### Avoiding “Retention = From Record Creation Date” Everywhere

For instance, a system storing **support tickets** might calculate retention from **ticket closure date**, not submission date; **training** records might use program completion; **incident** logs might have special rules during active investigation. If the notice says “kept X months after ending,” the system must define **ending what event**, rather than leaving engineering teams to interpret inconsistently.

### Scoping Exceptions Properly

A hold on invoices for a dispute is not automatic justification to retain browsing history or advertising profiles. Limit **affected records, basis, review date, and access controls**. When the exception no longer applies, evaluate deletion per the original rule or a new valid decision.

## 9. Sample Matrix: Purpose × Data × Retention

Assume **LearnHub** is an online learning platform serving individual consumers (B2C), enterprise clients (B2B), and support staff. The table below illustrates **notice structure** and governance logic. Cells marked **[approval required]** represent items that must be finalized before publication; this is **not an approved notice or retention schedule**.

| Purpose | Related Data Categories | Retention Criteria/Period to Publish After Approval | Boundaries and Notes |
|---|---|---|---|
| **Create and maintain accounts** | Email/account ID, authentication data, and login sessions. | During active account period and post-closure handling rules **[approval required]**. | Do not bundle marketing into sign-in purpose. |
| **Record progress and issue certificates** | Course ID, completed lessons, scores/results, certificates. | Per curriculum and progress/certificate record policy **[approval required]**. | Separate B2C courses from B2B-assigned courses. |
| **Process course purchases and refunds** | Order ID, purchased service, payment status, required billing data. | Per valid transaction duties and needs, with specific duration **[approval required]**. | Do not keep the entire learner profile solely due to billing duties. |
| **Send service notifications** | Target email/device, notification type, necessary delivery status. | Per notification lifecycle and delivery log rules **[approval required]**. | Separate service notices from promotional newsletters. |
| **Send optional newsletters** | Email, newsletter preference, opt-in/withdrawal events. | While purpose remains relevant and per choice-evidence rules **[approval required]**. | Honor choices and opt-out channels under processing conditions. |
| **User support** | Ticket, contact details, inquiry content, attachments if any. | Calculated from ticket closure milestone and support/related obligations **[approval required]**. | Tickets may contain third-party data; minimize and redact unnecessary data. |
| **Account security, incident investigation** | IP, login logs, timestamps, error codes, necessary admin actions. | Per security log policy and valid investigation exceptions **[approval required]**. | Logs can also be personal data; restrict access. |
| **Product performance analytics** | Error codes, app version, minimal event data. | Per diagnostic purpose and analytics deletion schedule **[approval required]**. | Check SDKs, cookies, identifiability, and recipients. |
| **Course personalization/recommendations if deployed** | Completed courses, preferences, inferred outputs. | Per recommendation purpose and input/output retention **[approval required]**. | New purpose and risk; do not assume using all history by default. |
| **Internal employee management** | Work accounts, access logs; HR records where relevant. | Per each HR/IT data group and applicable duties **[approval required]**. | Do not repurpose security logs for performance reviews without separate purpose assessment. |

### How to Read a Row of the Matrix?

For the **User support** row:

- **Purpose:** receive and resolve support inquiries.
- **Data:** contact details, ticket content, relevant logs; do not pull the full learner profile unnecessarily.
- **Retention:** must define ticket closure milestone, post-closure duration/basis, and attachment handling.
- **Recipients:** ticketing service / support staff authorized by role.
- **End-of-life action:** delete or handle per approved policy, including controls over copies at vendors.

This connects all three elements into an **actionable decision**, rather than scattered bullet points in a notice.

## 10. Writing in Plain Language With Layered Information

A notice with complete content is not necessarily readable. Users often need a short answer at the right moment, plus the ability to view details when desired.

### Layered Privacy Notice Structure

**Layer 1 — at point of collection:** states immediate purpose, data categories, and key points on choices or retention where appropriate.

**Layer 2 — activity transparency table:** explains purpose, data, source, recipients, duration/criteria, and corresponding rights/choices.

**Layer 3 — full notice:** includes identities and contacts of relevant parties, processing bases, data transfer info, rights, complaint mechanisms, or other disclosures required under applicable rules.

A short layer **must not contradict** the longer layer. Nor should critical details be buried so deep that users cannot learn them before deciding.

### Example on the Progress Saving Screen

> We save your most recent lesson and completion progress so you can continue your course when returning to your account. View [Data and Retention Information] for data categories, retention periods or criteria, recipients, and your rights.

Use this sample only if actual behavior matches the description and the link leads to **completed disclosures**. A “Learn more” button cannot rescue a long notice missing retention periods or actual data processed.

### Example on a Support Form

> We use the contact address, inquiry details, and technical information you submit to resolve issues. Please avoid sending unnecessary sensitive information. Support records are kept per [approved retention period and milestone, stated clearly here] and may be processed by our support tool provider under applicable conditions.

Illustrative samples must be **filled with real information**, never published with square brackets verbatim. Consider whether tickets may contain third-party data, sensitive data, or separate retention obligations.

## 11. Example of a Readable Notice Table With Finalized Items

A structure suitable for a privacy page once the organization has verified actual facts:

| What Do We Do? | What Information Do We Use? | How Long Do We Keep It? |
|---|---|---|
| **Help you continue your current lesson.** | Account ID, course and last lesson, completion status. | For [approved period/criteria], starting from [milestone], then handled per [defined rule]. |
| **Process orders and refunds.** | Order details, purchased services, necessary billing records and payment status. | Per [actual obligation/criteria and period], which may differ from learning account retention. |
| **Resolve support requests.** | Contact info, ticket content, and necessary diagnostic data. | [Duration] after [ticket closure milestone] unless a clearly stated valid retention ground applies. |

Items in **square brackets** are mandatory data to determine during implementation. This table is only an **editorial template**; do not use it as a published privacy notice while placeholders remain.

### When a Fixed Deletion Date Cannot Be Stated

One can publish **sufficiently clear criteria** instead of a single date, e.g., “while your account is active and for [defined period] after closure, except transaction records required to be retained under relevant obligations.” However, if the sentence only says “kept as long as needed,” readers have no basis to know *needed by what condition*.

## 12. System Retention Rules: Primary Data, Copies, and Backups

A notice may present information at the data-category level, yet operational processes must execute wherever **data exists**.

~~~~mermaid
flowchart TD
    A["Purposes and data categories in privacy notice"] --> B["Approved retention rule"]
    B --> C["Primary system"]
    B --> D["Analytics store / derived data"]
    B --> E["Caches, search indexes, exported files"]
    B --> F["Partners / vendors"]
    B --> G["Backups and recovery workflow"]
    C --> H["Execute and reconcile results"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I{"Sufficient evidence within scope?"}
    I -->|"Yes"| J["Confirm status within proper scope"]
    I -->|"No"| K["Track failures, exceptions, and pending copies"]
~~~~

### Distinctions Requiring Accurate Wording

- **Removed from UI:** users no longer see the data, yet it may still persist in the backend.
- **Hidden or deactivated account:** restricts access, does not necessarily delete source data.
- **Soft delete:** marks a record inactive, while content may remain in the database.
- **Deleting identifiable data:** handles records via an appropriate method; scope of copies and evidence must be defined.
- **Anonymization:** requires evaluating re-identification risk; pseudonymizing or stripping names does not automatically achieve true anonymization.
- **Backups:** usually have their own expiry cycle and risk reintroducing deleted data upon restore; require protection controls, restricted use, and re-applying deletion decisions where appropriate.

Do not write “we immediately delete all information when you close your account” if the organization has not addressed invoices, valid logs, BI stores, vendors, or backups. Conversely, do not use the existence of backups as an excuse to claim indefinite retention of all data.

## 13. Metadata Template Linking Notices to Retention Schedules

An internal record helps Privacy, Legal, Product, and Engineering align public disclosures. This is an **illustrative sample**, not a confirmed retention period or processing basis.

~~~yaml
notice_activity_id: PN-LEARN-02
notice_version: draft_1
subject_group: registered_learners
purpose:
  name: resume_learning
  public_description: >
    Save the most recent lesson and completion progress so learners
    can resume their enrolled course when logging back in.
data_categories:
  - learner_reference
  - course_reference
  - last_lesson_reference
  - completion_status
data_sources:
  - learner_actions_in_application
  - learning_service
recipients:
  - authorized_learning_services
lawful_basis_review: verify_for_applicable_regime
retention:
  policy_ref: APPROVED_LEARNING_PROGRESS_RETENTION
  trigger: to_be_defined_from_approved_policy
  duration_or_criteria: to_be_confirmed
  exceptions: assess_only_where_lawfully_applicable
  action_at_expiry: approved_delete_or_other_permitted_action
  technical_owner: learning_platform_team
rights_workflow_ref: PRIVACY_REQUESTS
publication_status: DRAFT_NOT_FOR_PUBLICATION
review_trigger:
  - purpose_change
  - new_data_category
  - new_recipient
  - retention_change
~~~

Information in this record **must not be published while in draft status**. Before use, finalize the public description, applicable basis and conditions, duration/criteria, recipients, and data subject rights workflow. A learner reference code can still be personal data if it traces back to a specific person.

### Why Is Versioning Needed?

Suppose in January the platform stores only last-lesson status, and in May adds an inferred “dropout risk” score sent to enterprise managers. Without notice versions and purpose IDs, auditors cannot tell what users were told before the new tool went live. Versions must tie to **actual published content**, effective timestamps, user scope, and approved changes.

## 14. Connecting Notices to Processing Bases and Recipients Without Diluting Focus

The three elements in this lesson’s title **do not stand alone**. Readers also often need to know **which organization processes, why it is permitted, who receives data, and what they can do**.

| Question | Example Needing Explanation | Notes |
|---|---|---|
| **Who decides the purpose?** | LearnHub platform, enterprise clients, or other parties depending on activity. | Controller/processor roles cannot be inferred solely from contract titles. |
| **What is the processing basis?** | Appropriate basis determined under the applicable legal regime. | Consent is only one possible mechanism, not the default for all data. |
| **Who receives the data?** | Authorized support staff, email/ticket providers, B2B admins within defined scope. | Not every partner may use data for its own purposes. |
| **Is data transferred outside the initial processing location?** | Cloud services or processors elsewhere if applicable. | Determine transfer requirements and appropriate disclosures if required by law. |
| **Individual rights?** | Be informed, access, correct, delete, object, withdraw consent, or corresponding statutory rights. | Conditions, exceptions, and handling timelines may vary. |

**B2B Example:** Company A assigns employees a security course. Employee progress data may be processed within Program A, yet personal courses an employee bought independently do not automatically become exportable to Company A’s admins. Both the notice and the system must distinguish **purpose, data group, recipient, and identity-linkage scope**.

## 15. Data Subject Rights and Retention Promises

A notice explaining a retention period does not mean users lose all rights before that period ends. Depending on applicable law, users may request access, correction, deletion, restriction, or objection to certain activities and withdraw consent for corresponding purposes.

### Illustrating Different Requests

| Request | Using the Purpose–Data–Retention Table | What Not to Do |
|---|---|---|
| **“Show me my data.”** | Look up activities, data types, sources, and storing systems to determine request scope. | Export only the account table, omitting tickets and inferred data when in scope. |
| **“My contact info is wrong.”** | Identify data source and copies used for communication purposes. | Update only the UI while leaving an old address at the mail provider. |
| **“I no longer want marketing.”** | Locate marketing purpose, preference state, and recipients. | Mistakenly delete transaction records belonging to another purpose with valid retention grounds. |
| **“I want my data deleted.”** | Inspect each row for purpose, duration, exceptions, and related systems. | Promise immediate deletion of everything before checking valid retention duties. |
| **“Why do invoices remain after closing my account?”** | Explain the data category and defined billing retention criteria. | Use “per internal policy” to dodge explaining the real basis and period. |

Certain data may be retained under a **genuinely independent ground or obligation**. Such retention must have defined scope, purpose, duration, and restriction controls; never turn an exception into a blanket excuse not to delete unrelated records.

## 16. Timely Notice and Handling Indirect Collection

A complete notice page that users fail to encounter at the appropriate moment may fail transparency goals.

~~~~mermaid
flowchart TD
    A["Proposed data collection/processing"] --> B["Identify purpose, data types, source"]
    B --> C["Determine basis, recipients, and retention"]
    C --> D["Draft clear, contextual notice"]
    D --> E["Deliver at timing required by rules"]
    E --> F["Deploy and test actual behavior"]
    F --> G{"Change in purpose, data, retention, recipients?"}
    G -->|"Yes"| H["Re-assess and update notice/process"]
    H --> C
    G -->|"No"| I["Maintain periodic review and rights handling"]
~~~~

**Direct collection:** usually has clear touchpoints like account forms, tickets, or newsletter opt-in screens. Provide information where users are about to submit data and link to detailed sections.

**Indirect collection:** may come from enterprise clients, identity partners, course inviters, or inference models. Check which party bears notice obligations, when, whether exceptions exist, and specific conditions under applicable law. Never assume “users didn’t type it directly, so no notice is required.”

**Material changes:** when adding GPS data, generating predicted scores, or sharing with partners for a new purpose, evaluate whether the old notice remains accurate and whether prior notice/choice conditions are met. **Silently editing text after processing has begun does not legitimize prior use.**

## 17. Applying Privacy by Design to the Three Notice Components

A notice should not be written only after a feature is already running. From design time, Product and Engineering can set gates:

| Design Point | Question | Recommended Control |
|---|---|---|
| **Forms** | Which fields are mandatory, and why? | Collect minimum, explain right beside key fields, avoid unnecessary pre-checked defaults. |
| **API responses** | Does it return data outside the screen’s purpose? | DTOs/views scoped by permission and purpose; inspect actual payloads. |
| **Events and SDKs** | Are clickstreams, IPs, cookies, or device IDs collected without notice coverage? | Data contracts, tracker audits, and source inventories. |
| **Warehouse and AI** | Are new derived data or behavioral profiles created? | Separate purpose record, review necessity, outputs, and recipients. |
| **Partners** | Are transfers/subprocessors added or data used for independent purposes? | Review roles, contracts, notices, and sharing controls. |
| **Retention jobs** | Are durations, triggers, and expiry actions defined? | Retention schedules linked to data tables and downstream systems. |
| **DSAR / individual rights** | Can data and copies belonging to each purpose be located? | Data inventory, lineage, deletion workflows, and reconciliation. |

### Pre-Release Gate Rules

A feature can be blocked when:

- No **specific purpose** is defined for a new data group.
- APIs/events contain fields not evaluated for **necessity and transparency**.
- No **retention period/criteria** or accountable Owner is defined.
- The notice says data is not shared while a new flow sends it to a provider.
- The policy promises deletion without an execution path or exception handling.

These checkpoints can be integrated into design reviews, schema pull requests, testing, and vendor approvals depending on risk level.

## 18. Practice Case: Improving LearnHub’s Notice

**Current state:** LearnHub publishes:

> “We may collect all information relating to you to operate and develop our services. Data is stored until no longer needed and may be shared with partners.”

In reality, the system has:

- Accounts and billing records.
- Learner progress and scores.
- Access logs, error data, and analytics SDKs.
- User-uploaded support files, sometimes containing third-party info.
- Copies of progress in BI and enterprise client reporting systems.
- A planned AI feature predicting dropout risk.

### Step 1 — Decompose Into Activities

Instead of one “operate and develop” description, split into groups: sign-in; recording progress; transaction processing; support; information security; performance analytics; B2B training reports; recommendations/predictions if deployed.

### Step 2 — Map Data, Sources, and Recipients

For each group, list truly necessary fields, sources, and destinations. For example, B2B reports may include only learners belonging to authorized enterprise programs; never automatically pull the same person’s self-purchased course history into B2B reports. AI-inferred data must be listed as **outputs**, not just information learners entered directly.

### Step 3 — Finalize the Retention Schedule

Each activity’s Owner must determine **approved rules**: start trigger, duration/criteria, exception grounds, copies, and expiry actions. Promises to delete “upon closing account” cannot be published while BI or support files lack a handling plan.

### Step 4 — Rewrite Around User Questions

| User Question | Answer Needed in the Notice |
|---|---|
| “Why do you need my email?” | Sign-in and service communications; marketing purposes, if any, must be described separately. |
| “What can my employer see?” | Reported data categories, purposes, program scope, roles, and defined recipients. |
| “What technical data does the app collect?” | Relevant event/log/identifier types, security or analytics purposes, and recipients. |
| “How long are my learning scores kept?” | Approved duration or criteria tied to the program, exceptions, and handling upon expiry. |
| “Where does my data go after I close my account?” | Distinguish account deletion, transaction data subject to retention duties, copies, and appropriate handling timeframes. |
| “Does AI evaluate me?” | Inference purpose, input/output data, recipients, impacts, and corresponding rights/choices if the feature is deployed. |

### Step 5 — Verify Against the Live System

- Inspect requests/responses and events to verify data fields.
- Check permissions of B2B admins, support staff, and recipients.
- Compare retention schedule against cleanup jobs, cache TTLs, and vendors.
- Test scenarios where users request access, correction, consent withdrawal, or deletion.
- Reconcile notices displayed at collection points with the published version.

**Desired outcome:** every description in the notice has a corresponding **Owner and operational evidence**; every real processing activity has an accurate, transparent disclosure line.

## 19. Common Mistakes

1. **“Use data to improve services.”** Too broad to understand purpose or check new uses.
2. **“May collect any kind of information.”** Fails to tell individuals what data is actually processed.
3. **“Keep until no longer needed.”** Lacks clear duration or criteria, especially when no end milestone is defined.
4. **One retention period for all data.** Ignores differences among logs, invoices, progress, tickets, and HR files.
5. **Describing only user-entered data.** Misses IPs, cookies, logs, B2B-supplied data, and inferred data.
6. **Equating UI deletion with complete deletion.** Overlooks BI, caches, exports, vendors, and backups.
7. **Naming “partners” without explaining the recipient’s purpose.** Can conceal independent uses or major data transfers.
8. **Promising instant deletion despite valid retention duties.** Creates inaccurate public claims.
9. **Citing a retention duty to keep all data.** A narrow exception does not automatically apply to the entire record.
10. **Assuming nameless data is anonymous.** Account IDs or small-group statistics can still relate to individuals.
11. **Updating text without checking SDKs/APIs.** The system keeps sending data outside disclosed scope.
12. **Long notice only, no point-of-collection info.** Users struggle to understand when making decisions.
13. **No version management.** Impossible to know which notice was effective when data was collected or purposes changed.
14. **Putting sensitive real info into public examples.** Document samples should use hypothetical data, avoiding exposing real records.
15. **Equating notice with obtaining consent.** Communicating info does not create a processing basis or right to reuse data.

## 20. Self-Check Questions and Answers

**Question 1.** A notice states “we process data to improve experience.” What additional details do learners need?

**Suggested Answer:** Specific activity/feature, data categories, sources, outputs, recipients, retention period or criteria, basis, and appropriate rights/choices. Transparency cannot be evaluated from one generic business goal.

**Question 2.** A website does not ask for names, yet collects cookie IDs, IPs, and visit history. Should these be listed in the notice?

**Suggested Answer:** They can be personal data if linkable to a person; inventory and assess under applicable law. Do not omit them simply because data is auto-collected or lacks full names.

**Question 3.** Can we write “we delete all data immediately when you close your account” if valid transaction records must still be retained?

**Suggested Answer:** No. Accurately state which data groups are deleted, justified exceptions, purposes and durations/criteria of retained records, and how to submit requests.

**Question 4.** Can a privacy notice omit a fixed deletion date for each person?

**Suggested Answer:** Yes, if the legal regime permits stating **criteria for determining the period** and those criteria are sufficiently concrete, understandable, and executable. “As long as needed” is not clear enough on its own. Check applicable law and actual required content.

**Question 5.** LearnHub adds a new feature inferring “dropout risk” and shares it with B2B clients. Product says the notice already includes the word “analytics,” so no update is needed.

**Suggested Answer:** Insufficient basis for that conclusion. Assess the new purpose, inferred data, recipients, consequences, basis, notice, rights, and risk level; update text and processes before deployment per applicable conditions.

**Question 6.** Deletion in the primary database is done, yet BI and vendors have not confirmed. Can we reply “completely deleted”?

**Suggested Answer:** No, not without evidence for that scope. Track desired/observed states per system, handle errors or exceptions, and respond accurately per applicable obligations.

## 21. Checklist Before Publishing or Updating a Notice

- [ ] Identified **accurate subjects/groups, B2B/B2C/employee/partner contexts**, and the responsible party?
- [ ] Does every activity have a **concrete, understandable purpose** instead of generic “improve and develop”?
- [ ] Can **data categories** be specified for each purpose, including self-provided, auto-collected, third-party, and inferred data?
- [ ] Verified that **fields, granularity, and volume** are genuinely necessary?
- [ ] Established **retention periods or sufficiently specific criteria**, start milestones, exceptions, and owners per data category?
- [ ] Are those rules approved and reflected in **retention schedules, TTLs, cleanup jobs, copies, and vendors**?
- [ ] Distinguished **deletion, deactivation, archiving, anonymization, soft delete, and backups** where public claims relate to them?
- [ ] Reviewed **processing bases, recipients, sharing/transfer scope**, and individual rights/choices per regulations?
- [ ] Provided **layered and point-of-collection** info, readable and consistent across versions?
- [ ] Explained **B2B data supplied by other organizations** and responsibility to inform learners?
- [ ] If using **AI, cookies, SDKs, or inferred profiles**, assessed impacts, transparency, and PIA/DPIA needs where appropriate?
- [ ] Assigned an **Owner** per item, version, effective date, and update workflow when changing purposes, fields, recipients, or retention?
- [ ] Inspected **APIs, logs, dashboards, BI, and data at partners** against text rather than only reviewing wording?
- [ ] Tested **access, correction, consent withdrawal, deletion, and retention exception** scenarios to ensure disclosures are executable?
- [ ] Removed all **placeholders, guessed durations, or inaccurate claims** from publication-ready documentation?

**Takeaway:** Users do not need to read system architecture diagrams to understand what happens to their data. A quality privacy notice must connect **sufficiently specific purposes**, **actual processed data categories**, and **understandable, executable, verifiable retention periods or criteria**. When these three elements align with product behavior, sharing flows, retention, deletion, and data subject rights, the notice becomes a useful component of **Privacy by Design**, rather than a formalistic page of text.
