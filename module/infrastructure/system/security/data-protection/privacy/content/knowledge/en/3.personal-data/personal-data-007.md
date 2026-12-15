# User-Provided Data and Observed Data

> **Chapter:** Personal Data  
> **Learning Scope:** SECURITY_DATA_PROTECTION_PRIVACY — distinguishing origins of personal data and governing them across the entire lifecycle: purpose specification, collection minimization, transparent notice, sharing control, retention, deletion, exercising data subject rights, and privacy impact assessment.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **user-provided data** from **system-observed data** and **inferred/generated data**; recognize borderline cases.
2. Explain why both directly entered data and automatically recorded data can be personal data, even without full names.
3. Determine purpose, necessity, granularity, and privacy risks for each data type.
4. Design notices, choices, access controls, sharing policies, and retention aligned with data origin and usage context.
5. Build a data flow inventory to apply **Privacy by Design** from the design stage.

## 1. Opening Scenario: Users Don't Type It, Yet the System Learns More

A learner signs up on an online training platform. On the form, they fill in email, display name, and select Vietnamese language. After clicking **Create Account**, they view three lessons and complete a quiz.

The learner easily recognizes the three items they just typed. However, the system backend may also record:

- Account creation and login timestamps.
- IP address appearing on the network connection, browser type, or operating system.
- Which lessons were opened, when opened, which buttons were clicked, time between events.
- Quiz scores and submission times.
- Session IDs, cookies, or device IDs tying interactions to the same person.

From those records, the system can further **infer**: the learner tends to study in the evening, may be struggling with a topic, or is likely to drop out.

Thus, there are three related yet distinct layers of information:

| Group | How Formed? | Examples | Privacy Questions |
| --- | --- | --- | --- |
| **User-provided data** | User proactively enters, selects, uploads, or submits information | Email, display name, profile photo, selected language, survey answers | Does the user understand why each field is needed, who receives it, and whether it can be edited? |
| **Observed data** | System records events, states, or signals during interaction/use | Lesson opens, connection IP, access times, button clicks, sensor data | Is the user informed about recording, granularity, and retention periods? |
| **Inferred or derived data** | System processes raw data to form assessments, predictions, or new attributes | Learners likely needing support, interest predictions, engagement index | Are outputs accurate, explainable, potentially harmful, or driving decisions? |

**Key message:** an individual does not have to actively type information for a system to hold data about them. How information is formed shapes user expectations and how privacy must be protected.

## 2. What Is Personal Data Viewed by Origin?

In principle, personal data is information relating to an identified or identifiable individual, directly or indirectly. Identifiability depends on processing context, auxiliary data usable for linkage, and applicable legal standards.

Two cases help prevent misunderstandings:

1. **Email entered by the user** can identify or contact a specific person. This is a classic example of actively provided personal data.
2. **A session ID or event sequence** contains no real name yet can link to a specific account or device; when identifiable in context, it can also be personal data.

Origin **does not independently decide** whether information is sensitive. Information about health status can be actively declared by the user, measured by sensors, or inferred by a model. Each formation path must be evaluated by content, linkability, context, and current regulations.

### 2.1. Four classification dimensions to keep separate

When inventorying data, classify across multiple dimensions simultaneously:

| Dimension | Examples | Why Distinguish? |
| --- | --- | --- |
| **Origin** | Provided, observed, inferred, received from partner | To understand where data enters and whether it aligns with user expectations. |
| **Identifiability** | Direct identifier, indirect identifier, aggregated, truly anonymous | To determine protection scope and re-identification risk. |
| **Content & sensitivity** | Contact info, study behavior, financial, health, biometric data | To choose safeguards proportionate to potential consequences. |
| **Purpose & context** | Authentication, lesson delivery, support, effectiveness measurement, ads | To control reuse of data for other purposes. |

**Note:** information received from a partner is classified by *intake source*. For the individual, that information itself may originally have been provided, observed, or inferred at the partner.

### 2.2. Provided, observed, and inferred are not three isolated silos

One field can change roles as it moves across systems:

- Learner **selects** Vietnamese in profile: origin is **provided**.
- Browser **sends** preferred language in header; system stores it: origin in that context is **observed from access session**.
- System **guesses** preferred language from reading history: that is **inferred**.

The destination might be the same “language” field, yet origin, reliability, transparency, and correction capabilities differ. Therefore, record **provenance and purpose** alongside essential governance metadata rather than merely saving the final value.

## 3. User-Provided Data: Proactive Yet Still Requiring Limits

**User-provided data** is personal information proactively submitted or selected via interfaces, documents, conversations, or another workflow. Common examples:

- Entering name, email, phone number, shipping address, or contact profile.
- Selecting language, timezone, learning goals, or notification channels.
- Submitting support requests via forms, email, calls, or chat tools.
- Uploading avatars, assignments, resumes, or eligibility verification documents.
- Choosing who can view a profile or selecting recipients of content.

Users usually know what information they submitted, yet **do not necessarily know** how it is used onward, which systems copy it, or how long it is kept.

### 3.1. Proactively providing data does not mean consenting to all purposes

Entering an email to receive a registration confirmation **does not automatically permit** using that email for ad profiling or selling to partners. Distinguish:

- **Act of submitting data:** user performs the input or submission action.
- **Processing purpose:** what the organization intends to do with the data.
- **Valid processing basis:** legal ground permitting processing in the specific context; consent may be one basis when requirements are met, though not the only basis.
- **Choices and rights:** individuals may hold rights to know, access, rectify, request deletion, object, or withdraw consent subject to applicable conditions and exceptions.

Consenting to submit data for Feature A is not implicit consent to transfer to Feature B. Notice, processing basis, necessity, and rights must be assessed per purpose.

### 3.2. One input field can contain another person's data

A user uploads an assignment containing a group chat screenshot, or enters an “emergency contact” on a form. Such data can relate to people **not directly using the system**. Uploading does not grant the sender unlimited authority over third-party information.

When designing upload features or free-text fields, consider:

1. Clearly guiding what content to submit and advising against sending unrelated data.
2. Designating which staff, services, or vendors are authorized to process content.
3. Setting limits on retention and how originals, previews, search indexes, and copies are deleted.
4. Protecting information embedded in file metadata, such as location data in certain photos.
5. Providing mechanisms when an affected person requests correction or deletion under applicable rights.

### 3.3. Reliability of self-declared data

Not every user-provided field is verified. Display names may be aliases, learning goals change, and typists mistype emails.

Good design typically lets users view and update info, separates **self-declared values** from **verified status** if verification is genuinely needed for the purpose, and avoids feeding unverified self-declared data into consequential decisions without proper assessment.

## 4. Observed Data: Generated During Usage

**Observed data** is information a system records from interactions, connections, devices, sensors, or activities occurring while the service operates. Users do not necessarily fill out a form field to create this data.

| Observation Source | Examples | Potentially Valid Purpose | Risks to Review |
| --- | --- | --- | --- |
| **Server and network** | IP, request timestamps, login state, session ID | Operate connections, detect errors or anomalous access | Long-term tracking, joining history to accounts, or exposing approximate location. |
| **Application UI** | Lesson opens, button clicks, page scrolls, inter-event duration | Record progress or evaluate features | Over-granular logging and misinterpreting behavior as ability or focus. |
| **Device and browser** | Device type, OS, language, technical specs | UI compatibility and troubleshooting | Combining signals to recognize or track devices. |
| **Cookies and identifiers** | Session ID, analytics cookies, SDK IDs | Maintain sessions or authorized engagement metrics | Linking behavior across time, services, or devices beyond expectations. |
| **Sensors/location** | GPS, accelerometer, camera, microphone, ambient signals | Sensor-dependent features when genuinely needed | Exposing residence, activities, audio, or nearby people. |
| **Transactions & interactions** | Payment times, plan changes, content viewing progress | Deliver service and handle requests | Revealing habits, financial capability, or preferences. |
| **System monitoring tools** | Traces, error logs, crash reports, SDK telemetry | Ensure stability and security | Inadvertently copying URLs, identifiers, form inputs, or tokens. |

### 4.1. Active observation and automatic observation

Some observed data ties to intentional user actions, like clicking **Complete Lesson**. Some arises automatically, like server error logs. Some comes from SDKs or integrated libraries where engineering teams have not inspected every transmitted field.

**Do not deduce that** automatically collected data is “unimportant” or implicitly permitted for use. Collection method only tells where data came from; purpose, processing basis, transparency, and boundaries still require evaluation.

### 4.2. Metadata can also be personal data

Metadata describes an event or file: timestamps, sender address, format, size, IP, coordinates, device, session ID, relationships between records. Combined together, metadata can reveal:

- When a person typically studies or works.
- Which areas they frequently appear in.
- Which people, groups, or topics they regularly contact.
- Service usage habits over time.

Therefore, one cannot conclude “we only store metadata so there is no privacy risk”. Granularity, linkability, and retention duration must all be evaluated.

### 4.3. Observation depth changes impact

Compare three ways to measure lesson usage:

| Design | What the System Knows | Commentary |
| --- | --- | --- |
| **Daily aggregated views** | Lesson A opened 120 times in a day | Useful for gauging overall interest, reduces need to track individuals; small groups still need review. |
| **Completion events tied to account** | Learner X completed Lesson A | May be needed to save progress and support learners; restrict purpose and viewing rights. |
| **Every per-second interaction tied to account** | Exact times learner opened, scrolled, paused, went back, switched windows | Enables reconstructing highly granular behavior; higher surveillance and inference risk. |

“Can collect” and “need to collect” are two different questions. High granularity must be justified by concrete necessity and paired with proportionate safeguards.

## 5. Inferred Data: New Product from Existing Data

Inferred data usually forms when a system aggregates, classifies, or predicts based on provided and observed data.

~~~~mermaid
flowchart LR
    A[User enters study goal] --> C[Feature data]
    B[System logs progress and interactions] --> C
    C --> D[Rules / analytical model]
    D --> E[Assessment: may need support]
    E --> F[Recommendation / decision]
~~~~

For example, a learner declares wanting to finish a course in a month; the system observes irregular study and a model predicts “likely behind schedule”. The prediction may help **suggest** a study plan, yet can also be wrong because the learner studies offline or shares a device.

Distinguish three layers:

- **Event:** system records a lesson completion.
- **Aggregated result:** system calculates 4/10 lessons completed.
- **Assessment:** model predicts the learner will not finish the course on time.

Aggregated results and predictions can become personal data when tied to a specific person; do not treat them as “ownerless” because an algorithm produced them. Particularly when assessments affect scholarships, opportunities, or how support staff treat learners, verify accuracy, access rights, purpose, and conclusion review mechanisms.

**Key takeaway:** provenance and transformations must be documented. If a learner corrects input data, the system must check whether inferred data dependent on stale info needs updating or retracting.

## 6. Using One Scenario to Distinguish All Three Data Types

A learning platform has schedule reminders and progress tracking.

| Field or Event | Type by Origin | Potentially Valid Purpose? | Design Question |
| --- | --- | --- | --- |
| Learner's registration email | Provided | Create account or send relevant notices | Are there alternatives; who can read it? |
| Preferred study slot chosen by learner | Provided | Create reminder schedule | Is home address or GPS needed? |
| **Complete** button click | Observed interaction | Record progress | Must every preceding micro-action be logged? |
| Notification send time and delivery result | Observed operations | Operations and delivery error handling | Keep how long, must a long-term personal ID attach? |
| IP in access logs | Observed connection | Security and operations when needed | Restrict in which logs, viewer rights, and retention? |
| “Learner usually studies at 20:00” | Inferred from history | Suggest optional reminder slot | Why infer if the learner can simply choose? |
| “High dropout risk” | Inferred / classified | Possibly assist advisors if properly designed | Does the label cause adverse effects, bias, or need feedback channels? |

One feature often uses multiple origins concurrently. Thus evaluate the **entire data journey**, including raw fields, generated data, and receiving people or systems.

## 7. Purpose-Driven Collection Minimization

The **Data Minimization** principle requires limiting processed data to what is necessary, relevant, and proportionate to the specified purpose. It applies equally to user-provided data, observed data, and inferred data.

### 7.1. Before adding a form field

Ask:

1. Which feature needs this field? Without it, does the feature fail?
2. Can **less information** be collected? For example, confirming age eligibility instead of storing full date of birth, where suitable.
3. Can the field be **optional** or let users choose how to provide it?
4. Is there a user-empowering alternative, e.g., manually setting timezone instead of enabling GPS?
5. How strictly must the value be verified? Does verification demand unnecessary extra data?

### 7.2. Before adding a telemetry event

Ask:

1. Which metric will be computed from the event? Who actually uses the output to make decisions?
2. Is a user ID needed or are group-level aggregate figures enough?
3. Are timestamps needed to the second, minute, or just day?
4. Is storing raw event history necessary after generating aggregate reports?
5. Does the event attach IP, URL, search terms, form fields, SDK IDs, or unexpected auto-collected content?
6. Could the data be used to track or evaluate individuals beyond the initial measurement purpose?

### 7.3. Before creating an inferred attribute

Ask:

- Does the conclusion have sufficient basis and real value for the individual?
- Can a direct user choice be offered instead of guessing?
- If the model is wrong, what are the consequences and can the individual adjust or request review?
- Does the conclusion reveal sensitive info or cause discrimination?
- Does the label need storing at the individual level, or only ephemeral computation to serve the feature?

## 8. Payload Design Example: From Over-Collection to Just Enough

Suppose the content team's sole purpose is knowing which lessons are completed most often to improve materials. An overly detailed event record might look like this.

**Unminimized example:**

~~~~json
{
  "event": "lesson_completed",
  "user_email": "learner@example.test",
  "full_name": "Sample Learner",
  "device_id": "device-demo-456",
  "ip_address": "192.0.2.10",
  "precise_timestamp": "2026-11-30T08:32:18+07:00",
  "lesson_id": "personal-data-007",
  "search_query": "private-topic",
  "form_contents": "unrelated personal details"
}
~~~~

The purpose of counting content completions does not justify why full name, email, IP address, search queries, or form contents belong in **content reporting**.

**Minimized payload example for content aggregation:**

~~~~json
{
  "event": "lesson_completed",
  "lesson_id": "personal-data-007",
  "day": "2026-11-30",
  "count": 1
}
~~~~

This illustrates **payload level** only and does not guarantee the event is anonymous. A network request can still carry IP, cookies, or session IDs; collection mechanisms and receiving warehouses may still tie events to accounts. If the system retains raw data prior to aggregation, that stage still requires evaluation.

**Separating needs:** to save progress for a learner, the system may need an account record and completed lessons. To analyze lesson effectiveness, the content team may only need aggregate figures. Two different purposes should have matching data, access rights, and retention periods.

### 8.1. Data inventory structure

Before adding a field or event, create a simple inventory entry:

| Attribute to Record | Example |
| --- | --- |
| Data name and origin | lesson_completed — observed from learner action |
| Data subject | Logged-in learner |
| Purpose | Record personal progress; aggregate reports use a separate dataset |
| Identifiability | Progress record linked to account |
| Necessity | Account ID, lesson ID, completion status |
| Accessing parties | The learner; progress service; authorized staff if genuinely needed |
| Processing basis and notice | Evaluated against regulations and specific activity; reflects actual operation |
| Retention period / criteria | Per progress-tracking needs and determined applicable obligations |
| Sharing flows | Transfer only needed data to evaluated services or processors |
| Rights and lifecycle end | How to view/update progress profile and request data handling per applicable rights |

Each dataset needs an owner accountable for specifying purpose, access permissions, and retention limits. Inventories must reflect **actual flows** across apps, logs, SDKs, and infrastructure, not merely database column names.

## 9. Transparency: Notices Matching How Data Forms

For user-provided data, explanations should appear at the **point of entry**: which fields are mandatory, why needed, who receives them, and what happens if not provided.

For observed data, notices should help users understand **which behaviors are recorded** and why: e.g., to save study progress, detect login incidents, or measure content effectiveness. Automatic collection does not mean that activity should stay hidden from users.

For inferred data, consider how to notify users about **generating and using conclusions**, especially when conclusions may affect opportunities or how they are treated.

| Data Type | Example Plain-Language Message | What to Avoid |
| --- | --- | --- |
| Provided | “Email is used to create your account and send essential course notices.” | “We use information to improve all services” without stating specific purposes. |
| Observed | “We record completed lessons to save progress and let you resume learning.” | Saying only “we collect usage data” without explaining necessary scope. |
| Inferred | “We may suggest review lessons based on progress; you can choose other content.” | Presenting predictive assessments as indisputable facts. |

The messages above are **examples only**. Official notices must accurately describe data, purposes, processing bases, recipients, retention, rights, and other disclosures required by applicable regulations; they must cover SDKs and third-party services too.

### 9.1. Consent and choice placed appropriately

A processing activity must have a valid basis under applicable law. Consent may be required in certain cases, yet **not all logging or progress saving automatically shares the same legal basis**. When relying on consent, choice design and withdrawal mechanisms must meet relevant conditions. Never treat entering data, continuing to use an app, or a bundled checkbox as blanket permission for all purposes.

Privacy controls should map to **real purposes**, carry clear labels, and produce consistent outcomes across linked systems. Never promise tracking is off while an SDK silently sends the same data to third parties.

## 10. Protecting Data Across the Entire Lifecycle

Origins differ, yet governance must follow the full journey from design through end of processing.

~~~~mermaid
flowchart TD
    P[Define purpose and needed data] --> C[Collect or observe]
    C --> S[Store and use per purpose]
    S --> A[Analyze or infer if needed]
    S --> H[Controlled sharing if needed]
    A --> R[Retain, review, and uphold rights]
    H --> R
    S --> R
    R --> D[Delete / properly anonymize / end processing]
~~~~

### 10.1. Collection and storage

- Separate data learners directly submit from data the app automatically records.
- Name events and fields to reflect purpose; avoid embedding sensitive data in URLs, event names, or arbitrary properties.
- Apply encryption, access control, secret management, log auditing, and proportionate security safeguards.
- Separate permissions of operations, product, analytics, and partners strictly by actual duties.
- Never copy real personal data into development or testing environments by default.

### 10.2. Use and sharing

- Verify whether data is used strictly for defined purposes with a valid processing basis.
- When integrating SDKs, analytics tools, email services, or other processors, check auto-transmitted fields too.
- Limit shared fields, duration, onward use rights, subcontractors, and request/incident responsibilities.
- For internal reports, consider aggregation, reduced resolution, or stripping identifiers when individual-level access is unneeded.
- Before joining data from multiple sources, re-assess identifiability and new conclusions that could emerge.

### 10.3. Retention, deletion, and generated data

Provided and observed data can appear in:

- Profile and progress databases.
- Event streams, data warehouses, and analytics systems.
- App logs, error monitoring tools, traces.
- Caches, search indexes, snapshots, and backups.
- Exported reports, support emails, or data stored at third parties.
- Inferred outputs, models, scores, and decision histories.

Establish **retention periods or criteria** per purpose; when processing ends, design workflows for deletion, restriction, appropriate anonymization, or retention under justified obligations. Deleting a primary record does not automatically erase all related copies and inferred outputs.

Do not claim all copies vanish instantaneously if the system cannot achieve that. Instead, maintain verifiable technical mechanisms, govern retention exceptions, restrict access, and explain clearly within applicable obligations.

## 11. Data Subject Rights and Differences by Origin

Data subjects are the individuals to whom information relates. Rights to know, access, rectify, erase, withdraw consent, object, or other rights carry scopes, conditions, and exceptions depending on applicable law.

Origin affects **how rights fulfillment is implemented**:

| Case | Operational Issue | Approach |
| --- | --- | --- |
| User wants to edit an email they entered | Can update directly in profile, yet must check account integrity | Edit UI with appropriate verification; sync changes to linked systems. |
| User asks which learning history the system records | Events are scattered across progress store, logs, and analytics | Scope request per regulations and linkable data; do not treat observed data as out-of-scope just because the user didn't type it. |
| User objects to an “unfocused” label | Label may be inferred from inaccurate signals | Provide channel to review source data, correct errors, and re-assess continued label use per applicable rights. |
| User requests account deletion | Data exists in primary store, copies, vendors, inferred outputs | Assess grounds and exceptions, apply scoped workflow with clear evidence. |
| User withdraws consent for an optional purpose | SDK or pipeline may keep collecting after setting change | Sync choice across collection points and recipients; test real effectiveness. |

During product design, assign responsibility for intake and execution, proportionate requester verification, where data resides, and pathways to forward requests to vendors when necessary.

## 12. Privacy by Design: Designing Provided and Observed Data Together

**Privacy by Design** is not merely creating a policy page. It embeds privacy into functional requirements, UX design, APIs, data models, integrations, operations, and end-of-processing.

| Design Question | Provided Data | Observed Data |
| --- | --- | --- |
| **Is it needed?** | Must we ask for phone number when email suffices? | Must we log every click or only completion state? |
| **How granular?** | Need full birth date or just age-eligibility confirmation? | Need GPS or just region, exact timestamp or just day? |
| **What is default?** | Are optional fields clearly distinguished? | Are optional events enabled only under valid conditions? |
| **How explained?** | Do users know why they enter it and how to edit? | Do users know what behaviors are logged and why? |
| **Who can view?** | Which fields do support staff need to see? | Does analytics need individual or aggregate data? |
| **How does it end?** | Do profile data have limits and deletion workflows? | Do events, logs, IDs, and generated data have matching lifecycles? |

### 12.1. Inspecting each entry and observation point

In code review or API design, use this workflow:

1. **List** all form fields, file uploads, headers, cookies, SDKs, events, and logs.
2. **Attach explicit purpose** to each data group; flag fields lacking necessity justification.
3. **Assess identifiability** and linkability across systems.
4. **Design data reduction** at source, in transit, and in reporting stores.
5. **Audit access permissions** and transfers to third parties.
6. **Set retention limits** and end-of-processing workflows for both raw and generated data.
7. **Verify notices, choices, and rights** work accurately in real deployments.

### 12.2. Checking completeness of data flow diagrams

An inventory listing only database fields easily misses:

- HTTP or reverse-proxy logs auto-saving IPs and URLs.
- Analytics SDKs auto-attaching device IDs and browser info.
- Crash reports capturing screen state or user error contents.
- Queues and caches retaining data deleted from the primary DB.
- Dashboards using aggregate datasets yet offering filters that identify an individual.
- Input events used to train models or infer additional attributes.

For reliable design, reconcile **documentation against live runtime**: network requests, event schemas, access rights, exports, and deletion paths.

## 13. Privacy Impact Assessment When Data Sources Are Combined

One data source alone may pose moderate risk; combining sources can sharply elevate identifiability and inference power.

Suppose a learning platform wants to combine:

- Study hours chosen by the user (**provided**).
- Access schedule, lesson duration, and IP (**observed**).
- Predicted focus score (**inferred**).

Using this solely on-device to suggest a study schedule carries very different impact from feeding a “focus” score into scholarship evaluations or employer reports.

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** where appropriate should check:

| Component | Question |
| --- | --- |
| Purpose | Does the feature serve the individual or evaluate them? |
| Data and origin | Which data is provided, observed, inferred, or received from partners? |
| Affected people | Direct learners, people in uploaded files, shared-device users? |
| Scale and sensitivity | How many people, how long kept in detail, could sensitive attributes emerge? |
| Risks | Unexpected tracking, wrong inference, info exposure, stigma, or lost opportunities? |
| Likelihood and severity | Are errors likely; could consequences be severe or hard to reverse? |
| Mitigations | Collect less, lower precision, restrict access, limit purpose, test bias, allow review? |
| Residual risk | After safeguards, what can still cause harm and who accepts/monitors it? |
| Re-review | Have purpose, models, partners, or user groups changed? |

Exact naming, mandatory triggers, procedures, and assessment records depend on specific regulations. Even without a legal mandate for a feature, impact-assessment thinking keeps teams from deciding purely on technical convenience.

## 14. Case Study: Designing a Responsible Learning Platform

### 14.1. Product requirements

The product team wants:

- Learners create profiles and save progress.
- System sends study reminders at suitable times.
- Content team measures completion rates to improve lessons.
- Advisors can reach out to support struggling learners.

The first proposal collects full name, date of birth, home address, phone number, GPS, and every mouse and keyboard action; retains data indefinitely. Analytics wants to send full records to an SDK vendor and generate a “dropout likelihood” label for advisors.

### 14.2. Decomposing needs by data type

| Need | Provided Data Potentially Needed | Observed Data Potentially Needed | Inferred Data Requiring Scrutiny |
| --- | --- | --- | --- |
| Registration | Email or suitable account method; display name if needed | Login times and necessary security info | Anomalous login classification if serving proper security |
| Progress tracking | No extra profile fields strictly needed | Lesson completion status tied to account | Not required |
| Reminders | Preferred study time and contact channel chosen by learner | Notification delivery status for error handling, if needed | Could suggest times, yet prefer direct user choice when sufficient |
| Content analytics | No name/contact details needed in reports | Appropriately aggregated view and completion counts | No individual scores needed merely to measure lesson quality |
| Learner support | Support opt-in and appropriate contact channel | Progress signals at level needed for support | Labels require assessing accuracy, transparency, and misuse risk |

**Assessment:** home address, precise GPS, keystroke logs, or indefinite history are unjustified by the requirements above. Consider removing them before building the system.

### 14.3. Design proposal

1. **Profile:** require minimal fields to operate; clearly mark optional fields' purposes and let users edit via proper workflows.
2. **Progress:** record only events or states needed for learners to continue studying; separate permissions across learners, advisors, and ops.
3. **Reminders:** let learners pick time slots; do not default to precise location or granular behavioral tracking.
4. **Content reports:** build aggregated reports assessing re-identification risk for tiny groups; withhold emails or identities from analytics unless needed.
5. **Support:** use meaningful signals, test for bias, restrict viewers, and provide learner feedback channels; do not treat inferred scores as fact or drive unchecked adverse automated decisions.
6. **Partners:** verify what the SDK actually collects, sends to whom, whether reused, retention limits, rights, and contractual duties.
7. **Lifecycle:** define limits per data group; implement updates/deletion covering event stores, caches, logs, backups, and vendors.

### 14.4. Pre-release checks

- Use a request inspector to reconcile transmitted fields against the inventory table.
- Create a test account providing minimal info and confirm essential features still complete.
- Toggle optional choices and observe whether the SDK actually changes behavior accordingly.
- Test API authorization: content team sees only needed reports, advisors see only support-scoped data.
- Test editing user-provided data; check results across dependent systems.
- Test end-of-processing workflows on provided, observed, and inferred data; note technical limits and justified exceptions.

### 14.5. Post-release review

If product wants to add personalized ads, expand vendor-shared data, retain study history longer, or use “dropout risk” scores to evaluate learners, that is a **change in processing purpose/scope** requiring re-review. An existing field does not automatically legitimize new uses.

## 15. Common Misconceptions

**“Observed data is not personal data because the user didn't enter it.”**  
Identifiability depends on relation to an individual, not who typed the info. Session IDs or access histories can identify indirectly.

**“The user submitted the data, so the organization can use it however it wants.”**  
Specified purpose, valid processing basis, limits, and corresponding obligations are required. Filling a field does not grant unlimited usage rights.

**“Automatic recording means users don't need to know.”**  
Automatic collection still requires assessing transparency and corresponding obligations in the applicable context.

**“No name and email means the data is completely anonymous.”**  
IPs, device IDs, cookies, histories, and data combinations can enable re-identification. Pseudonymity does not automatically equal anonymity.

**“Observed data is always more accurate than user-provided data.”**  
Events can be missing or skewed due to offline study, shared devices, tracking blockers, SDK bugs, or network drops. Inferences from events can also be wrong.

**“Aggregating data when building the dashboard is enough.”**  
Raw event stores, SDKs, logs, and exports may still hold individual-level data. Inspect both before and after the aggregation step.

**“Deleting the profile deletes all user data.”**  
Events, models, exported reports, backups, and partner data may persist. Inspect the entire data flow and justified retention exceptions.

## 16. Practice Exercise

A language-learning app collects:

1. Display name and target language entered by the learner.
2. Audio uploaded by the learner for pronunciation practice.
3. Timestamps of clicking **Start**, **Pause**, lesson re-opens, and connection IP.
4. Device ID generated by an SDK to link sessions.
5. “Speaking confidence” score predicted by a model from audio and practice counts.
6. Average daily study minutes computed from events.
7. Public class leaderboard showing “pronunciation improvement”.

**Questions:**

1. Classify the seven items as provided, observed, inferred, or aggregated/derived data. Can any item span multiple groups depending on context?
2. Identify which items can be personal data and why lacking a full name does not eliminate identifiability.
3. List three privacy risks tied to audio, device ID, and the leaderboard.
4. If the sole purpose is letting learners track **their own** progress, propose data-minimization and viewer-restriction measures.
5. Outline steps to check rights, sharing, retention limits, and deletion when a learner requests account termination.

<details>
<summary>Suggested Answers</summary>

- (1) and (2) are **provided** data; (3) and (4) are **observed/operationally generated identifiers**; (5) is **inferred**; (6) is **derived/aggregated from observations**, potentially still personal data if tied to an account; (7) is **processed and published output** based on results—displaying it should not be treated as an independent origin. Actively uploaded audio can also be automatically analyzed to generate new information.
- Audio can identify via voice or contain third parties, background context, or sensitive info; specific legal classification and duties depend on context and purpose. Device ID links sessions. Leaderboards can expose progress, create pressure, or foster skewed evaluations.
- When the goal is self-tracking only, keep practice history scoped to the account, shorten raw audio retention if unneeded, limit SDKs, use suitable aggregation, and avoid making individual rankings public by default.
- Inspect audio storage, metadata, prediction scores, event stores, caches, backups, analytics systems, external tools, and exported reports; apply rights workflows under applicable legal conditions, limits, and exceptions.

</details>

## 17. Checklist for Design and Review

Before finalizing a feature handling personal data:

- [ ] Classified data as **provided, observed, inferred, and received from third parties**.
- [ ] Examined **directly and indirectly identifying** personal data, including metadata, cookies, and device IDs.
- [ ] Every field/event has a **specific purpose** and is minimized to genuine need.
- [ ] A **valid processing basis** exists and notices accurately reflect real operations.
- [ ] UI clearly explains user-entered fields and system-observed behaviors where needed.
- [ ] User rights and choices have **real technical enforcement**, not merely policy text.
- [ ] Inferred data has quality, bias-risk, and individual-impact assessments.
- [ ] Data flow diagrams exist across app, APIs, logs, SDKs, analytics, and third parties.
- [ ] **Access rights, sharing, and onward use** are controlled by purpose.
- [ ] **Retention periods/criteria** and end-of-processing steps cover raw data, copies, and generated data.
- [ ] Privacy risks have been proportionately assessed, especially for data combinations, inferences, or sensitive info.
- [ ] Tested with **realistic data and live flows** prior to release; an owner is assigned to review changes.

## 18. Summary and Glossary

| Term | Key Meaning |
| --- | --- |
| **Provided data** | Data proactively provided, entered, selected, or uploaded by an individual. |
| **Observed data** | Data recorded from behavior, interactions, devices, sensors, or operations. |
| **Inferred/derived data** | New information aggregated, computed, or inferred from other sources. |
| **Personal data** | Information relating to an identified or identifiable individual, directly or indirectly. |
| **Metadata** | Information describing an event/file/connection that can become personal data in specific contexts. |
| **Data minimization** | Processing only data necessary, relevant, and proportionate to the specified purpose. |
| **Purpose limitation** | Restricting processing activities to specified, permitted purposes. |
| **Privacy by Design / Default** | Embedding privacy from the start and setting defaults to necessary/appropriate scope. |
| **PIA / DPIA** | Methods to assess impacts, risks, and safeguards for privacy/data protection. |

Whenever a system “knows” something about a user, trace it back: **did the person actively tell us, did the system observe it, or did the system infer it?** Then check whether the data is necessary, clearly explained, used strictly for its purpose, shared within proper bounds, and disposed of at the right time. That is the foundation of protecting privacy across the personal data lifecycle.

### Guiding References

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — methodology for managing privacy risk across operations and systems.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — principles for privacy protection and personal data flows.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — an example personal data protection legal framework; applies only within its scope and conditions.

> **Application note:** examples in this lesson illustrate concepts and design choices and do not automatically establish the legal basis for real-world activities. During implementation, verify specific laws, contracts, policies, and obligations applicable to the data subjects, processing activities, locations, and timeframe involved.
