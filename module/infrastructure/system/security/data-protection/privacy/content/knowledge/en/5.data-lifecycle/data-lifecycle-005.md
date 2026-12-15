# Use and Sharing

## 1. Role of Use and Sharing in the Data Lifecycle

Once personal data is collected, an organization must decide **what the data will be used for, who may use it, for how long, and whether it may be transferred to other parties**. This is the stage where purpose expansion easily arises: an email address originally provided for login can be added to a promotional mailing list; learning history saved to resume progress can be used to score capability; an analytics library can send device data to an unexpected provider.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, **Use and Sharing** belongs to the **Data Lifecycle** chapter. It follows purpose definition and collection minimization, precedes retention and deletion decisions, and directly connects to transparency, data subject rights, **Privacy by Design**, and privacy impact assessments.

Learning objectives:

- Distinguish **internal use**, **disclosure/sharing**, **entrusted processing**, **public disclosure**, and **cross-border data transfer**.
- Verify whether a data use aligns with the **defined purpose and valid processing basis**.
- Design access restrictions, data minimization, data export controls, and safeguards against out-of-purpose reuse.
- Determine accountability of controllers, processors, independent recipients, and subprocessors based on actual activities.
- Assess risks of APIs, SDKs, analytics services, AI platforms, cloud providers, and data transfer operations.
- Document sharing records, contractual conditions, rights-fulfillment flows, incident handling, and data deletion across involved parties.

**Overarching question:** "Where is this information permitted to go and which decisions does it serve?" If an organization cannot answer with **clear purposes, actual data flows, and verifiable control evidence**, use or sharing is not yet adequately governed.

> **Scope of application:** Terms such as "data subject," "controller," "processor," "recipient," and requirements for processing grounds are defined differently across legal frameworks. For instance, GDPR uses *controller* and *processor*; Vietnamese law has corresponding roles and obligations under current regulations. This lesson provides a general technical and governance framework; it does not prescribe a single legal basis or mandatory timeframe applicable to every jurisdiction.

## 2. Understanding "Use" and "Sharing" Properly

### 2.1. What Is Data Use?

**Data use** is any operation or sequence of operations exploiting information for a purpose: querying profiles, displaying results, personalization, reconciliation, sending notifications, analytics, forecasting, reporting, verification, automated decision-making, or serving as model input.

Use can occur **entirely within a single organization**, yet still requires purpose limitation. The fact that data has not left the organization does not mean every department is free to use it.

For example, an online learning platform might use learning progress to:

1. Display the percentage of a course completed.
2. Let learners resume the lesson they were viewing.
3. Compute statistics on the number of course completers.
4. Recommend the next lesson based on study history.
5. Evaluate dropout likelihood or mental health status.

These five activities differ in **purpose, required data level, learner expectations, and risk**. Permission for item (1) does not automatically justify item (5).

### 2.2. What Is Data Sharing?

**Sharing** in practice means making personal data accessible to or receivable by another entity, system, or organization. This includes API transmissions, system syncs, sending files, granting access accounts, sending events via SDKs, transferring data to providers, publishing on websites, and many other methods.

Distinguish the following forms:

| Form | Illustration | Control Points |
| --- | --- | --- |
| Internal access | Support staff views learner profile | Business purpose, least privilege, logging |
| Sharing across departments in the same org | Support team provides metrics to product team | New purpose, required fields, authorization |
| Processing on behalf | Hiring a provider to send confirmation emails | Processor role, instructions, contract, subprocessors |
| Sharing with an independent controller | Passing data to a partner deciding its own purpose | Sharing basis, transparency, separate accountability of each party |
| Public disclosure | Posting a list of scholarship winners | Viewer scope, individual choice, search/archiving capability |
| Cross-border transfer or access | Support team in another country accesses profiles | Flow map, legal conditions, and applicable safeguards |

A department permitted to **view** data is not inherently permitted to **export**, **copy**, **sell**, **train models on**, or **onward-share** that data.

### 2.3. "Data Transfer" and "Sharing" Do Not Fully Overlap

Data backed up from server A to server B within the same system may be a technical transfer without creating an independent recipient. Conversely, granting login credentials to an external contractor can create data disclosure even without exporting any file.

Therefore, when mapping sharing, examine all three:

- **Where data moves** (transmission, sync, backup, API, queue).
- **Who can access or infer from the data** (employees, services, contractors, subprocessors).
- **Who decides the purpose** and has authority for further use.

## 3. Five Principles Before Using or Sharing

| Principle | Mandatory Question | Expected Evidence |
| --- | --- | --- |
| **Purpose limitation** | Does the activity serve a defined and permitted purpose? | Purpose catalog, assessment decision upon change |
| **Basis and processing conditions** | What ground permits processing, and are there additional conditions? | Grounds/conditions assessment record, individual choice where applicable |
| **Minimization** | Can fewer fields, fewer viewers, or shorter durations be used? | Necessity analysis, field-filtering and permission configs |
| **Transparency and rights** | Are data subjects properly informed and able to exercise rights? | Notices, choice UI, request-fulfillment workflow |
| **Protection and accountability** | Who controls, monitors, and is accountable for misuse? | Data flows, contracts, logs, risk assessments, approval records |

All five principles must be present simultaneously. **Strong encryption does not compensate for lacking a valid purpose**; having a processing basis does not justify collecting more data than needed; and vendor contracts do not replace notifying individuals.

### 3.1. Distinguishing Access Rights from Usage Rights

An engineer having database query access to fix incidents does not mean they may use learner data to test a personal algorithm. Technical access permission is a **capability**, whereas usage rights for a specific purpose are a **boundary that must be governed**.

Each activity should carry four attributes:

~~~text
Acting subject: who or which system?
Purpose: specific business outcome to achieve?
Data scope: which fields, records, time range?
Conditions: which grounds, choices, permissions, limits, and evidence?
~~~

These attributes can translate into technical policies, approval workflows, or contractual clauses.

## 4. Purpose Limitation and Using Data for New Purposes

### 4.1. Original Purpose as the Baseline

Suppose a learner provides an email for account creation and password recovery. Later, the product team wants to use that email for promotional newsletters. The organization must separately evaluate the promotional activity regarding purpose, legal basis, notice or choice conditions, reasonable learner expectations, and enforcement measures.

The fact that **"data is already available" is not a basis for new use**.

Similarly, progress data collected to resume lessons is not automatically permitted to score employment risk or be shared with recruiters.

### 4.2. Questions When Reusing Data

Before enabling a new feature, answer:

1. Is the new purpose described specifically or still vaguely as "improve the service"?
2. What were users informed of at collection time?
3. Is the new purpose reasonably related to the original purpose, or a significant expansion?
4. Do needed new data points sit within already-collected fields? Are aggregation or de-identification options available?
5. Upon which **processing basis and conditions** under applicable law does the new activity rely?
6. Are there sensitive data, children's data, detailed behavioral profiling, or significant automated decisions?
7. Are there new recipients or processing countries?
8. Do individuals have rights to be informed, object, withdraw consent, restrict, or delete related data?
9. Which impact assessments, documents, contracts, or configurations need updating?
10. When the purpose ends, does the system halt processing and handle remaining data appropriately?

**One cannot conclude that all subsequent processing is prohibited or all is permitted.** Certain legal frameworks contain purpose-compatibility principles or distinct processing bases. Conclusions must rely on applicable law and specific circumstances.

### 4.3. Purpose Comparison Table

| Existing Data | Original Purpose | Proposed New Use | Evaluation Direction |
| --- | --- | --- | --- |
| Email | Login, account recovery | Send marketing | Check marketing grounds/choice, notice, and opt-out functionality |
| Learning progress | Save course state | Recommend next lesson | Assess personalization, data reduction, choice rights, and retention |
| Access history | Detect errors and incidents | Track individual productivity | Evaluate surveillance risk and new purpose; avoid default expansion |
| Support tickets containing health info | Accessibility support | General model training | High risk; must evaluate necessity, sensitive data, and recipients |
| Transaction data | Complete transaction | Aggregate revenue analysis | Consider aggregation options, de-identification, and retention |

**Scenario requiring a pause for clarification:** a team requests "give us all raw data to find more insights" without specifying insight types, usage grounds, or retention deadlines. Require a problem statement first, then design the smallest suitable dataset.

## 5. Processing Basis, Consent, and Transparent Notice

### 5.1. Every Purpose Needs an Appropriate Basis

Depending on the legal regime, processing grounds may relate to valid consent, contract performance, legal obligations, legitimate interests, or other bases. **Do not treat this list as a uniform set of grounds applicable in every country.** For sensitive data, deep tracking, or children's data, additional conditions may exist.

When deciding to use or share data, records should connect **purpose → data category → recipient → basis/conditions → notice → rights → retention**.

For example, sending a course completion confirmation email and sending a promotional discount email for another course must be evaluated separately, even though both use the same email address and the same mail provider.

### 5.2. Consent, Withdrawal, and Enforceability

When an activity relies on consent under applicable law, interfaces and systems must satisfy consent conditions. Depending on context, this typically requires choices that are clearly informed, freely given, purpose-specific, demonstrable, and have an appropriate withdrawal mechanism.

Key operational details:

- Record **selected purpose, notice version, timestamp, and capture method** when proof is required.
- Opt-out or withdrawal choices must control **actual processing flows**, not merely toggle a UI button.
- If a purpose requires sharing across multiple systems, preference states must be **synchronized to relevant parties** within the scope of obligations.
- Withdrawing consent does not automatically erase all other lawful retention obligations; distinguish which data stops being processed and which remains retained on separate grounds.

### 5.3. Transparency Must Match Design

A notice saying "we use data to improve experience" fails to inform learners whether data is sent to analytics tools, used for profiling, or used for model training.

A contextual notice could read:

> "When you enable learning recommendations, the system uses your completed lessons and selected interest topics to suggest the next lesson. You can turn this feature off in settings. Data sent to providers supporting this feature, if any, is described in the privacy notice."

This statement should only appear when the system truly has an **off switch**, processing halts upon choice, and documentation accurately reflects real recipients.

## 6. Minimizing Data Used and Shared

### 6.1. Minimization Does Not End at Collection

Even if an organization validly stores a data field, not every feature needs that field.

A study reminder service might only need:

| Field | Needed for Reminder Service? | Illustrative Decision |
| --- | --- | --- |
| Email address or notification token | Yes, depending on delivery channel | Transmit only the needed contact channel |
| Notification template ID | Yes | Transmit template ID; dynamic content at minimal level |
| Scheduled study time | May need send date/time | Transmit only relevant schedule info |
| Full score history | No | Do not transmit |
| Health support tickets | No | Do not transmit |
| Passwords, session tokens | No | Strictly avoid placing in notification payloads |
| Click behavior across all pages | Unnecessary for simple reminders | Do not collect/share for this purpose |

Minimization includes **reducing viewer count**, **reducing field count**, **reducing granularity**, **reducing copy count**, **reducing duration**, and **reducing recipient count**.

### 6.2. Scope-Reduction Techniques

- **Projection/field allowlist:** retrieve and transmit only approved fields.
- **Aggregation:** compute group metrics instead of transferring full individual records when sufficient for the purpose.
- **Pseudonymization:** replace direct identifiers with protected linkage codes; data usually remains personal data.
- **Redaction/masking:** mask data before display or export; protect original records.
- **Granularity reduction:** use province/city-level region instead of exact GPS coordinates when sufficient.
- **Time-window restriction:** read only data within a necessary window, avoiding querying full history.
- **On-device/local processing:** process on device when practical to reduce sending data to servers.
- **Retention limit:** set expiration limits on intermediate data, exports, and queues.

**Practical warning:** Removing names from a file does not automatically make it anonymous; user IDs, IPs, study history, or combined attributes can still link to individuals. Assess re-identification risk.

## 7. Designing Internal Usage Permissions

### 7.1. "Need-to-Know for Duty Execution" Model

A support staff member may need to view a learner's name and email to resolve an inquiry, yet does not inherently need permission to view detailed behavioral reports, health records, export all learners, or access full payment details.

Authorization design should rely on:

1. **Role and duties:** which department handles which tasks.
2. **Subject scope:** support staff view only assigned profiles, not all learners.
3. **Data sensitivity:** health, biometric, or ID fields may require extra controls.
4. **Actions:** view, edit, export, share, delete, and approve can be separate permissions.
5. **Duration:** temporary permissions must expire; offboarded accounts must be revoked.
6. **Access justification and audit trail:** privileged or out-of-band access must be monitored.

### 7.2. Controls Across Multiple Layers

~~~mermaid
flowchart LR
    A[Internal user or service] --> B[Authentication]
    B --> C[Check permissions by purpose and scope]
    C --> D[API returns only allowed fields]
    D --> E[(Data store)]
    C --> F[Secure access log]
    D --> G{Export or share requested?}
    G -->|Yes| H[Check additional scope, approval, and receiving channel]
    G -->|No| I[Display in application]
~~~

Blocking in the UI is insufficient. APIs, service accounts, reporting tools, SQL queries, admin tools, log stores, internal dashboards, and file export features must enforce the same purpose and permission scopes.

### 7.3. Illustrative Processing Policy Example

~~~text
Allow retrieving learner profile when:
  actor is authenticated;
  actor holds role for current duty;
  profile falls within assigned work scope;
  requested purpose belongs to approved list;
  only necessary fields are returned;
  action is appropriately logged.

If EXPORT or BULK_READ:
  apply additional approval, row count limit,
  secure storage/transfer channel, and export deletion deadline.
~~~

These are design rules, not code deployable verbatim. Incident response workflows may need separately controlled emergency access with justification, time limits, and post-event review.

## 8. Data Analytics, Personalization, and Secondary Use

### 8.1. Aggregated Statistics vs. Individual Behavioral Analysis

The need to "know how many people completed a course" can usually be met via data aggregation. The need to "predict whether learner X might drop out" requires individual-level processing, which can impact a learner's opportunities and experience.

| Objective | Data to Examine | Characteristic Risk |
| --- | --- | --- |
| Course completion count report | Aggregated events or de-identified data | Groups too small may allow deducing individuals |
| Suggest next lesson for opted-in learners | Account ID, completed lessons, relevant interests | Profiling beyond expectations, excessive data use |
| Alert at-risk learners | Learning behavior and model outputs | Mislabeling, bias, adverse decisions |
| Learning quality surveys | Survey answers, potentially voluntary | Collecting unneeded sensitive information |
| Security log analysis | IP, timestamps, anomalous events | Extending retention or repurposing logs for employee surveillance |

When analyzing, define **what the output is**, who sees it, whether it attaches to a person, and whether it drives significant decisions. Risk lies not only in input data, but also in **generated inference labels**.

### 8.2. Inferred Data Can Be Highly Sensitive

A system might not collect health conditions, yet from access history to mental health courses infer that a user is "at risk of illness." Even if the prediction is wrong, inferred labels can cause stigma or discrimination if shared.

Before creating or using inferred labels, check:

- Is this label genuinely needed to achieve the purpose?
- Does the label touch sensitive traits or trigger extra legal conditions?
- What harm could a wrong model output cause an individual?
- Are individuals informed and afforded appropriate rights regarding the processing?
- Is the label used for classification, recommendations, or automated decisions with significant impact?
- Who can see it, and how long are inputs/outputs retained?

### 8.3. Do Not Automatically Reuse Data to Train AI

Personal data in support tickets, chats, logs, and learner profiles **is not by default permitted** to be sent to AI services or used to train models. In particular, a prompt can contain health text, emails, phone numbers, or third-party contact info.

An AI review workflow must examine:

1. Purpose: summarizing a support ticket, search, classification, or general training?
2. Data: which fields are genuinely needed in the prompt; can identifying information be stripped first?
3. Provider: processing role, input/output reuse policy, subprocessors, location, and retention limits?
4. Controls: access permissions, logs, sensitive-data blocking, checking returned data?
5. Accountability: who approves and reviews outputs if they affect individuals?

**Example:** If summarizing feedback on a learning UI, the product team can strip names, emails, and health details from inputs before sending to an AI service, when this still meets the purpose and processing conditions.

## 9. Commonly Overlooked Sharing Channels

When listing recipients, do not just list the "primary vendor." Data can flow through secondary technical channels and workflows:

| Channel | Example Outbound Data | Controls to Check |
| --- | --- | --- |
| REST/GraphQL API | Profiles, account IDs, learning results | Authorization, field limits, authentication, logs |
| Web/mobile analytics SDK | IP, device, identifiers, pages viewed, events | Event config, actual payloads, consent/choice if applicable |
| Webhook | Lesson content, email, payment status | Destination verification, signatures, stripping excess fields |
| Customer support tool | Ticket content and attachments | Recipients, staff permissions, sensitive data |
| Email and file exports | Learner lists, individual reports | Recipients, passwords/secure channels, deletion deadlines |
| Log/APM systems | URLs, queries, tokens, IPs, request bodies | Data masking, collector config, retention limits |
| AI tools | Prompts, files, outputs, embeddings, logs | Purpose, provider terms, sharing and retention |
| Backups and DR | Near-full copies of data | Storage regions, encryption, access governance, lifecycle deletion |
| Behavioral tracking tools | Heatmaps, session replay, clicks, typed text | Data reduction, excluding sensitive inputs, retention limits |

An SDK can send data **directly from a user's browser to a third party**, bypassing the organization's backend API. Hence, checking backend code alone is insufficient; observe **live network traffic and SDK configurations**.

## 10. External Sharing: Defining Roles and Grounds

### 10.1. First Question: "What Does the Recipient Do with the Data?"

- **Processor:** processes on behalf of the controller within the scope of instructions.
- **Subprocessor:** further engaged by a processor to carry out part of the processing.
- **Independent controller:** independently decides essential purposes and means of its own activity.
- **Joint controllers:** jointly determine essential purposes/means within the context of applicable law.
- **Third-party disclosee:** individuals, organizations, or the public receiving info without necessarily acting as a processor.

Roles must be assessed **per activity**, as the same vendor might both process customer data under instructions and independently manage contact info for their own invoicing. Naming roles in a contract does not replace assessing actual authority over purpose decisions.

### 10.2. Illustrative Decision Table

| Data Flow | Who Determines Purpose? | Typical Role | Questions Remaining to Check |
| --- | --- | --- | --- |
| Learning platform → email service to send account confirmations | Learning platform | Email service may be a processor | Does it reuse email lists for its own marketing? |
| Learning platform → storage and backup service | Learning platform | Storage provider may be a processor | Which subprocessors, processing regions, and deletion schedules exist? |
| Learning platform → curriculum partner deciding entrance evaluations | Potentially partner for its own purpose | Potentially independent controller or another structure | Are sharing basis and notices sufficient? |
| Learning platform → analytics SDK permitted only to report to platform | Learning platform for defined purpose | SDK may be a processor | Is any data used for its own purposes or sub-tools? |
| SDK independently uses events to build ad products | Provider decides own purpose | Must evaluate controller role for the new activity | Is the activity lawful, transparent, and permitted? |

**No role conclusion applies solely from a service's name.** Contracts, configurations, and data flows must align.

## 11. Preconditions Before Sharing with Providers

A sharing activity can be evaluated through a **decision gate** consisting of:

1. **Genuine need:** is transferring personal data required, or can aggregated results or internal computation suffice?
2. **Purpose and basis:** is scope defined, notified, and backed by an appropriate processing basis/conditions?
3. **Data classification:** are children's data, health info, biometrics, financials, or sensitive inferences involved?
4. **Recipient role:** processor, independent controller, joint controller, or subprocessor?
5. **Technical scope:** which data, over which channel, and who can access it?
6. **Processing locations:** in which countries is data stored/accessed; is there cross-border transfer?
7. **Contract:** obligations, permitted purposes, reuse bans, security, subprocessors, incidents, rights support, and deletion?
8. **Security and governance:** encryption, authorization, API protection, logs, key management, restore testing?
9. **Retention and termination:** how long does the recipient keep it, how is it deleted/returned, and what happens to copies?
10. **Oversight:** who is responsible for monitoring service changes and processing behavior?

If **clear purpose, basis, and recipients** are missing, do not activate the sharing flow. Control gaps must be resolved according to risk level and applicable obligations prior to release.

### 11.1. Contracts and Processing Instructions

In a controller–processor relationship, a Data Processing Agreement (**DPA**) may need to specify: subject matter, duration, nature and purpose, data types, data subject categories, rights and obligations, documented instructions, security, rights assistance, incident reporting, audits, subprocessor use, and data return/deletion. For example, GDPR Article 28 sets specific requirements for this relationship.

For independent controllers, legal mechanisms and responsibility allocation may differ from a processor DPA. Do not use a generic template to "turn" an independent party into a processor merely through wording.

A good contract connects with **system configurations, real recipients, subprocessor lists, and deletion capability upon expiration**. Vague claims like "data is kept completely secure" cannot replace specific clauses and testing.

## 12. Privacy by Design for APIs, SDKs, and System Integrations

### 12.1. Designing with Allowlists Instead of Dumping Full Profiles

An API serving notifications should send only needed fields; avoid the pattern of "returning the entire user object" and expecting the recipient to ignore unneeded fields.

**Illustrative JSON payload:**

~~~json
{
  "recipient": "learner@example.invalid",
  "template_id": "course-completion",
  "course_title": "Personal Data Protection"
}
~~~

This example illustrates notification delivery needs without sending date of birth, location, grade history, medical records, or full profiles.

To design safer use/sharing flows:

- Select a **field allowlist** per purpose and per recipient.
- Never include tokens, passwords, API secrets, health content, or full payment data in logs or callbacks.
- Use short-lived/service-scoped identifiers when appropriate, limiting cross-purpose linkage.
- Enforce authentication, authorization, and query limits at both API and data layers.
- Cap record counts and control exports/bulk downloads.
- Inspect data sent from browsers/mobile via SDKs using proper flow-observation tools.
- Protect webhooks from misdirected sends; verify message source and integrity.

### 12.2. Purpose-Based Sharing Control Policy

~~~text
function mayShare(request):
    assert request.actor_is_authenticated
    assert request.purpose in approved_purposes
    assert request.recipient in approved_recipients_for(request.purpose)
    assert request.fields subset_of allowed_fields(request.purpose, request.recipient)
    assert request.legal_conditions_satisfied
    assert request.data_subject_choices_honored
    assert request.transfer_conditions_satisfied
    assert request.retention_policy_defined
    log_minimal_decision_metadata(request)
    return ALLOW
~~~

This is **pseudocode illustrating policy decisions**, not an out-of-the-box complete check. Legal conditions generally must be governed by records and policy systems, and cannot be simplified to a developer-set boolean flag. Sharing denials require appropriate handling paths; decision logs should avoid storing personal data beyond necessity.

### 12.3. Execution Diagram from Purpose to Recipient

~~~mermaid
flowchart TD
    A[Propose using or sharing data] --> B[Define purpose and grounds]
    B --> C[Minimize data and check individual choices]
    C --> D[Classify recipient, location, and risks]
    D --> E{Legal and governance conditions met?}
    E -->|Not yet| F[Adjust or halt flow]
    F --> B
    E -->|Yes| G[Approve data fields, API, and contract]
    G --> H[Test payloads, permissions, and controls]
    H --> I[Deploy, log, and monitor]
    I --> J[Re-evaluate when purpose or recipient changes]
~~~

## 13. Cross-Border Data Transfers and Remote Access

A company might store its database in Vietnam yet have vendor support staff in another country with access rights. Monitoring tools or backups might also send copies to other regions. Therefore, sharing diagrams must document **where data is stored, transmitted, accessed, backed up, and processed**, not merely where the primary server sits.

Core questions:

- In which countries do primary systems, standby stores, analytics services, and subprocessors operate?
- Is data transferred automatically during failover, region migration, or technical support?
- Can overseas personnel access data remotely?
- Are there international data transfer legal requirements, procedures, safeguards, assessments, or documentation to complete?
- Has an accountable person been assigned to maintain information on transfer flows?

**Do not assume all overseas transfers are unlawful**, nor assume a commercial contract alone suffices. Conditions and procedures depend on applicable law, data type, roles, and actual transfer structure. Standard contractual clauses or transfer mechanisms under GDPR, if relevant, do not automatically replace distinct obligations under other laws.

A data diagram should reflect both **active flows** and **operationally generated flows**:

~~~mermaid
flowchart LR
    U[Learner] --> APP[Application]
    APP --> DB[(Primary DB)]
    APP --> MAIL[Email service]
    APP --> ANALYTICS[Analytics service]
    DB --> BACKUP[(Backup store)]
    DB -.-> SUPPORT[Authorized support access]
    ANALYTICS -.-> SUB[Subprocessors if any]
~~~

On actual diagrams, annotate **country/region, data types, decision owner, duration, basis, and approval status** on every edge.

## 14. Sensitive Data, Children, and Public Disclosure

### 14.1. Sensitive Information

Health data, biometrics, private life, or legally defined sensitive data types can cause severe consequences if shared out of purpose. Beyond legal classification, organizations must evaluate contextual risk: a learning progress report combined with a health-topic course can reveal sensitive inferences.

**Example:** A learner requests captions for accessibility needs. The class operations team needs to know "enable captions for this learner," not necessarily view attached health diagnoses or medical records. Sharing **the required action result** instead of full private underlying reasons is a way to minimize data.

### 14.2. Children's Data

When learners are children or minors, evaluate additional protective conditions under relevant law, such as age rules, guardian roles, age-appropriate UI design, limits on tracking and advertising, and related rights.

Do not assume children's data always falls into the exact same "special category" across all laws; **however, vulnerable groups raise risk levels and protection requirements**.

### 14.3. Public Disclosure Is a Major Sharing Decision

Posting leaderboards, scholarship recipient lists, learner photos, testimonials, or contact details on websites can expand viewership far beyond the organization. Data may be indexed by search engines, screenshotted, or archived elsewhere.

Verify **disclosure purpose, processing basis/conditions, information scope, notice method, individual choice where applicable, and request-handling mechanisms**. Restricting search results or deleting posts does not guarantee recalling every external copy; do not promise control capabilities beyond reality.

## 15. Data Subject Rights Propagate Across Sharing Flows

When a person requests access, rectification, erasure, restriction of processing, objection, or withdrawal of consent, the organization must understand which **activities and recipients** the request affects under applicable law.

For example, a learner turns off personalized recommendations:

1. The app updates the preference and stops displaying corresponding recommendations.
2. The event-collection service checks whether to stop sending events dedicated solely to that purpose.
3. Queues and background jobs stop building profiles for the halted purpose.
4. Data already transferred to providers is handled per grounds, obligations, and appropriate contractual mechanisms.
5. Retention policies and deletion requests are applied to relevant datasets per law.
6. System records document execution without creating unnecessary extra sensitive data.

**Toggling a UI switch is insufficient if processing continues in the backend, analytics warehouse, or external services.**

### 15.1. Division of Duties When an Individual Requests Deletion

~~~mermaid
flowchart TD
    A[Data subject submits request] --> B[Accountable unit receives and verifies]
    B --> C[Determine scope, rights, and exceptions]
    C --> D[List systems, copies, and recipients]
    D --> E[Instruct deletion, restriction, or appropriate action]
    E --> F[Internal systems and processors execute]
    F --> G[Gather evidence and handle exceptions]
    G --> H[Respond within applicable legal deadlines]
~~~

In a typical controller–processor model, the controller determines grounds and decides fulfillment scope, while the processor assists within the limits of obligations and instructions. Specific exceptions and deadlines must be checked against applicable law.

## 16. Sharing Must Pair with Retention Schedules and Deletion Mechanisms

Every copy created through sharing increases risk exposure and rights-fulfillment costs. Therefore, sharing decisions must immediately include **retention periods, termination events, deletion/return mechanisms, and accountable owners**.

| Data Location | Retention Question | Verification Method |
| --- | --- | --- |
| Product DB | Retained until when per purpose? | Retention schedule and verification queries |
| Email delivery tool | How long are lists and send logs kept? | Configurations, contracts, and provider reports |
| Analytics store | How long do user-linked events persist? | TTL/retention and record checks |
| Reporting dashboards | Do exported copies still identify individuals? | Report export and deletion policies |
| Shared CSV files | Who owns them and what is the purge deadline? | Sharing channel, permissions, and audit trails |
| Backups | After how long do copies expire? | Backup policies and recovery workflows |
| Subprocessors | Who coordinates data deletion or return? | DPA, recipient list, and completion confirmations |

Distinguish between:

- **Stopping purpose use:** ceasing processing for a purpose that has ended.
- **Hiding from UI:** records may still exist in the system.
- **Restricting processing:** data may remain stored yet operations are limited under valid conditions.
- **Deletion or anonymization:** processing within scope and appropriate technical/legal standards, controlling copies and re-identification risk.

In some situations, law requires continuing to retain part of the data. One must not assume every deletion request takes absolute effect or every copy must be wiped immediately. What matters is having **reasons, scope, and processing timelines that are explained, documented, and enforced**.

## 17. Out-of-Purpose Use or Sharing Incidents

Privacy incidents are not limited to hacker attacks. Examples:

- Staff exports entire learner list to personal email.
- An SDK accidentally sends health info in event parameters.
- Staff sends grade sheets to the wrong recipient.
- A public dashboard allows viewing personal profiles via guessable URLs.
- A provider independently uses customer data to train models outside agreed scope.
- The system continues sending tracking events after a user changed preferences requiring cessation under applicable rights.

A response workflow should cover:

1. **Detection and containment:** lock permissions, revoke links, disable SDK flows, or rotate keys if needed.
2. **Identify data and recipients:** which fields, how many people, which systems, since when, and who are the actual recipients.
3. **Assess impact on individuals:** risks of tracking, phishing, privacy loss, stigma, or adverse decisions.
4. **Determine notification obligations:** which authorities, individuals, or partners must be notified under actually applicable conditions and deadlines.
5. **Remediate root cause:** fix configs, APIs, authorization, contracts, monitoring, or processes.
6. **Post-incident audit and evidence:** verify flows stopped, how copies were handled, and what involved parties executed.

An improper sharing flow may require resolving **security, legal, and individual rights aspects** simultaneously. Do not declare "safe now" merely because a public link was disabled without determining whether data was copied.

## 18. Privacy Impact Assessments for Sharing Activities

Privacy Impact Assessments (**PIA**, and **DPIA** when under regimes with specific mandates) should be considered prior to launching high-risk activities or making major changes to data use/sharing practices.

Screening indicators:

- Sensitive data or children, vulnerable individuals.
- Large-scale or continuous behavioral monitoring.
- Inferring health characteristics, beliefs, or sensitive personal information.
- Scoring, profiling, or automated decisions with significant impact.
- Combining multiple sources increasing identifiability.
- Transferring data to new providers, using AI services, or changing processing countries.
- Publicly disclosing data with broad or hard-to-revoke impact.

An assessment can use a risk table:

| Activity | Consequence for Individuals | Mitigation Measure |
| --- | --- | --- |
| Sending full learning behavior to SDK | Unexpected tracking, broad profiling | Send only needed events, limit identifiers and retention |
| Using study results to evaluate further study eligibility | Mislabeling, discrimination | Check necessity, accuracy, human oversight, and appropriate rights |
| Sharing health support records to AI service | Exposure of sensitive info, data reuse | Strip sensitive data when unneeded, assess recipient and purpose |
| Publishing grade list of a small class | Easy to identify individuals and cause reputational harm | Avoid publishing identifiers, reduce granularity, and enforce group limits |
| Storing CSV exports with no purge deadline | Data lost or misused | Restrict exports, set deadlines, encrypt, and revoke permissions |

Do not evaluate only organizational risks (fines, reputation); describe **specific impacts on individuals**. After selecting controls, document **residual risks**, accountable owner, release conditions, and next review date.

## 19. End-to-End Example: Learning Platform Expands Analytics and Marketing

### 19.1. Context

A hypothetical online learning platform **Hoc Tot** currently stores email, learner ID, completed lessons, and login events to operate accounts. The product team proposes three changes:

- **Feature A:** recommend next lessons from completed history.
- **Feature B:** sync emails to a provider sending promotional course newsletters.
- **Feature C:** send all learning events to an external analytics service, where the provider offers an option to use data for general model training.

All parties and names in the example are fictional.

### 19.2. Analysis by Purpose

| Criterion | Feature A: Recommendations | Feature B: Newsletters | Feature C: External Analytics |
| --- | --- | --- | --- |
| Purpose | Suggest relevant content | Market courses | Usage statistics and potential model training |
| Data potentially needed | Learner ID, topics, and progress | Contact address, choice status | Minimal events for reporting, potentially aggregated |
| Risks | Inferring sensitive interests, profiling | Unwanted outreach | Deep tracking, recipient data reuse |
| Legal points to check | Grounds for personalization, transparency, and rights | Marketing conditions and choices under law | Provider role, secondary purposes, sharing conditions |
| Privacy by Design | Do not need overly granular history | Sync only eligible users | Event allowlist and block out-of-scope data |
| Retention/deletion | Cease or delete data per valid purpose | Sync opt-out status | TTL, deletion at recipient and subprocessors |
| Accountable owners | Product owner with privacy lead | Marketing with privacy and ops | Analytics, engineering, procurement, and privacy |

### 19.3. Decisions Required Before Enabling

**For A:** Determine whether individual click events are needed or just completed lesson lists and user-selected topics. Clarify grounds, feature explanations, personalization scope, and appropriate choices.

**For B:** Determine marketing outreach conditions under applicable law. If consent or opt-out mechanisms are needed, the system must store and sync that status, avoiding importing ineligible users. Service contracts must restrict purpose and list retention.

**For C:** Inspect actual SDK payloads, processing regions, subprocessor lists, and model-training terms. If the provider independently decides to use data to build models for its own purposes, separately assess the activity, legal roles, sharing grounds, and applicable conditions. Do not enable by default merely because a technical option exists.

### 19.4. End-to-End Test Scenarios

**Test 1 – Choice withdrawal:** Learner opts out of marketing. Verify API syncs status, mail service stops sending newsletters for that purpose, and UI displays status accurately.

**Test 2 – Unneeded data:** Learner has a health support ticket. Verify analytics SDK and newsletter provider **do not receive** support tickets or unrelated sensitive fields.

**Test 3 – Account deletion:** Learner submits a deletion request. Trace from application to analytics store, mail provider, and related copies; verify valid exceptions and completion evidence.

**Test 4 – SDK change:** Provider releases an SDK update adding automatic fields like IP, device, and granular behavior. Verify new flows are reviewed, documented, restricted, or blocked per approval decision.

**Test 5 – Small-group reports:** Analytics dashboard displays headcounts by health-topic group. Check risk of deducing individuals when each group has only one or two people.

### 19.5. Final Decision Table for the Example

| Initial Proposal | Privacy Adjustment |
| --- | --- |
| "We already have progress data, use it freely." | Assess new purpose, grounds, and necessity of each field |
| "Push entire learner profile to mail service." | Send only necessary contact info for eligible recipients |
| "SDK collects all events by default." | Allowlist events, disable surplus fields, inspect actual network traffic |
| "Provider may freely use logs to improve AI." | Clarify purpose, role, processing conditions, and approval decision |
| "Deleting in primary DB finishes the job." | Check secondary stores, recipients, rights, copies, and justified exceptions |
| "DPA is signed so no further review needed." | Verify implementation aligns with contract, notices, and individual rights |

## 20. Sample Use and Sharing Approval Record

A **processing/sharing record** can integrate with the data inventory and product change workflow. Focus on actionable details rather than creating sign-off paperwork.

~~~yaml
# Learning template; not a mandatory legal form.
activity_id: learning-recommendations
owner: "Learning Product Owner"
data_subjects:
  - "Learners with accounts"
purpose: "Recommend next lessons when processing conditions are met"
data_fields:
  - "learner_id"
  - "completed_lesson_ids"
  - "selected_topics"
data_sources:
  - "Progress DB"
legal_basis_and_conditions: "Assessed under applicable law; separate record"
notice_and_choices: "Appropriate notice and rights mechanisms defined"
recipients:
  - name: "Approved processing service"
    role: "Verify based on actual activity"
    data_fields:
      - "scoped_learner_id"
      - "completed_lesson_ids"
locations: "Processing locations recorded and vetted separately"
controls:
  - "API field allowlist"
  - "Duty-based authorization"
  - "Minimal action logging"
retention: "Per approved retention schedule"
rights_handling: "Relevant systems and recipients identified"
risk_assessment: "Screened for PIA/DPIA need"
approval: "Product owner and relevant contacts"
review_triggers:
  - "Purpose change"
  - "Adding data fields"
  - "Changing recipient or processing region"
  - "Adding AI tools or changing algorithms"
~~~

What matters is **filling in real facts** and linking to evidence: configurations, contracts, recipient lists, notice copies, test results, and risk decisions. A record marked "reviewed" without an owner or deadline is hard to sustain.

## 21. Pre- and Post-Sharing Checklist

### Before Deployment

- [ ] **Specific purpose** described for each use/sharing activity.
- [ ] Legal basis, additional conditions, and notices/choices defined where applicable.
- [ ] Compared against original purpose and validity of new use assessed.
- [ ] Identified **whose** data is involved, which categories, and whether sensitive inferences exist.
- [ ] Unneeded fields and records removed; minimal granularity chosen.
- [ ] **Role of each recipient** determined and documented per activity.
- [ ] DPAs/sharing agreements and subprocessor lists checked as needed.
- [ ] Storage regions, remote access, and international transfer conditions identified.
- [ ] Payloads, APIs, SDKs, webhooks, logs, and export flows tested.
- [ ] Least privilege, transit/storage security, and appropriate monitoring in place.
- [ ] Retention periods, return/deletion workflows, and recipient coordination defined.
- [ ] Mechanisms for fulfilling individual rights defined across all relevant systems.
- [ ] Screened for PIA/DPIA need and residual risks addressed.
- [ ] Owner, approval decision, evidence, and reassessment triggers documented.

### After Deployment

- [ ] Monitor new releases for emerging **new data fields, destinations, or purposes**.
- [ ] Periodically audit access permissions and data usage/export logs based on risk.
- [ ] Monitor providers, subprocessors, and processing region changes.
- [ ] Verify retention periods and deletion evidence for copies/exports.
- [ ] Test choice-withdrawal, access, rectification, or deletion flows where appropriate.
- [ ] Review and update records upon incidents or when feature purposes change.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Data is inside the company, so anyone can use it." | Each use still requires valid purpose, access permissions, and processing conditions. |
| "Customers provided emails, so any content can be sent." | Notification purposes and marketing purposes may face different conditions. |
| "Sharing only account IDs makes data anonymous." | IDs can still indirectly link or identify an individual. |
| "Vendor committed to security, so they can reuse data." | Security commitments do not grant authority to decide new purposes. |
| "Signing a DPA is enough." | Roles, grounds, notices, flows, and actual enforceability must be checked. |
| "No files sent means no sharing occurred." | Granting access permissions, SDKs, APIs, and webhooks can also transfer data to recipients. |
| "Hosting servers domestically means no cross-border processing." | Remote support, backups, logs, and subprocessors can generate overseas flows. |
| "AI tools can learn from all input data." | Using data for separate training purposes must be evaluated and controlled. |
| "Turning off the feature means the system stopped processing." | Backend, queues, analytics warehouses, and recipients must be verified. |
| "Keep CSV files forever for easy reconciliation." | Exports require clear purpose, permissions, and managed deadlines. |
| "Removing names makes reports anonymous." | Feature combinations or small groups can still expose individuals. |
| "UI access permissions equal system-wide permissions." | APIs, logs, backups, reports, and service accounts need separate controls. |

## 23. Self-Check Questions

**Q1 – New purpose.** A platform uses email for account recovery, then uses the same email to send course ads. Can it assume this is the same purpose?

**Hint:** No. Marketing purpose, processing basis, and conditions under applicable law, along with appropriate notice and choice/rights mechanisms, must be evaluated.

**Q2 – Minimization.** A course-completion email service receives full learner profiles because the existing API only returns complete objects. Where should the fix happen?

**Hint:** Design the API/payload with an allowlist, sending only task-necessary info; do not offload stripping excess data onto the vendor.

**Q3 – Recipient role.** An analytics provider computes reports on instruction while also using customer events to build its own ad product. Can they be treated as a processor for all activities?

**Hint:** No. Roles must be classified per purpose, and the lawfulness of using data outside instructions must be evaluated.

**Q4 – Rights.** A learner opts out of personalization. Why is updating only the UI setting insufficient?

**Hint:** Processing in APIs, queues, recommendation models, analytics stores, and recipients must be checked; enforce the choice per applicable conditions and retain evidence.

**Q5 – Processing location.** A DB sits in one country, yet recipient support staff have remote access from another country. Does the data map need updating?

**Hint:** Yes. Actual access capability and processing flows are factors to evaluate alongside primary storage location.

**Q6 – Aggregated data.** An "anonymous" report shows all two learners in a class enrolled in a health-support course. Is that enough to stop worrying about re-identification?

**Hint:** Not yet. Group size is too small and background info can allow deducing participants; review aggregation level and disclosure scope.

**Q7 – Retention.** A provider reports deleting learner data, yet still keeps events tied to learner IDs in an analytics warehouse. Can completion of all deletion requests be reported?

**Hint:** No. Scope, valid exceptions, stores, and recipients must be verified; confirm status before giving an accurate response.

## 24. Case Exercise: Proposal to Integrate Three Services

**Prompt:** An online learning platform is preparing to integrate an email service, a behavioral analytics service, and an AI tool summarizing learner support inquiries. Existing data includes emails, account IDs, progress, access logs, and some support tickets containing health information. The analytics vendor wants permission to use events to improve general models. The product team wants a fast launch and proposes sending all raw data.

Create a plan covering:

1. **Separate purposes** for each service and why each data field is needed.
2. **List of data not to send** and alternative data-reduction options.
3. **Role classification** of each recipient by actual activity; point out activities that may be the vendor's own purpose.
4. **Notices, choices, and processing grounds** to define, including health info if relevant.
5. **Flow diagram** from app to providers, subprocessors, logs, and backups; specify processing locations if needed.
6. **Privacy by Design measures:** API allowlists, authorization, SDK configs, log filtering, AI tool controls, and deadlines.
7. **Rights and deletion workflow:** when a learner requests deletion, who decides, which systems execute, and what evidence is collected.
8. **Impact assessment:** two biggest risks to individuals, mitigations, residual risk, and release decision.

**Evaluation criteria:** A strong result connects **purpose, minimal data, recipients, processing conditions, technical controls, individual rights, and verifiability**. Do not equate having data with having the right to reuse it, do not infer that confidentiality agreements permit all activities, and do not overlook copies arising from sharing.

## 25. Takeaways

The **use and sharing** stage is where purposes translate into actual operations on personal data. Every activity must answer **why it is used, what data is used, who accesses or receives it, under what basis, for how long, with what controls, and how data subjects exercise their rights**.

The operational principle is **use for the right purpose, share minimally, assign roles clearly, inform transparently, and design so individual rights are enforceable across the entire processing chain**. When purposes or recipients change, re-evaluate before the new flow operates; when data is no longer needed, appropriately manage cessation of use, retention, return, or deletion across both primary systems and related copies.
