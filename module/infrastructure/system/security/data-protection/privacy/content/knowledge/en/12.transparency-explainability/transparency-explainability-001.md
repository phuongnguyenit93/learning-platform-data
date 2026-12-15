# Transparency in Processing Activities

## 1. What is Transparency and Why Must It Be Designed from the Start?

**Transparency** in personal data processing is enabling individuals to understand **what data an organization processes about them, for what purposes, under what conditions, where the data comes from, who it may go to, how long it exists, and how they can exercise their rights**. Transparency is not just posting a long privacy policy at the bottom of a website; it is an attribute of **how processing activities are designed, operated, and accounted for**.

For example, an online learning platform collects emails to create accounts, saves progress so learners can resume lessons, writes logs to detect errors, and uses an SDK for behavioral analytics. If it merely states "we collect information to improve the experience," learners can hardly tell which data is used for operations, which for analytics, whether external providers are involved, and how to stop optional activities.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the topic **Transparency in Processing Activities** belongs to the **Transparency and Explainability** chapter. This lesson places transparency across the entire lifecycle: from defining purposes, minimizing collection, and selecting processing grounds, to Privacy by Design, sharing and data transfers, retention/deletion, handling data subject requests, and screening for privacy impact assessments.

### Learning Outcomes

After this lesson, learners can:

1. Explain the components of transparency and distinguish it from consent, right of access, algorithmic explainability, or incident reporting.
2. List the information that must be provided to individuals about processing activities, using GDPR Articles 12–14 as a structured example.
3. Design privacy notices that are **clear, contextual, layered, accessible, and aligned with the actual system**.
4. Map relationships among **purpose – data categories – processing basis – source – recipients – retention period – rights**.
5. Handle transparency when data is collected indirectly, used for a new purpose, shared with a processor, or transferred abroad.
6. Assess appropriate information levels for profiling, AI, automated decisions, sensitive data, and vulnerable individuals.
7. Build a process to update notices when products, SDKs, vendors, data, or retention periods change.
8. Test that users **actually find and understand the information**, rather than merely having a published document.

> **Scope of application:** Detailed rules differ across the GDPR, Vietnamese law, and other legal systems. Certain data categories and purposes also carry specific requirements. References to GDPR provisions in this lesson serve as technical and legal learning examples; before implementation, you must verify **applicable law, legal roles, and specific circumstances**, rather than assuming every provision, exception, or deadline applies in every jurisdiction.

## 2. What Questions Does Transparency Answer?

A user does not need to read a database diagram to know how their data is processed. However, the organization must maintain a sufficient internal map to answer practical questions:

| Individual's Question | What the Organization Needs to Explain | Operational Evidence |
| --- | --- | --- |
| **Who** processes my information? | Controller/responsible entity, contact details, and relevant parties where required | Controller list and vendor roles |
| **What data** is processed? | Data categories, sources, and inferred information where relevant | Data inventory, schema, SDK payload |
| **Why** is that data used? | Specific purposes and corresponding processing basis/conditions | Purpose catalog, basis assessment records |
| **How** is it processed? | Collection, storage, analytics, sharing, profiling, or automated decisions as applicable | Flow diagrams, architecture, and tests |
| **Who else receives** the data? | Recipients or categories of recipients, partners, and processing locations where required | Vendor register, contracts, and data flows |
| **How long** does the data exist? | Retention period or criteria used to determine it | Retention schedule, TTL, backup policy |
| **What can I do**? | Rights, choices, and how to submit requests | Privacy center, support channels, rights-handling process |
| **What has changed**? | Meaningful changes to purposes, scope, recipients, or uses | Version history and change management process |

**Good transparency is verifiable transparency.** If the notice page states "we do not share with third parties" while the application still sends IP addresses and learning events to an external SDK, the issue is not merely wording; the product and the notice contradict each other.

### 2.1. Transparency Occurs at Multiple Points in Time

- **Before or at collection:** helps individuals know what will happen.
- **When processing occurs:** accurate information at the moment a feature or choice is enabled.
- **Upon significant changes:** updated information provided before new processing where required by law.
- **When individuals exercise rights:** responses regarding relevant data and processing activities.
- **During incidents or mandatory notifications:** using a communication workflow tailored to incident-specific requirements.

An organization cannot rely on an email sent years ago to claim that every subsequent system change has already been made transparent.

## 3. Representative Legal Principle: Lawfulness, Fairness, and Transparency

### 3.1. GDPR Article 5(1)(a)

The GDPR requires personal data to be processed **lawfully, fairly, and in a transparent manner** in relation to the data subject. These three properties are related but do not substitute for one another:

- **Lawfulness:** having a legal basis and meeting processing conditions.
- **Fairness:** avoiding deception or using data in ways that create unreasonable surprises or unfair impacts.
- **Transparency:** providing individuals whose data is processed with appropriate information about processing activities, and ensuring they can understand and locate that information.

Having a written notice does not automatically make an activity lawful. Conversely, an activity with a lawful basis can still lack transparency if the organization fails to provide required information.

### 3.2. GDPR Article 12: How Information Must Be Communicated

Article 12 sets out requirements for providing information and communicating regarding rights: communication must be **concise, transparent, intelligible, and easily accessible**, using **clear and plain language**, especially for information addressed to a child. Information may be provided electronically where appropriate. Matters concerning rights, identity verification, deadlines, and exceptions also have specific rules.

This creates practical requirements:

- Do not hide critical information inside long, hard-to-read paragraphs.
- Do not use technical jargon that the actual audience does not understand, unless explained.
- Do not force users to hunt for answers across multiple broken links.
- Do not design only for users with good eyesight or advanced legal or technical literacy.
- Do not replace clear information with an "I have read" button without giving users an opportunity to view the content.

### 3.3. GDPR Articles 13 and 14

These two articles distinguish between:

- **Article 13:** information to be provided when personal data is **collected directly from the data subject**.
- **Article 14:** information to be provided when personal data has **not been obtained from the data subject**.

The information items largely overlap, but indirect collection adds details on **categories of data and the source of the data**, along with distinct rules on timing and exceptions.

### 3.4. Local Law Must Be Verified Independently

Vietnamese personal data protection law contains provisions on processing information/notifications and party responsibilities; exact content, delivery methods, exceptions, and conditions must be determined according to **legislation currently in force at the time of application**. Do not copy GDPR Articles 13–14 verbatim into a default checklist and assume all local obligations are satisfied.

## 4. How Does Transparency Differ from Consent, Explainability, Access, and Incident Notification?

| Concept | Objective | Example | Why It Does Not Replace Transparency |
| --- | --- | --- | --- |
| **Transparency** | Enable individuals to understand processing activities, responsible parties, and rights | Notice explaining purposes for using learning progress data | Forms the foundation for informed decisions |
| **Consent** | Obtain a valid choice when processing relies on consent | Learner enables optional analytics | A consent button alone does not provide sufficient information about data, recipients, or retention |
| **Right of access** | Enable individuals to know about and obtain specific personal data as provided by law | Requesting a copy of stored data | Proactive transparency must exist beforehand, without waiting for a request |
| **Explainability** | Explain mechanisms or decisions, depending on context | Why a learning recommendation appeared | Not just algorithms; transparency also covers data, legal basis, recipients, and rights |
| **Incident notification** | Notify of incidents under statutory conditions | Notifying of a data breach posing relevant risks | A distinct obligation, not a substitute for routine processing notices |
| **Contract/DPA** | Allocate obligations between processing parties | Contract with an email service | A contract may be an internal document that does not meet notice requirements for individuals |
| **Security disclosure** | Provide appropriate security information | Describing general safeguards | Does not necessarily require revealing technical secrets to achieve processing transparency |

**Transparency does not mean "asking consent for everything."** If an activity relies on contract performance or another basis, information obligations still need to be assessed under the law, while avoiding unnecessary consent checkboxes.

**Explaining a decision** can be a crucial component, particularly when a system performs profiling or automated decision-making. However, the question "how was I classified?" differs from "who has my data and why?" A good design addresses both when needed.

## 5. Before Writing a Notice: Know the Actual Processing Activities

Accurate transparency documentation cannot be written before data flows are identified. The process should begin with **data discovery and data mapping**:

~~~mermaid
flowchart TD
    A[Identify features and purposes] --> B[Catalog data and sources]
    B --> C[Map internal and vendor flows]
    C --> D[Assess basis, conditions, and necessity]
    D --> E[Define retention, rights, and choices]
    E --> F[Draft transparency information]
    F --> G[Test with users and real payloads]
    G --> H[Deploy and monitor changes]
    H --> C
~~~

A basic mapping table:

| Purpose | Data Categories | Source | Basis/Conditions | Recipients | Retention Period | Rights/Choices |
| --- | --- | --- | --- | --- | --- | --- |
| Create and protect accounts | Email, account ID, necessary authentication events | Learner, login system | Determined by law and function | Identity system / relevant processors | Per approved schedule | Access, rectification, applicable rights |
| Save progress | Lesson ID, completion milestones | Learning behavior and application | Assessed by service | Progress store | Aligned with account purpose | Check/edit/delete where conditions apply |
| Send optional newsletter | Email, subscription preference | Learner | E.g., consent where required and valid | Email delivery service | Per newsletter schedule | Withdraw/unsubscribe, other rights |
| Optional analytics | Events, scoped identifiers | Web/mobile SDK | Assess tracking basis and conditions | Analytics service | By event type | Enforce choice where applicable |
| Error detection | Error code, request ID, technical route | Application/collector | Appropriate processing basis | Monitoring store | Per operational schedule | Appropriate rights and exceptions |

This is an illustrative table. Organizations must fill in **assessed conclusions** rather than writing vague phrases like "in accordance with law" in real notices. If you do not know whether an SDK automatically sends IP addresses or which subprocessors a vendor uses, resolve those gaps before making affirmative statements.

## 6. Information Needed for Direct Collection: GDPR Article 13 Example

For data collected directly from individuals within the scope of the GDPR, key items typically include:

1. **Identity and contact details of the controller**, and of its representative where applicable.
2. **Contact details of the Data Protection Officer (DPO)**, where applicable.
3. **Purposes of processing and the corresponding legal basis**.
4. **Legitimate interests** pursued by the controller or a third party when relying on Article 6(1)(f).
5. **Recipients or categories of recipients** of the data, if any.
6. **Transfers to a third country/international organization** where applicable, along with information on adequacy decisions or appropriate safeguards and how to obtain a copy or where they have been made available.
7. **Retention period**, or the criteria used to determine it if a fixed period cannot be stated.
8. **Rights** such as access, rectification, erasure, restriction, objection, and data portability under applicable conditions.
9. **Right to withdraw consent at any time** when processing is based on consent, without affecting the lawfulness of prior processing.
10. **Right to lodge a complaint with a supervisory authority**.
11. **Whether providing data is a statutory/contractual requirement or necessary to enter into a contract**, the obligation to provide it, and consequences of not providing it.
12. **Existence of automated decision-making, including profiling**, in cases referred to in Article 13(2)(f), along with meaningful information about the logic involved, significance, and envisaged consequences.

Not every item applies identically in every scenario: for instance, if data is not transferred outside the relevant scope, do not generate boilerplate claiming transfers occur; if there is no automated decision-making within the provision's scope, do not invent a process just to fill a template.

### 6.1. Purposes and Bases Should Be Paired Together

Writing "we use data under the GDPR" does not indicate **which activity relies on which basis**.

Illustrative example:

| Purpose | Basis to Determine | Clarity Needed in Description |
| --- | --- | --- |
| Process registration and deliver courses | May relate to contract performance if conditions are met | Which data is necessary to deliver the service |
| Send promotional messages | Review applicable basis and marketing rules | What rights/choices the user has to stop them |
| Detect account abuse | Assess obligations/security or another suitable basis | Scope of events, purpose, and retention limit |
| Optional personalized recommendations | Assess purpose, profiling approach, and suitable basis | Data used, significance, and user controls |

Do not automatically choose **consent** as the basis for every activity or switch to "legitimate interests" merely to avoid the right of withdrawal.

## 7. When Data Is Collected Indirectly: GDPR Article 14 Example

Data may come from school partners, guardians in appropriate contexts, data providers, public information, other systems within the same corporate group, or inference results. When **not collected directly from the identified individual**, separate transparency obligations must be evaluated.

### 7.1. Items Requiring Special Attention

Alongside items mirroring Article 13, GDPR Article 14 specifically addresses the **categories of personal data concerned** and the **source of the data**, including whether it came from publicly accessible sources where relevant.

For example, an organization receiving learner emails from a partner to run a course must explain the receiving source and actual purpose appropriately, rather than writing a generic "you provided this to us" if that person never interacted directly with the system.

### 7.2. Timing of Information Under Article 14(3)

Under GDPR Article 14(3), information must be provided **within a reasonable period after obtaining the data**, considering the specific circumstances of processing and at the latest within **one month**; if the data is used for communication with the individual, at the latest at the **time of the first communication**; or if disclosure to another recipient is envisaged, at the latest when the data is **first disclosed**, as applicable.

These timelines are **GDPR rules within its scope of application**, not universal deadlines for every country or notification regime. Organizations must determine specific obligations and must not use excuses such as "we haven't sent a notice because they don't have an account yet" to bypass required disclosures.

### 7.3. Exceptions Must Not Be Used Arbitrarily

GDPR Article 14(5) provides exceptions, such as where the individual **already has the information**, or certain situations where provision proves impossible or involves disproportionate effort subject to safeguards, where obtaining/disclosure is laid down by law with appropriate measures, or specific professional secrecy obligations.

Do not treat "we have millions of users" as automatic proof qualifying for an exemption. You must assess **the conditions of each exception, its scope, alternative measures, and accountability documentation**.

### 7.4. Publicly Available Data Can Still Be Personal Data

An email appearing on a website does not automatically become free to harvest and use for any purpose. You must assess legal basis, necessity, transparency, rights, and obligations in indirect collection cases.

## 8. Timing of Notices and Contextual Transparency

Full details may belong in a privacy notice, but users also need information **at the right moment**.

| Timing | Appropriate Transparency Example | Avoid |
| --- | --- | --- |
| Account creation | Why email is needed; mandatory vs. optional data | Lumping all data into a single generic statement |
| Enabling a location feature | Clearly state why location is needed and when it stops | Collecting background GPS and mentioning it only deep in a policy |
| Enabling an optional analytics SDK | Explain data types, purpose, and choices | Logging events before enabling conditions are met |
| Uploading files or importing contacts | Explain how third-party data is involved | Implying only the uploader's data is affected |
| Starting personalized recommendations | State data sources, scope, and impact | Hiding profiling activity |
| Changing purpose or recipients | Communicate changes timely as required by law | Silently reusing old data for a new purpose |
| User viewing settings | Show processing status and controls | Toggles that do not actually control the backend |

### 8.1. Just-in-Time Notices

A short notice appearing **right before a notable processing activity**—such as before using precise location or before entering health details into a support feature—helps users understand the context better.

Example:

> "Only when you select 'Find nearby centers' does the app use your current location to sort locations. You can enter your area manually if you prefer not to share your location."

This statement must match reality. If an external map provider receives coordinates, or if location continues to be stored to build history, that must be explained appropriately and its separate purpose/basis assessed.

### 8.2. Transparency Does Not Mean Constant Interruption

Excessive notifications can also cause **user fatigue and inattention**. Choose the right timing, use concise language, allow expanding details, and avoid repeating unnecessary prompts when nothing has changed.

## 9. Layered Privacy Notices: From Summary to Detail

A **layered privacy notice** balances the need for quick reading with the requirement to provide complete information.

~~~mermaid
flowchart TD
    A[Layer 1: What users need to know immediately] --> B[Layer 2: Information by purpose/feature]
    B --> C[Layer 3: Full policy, rights, and contact details]
    C --> D[Supporting reference docs/tables where appropriate]
~~~

### 9.1. Layer 1: Key Information at the Point of Interaction

Example before enabling personalized recommendations:

> "When recommendations are on, we use your completed lessons and selected topics to suggest the next lesson. You can turn off recommendations in Privacy Settings. Learn more about how we process data and the parties involved."

The notice must not lead users to believe processing only happens when the feature is enabled if the system actually continues tracking elsewhere.

### 9.2. Layer 2: Information by Purpose

A "Learning Recommendations" section can set out **what data**, **what sources**, **what basis**, **specific purpose**, **recipients**, **retention**, **how to disable**, and practical consequences. Keep this distinct from academic notices or anti-fraud sections.

### 9.3. Layer 3: Full Privacy Notice

The full document must cover the information requirements of the applicable framework. Layering **does not permit omitting mandatory information**; users must be able to reach the full text without encountering broken links, unnecessary forced logins, or documents available only in an unintelligible language.

### 9.4. Do Not Use Summary Layers to Hide Unfavorable Information

For example, Layer 1 says "only helps improve courses," while Layer 3 discloses that the service automatically infers learner health labels and sends them to partners. This is an unfair approach to layering. Information that is **unexpected, high-impact, or choice-altering** must be surfaced clearly at the appropriate point.

## 10. Using Plain Language Without Sacrificing Accuracy

### 10.1. Comparing Writing Styles

| Vague or Overly Technical | Clearer and Closer to User Experience |
| --- | --- |
| "We collect telemetry to optimize KPIs." | "We record error codes and page load times to troubleshoot issues and improve speed." |
| "Information may be processed for legitimate purposes." | "We use your email to sign you in, recover your account, and send course-related notices." |
| "May be shared with strategic partners." | "Our contracted email delivery service receives the address needed to deliver notifications." |
| "Data is retained as necessary." | "We keep data by purpose; periods or determination criteria are described in the Retention section." |
| "AI delivers an optimal experience." | "The system uses completed lessons to suggest the next lesson; choices and limits are described under Learning Recommendations." |
| "You have full rights over your data." | "You may submit requests to access, correct, delete, or exercise other rights under applicable legal conditions." |

### 10.2. Avoid Absolute Claims That Are Hard to Prove

Statements that easily mislead:

- "Your data is **never** shared."
- "You can always delete **all information immediately**."
- "We **collect no personal data whatsoever**" while still logging IPs, identifiers, or logs.
- "AI **has no impact** on any decision" when the product performs scoring or ranking.

Replace these with descriptions of **actual scope, conditions, and exceptions**. Transparency does not require alarming language, but it does require honesty about the system.

### 10.3. Put the User at the Center

Verify whether readers can understand:

- Which action of theirs generates the data?
- If they do not provide it, which features will not work?
- Can they refuse or change their choice where permitted?
- Do other parties receive the data?
- Is how long the data persists defined clearly enough?

If answers only exist in internal documentation or require decoding jargon, the notice needs improvement.

## 11. Accessibility, Language, and Children

Transparency must fit the **actual audience**, not only legal specialists.

### 11.1. Accessibility

- Usable via keyboard and screen readers.
- Buttons and links have clear labels, sufficient contrast, and logical focus order.
- Do not hide information inside images without text alternatives.
- Do not force users to scroll through long unformatted walls of text without structure, a table of contents, or search when content is complex.
- Notices render properly on small screens and when zoomed.
- Ensure privacy forms display clear error and confirmation messages.

### 11.2. Language

Users must access information in a **language appropriate** to the market/audience and applicable legal conditions. Translate content faithfully for practical meaning; avoid machine translations that turn "may object" into "must object" or confuse withdrawing consent with deleting an account.

### 11.3. Content Addressed to Children

If a product targets children, provide age-appropriate, intelligible information and meet specific guardian/representative requirements where applicable. Short sentences, concrete examples, and visuals may help, but do not use graphics to replace essential disclosures.

Example:

> "The app remembers which lessons you finished so you can continue next time. If recommendations are turned on, it also looks at completed lessons to suggest new ones. You can ask a parent or adult to help review your privacy settings."

Actual design must match the age group, children's rights, and representative roles under relevant laws.

## 12. Transparency Regarding Purposes, New Uses, and Purpose Limitation

A major source of lost trust is **function creep**: data collected for purpose A is later used for purpose B without adequate explanation.

Examples:

- Login email → marketing.
- Course progress → career competency evaluation shared with recruiters.
- Anti-fraud logs → employee productivity monitoring.
- Support tickets → training AI for a vendor's own purposes.

Organizations must evaluate **legal basis, purpose compatibility where applicable under law, sensitive data conditions, sources, and new recipients**.

### 12.1. Change of Purpose Under the GDPR

GDPR Articles 13(3) and 14(4) set rules for providing information about **another purpose** prior to further processing for that purpose, together with relevant additional information under applicable conditions. This is not a license claiming that **merely sending a notice permits processing for a new purpose**.

Distinguish four questions:

1. **Is processing for the new purpose permitted?** Check basis and processing conditions.
2. **What new information must be provided and when?** Check transparency obligations.
3. **What systems and rights need updating?** Check consent/choice, SDKs, data flows, and retention.
4. **How does risk change?** Check PIA/DPIA needs and safeguards.

### 12.2. Change Notices Must State What Actually Changes

Instead of "Our policy has been updated," state:

> "The recommendation feature will soon also use topics you actively select. This use applies only when corresponding processing conditions are met. You can view the Learning Recommendations section for the fields, purposes, and choices."

If a change introduces new recipients, sensitive data, cross-border transfers, or significant impacts, provide more specific explanation and determine whether fresh consent or other legal steps are required.

## 13. Transparency About Data Sources and Inferred Data

### 13.1. User-Provided Data

The source is relatively obvious: account sign-up forms, course selections, support details, or messages sent by users.

However, entering data into one feature does not mean users know about every subsequent **copy or secondary use**. Significant recipients and purposes must be explained under applicable obligations.

### 13.2. Automatically Collected Data

IP addresses, device identifiers, browser details, event logs, cookies, or coordinates may be collected by the system. Transparency must reflect **what is actually collected**, not solely fields visible on forms.

### 13.3. Data from Third Parties

If learner profiles are supplied by an affiliate or training organization, notices should state the **appropriate source category** and party roles under the law. A vendor sending a file under contract does not automatically prove the individuals concerned have been informed.

### 13.4. Inferred Data

A "dropout risk" score or "mental health interest" label may be derived from behavioral data. Even if never entered directly by the user, such labels can still relate to an identifiable person, carry harm if inaccurate, and require assessment for transparency, rights, and impact.

**Note:** Never imply to users that an algorithm has "diagnosed" a health condition when only uncertain inference exists. Organizations must accurately describe the predictive nature, purpose, and consequences.

## 14. Transparency About Recipients: Processors, Independent Controllers, and Subprocessors

When data is shared, users need to understand **who receives it and why** at the level of detail required by applicable law.

### 14.1. Recipient Roles

- **Controller:** determines the purposes and essential means of processing.
- **Processor:** processes data on behalf of the controller under instructions and corresponding obligations.
- **Subprocessor:** engaged further by a processor within permitted scope.
- **Independent controller:** has its own purposes and obligations.
- **Joint controllers:** jointly determine purposes and means in legally defined situations.

Roles must be determined **based on actual operations**, not solely on labels written in a contract.

### 14.2. Describing Recipient Categories More Clearly

| Overly Broad Wording | More Helpful Description |
| --- | --- |
| "We share with providers." | "Our email delivery service receives contact addresses and message content needed to send emails on our behalf." |
| "Partners may access data." | "Course-hosting partners may receive enrollment details needed to manage classes; roles and purposes are described separately." |
| "Data is stored in the cloud." | "Infrastructure providers process and store operational data under contractual terms and defined configurations." |
| "SDKs help optimize." | "Analytics tools may receive usage events and described device information when applicable conditions are met." |

The GDPR in multiple provisions requires information on **recipients or categories of recipients**, where applicable. This does not mean every system must always publish a granular list of every subprocessor in a single static place; specific obligations and required transparency levels must be assessed. However, internal vendor inventories must remain accurate enough for accountability.

### 14.3. Do Not Promise Control Beyond Reality

If a partner acts as an independent controller, do not describe them as if your organization unilaterally controls all their systems and data uses. Provide appropriate information on roles, sharing grounds, rights, and channels to handle requests.

## 15. Transparency About Cross-Border Data Transfers

Users may mistakenly assume data stays solely in the country where they log in. In reality, flows may include:

- Cloud backends in one region.
- Backup storage in another region.
- Analytics tools located abroad.
- Remote vendor support staff.
- Subprocessors located in other countries.
- Emails, alerts, or support tickets routed to systems outside the region.

The GDPR specifies dedicated disclosure items when intending to transfer data outside its relevant scope, including safeguards and how to access information where applicable. Other national laws have distinct conditions and assessments.

**Do not write:** "Data is protected under international standards" and treat that as a complete description of processing locations and transfer conditions.

A useful practice is maintaining a map:

~~~mermaid
flowchart LR
    A[Learner] --> B[Application]
    B --> C[(Primary data store)]
    B --> D[Email service]
    B --> E[Analytics when permitted]
    C --> F[(Backup)]
    C -.-> G[Authorized support team]
~~~

Each edge should record **data types, purpose, roles, storage/access locations, and assessed legal conditions**. Do not infer location solely from the primary server region label.

## 16. Transparency About Retention and Deletion

Users frequently want to know "how long is data kept?" Saying "we keep data as long as necessary" can be overly vague if the organization already applies specific periods or criteria without explaining them.

### 16.1. Describing Retention by Purpose

| Data | Example Explanation | Corresponding Controls Required |
| --- | --- | --- |
| Account information | Retained while serving the account and per applicable retention obligations | Account closure workflow, valid exceptions |
| Learning progress | Managed so learners can continue courses and per approved retention schedule | TTL/lifecycle, deletion on request where appropriate |
| Debugging logs | Retained for a defined period supporting diagnostics and security | Log/trace schedule, permissions, backups |
| Optional marketing data | Used within scope while purpose remains permitted | Withdrawal/objection, suppression records, stale data |
| Vendor copies | Retention period and return/deletion mechanism must be defined in process | Contracts, APIs, and deletion evidence |

In real notices, organizations must state **specific durations or sufficiently clear criteria** under applicable rules, rather than merely repeating "per our policy."

### 16.2. Distinguishing Stopping Processing, Hiding, Restricting, and Deleting

- **Stop collecting:** generate no new data for an ended purpose.
- **Stop using/sharing:** cease processing for a purpose no longer permitted.
- **Hide from UI:** records may still exist.
- **Restrict processing:** data may be retained but constrained under specific conditions.
- **Delete or anonymize:** handle data within an appropriate legal/technical scope, checking replicas and re-identification risk.

An honest notice must not promise "immediate deletion of every copy" if other lawful retention applies or backups must expire on an assessed schedule.

### 16.3. Right to Erasure and Exceptions

Rights carry legal conditions and exceptions. Organizations should explain how to submit requests, expected scope, applicable exception grounds, and response mechanisms, avoiding phrasing that makes users think they have no rights simply because data resides in logs.

## 17. Transparency About Rights and How to Exercise Them

Notices must let individuals know **what they can do right now**:

- View or request access to data under legal conditions.
- Correct inaccurate data.
- Request deletion or restriction of processing where applicable.
- Object to processing activities in accordance with regulations.
- Withdraw consent when processing relies on consent.
- Request data portability where that right applies.
- Contact the responsible point of contact or lodge a complaint through appropriate mechanisms.

Do not say "you may contact us" without an **active contact channel** or instructions on what details are needed to locate the right records.

### 17.1. Providing a Clear Path

~~~text
Account Settings
  └── Privacy
       ├── View processing purposes
       ├── Change optional preferences
       ├── Request access or correction
       ├── Request deletion/restriction under applicable conditions
       └── Contact Privacy Team
~~~

This is only one UI example. For non-logged-in users, provide an appropriate channel that does not force creating a new account unnecessarily.

### 17.2. Do Not Turn Notices into Obstacles

A complete document that users must hunt through multiple unlinked pages to find, or a rights request form restricted to business hours with unnecessary paperwork, can render transparency ineffective. Account for **accessibility, proportionate identity verification, language, and support channels**.

## 18. Transparency for Profiling and Automated Decisions

Using personal data to build profiles, segment users, make predictions, or support decisions can have major impacts. Examples:

- Computing a "dropout risk" score.
- Recommending courses based on learning history.
- Flagging anomalous transactions.
- Automated decisions significantly affecting an individual's opportunities.

### 18.1. Explaining Purpose and Consequences

Do not stop at "we use advanced algorithms." Assess obligations to provide relevant information:

1. Which categories of input data are used?
2. What does the system infer or predict?
3. Who **uses the output and to decide what**?
4. Are there significant impacts or risks of mislabeling, bias, or discrimination?
5. What rights/means of intervention, review, or objection do users have by law?
6. Are results or labels shared with partners?

### 18.2. Specific GDPR Rules

GDPR Articles 13(2)(f) and 14(2)(g) address information on the existence of automated decision-making, including profiling, within the scope referenced in Articles 22(1) and 22(4), along with **meaningful information about the logic involved, significance, and envisaged consequences**. Article 22 and related articles carry specific conditions, scope, and rights; do not assume **every automated recommendation** automatically falls under Article 22.

Even if a feature does not meet that threshold, general transparency regarding purposes and processing may still apply.

### 18.3. Balancing Transparency with Security and Legitimate Secrets

Providing meaningful information does not necessarily force publishing source code, secret parameters, or detailed anti-fraud rules that would compromise security. Organizations must explain **the nature of processing, data categories, role of outputs, and actual impacts** as required, while protecting information that cannot be disclosed. Never use "algorithmic trade secret" as an excuse to withhold all required disclosures.

## 19. Generative AI and Processing Transparency

A learner-support chatbot may process prompt text, attachments, interaction history, model outputs, and vendor logs. Users need to understand the distinction between:

- **AI processing the current prompt** to generate an answer.
- **Saving conversations** to support chat history.
- **Quality analysis** of the service.
- **Training or improving models** using the data.
- **Sharing information with AI providers**, subprocessors, or parties determining independent purposes.

### 19.1. A Contextual Notice

> "When you use the learning assistant, the text you enter is processed to generate an answer. Avoid entering passwords or unnecessary health information. See the Privacy Notice for processing locations, conversation retention, and applicable choices."

This notice must **be backed by factual details**: if conversations are used for training or the provider has its own purposes, do not omit that. If the product states "not used for training," systems, contracts, and provider settings must substantiate it.

### 19.2. Necessity and Accuracy

Do not dump the entire learner profile into prompts merely for implementation convenience. Transparency does not make excessive sharing valid. Apply **minimization, purpose limitation, contracts, security, retention, and rights**.

### 19.3. Avoid Confusing "Output Explanation" with "Processing Notice"

A chatbot might explain why it suggested a lesson yet still lack transparency if users do not know **which fields the provider receives, whether data is retained, or whether conversations are reused**. Both information layers must be designed separately and linked where appropriate.

## 20. Cookies, SDKs, Tracking, and Operational Transparency

Many collection activities occur outside forms visible to users: analytics SDKs, advertising, crash reporting, pixels, cookies, device signals, and observability systems.

### 20.1. Direct Transmission from the Browser

An SDK may send IP addresses, user agents, page URLs, event names, and identifiers directly from the browser/mobile app to a vendor without passing through the backend collector. Therefore, a processing diagram listing only the organization's databases omits a critical flow.

### 20.2. Transparency Must Pair with Genuine Choice

If a type of tracking requires consent or another choice under applicable law, provide appropriate information and ensure the choice truly controls **scripts, SDKs, event queues, and recipients**. A "Disable analytics" toggle cannot merely alter a UI flag.

### 20.3. Do Not Equate Notice with Legal Basis

A banner stating "this site uses cookies" is not automatically valid consent, nor does it establish a complete legal basis for personal data processing activities. Separately review device/cookie rules, privacy obligations, and data-use conditions under applicable laws.

### 20.4. Do Not Guess Data Categories from an SDK's Name

An SDK can begin automatically collecting new fields upon a version upgrade. Test **actual network traffic, live payloads, configurations, vendor purposes, and subprocessors**, then update notices if needed. Never claim "we do not collect IPs" solely because application code does not explicitly send an IP field.

## 21. Transparency for Sensitive Data or Vulnerable Individuals

Health fields, biometrics, precise location in sensitive contexts, inferred traits, children, or vulnerable groups can amplify harm if processing diverges from expectations.

For example, a learner enters health information to request course accessibility accommodations. The notice should state **why it is needed, who inside the organization sees it, whether it goes to vendors, usage limits, retention, and relevant rights**. Class coordinators may only need to know to enable captions or prepare support, rather than seeing full medical records.

### 21.1. Do Not Stop at Labeling Data "Sensitive"

Classify properly under applicable law, identify special conditions where applicable, protect the information, and design **contextual transparency**. Do not require all learners to supply health information on general sign-up forms just because an individual accommodation feature exists.

### 21.2. Children

Information must be clear, age-appropriate, include guardian/representative mechanisms where required by law, and avoid coercive choices. Whether parents may view or decide on a child's behalf depends on **specific laws and context**, rather than automatically permitting disclosure of all of a child's private content.

## 22. Building a Maintainable Notice System

A document written once and forgotten quickly goes stale. Transparency must become **a workflow tied to product changes**.

### 22.1. Transparency Registry

An internal table or management system can store:

| Component | Meaning |
| --- | --- |
| Purpose ID | Stably named purpose with a concrete description |
| Data categories | Categories of data and sources |
| Processing activity | Collect, store, analyze, share, delete |
| Legal basis and conditions | Assessed basis/conditions under applicable law |
| Controllers/processors | Responsible entities and recipient roles |
| Recipient groups | Current list of recipients and subprocessors |
| Locations/transfers | Storage, access locations, and transfer conditions |
| Retention criteria | Duration or determination criteria |
| Rights/choices | How to exercise and point of contact |
| Notice section | Corresponding notice section/version |
| Owner/approval | System owner, legal/privacy, approval timestamp |
| Review triggers | Events requiring reassessment |
| Evidence | Configs, flow diagrams, contracts, test results |

### 22.2. Governance Data Template

~~~yaml
# Learning template, not a mandatory legal schema.
activity_id: optional_learning_recommendations
owner: learning_product
purpose: recommend_relevant_lessons
data_subjects:
  - learners_who_use_feature
data_categories:
  - completed_lesson_ids
  - explicitly_selected_topics
data_sources:
  - learning_progress_store
  - user_preferences
legal_basis_and_conditions: requires_documented_assessment
recipients:
  - name: approved_recommendation_processor_if_used
    role: verify_actual_contract_and_processing
retention: approved_purpose_specific_schedule
choices_and_rights: documented_in_privacy_center
notice:
  section_id: learning_recommendations
  version: notice_v3
  published_channels:
    - feature_context
    - privacy_center
review_triggers:
  - new_personal_data_field
  - new_processing_purpose
  - new_ai_service_or_vendor
  - changed_retention_or_country
  - changes_to_user_rights_flow
evidence:
  - data_flow_review
  - sdk_payload_validation
  - change_approval
~~~

Values like `requires_documented_assessment` or `verify_actual_contract_and_processing` represent **unfinished placeholders in the template**, not text allowed to remain at feature launch. Real records must point to approved conclusions and evidence.

### 22.3. Do Not Replace User-Facing Text with a Registry

A registry is an internal tool to **keep notices accurate**. It may detail fields, clusters, legal bases, and technical flows; users need clear, contextual explanations, not raw YAML files.

## 23. Change Process and Sustaining Transparency

A new feature or vendor change can invalidate an old notice. Build **gates** into the release pipeline:

~~~mermaid
flowchart TD
    A[Propose feature/SDK/recipient change] --> B[Assess changes to data, purposes, and sources]
    B --> C[Assess basis, conditions, and rights]
    C --> D[Compare against current notice]
    D --> E{Information still complete and accurate?}
    E -->|No| F[Update content, channels, and notice timing]
    F --> G[Test UX, rights, and data flows]
    E -->|Yes| G
    G --> H{Controls and release conditions met?}
    H -->|Not yet| I[Adjust or pause]
    I --> B
    H -->|Yes| J[Release and retain evidence]
    J --> K[Monitor actual changes]
~~~

### 23.1. Events Triggering Reassessment

- Adding a processing purpose or using data for a secondary purpose.
- Adding data categories or inferred data.
- Enabling AI, profiling, or automated decision features.
- Enabling a new SDK or changing automatic capture settings.
- Adding or changing a vendor, subprocessor, or independent recipient.
- Changing storage/access locations or international transfer conditions.
- Changing retention schedules, deletion methods, or backup policies.
- Changing legal basis or consent collection/withdrawal mechanisms.
- Discovering actual payloads differ from the notice.
- Modifying rights-request workflows or contact details.
- Legal updates changing notice obligations.

### 23.2. Versioning and History

A notice should maintain **versions, effective dates, and meaningful change histories**. This supports tracing what information was shown at a given point in time, especially for consent-based activities. Never assume publishing a new version proves users consented to a new purpose.

### 23.3. Change Notices Do Not Replace Processing Approval

If a new purpose or condition requires fresh consent, emailing "we updated our policy" does not create that consent. Conversely, if another basis applies, the organization must still fulfill appropriate transparency without adding a consent checkbox merely to legitimize it.

## 24. Cross-Team Responsibility Coordination

Transparency is a cross-functional responsibility. Legal text may look right on paper while contradicting SDKs and systems, whereas engineering knows data flows but has not described them suitably for users.

| Activity | Product | Engineering/Data | Privacy/Legal | Vendors | Support |
| --- | --- | --- | --- | --- | --- |
| Define purposes | Lead business need description | Assess data required | Review basis and conditions | Provide functional descriptions where relevant | Share input from real user questions |
| Map data flows | Coordinate | Lead technical mapping | Check scope and roles | Confirm fields/destinations | Point out auxiliary tools |
| Draft notices | Write user-facing language | Verify accuracy | Lead obligations/legal approval | Verify processing descriptions | Check readability |
| Design UI | Lead | Implement | Check rights/choices | Support APIs | Provide support channels |
| Behavior testing | Define UX criteria | Test payloads, APIs, SDKs, retention | Assess gaps | Evidence/terms | Check questions and complaints |
| Maintain updates | Feature owner | Track changes | Review as needed | Notify of service changes | Flag confusing points |

This table is a coordination example, not a mandatory organizational chart. **One clear owner** must be accountable for deciding which notice version is accurate for each activity.

### 24.1. Controller Accountability

In a typical GDPR structure, the controller bears primary responsibility for information required under Articles 13/14; processors assist with appropriate information and obligations. Where independent controllers or joint controllers exist, roles and how obligations are fulfilled must be determined under law. Do not assume a processor contract resolves all transparency obligations toward individuals.

## 25. Measuring Transparency: Beyond Checking Whether a Policy Is Posted

A lengthy privacy notice may be formally present while no one can find or understand it. Measure **accuracy, findability, comprehension, and effectiveness of choices/rights**.

| Metric | Evaluation Method | Risk to Avoid |
| --- | --- | --- |
| Activity coverage | Share of purposes in data inventory covered by notice sections | Counting sections while missing live SDK flows |
| Accuracy | Compare actual collected fields/destinations against notice | Relying solely on vendor marketing docs |
| Findability | Can test participants locate where to view the information? | Measuring clicks alone without checking outcomes |
| Comprehension | Ask users what data is used for, who receives it, and how long it is kept | Leading questions that produce false "correct" answers |
| Accessibility | Test keyboard, screen readers, mobile, and multilingual support | Inspecting only desktop screenshots |
| Rights fulfillment rate | Measure end-to-end completion of rights requests | Using metrics to restrict rights |
| Update lag | Delay between system change and notice update | Optimizing speed at the expense of accuracy |
| Discrepancies found | Payloads/SDKs/vendors differing from notice text | Hiding discrepancies to keep metrics looking good |
| Support feedback | Frequently repeated user questions | Dismissing questions as user error |

**Note:** Tools measuring how users read notices can also process personal data. Do not deploy intrusive tracking just to prove transparency. Where possible, use **controlled testing, voluntary surveys, usability testing, and aggregated metrics**.

## 26. Difficult Cases and Avoiding Mechanical Reasoning

### 26.1. Transparency and Investigative Confidentiality

Certain security, anti-fraud, or investigative activities may have statutory conditions, limits, or disclosure exceptions. Organizations still must establish basis and scope rather than declaring "we do security so we never have to disclose anything."

### 26.2. Indirect Collection Without Contact Channels

Statutory exceptions and suitable alternative measures may need assessment. Lacking an email address does not automatically excuse information duties; nor should you unnecessarily harvest new emails just to send notices if that introduces unneeded processing. Seek solutions aligned with law and circumstances.

### 26.3. Data in Backups and Logs

Do not claim an individual has zero data in the system merely because a record was deleted from primary tables. Notices and rights workflows must reflect potential persistence in logs, backup archives, and replicas within assessed legal/technical boundaries.

### 26.4. Transparency vs. Information Overload

Listing hundreds of technical fields or subprocessors can overwhelm users on small screens. Use meaningful layering and grouping, **without omitting essential information** or creating misleading phrasing.

### 26.5. Non-Consent Does Not Eliminate Transparency

For processing based on contract, legal obligation, or other grounds, organizations may still need to provide information. Do not turn an "I have read" checkbox into a gate substituting for substantive obligations.

### 26.6. "All Data Is Anonymized" Requires Evidence

Pseudonymized data, hashed emails, or device IDs can still link back to individuals. Do not use the label "anonymous" in notices without evaluating re-identification risk given context and technology.

## 27. End-to-End Scenario: Learning Platform Adding Analytics and AI Tools

### 27.1. Context

A hypothetical platform **Hoc Sang** collects email for login, course IDs and progress to resume lessons, and technical logs for troubleshooting. The product team proposes:

1. Enabling a web/mobile analytics SDK.
2. Using completion history for personalized recommendations.
3. Allowing learners to submit prompts to an AI assistant.
4. Transferring required data to a new email delivery provider.
5. Extending the retention period for certain analytics events.

The current notice merely states: "We use data to provide and improve the service."

### 27.2. Gaps to Identify

| Proposal | What Learners Need to Understand | Internal Verification Needed |
| --- | --- | --- |
| Analytics SDK | Which events, what purpose, which recipients, what choices | Browser/mobile payloads, permissions, vendor, secondary purposes |
| Personalized recommendations | Input data, purpose, related consequences/choices | Inference profile, processing basis, retention |
| AI assistant | Chat content, conversation storage, provider, data reuse | Contracts, training settings, logs, and subprocessors |
| Switch email provider | Data types and recipients, role and scope | Data flow, DPA, processing locations, and rights requests |
| Extend retention | New period/criteria and impact on rights | Necessity, retention schedule, backups, PIA if needed |

### 27.3. Writing Information by Purpose

**Notice on the recommendations page:**

> "When you turn on learning recommendations, the system uses your completed lessons and chosen topics to suggest the next lesson. You can view or change your selection in Privacy Settings. Details on processing basis, retention, and recipients are provided in the Privacy Notice."

**Notice at the AI assistant:**

> "The text you enter is processed to generate a response to your current request. Do not enter passwords or unnecessary sensitive information. See the AI Assistant section for data storage, recipients, and applicable choices."

These are **conditional examples**; they must not be published as factual claims if the SDK keeps firing when turned off, if the AI provider still uses data for out-of-scope training, or if retention/recipients remain undetermined.

### 27.4. Data Mapping

~~~mermaid
flowchart TD
    A[Learner] --> B[Web/mobile]
    B --> C[(Account profile)]
    B --> D[(Progress store)]
    B --> E[Analytics SDK if eligible]
    B --> F[AI assistant when used by learner]
    C --> G[Email service]
    D --> H[Recommendation pipeline if eligible]
    B --> I[Field-scoped technical logs]
    E --> J[Analytics provider]
    F --> K[AI provider if any]
~~~

For each edge, engineering must document **data categories, locations, recipient roles, purposes, retention periods, conditions, and rights channels**. This forms the basis for confirming the notice misses no service.

### 27.5. Deployment Decisions

- Do not enable a new SDK before checking actual received data, purpose, recipients, and conditions.
- Do not use learning history for profiling merely because the data already exists.
- Do not claim AI does not use data for training before verifying contracts and settings.
- Do not promise instant deletion of all copies while backends/backups maintain separate cycles.
- Update notices at the right time and per obligations, while completing separate approval conditions.
- Test that users can locate, understand, and exercise choices/rights as described.

### 27.6. Test Scenarios

**Test A – Comprehension:** A non-technical learner must identify which activities use learning history, which recipients exist, and how to disable optional features.

**Test B – Live flow:** Using mock data, inspect browser, SDK, backend, and AI provider requests; compare against the notice.

**Test C – Choice withdrawal:** The learner turns off optional analytics; verify scripts, queues, event dispatch, and recipients are governed as required.

**Test D – Access request:** The system surfaces relevant datasets, including inferred data and recipients, within valid limits.

**Test E – Vendor update:** A vendor adds a storage region or changes a subprocessor. The system detects the change and assesses update obligations.

**Test F – Retention change:** When the retention schedule changes, notices, data inventory, TTLs, and backup policies must be reviewed together.

## 28. Privacy Notice Structure Template for an Online Learning Product

Below is an **implementation outline**, not a complete legal text:

### 28.1. Who Is Responsible?

- Name of organization/controller or relevant parties.
- Contact information, DPO/representative where applicable.
- How to contact for questions or to exercise rights.

### 28.2. Data, Sources, and Purposes

For each purpose, include a table:

| Purpose | Data Categories and Sources | Basis/Conditions | Recipients | Retention/Criteria | Rights/Choices |
| --- | --- | --- | --- | --- | --- |
| Account provision | Fill actual data | Fill actual conclusion | Fill actual recipients | Fill actual schedule | Fill actual handling path |
| Progress saving | Fill actual data | Fill actual conclusion | Fill actual recipients | Fill actual schedule | Fill actual handling path |
| Security and debugging | Fill actual data | Fill actual conclusion | Fill actual recipients | Fill actual schedule | Fill actual handling path |
| Optional features | Fill actual data | Fill actual conclusion | Fill actual recipients | Fill actual schedule | Fill actual handling path |

### 28.3. Sharing and Processing Locations

- Recipients/processors/independent controllers, per obligations.
- Cross-border transfers and safeguards where required.
- Activities differing from the original purpose, if any.

### 28.4. Rights, Retention, and Changes

- Retention periods or criteria by purpose group.
- Rights, how to request, how to withdraw consent/object where applicable.
- Consequences of not providing mandatory data, if any.
- Automated decision-making/profiling within disclosure scope, if any.
- How changes are notified and current effective date/version.

**Do not publish** documents still containing placeholders like "Fill actual conclusion." Replace them with verified, approved facts before release.

## 29. Pre-Release Transparency Review Checklist

### A. Accuracy and Completeness

- [ ] Data inventory and flow maps cover web/mobile, APIs, SDKs, logs, AI, vendors, and backups.
- [ ] Every purpose has a concrete description, not merely "improve the service."
- [ ] Data categories, sources, secondary processing, and relevant inferred data have been reviewed.
- [ ] Processing basis/conditions match reality, not just form options.
- [ ] Controller/contact/DPO details are included where applicable.
- [ ] Recipients/recipient categories, roles, and cross-border transfers are described appropriately.
- [ ] Retention periods or criteria are specific and match live configurations.
- [ ] Rights and how to exercise them have functioning channels.
- [ ] Specific obligations for indirect collection and automated decisions have been checked where relevant.

### B. User Design

- [ ] Summary layers exist at required interaction points.
- [ ] Full documentation is accessible and linked from relevant UI screens.
- [ ] Language is plain, without obscuring critical information.
- [ ] Absolute statements or promises the system cannot fulfill are avoided.
- [ ] Accessible for users with disabilities and small-screen devices.
- [ ] Language/age-appropriate, especially when children are involved.
- [ ] Choices and rights align with actual processing behavior.
- [ ] Notices are not used as a substitute for a processing basis or required valid consent.

### C. Operations and Verification

- [ ] Each notice and each purpose has an assigned owner.
- [ ] Actual data payloads and recipients have been tested.
- [ ] Privacy settings, consent withdrawal, rights requests, and scoped deletion have been tested.
- [ ] Versioning and change records are maintained.
- [ ] Processes exist to trigger review when adding SDKs/AI/vendors or changing retention.
- [ ] PIA/DPIA screening has been performed for risky activities.
- [ ] A channel exists to collect user feedback on notices.
- [ ] A remediation plan exists if text is found to mismatch the product.

## 30. Common Misconceptions

| Statement | Accurate Understanding |
| --- | --- |
| "Having a long privacy policy means we are transparent." | It must be intelligible, findable, accurate to operations, and kept up to date. |
| "Transparency means asking consent for everything." | Transparency and legal basis are related but distinct requirements. |
| "Writing generically that data improves the service is enough." | Purposes must be specific enough for users to understand uses and rights. |
| "Only user-entered data needs disclosure." | Automated, indirect, and inferred data may also apply. |
| "If a partner sends the data, the partner handles everything." | Obligations of each party must be determined by activity and applicable law. |
| "Having a DPA with a vendor is enough." | A DPA does not replace information duties toward individuals. |
| "Data stays on domestic servers, so there is no foreign access." | Support, backups, subprocessors, and SDKs can create cross-border flows. |
| "Removing names makes data anonymous." | IDs, IPs, hashes, and combined data may still link to individuals. |
| "Announcing a change grants permission for a new purpose." | Legal basis, conditions, and other required steps must still be met. |
| "Plain language means leaving out details." | Use layering to provide both summaries and full required disclosures. |
| "Explaining AI just means naming the model." | Address purpose, data, consequences, rights, and logic information where applicable. |
| "No significant automated decisions means no AI disclosure is needed." | General transparency may still apply to related data processing. |
| "Withdrawing consent deletes all data immediately." | Distinguish stopping processing, deletion, retention, and exceptions. |
| "Publish a notice once and no maintenance is needed." | Purposes, vendors, SDKs, and laws can change. |
| "Stuffing all legal terms into the notice is enough." | Users must be able to find and understand important content. |
| "Disclosing full security details is mandatory for transparency." | Provide meaningful required information without exposing unnecessary secrets. |

## 31. Self-Check Questions

**Q1.** A privacy notice says "we collect data to improve the service," while an SDK sends IP addresses and lesson history externally. Why is this a problem?

**Hint:** Purposes and recipients are not clearly described; the notice mismatches actual flows. Data mapping, basis/condition assessment, and appropriate notice updates are required.

**Q2.** An organization receives learner emails through a partner rather than directly from learners. Under the GDPR, which article governs disclosures and source details?

**Hint:** Article 14; check categories of data, source, timing of disclosure, and conditional exceptions.

**Q3.** Under GDPR Article 14(3), can an organization always wait one month before providing a notice even if it already contacted the individual or disclosed the data to another party earlier?

**Hint:** No. Specific triggers tie to the first communication or first disclosure under that paragraph's conditions.

**Q4.** An activity relies on a contract rather than consent. Can the organization skip notifying individuals?

**Hint:** Not by default. Transparency and legal basis are separate requirements.

**Q5.** Why might a short first-layer notice be helpful yet insufficient?

**Hint:** It aids contextual understanding but must link to complete content and must not hide material purposes or risks.

**Q6.** A platform uses AI to recommend lessons. Is every recommendation an Article 22 GDPR decision?

**Hint:** No. Evaluate the scope and conditions of Article 22; general transparency remains relevant.

**Q7.** A "disable analytics" button changes UI state, but the SDK still sends events. Is this merely a UI bug or also a transparency issue?

**Hint:** Both the execution of rights/choices and the truthfulness of provided disclosures are compromised.

**Q8.** After switching email providers, the organization only updates the vendor name internally. What should be reassessed?

**Hint:** Recipient role, data fields, processing locations, contracts, retention, rights, and notice update obligations under applicable law.

**Q9.** Is "data is kept for as long as necessary" always sufficient?

**Hint:** No. Depending on context, provide clear periods or criteria, cross-checked against actual policies and systems.

**Q10.** Someone requests deletion, but copies remain in backups. Should you reply "everything was deleted immediately"?

**Hint:** Not without proof. Distinguish primary stores, backups, valid exceptions, retention timelines, and accurate responses.

## 32. Case Exercise: Pre-Launch Transparency Audit

**Context:** A hypothetical training platform **LearnBridge** provides accounts, progress saving, behavioral analytics, AI recommendations, and learner support. Its current notice only contains one paragraph saying "we use information to personalize and optimize the service." Engineering is preparing a new release containing:

- A web SDK tracking lesson views, IPs, devices, and URLs.
- An email provider located in another country.
- An AI model predicting dropout likelihood from interaction history.
- An optional health-support field entered by learners when needed.
- Log stores and backups with differing retention periods.
- A control panel for learners to opt out of optional analytics and request deletion.

**Tasks:**

1. **Inventory:** list all data categories, including inferred data, IPs, and automatic metadata.
2. **Purposes:** separate account provision, progress saving, security, analytics, AI, health accommodations, and marketing if any.
3. **Bases/conditions:** identify what must be assessed for each purpose under applicable law without assigning consent to everything.
4. **Sources:** distinguish direct, automatic, and indirect data; how might GDPR Articles 13/14 relate?
5. **Data flow:** diagram application, SDK, backend, warehouse, AI, ESP, logs, backups, and subprocessors.
6. **Recipients and transfers:** indicate who decides purposes, who processes on behalf, and relevant storage/access regions.
7. **Retention:** establish periods or criteria per group; identify exceptions and replicas.
8. **Layered notices:** draft Layer 1 for the AI feature, Layer 2 for analytics, and a full notice structure.
9. **UX and rights:** design where choices are changed, rights requested, policies viewed, and live status verified.
10. **AI explainability:** describe the predictive nature, output use, impact, and specific information duties that may apply.
11. **Testing:** propose methods to detect mismatches between notices and SDKs/payloads/downstream systems.
12. **Governance:** specify who approves content, update triggers, versioning, and evidence.
13. **PIA/DPIA:** identify high risks to learners and mitigations; evaluate formal assessment needs.

**Passing criteria:** Submissions must prove notices **match actual data and flows**, present information clearly to learners, distinguish transparency from consent, account for secondary uses and inferred data, and establish rights workflows and change-driven updates—not merely submit a lengthy privacy policy detached from technical and legal verification.

## 33. Key Takeaways

**Transparency in processing activities** is enabling individuals to understand **who processes their data, which data, from where, for what purposes and grounds, to whom it is transferred, how long it remains, and how they can exercise their rights**. Transparency must be built on **real data maps**, not boilerplate written apart from system architecture.

Core tools include **plain and layered notices, contextual explanations, data inventories, change-review workflows, SDK/vendor flow testing, rights UX, and accountability evidence**. Privacy protection requires clear disclosures alongside **minimizing collection, limiting purposes, controlling sharing, managing retention/deletion, and assessing impacts**. Well-written words never substitute for properly designed and operated processing activities.
