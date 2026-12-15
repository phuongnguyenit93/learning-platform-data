# What Is a Privacy Notice?

> **Chapter:** Privacy Notices  
> **Scope:** SECURITY_DATA_PROTECTION_PRIVACY — learn how to protect privacy from defining personal data processing purposes to data minimization, transparency, exercising rights, sharing controls, retention, deletion, and impact assessment. This lesson focuses on the **privacy notice** as a tool that helps individuals understand data processing activities.

## Learning Objectives

After this lesson, learners can:

1. Explain what a **privacy notice** is, who it is for, and why it is not just a piece of legal text.
2. Distinguish a privacy notice from a **privacy policy, terms of service, cookie notice, consent request**, and privacy controls.
3. Identify the information that must be clarified regarding **the processing entity, data categories, sources, purposes, processing conditions, recipients, retention periods, and individual rights**.
4. Design **layered and contextual** notices so users know what happens before or at the relevant moment, rather than having to search through an overly long document.
5. Link each statement in a notice to **actual data flows and system behaviors**, including SDKs, logs, caches, queues, analytics tools, third parties, and inferred results.
6. Detect notices that are vague, unsubstantiated, outdated, or likely to mislead users; propose fixes and pre-release checks.

## 1. Opening Scenario: What Do Learners Know About Their Data?

An online learning platform asks learners to enter their email, create an account, and then open a lesson. The system simultaneously records progress, activity timestamps, and several application events. The product team wants to use the data to:

- Save the current lesson so users can resume on their next login.
- Send notifications about enrolled courses.
- Count lesson completions to improve content.
- Recommend the next lesson based on progress or behavior.
- Potentially connect email delivery and analytics tools operated by other providers.

Learners see a small line at the bottom of the page: **“By using the platform, you agree to the privacy policy.”** When they click the link, they encounter a long page with the sentence “We collect information to improve our services.”

This information does not yet help them understand:

- **Which data** they directly provide and which data the system observes automatically?
- **Which purposes** require data to operate functionality, and which are optional or require other conditions?
- **Who** may receive the data, including email or analytics providers?
- How long is the data **retained**, and is it combined or inferred into new information?
- How can learners **view, correct, change choices, or request data processing**?

A useful privacy notice must close that gap. It needs to describe the actual processing activities, for the right audience, at the moment they need to understand, in language they can use to make choices.

## 2. Definition of a Privacy Notice

A **privacy notice** is information an organization provides to individuals about how personal data relating to them is **collected, used, retained, shared, and processed in a defined context**, along with the applicable rights or choices.

The notice helps individuals answer practical questions:

> “Who is processing data about me, what kind is being processed, why, where does the data go, how long does it exist, and what can I do?”

It may take the form of:

- An overall, publicly accessible privacy notice page.
- A short notice section on a sign-up form or before enabling a feature.
- A short explanatory panel in privacy settings.
- A contextual notice before collecting location, photos, audio, or other data.
- An updated notice when processing activities change significantly.
- A version adapted for user groups with different accessibility needs or ages, if needed.

Format does not determine quality. A very long page can lack transparency if the wording is too generic; conversely, a short notice at the right moment can be very helpful, yet **does not necessarily replace** all the information required under applicable regulations.

### 2.1. A Notice Is Not a License to Process Data

Disclosing how data is collected **does not automatically make every processing activity valid**. The organization must still determine the purpose, necessity, legal basis or processing conditions, protection obligations, and data subject rights under applicable law.

For example, writing “we use data to advertise for partners” does not by itself prove that the purpose, conditions, sharing practices, or user choices have been met. **Transparency is an important requirement, but it does not replace other requirements.**

### 2.2. Readers May Not Be the People Who Entered the Data

Notices need to account for people whose data is processed even though they did not directly create an account—such as people mentioned in support tickets, emergency contacts, individuals appearing in uploaded photos, or participants in a recorded event. Timing, communication channels, and exceptions may differ depending on how the data was collected and applicable regulations.

## 3. Distinguishing Common Documents and Controls

In a product, many related concepts sit side by side without serving the same function.

| Component | Primary Function | Examples and Limits |
| --- | --- | --- |
| **Privacy notice** | Informs individuals about data processing activities and rights/choices | Explains that email is used to create an account, progress is saved, and there is a notification sender |
| **Privacy policy** | May be a public document describing processing practices or an internal document governing how an organization manages privacy; meaning depends on context | A “Privacy Policy” page may simultaneously serve as a privacy notice, but the title does not prove the content is complete |
| **Terms of service** | Governs the relationship, conditions for using the service, and contractual obligations | Should not use general terms to obscure data processing information that needs explanation |
| **Cookie/tracking notice** | Information about cookies, SDKs, identifiers, or tracking technologies within scope | Talking only about cookies does not cover all processing such as profiles, logs, and inferred data |
| **Consent request** | Asks an individual to express consent when an activity relies on this basis and meets relevant conditions | Does not mean every activity uses consent; providing notice does not by itself create consent |
| **Privacy settings** | Allows individuals to choose or adjust certain appropriate activities | A personalization toggle must affect the actual pipeline, not merely change the UI |
| **Internal privacy standard** | Guides employees and engineering on responsibilities, data, retention, and security | Does not replace information that must be provided to individuals |

An organization may title its public page “Privacy Policy”, “Data Protection Notice”, or another name. Evaluate the **content, recipients, and usage**, rather than concluding from the title alone.

### 3.1. Privacy Notice and Consent Are Two Different Things

A **notice** aims to help users know and understand how data is processed. **Consent**, when used as an applicable processing basis, must satisfy separate conditions regarding validity and scope, along with mechanisms to manage and withdraw choices where relevant.

Three illustrative cases:

1. A platform stores login state to provide an active session: transparency and corresponding obligations still need to be evaluated; one cannot assume every such activity must use the same consent basis.
2. A platform wants to use data for an optional feature requiring consent under applicable rules: the notice explains the purpose, while the mechanism to request consent and record the choice must be designed separately.
3. A user clicks “Got it” to dismiss a notice box: this action **does not by itself prove** they have validly consented to any purpose.

Do not place a single “I accept all” button and treat it simultaneously as notice, unlimited consent, and proof of compliance with every regulation.

## 4. Why Are Privacy Notices Important to Individuals and Systems?

### 4.1. Helping Individuals Anticipate How Their Data Is Used

A person may accept providing an email to receive login information, without expecting their learning history to be used to evaluate behavior or transferred to advertisers. Clear notices reduce surprises and allow users to understand relevant consequences.

### 4.2. Supporting Choice and Exercising Rights

Information about channels to access or correct data, update choices, ask questions, or submit data processing requests gives individuals concrete paths to act. Merely listing the names of rights without explaining **where to exercise them** can create practical barriers.

### 4.3. Creating Positive Design Pressure

If the product team cannot write the sentence “why we need this field”, that is a signal to reconsider collecting it. If they do not know where the data goes, that is a signal of missing data mapping. If they cannot articulate the retention period, the retention policy and copies need review.

Therefore, drafting a privacy notice should not be left solely to a content team at the end of a project. It can help uncover issues in **Privacy by Design**, purpose limitation, minimization, and lifecycle governance.

## 5. What Does a Privacy Notice Need to Clarify?

The list of mandatory information depends on applicable law, activity type, data sources, and exceptions. The table below is a **design and review framework**, not a legal checklist that applies identically everywhere.

| Information Group | Questions to Answer | Examples in a Learning Platform |
| --- | --- | --- |
| **Processor/controller and contact** | Which organization/unit is responsible for the activity, and where to contact them? | Platform operator, dedicated privacy contact channel |
| **Scope of people and data** | Whose data is involved, what categories, and from what sources? | Learner email, progress, login events, inferred data |
| **Processing purposes** | What specific task is each information group used for? | Account creation, saving progress, account security, lesson analytics |
| **Processing basis or conditions** | What ground and conditions permit the activity under applicable law? | Assessed per purpose, not assumed from a checkbox |
| **Necessity and choice** | Which fields are mandatory vs. optional; what happens if not provided? | Without email, can an account be created via this method? |
| **Recipients and sharing** | Who may receive, further process, or access the data? | Email delivery service, hosting, support team, analytics provider |
| **Data transfers** | Is there transfer or processing in another location requiring explanation? | Assess processing locations and recipients under relevant rules |
| **Retention** | Until when is data kept, by what duration or criteria? | Progress per functional need; security logs have a separate policy |
| **Individual rights** | What rights exist, how to exercise them, and what conditions/exceptions apply? | View/edit profile, contact to submit data processing requests |
| **Inference and automation** | Is profiling, prediction, or decision-making affecting individuals performed? | Lesson recommendations from progress; dropout risk scoring needs separate review |
| **Notice changes** | Which version applies; how is new information provided? | Display update date and how updates are communicated when adding SDKs/purposes |

**Note:** Not every service has all activities listed in the examples column. Describe only what the system **actually processes or plans to process in a clearly explained manner**, avoiding copying this table into inaccurate commitments.

### 5.1. Purposes Should Be Split by Activity, Not Lumped Into Vague Phrases

“To improve the experience” can conceal very different activities. For example:

| Vague Wording | More Specific Description |
| --- | --- |
| “We collect information to improve our services.” | “We record completed lessons to save your progress and help you continue learning.” |
| “We use analytics data.” | “We count lesson starts and completions per lesson to identify content that needs improvement.” |
| “We personalize the experience.” | “When the recommendation feature is used, the system may use progress to suggest the next review lesson.” |
| “We process information for security.” | “The system records necessary sign-in signals to detect unusual access.” |

The rewritten sentences are only **examples of how to explain**; real content must verify data granularity, choices, processing basis, and sharing flows of each system.

### 5.2. Stating Data Sources: Provided, Observed, and Inferred

Individuals usually recognize fields they enter directly, but may not know the system observes events or infers new conclusions.

| Source | Examples | What Needs Explanation |
| --- | --- | --- |
| **Provided by the individual** | Email, display name, learning goals | Why it is needed, whether it is mandatory, how to edit it? |
| **Observed by the system** | Completions, activity timestamps, session IDs, login logs | What behavior is recorded, level of detail, and purpose? |
| **Inferred by the system** | Topics that may need review, next-lesson recommendations | Which signals the inference uses at an understandable level, and how results are used? |
| **Received from other parties** | Payment status from provider, info imported via integrations | Which source provides it, which data, and why it is received? |

Do not assume an account ID or de-named data is anonymous. Indirect identifiability must be assessed in context.

## 6. When Should a Privacy Notice Be Displayed?

A notice that appears only after data has already been used in ways an individual does not know can undermine transparency. Timing and delivery format **must be checked against applicable regulations**; from a design perspective, touchpoints aligned with the user journey can be used.

| Touchpoint | Contextual Information Possibly Needed | Design Action |
| --- | --- | --- |
| **Account registration** | Email, mandatory/optional fields, account creation purpose | Explain near the form, link to full information |
| **Enabling a new feature** | Additional data and purpose of the feature | Display before enabling/collecting per applicable requirements |
| **Requesting device permissions** | Location, photos, camera, microphone | Explain in product language before or alongside the OS permission prompt |
| **Enabling optional analytics** | Events/identifiers recorded and related choices | Present purpose and appropriate controls, unbundled from essential functions |
| **Sharing with others** | Data and audience who will view it | Show scope and consequences before a public action |
| **When purposes change** | What existing data will further be processed for | Assess applicable conditions, update information and choices when needed |
| **When exercising rights** | Verification method, processing scope, exceptions, and outcomes | Provide clear action instructions and an easy-to-find contact channel |

### 6.1. Notice Right at the Point of Collection

Suppose a form requires an email. A simple description readable before submission:

> **Email:** used to create your account and send essential information about your courses. Learn more about how data is processed in the [Privacy Notice](#).

The placeholder link in the example must be replaced with a real link upon implementation. Stating that email is **only** used for those purposes would be false if the application also uses email for marketing or shares it into systems not described.

### 6.2. Direct vs. Indirect Collection

When users submit information via a form, the organization has a clear touchpoint to notify them. When data is received indirectly from partners or generated via observation, identifying the audience, channel, and timing of notice can be more complex. Map data sources and evaluate applicable requirements instead of assuming “we don’t meet the user directly, so no notice is needed.”

### 6.3. Does Post-Change Notice Replace Prior Obligations?

Posting an update on a website should not be viewed as sufficient in all circumstances. One may need to consider the materiality of the change, information requirements, new processing conditions, and whether users must make a choice before continuing. **A content update does not by itself legitimize a new processing activity.**

## 7. Layered Privacy Notice

A layered privacy notice organizes information into a **short, visible, contextual** level and a **complete, easily accessible** level when needed.

### 7.1. Illustrative Three-Layer Model

| Layer | Purpose | Typical Content |
| --- | --- | --- |
| **Layer 1 — at the time of action** | Answers what matters most when the user decides | What is collected, why it is used, mandatory/optional fields, link to more explanation |
| **Layer 2 — by feature or purpose group** | Organized explanation so users find the right section | Profile, progress, notifications, analytics, recommendations, sharing, and related choices |
| **Layer 3 — full notice** | Provides detailed information required by regulations | Responsible entity, purposes/bases, recipients, retention, rights, contact, data transfers where relevant |

Not every product must implement exactly three layers. The principle is that **important information is not buried inside a document**, while necessary detailed information remains easy to look up.

~~~~mermaid
flowchart TD
    A[User prepares to take an action] --> B[Layer 1: short explanation at touchpoint]
    B --> C[Choice / continue under applicable conditions]
    B --> D[Layer 2: details by feature and purpose]
    D --> E[Layer 3: full notice]
    E --> F[Rights guidance and contact]
    F --> G[Intake and handling workflow]
~~~~

### 7.2. Example: Lesson Recommendation Feature

**Layer 1 — before using the feature (illustrative sample):**

> **Next lesson recommendations:** when this feature is active, the platform may use your learning progress to suggest review content. View how recommendations are generated and related choices in the feature’s Privacy section.

**Layer 2 — explanation in the feature info screen:**

> Data considered may include completed lessons and learning goals you select. The system generates suggestions for your account; this is not a definitive conclusion about your ability. Information about providers, managing choices, and retention is described in the full notice, reflecting actual deployment.

**Layer 3 — full notice:** specifically states data categories, purposes, legal basis/conditions, recipients, retention periods or criteria, rights, and verified contact channels.

**Note:** The excerpts above are notice-writing exercises, not approved text for a real system. If the data is also used for dropout risk scoring or marketing, those additional activities must be accurately described.

## 8. Transparent Language: Specific, Accurate, Easy to Understand

Readers are not always technical or legal experts. A technically accurate sentence can still be useless if they do not understand its practical consequences.

### 8.1. Wording Principles

1. **State the action clearly:** “record completed lessons” instead of “process data for optimization.”
2. **State the specific purpose:** “save learning progress” instead of “improve the experience” if that is the true purpose.
3. **Avoid unsubstantiated absolutes:** “always”, “never”, “100%”, “permanently deleted immediately.”
4. **Avoid liability-shifting language:** “you bear all consequences if you use the product” does not replace organizational accountability.
5. **Do not equate cryptography with anonymization:** encrypting data does not mean data cannot be linked to a person.
6. **Explain what can be done:** links to open settings, how to contact, or where to submit requests.
7. **Structure for readability:** headings, short sentences, tables where helpful; support mobile reading and assistive technologies.
8. **Stay consistent with the system:** do not write “tracking disabled” if the SDK continues recording events within the stated scope.

### 8.2. Rewrite Examples

| Vague or Misleading Statement | Clearer Wording for Further Review |
| --- | --- |
| “We collect all necessary information.” | “We require an email to create an account; certain additional information is optional and serves separate purposes.” |
| “We may share with trusted partners.” | “Our email delivery provider may receive the recipient address and notification content to be sent; actual scope is defined per the system.” |
| “We do not store personal data.” | “The system stores account and progress data; retention periods are defined by each purpose.” |
| “Data is completely anonymized.” | “Reports supporting content improvement are aggregated; re-identification risk is evaluated by group size and context.” |
| “You have full control over your data.” | “You can view or edit certain profile information and submit data requests via support channels, subject to applicable rights and conditions.” |

The options in the second column are **only accurate if actual operations match**. When uncertain, flag for verification rather than making a new promise.

### 8.3. UX Must Not Deceive Choices

A notice can be readable yet still misleading if:

- The accept button is prominent while other options are hidden or accompanied by pressuring wording.
- Unrelated purposes are bundled into a single action even though separate choices are required.
- Selecting “Reject” still results in the system processing the same data in SDKs.
- Users only see important explanations after completing an action.
- Turning off a feature is much harder than turning it on, even though the organization promised convenient choice.

Design must be grounded in specific legal and business conditions. Do not assume all buttons must look identical in every case; what must be avoided is **distorting understanding and genuine choice**.

## 9. A Privacy Notice Must Originate From a Data Map

An accurate notice cannot be written solely from the list of fields on a sign-up screen. The platform also records telemetry, logs, queue events, reports, caches, and data at third parties.

### 9.1. From Data Journey to Notice Content

~~~~mermaid
flowchart LR
    U[User] --> UI[Application / form]
    UI --> DB[(Profile and progress)]
    UI --> SDK[Telemetry / SDK]
    DB --> Q[(Event queue)]
    Q --> N[Notification service]
    Q --> AN[Analytics / inference]
    AN --> DS[(Analytics store)]
    DB --> CA[(Cache / replicas)]
    N --> EXT[Notification partner]
    UI -. Logs .-> LOG[(Logs / monitoring)]
    SDK --> DS
    DB --> MAP[Data inventory]
    SDK --> MAP
    Q --> MAP
    DS --> MAP
    CA --> MAP
    LOG --> MAP
    EXT --> MAP
    MAP --> PN[Privacy notice reflecting real activity]
~~~~

The diagram is a conceptual example. In a real system, each branch may involve additional tools, providers, copies, or processing regions. A data map is used to verify **whether the wording matches the running flows**.

### 9.2. Mapping Purposes to the Notice

| Activity | Data | Accessing/Receiving Parties | Retention Period or Criteria | Where Should It Appear? |
| --- | --- | --- | --- | --- |
| Account creation | Email, account ID, required attributes | Account service and authorized support staff | Per account purpose and justified obligations | At registration and in full notice |
| Saving progress | Lesson ID, completion status per account | The learner, progress service; authorized roles when needed | Per progress delivery need and applicable obligations | During learning use and in notice |
| Service notifications | Email/destination channel and message content | Delivery service, external provider if any | Per activity and recipient policies | Notification settings and full notice |
| Content analytics | Events or aggregated metrics per lesson | Content team or analytics service | Raw and aggregated data retention may differ | Analytics/tracking section, if present |
| Lesson recommendations | Progress, goals, and inferred outputs | Recommendation service and appropriate recipients | Per purpose and model/output lifecycle | Before/at recommendation feature and full notice |
| Account security | Login logs and necessary signals | Security services and authorized security staff | Per security purpose and related policy | Full notice under security section |

The periods in this table are **guiding criteria**, not a finalized policy. When drafting a real notice, determine the specific periods or criteria required by applicable law instead of leaving every item as “stored as needed.”

### 9.3. From Schema and Config to Evidence

An engineering team may maintain an internal table, for example:

~~~~yaml
processing_activity:
  id: learning_progress
  purpose: "Save completed lessons so learners can continue"
  data_categories:
    - account_reference
    - lesson_id
    - completion_status
  sources:
    - learner_action
  recipients:
    - progress_service
  notice_section: "Learning Progress"
  storage_and_retention_review: pending
  lawful_basis_review: pending
  verified_against_runtime: false
~~~~

**This is an inventory template, not proof of compliance.** The `pending` and `false` statuses remind authors not to publish definitive claims before verification. Public configurations, business logic, and legal content must be reviewed by responsible parties according to process.

## 10. Designing Notices for the Entire Data Lifecycle

A good notice must help readers understand not only **how data is collected** but also **subsequent use** and the end of processing.

### 10.1. Collection and Initial Use

- Is data entered, observed, or received from another party?
- Which fields are truly necessary for the function?
- What do users learn before using the feature or when data is generated?
- Are essential purposes separated from optional activities when needed?

### 10.2. Processing, Combining, and Inference

- Is interaction history combined with account profile data to generate recommendations?
- Are labels/scores created that may affect how an individual is treated?
- Are results delivered only to the learner, or also to instructors, advisors, or partners?
- Is additional explanation of decision logic or review rights required under applicable conditions?

Do not state “data is only used to save progress” if the same dataset is also used for scoring or advertising.

### 10.3. Sharing and Data Transfers

An application may use cloud hosting, email delivery services, analytics SDKs, crash reporting tools, and subcontractors. Inventory actual recipients and roles before writing “we do not share data with anyone.”

Depending on regulations, the notice may need to cover recipient categories, transfers of data to other regions, or related safeguards. **Do not infer processing location solely from the user’s registration country or where the primary API is hosted.**

### 10.4. Retention and Deletion

Explain by what duration or criteria data is kept; examine every layer:

1. Primary database and replicas.
2. Event brokers, queues, retry queues, or dead-letter queues.
3. Caches, search indexes, reports, and exports.
4. Operational logs and monitoring tools.
5. Backups, snapshots, and data held by recipients.

“There is a delete account button” is insufficient to claim all data **disappears instantly from every copy**. Describe the process honestly along with retention exceptions grounded in applicable law.

### 10.5. Rights and Contact

Channels to exercise rights may include account settings, forms, dedicated email addresses, or a support team. The notice must explain **how to use that channel** and the scope of rights, conditions, and exceptions under relevant law. Do not state a fixed handling timeframe for all cases unless verified.

## 11. Process for Creating and Updating a Privacy Notice

### 11.1. Recommended Steps

1. **Identify audience and journeys:** who uses the product, whose data is processed, and when do they need to understand?
2. **Inventory activities:** list purposes, sources, data categories, SDKs, recipients, retention, deletion, and inference.
3. **Assess applicable requirements:** determine bases/conditions, transparency obligations, and rights within the relevant scope.
4. **Layer the content:** write touchpoint notices and deeper sections; avoid cramming everything into one dialog.
5. **Technical verification:** compare each statement against configurations, requests, pipelines, permissions, storage systems, and vendor contracts.
6. **Comprehension check:** test with representative readers; do they know what data is used and what they can do?
7. **Approve and publish:** record version, accountable owner, effective date, and appropriate distribution channels.
8. **Monitor changes:** adding a data source, purpose, SDK, recipient, retention period, or right change must trigger a review.

### 11.2. Cross-Functional Responsibilities

| Role | Primary Responsibilities |
| --- | --- |
| **Product** | Defines purposes, features, users, and appropriate notice points |
| **Engineering / Architecture** | Provides data diagrams, payloads, logs, SDKs, queues, caches, APIs, copies, and actual deletion behavior |
| **Privacy / Legal** | Evaluates regulations, bases, transparency duties, rights, and content requiring legal review |
| **Security** | Confirms access controls, system security, and boundaries of security claims |
| **UX / Content** | Writes clearly, designs layered layouts and accessibility, avoids misleading patterns |
| **Data / Analytics** | Confirms observed data, inferred data, reports, linkability, and recipients |
| **Operations / Support** | Verifies rights channels, retention/deletion, request handling, and operational updates |

### 11.3. Creating a Verification Checklist for Each Claim

Text approved once should not be assumed forever accurate. For example:

| Planned Claim | Evidence Needed | When to Re-review? |
| --- | --- | --- |
| “We save progress so you can continue learning.” | Data schema, save/read functionality, and actual access permissions | Learning tracking mechanism changes or recipients are added |
| “You can turn off activity X.” | Testing collection points, SDKs, and pipelines after turning off | Adding SDKs, new jobs, or changing choice states |
| “Data is shared with provider group Y.” | Inventory, integration configs, contracts, and recipients | Adding providers/subprocessors or purposes |
| “Records of type Z are kept per policy.” | Retention configs, backups, logs, deletion plan | Changing storage infrastructure, policy, or obligations |
| “Information has been anonymized.” | Method and re-identification assessment in context | Adding joinable data, changing group size, or changing access rights |

If evidence is missing, **perform additional checks, narrow the statement’s scope, or temporarily omit that claim from public documentation**.

## 12. Notice Versioning and Purpose Changes

Processing activities evolve over time; do not update a single text page while forgetting other touchpoints.

### 12.1. When Should a Review Happen?

- Adding data fields, telemetry, SDKs, or third-party sources.
- Changing purpose from learning support to marketing or user evaluation.
- Granting access to a new department, new vendor, or sharing to another region.
- Changing retention policies, deletion workflows, inference mechanisms, or automated decisions.
- Changing choice conditions or rights users can exercise.
- Identified changes in laws, guidance, or applicable requirements.

### 12.2. An Illustrative Versioning Workflow

~~~~mermaid
flowchart TD
    A[Product or regulatory change] --> B[Assess data flows and purposes]
    B --> C[Assess obligations and rights]
    C --> D[Update notice content]
    D --> E[Test display points and functionality]
    E --> F{Approved within scope?}
    F -->|Not yet| G[Fix or hold feature from release]
    G --> D
    F -->|Approved| H[Publish version and required information]
    H --> I[Retain version history and monitor changes]
~~~~

Maintain records of published content and corresponding effective timestamps as needed for accountability. If a purpose change requires new choices or processing conditions, updating a notice page **does not by itself replace** those steps.

## 13. Case Study: Building a Privacy Notice for a Learning Platform

### 13.1. Hypothetical System

The platform has the following features:

- Create an account using email and display name.
- Save progress and quiz results.
- Send study schedule notifications via an email service.
- Record login logs for error/security detection.
- Count completions per lesson for the content team.
- Recommend the next lesson based on progress.

The product team wants to place a single notice on the registration page. Before writing, the team confirms **these features are hypothetical**, and must then inventory the real system: data types, SDKs, destinations, processing bases, rights, and retention schedules.

### 13.2. Decomposing Activities Before Writing

| Activity | Typical Data | Potential Notice Touchpoints | What Not to Promise Before Checking |
| --- | --- | --- | --- |
| Account | Email, display name, account ID | Registration fields and full notice | “Email is never used anywhere else” if a notification delivery service is used |
| Progress | Opened/completed lessons per account | Starting learning, progress profile | “Only the learner can view it” if support/instructor roles appropriately have access |
| Notifications | Email and message content | Notification settings | “Never shared externally” if an external email delivery provider exists |
| Security | Login logs, necessary connection signals | Security section in full notice | “We do not record IPs” if underlying infrastructure logs them |
| Content reporting | Aggregated counts, underlying events if any | Measurement/analytics section | “Completely anonymous” if a raw event store linked to accounts exists |
| Recommendations | Progress, goals, and inferred outputs | Screen for enabling/using recommendations | “Does not affect any decisions” if data is also sent to another system |

### 13.3. Short Layer Sample at Registration

> **Account information:** we use your email to create your account and send service-related communications per verified design. You can view details about data, purposes, recipients, retention periods, and related rights in the Privacy Notice.

This sample is **not ready for verbatim use**: real activities must be verified, notification channels clarified, the link replaced with a real path, and mandatory disclosures provided per applicable law.

### 13.4. Feature-Level Description Samples

> **Learning progress:** when you study and complete lessons, the system records status associated with your account so you can view progress and resume from your last session. Other parties with access and retention periods are stated in the corresponding detailed sections.

> **Next lesson recommendations:** when this feature is active, the platform may use learning progress and preferences to suggest content. Suggestions may not always be accurate; we must clearly define how results are used and any related choices or rights.

> **Course notifications:** when sending notifications, the system uses your contact channel and necessary content. If a notification delivery provider is used, accurately describe the recipient and data scope.

The paragraphs above are **illustrative content frameworks**, not substitutes for stating verified processing bases, conditions, rights, and mandatory information. In particular, do not write that users “can turn off all analytics data” if the system does not actually enforce that.

### 13.5. Full Notice Structure Sample

A full notice page can be divided into sections:

1. Responsible organization, contact details, and service scope.
2. Personal data collected, provided/observed/third-party sources, and inferred data.
3. Each processing purpose and its assessed corresponding basis or condition.
4. Mandatory/optional fields and consequences of not providing when required to state.
5. Recipient categories, processors/partners, and relevant data transfers.
6. Retention periods or criteria per activity and end-of-processing principles.
7. Individual rights, how to submit requests, related conditions, and exceptions.
8. Inference/automation activities requiring explanation under regulations.
9. How the notice is updated, version information, and contact details.

This is an editorial structure, **not guaranteed legally complete** for every country or service type.

### 13.6. Pre-Release Checks

- Create a test account; compare fields sent in requests against published disclosures.
- Inspect progress events, analytics SDKs, and logs for data collected outside the description.
- Check permissions of support staff, instructors, content teams, and providers.
- Test changing preferences; verify collectors, consumers, caches, and recipients reflect the choice.
- Confirm retention for databases, analytics stores, event brokers, logs, backups, and data at providers.
- Test correction/deletion under valid workflows and document where data remains under exceptions.
- Read the content on mobile devices and with assistive technologies.
- Verify every link, request channel, and contact detail actually works.

**Expected outcome:** public descriptions accurately reflect operations, while implementation gaps are fixed or documented before making promises.

## 14. Privacy Impact Assessment for Noticed Activities

Drafting a notice can expose risks requiring deeper evaluation. For example, a team discovers an SDK receives location or search queries unnecessary for lesson recommendations; or an inferred label is shared with advisors and could affect learning opportunities.

In a **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** where appropriate, consider:

| Question | Purpose |
| --- | --- |
| Who is affected and what are their reasonable expectations? | Assess impact on individuals and vulnerable groups |
| What data and for what purpose? | Determine necessity and limit collection |
| Sources and identifiability level? | Avoid missing observed data, metadata, and inferences |
| Who receives it and has rights to further use? | Control sharing, partners, and subcontractors |
| What risks could cause harm? | Unexpected tracking, inaccurate inference, exposure, adverse treatment |
| Is the notice clear and timely enough? | Assess real comprehension and meaningful choice |
| What measures exist beyond notice? | Data minimization, access control, retention limits, recipient controls, decision review |
| What residual risk remains? | Identify accountable owner and deployment conditions |

**A notice is not a substitute for risk-reduction measures.** Do not legitimize an excessive data flow merely by adding a long paragraph explaining that the flow exists.

## 15. Misconceptions to Avoid

**“Just having a Privacy Policy link equals transparency.”**  
Content may be incomplete, outdated, or hard to understand; key information may need to be shown at appropriate touchpoints per applicable requirements.

**“A privacy notice is a consent request.”**  
Notice and consent serve different functions. Having a notice does not automatically create a valid processing basis; not every purpose uses the same basis.

**“One general sentence about improving the experience covers all purposes.”**  
Saving progress, content analytics, personalization, and advertising are activities that must be distinguished.

**“Users didn’t enter the data, so we don’t need to mention it.”**  
Telemetry, IPs, cookies, session IDs, device data, vendor-supplied data, and inferred data may also relate to individuals.

**“We only need to give notice about data in the primary database.”**  
Queues, caches, SDKs, logs, exports, backups, and recipient-held data can be critical parts of the processing flow.

**“The longer the notice, the more complete it is.”**  
Length does not guarantee accuracy, readability, or ability to exercise rights. Layered notices must pair with verified detailed content.

**“Once the notice is updated, we can use data for the new purpose.”**  
Basis, conditions, purpose compatibility, and other requirements within the applicable scope must be evaluated. Public text does not replace this step.

**“Encrypted or nameless data can be described as anonymous.”**  
Identifiability must consider indirect identification, linkage, and context. Encryption and pseudonymization do not equal anonymization.

**“Users can delete data in their profile, so no need to mention retention.”**  
Data may remain in copies, logs, partner systems, and retention under justified obligations; describe this honestly.

## 16. Practice Exercise

A language-learning application has the following characteristics:

1. Learners provide a display name, email, and target language.
2. The app records lesson open timestamps, practice results, and several interaction events.
3. Users can upload pronunciation practice audio; the system uses another service to analyze it.
4. An analytics SDK records device identifiers and connects to an analytics service provider.
5. The app generates a predicted “course completion likelihood” score.
6. Data exists in a database, cache, event stream, reports, and backups under different policies.
7. The registration page states only: “We collect necessary data to deliver the best experience.”

### Tasks

1. Explain why the current notice statement fails to help users understand processing activities.
2. Categorize the data into **provided, observed, and inferred**; identify cases where another person’s data must be considered.
3. Write a short **Layer 1 notice** for the pronunciation audio upload feature, with a link to detailed information.
4. Create a Layer 2/Layer 3 content table for three purposes: saving progress, analyzing audio, and measuring lesson effectiveness.
5. List what needs to be verified before giving notice about third parties, retention periods, rights, and choices.
6. Propose testing methods to ensure the notice accurately reflects requests, SDKs, caches, queues, and data at partners.
7. If the product team wants to use the predicted score to publicly rank learners, what must be evaluated and updated before deployment?

<details>
<summary>Reference Hints</summary>

- The generic statement fails to specify which data, why it is collected, recipients, inferred outputs, lifecycle, or individual rights.
- Name/email/goals are provided data; activity events and device IDs are observed/operationally generated data; the predicted score is inferred data. Audio is actively submitted, but the recording may contain another person’s information.
- A Layer 1 notice can explain that audio is processed to provide pronunciation feedback; if an external provider processes it, clarify the recipient in detailed information. Do not claim “not stored” or “internal use only” without verification.
- Layer 2/Layer 3 need to clarify separate purposes, data, sources, bases, recipients, retention times, rights, and additional processing cases.
- Verify SDK payloads, audio processing configs, contractual terms, storage locations, correction/deletion mechanisms, logs, and backups.
- Making predicted scores public significantly changes recipient scope, consequences, accuracy impact, learner expectations, and processing conditions. Conduct a privacy assessment, design controls, and update notices appropriately—not just tweak one sentence.

</details>

## 17. Pre-Release Checklist for a Privacy Notice

- [ ] Does the notice describe the **relevant organization/unit and contact channels** within the applicable scope?
- [ ] Is data categorized into **provided, observed, inferred, and received from other parties**?
- [ ] Does each activity have a **sufficiently clear purpose**, not just a generic “improve services” line?
- [ ] Have processing bases/conditions and transparency duties been properly reviewed?
- [ ] Have forms, SDKs, logs, queues, caches, analytics, and backups been inventoried to avoid missing flows?
- [ ] Are recipients, providers, and relevant data transfers described accurately?
- [ ] Do retention periods/criteria and deletion workflows have appropriate **evidence or execution mechanisms**?
- [ ] Does the notice state rights and **paths to submit requests** per applicable regulations?
- [ ] Is information provided on inference, automated outputs, and impacts where relevant?
- [ ] Are **contextual notices** present at collection points or feature activation where appropriate?
- [ ] Is layered content easy to find, easy to understand, accessible, and consistent across devices and channels?
- [ ] Are notices and consent requests, if any, designed **separately according to their respective roles**?
- [ ] Have unproven absolute claims like “100%”, “never”, “always anonymous” been avoided?
- [ ] Are user choices enforced in **real data flows**, not merely UI state changes?
- [ ] Are version, approver, effective date, and review triggers recorded?
- [ ] When purposes or recipients change, is there a **review and re-notification process** per applicable requirements?

## 18. Key Terms to Remember

| Term | Brief Meaning |
| --- | --- |
| **Privacy notice** | Information provided to individuals about data processing concerning them along with related rights/choices |
| **Transparency** | Clarity, openness, and ability for readers to understand how data is processed |
| **Layered notice** | Multi-level information: contextual summary plus easily accessible detailed sections |
| **Just-in-time notice** | Notice appearing close to the time a relevant feature or data action occurs |
| **Privacy policy** | Document describing or governing privacy practices; may overlap with notice function depending on context |
| **Consent** | Agreement when used as a processing basis and meeting applicable legal conditions |
| **Purpose limitation** | Restricting processing to specific, permitted purposes |
| **Data minimization** | Processing only data that is necessary, relevant, and proportionate to the purpose |
| **Data inventory / flow map** | Catalog of data and flow diagram across sources, systems, recipients, and endpoints |
| **Data subject rights** | Rights relating to personal data under applicable regulations |
| **Retention** | Duration or criteria for keeping data based on purpose and related obligations |
| **PIA / DPIA** | Activity assessing privacy/data protection impacts and risks when appropriate |
| **Privacy by Design** | Integrating privacy requirements from requirements definition and architecture through operations and end-of-processing |

**Takeaway:** A privacy notice is valuable when people whose data is processed **understand what the system actually does**, rather than merely seeing a long piece of text. Start from purposes and a data map, state things accurately, place information where users need it, clarify rights/choices, and re-review whenever processing activities change.

### Guiding References

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — approach to privacy risk management and communicating about processing activities.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — principles on transparency, purpose, and accountability for personal information.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example legal framework governing information obligations and rights; applies only when relevant conditions are met.
- [European Data Protection Board](https://www.edpb.europa.eu/) — reference guidance within EU data protection scope; check version and effective scope.

> **Application Note:** This lesson teaches concepts and methods for designing notices, not a ready-to-use legal template or legal advice for any organization. Mandatory content, timing of disclosures, legal bases, rights, retention periods, and exceptions must be determined by applicable law, contracts, activity types, and scope. Do not copy sample promises into products without verifying actual data and operational behavior.
