# Processing to Protect Vital Interests

## 1. What Are Vital Interests in Privacy Protection?

In personal data protection, **vital interests** refer to interests of life-or-death importance to a human being, typically **human life and physical health**. A processing activity may be necessary to protect that person or another person facing a serious threat—such as providing contact details and minimal medical status to emergency responders during a critical incident.

Within the **Lawful Basis for Processing** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, **Processing to Protect Vital Interests** helps learners determine **when protecting human safety can serve as a lawful basis for a data processing activity**, and why this basis must be interpreted narrowly. Protecting people does not authorize an organization to collect, analyze, share, or retain arbitrary information without limits.

This topic connects directly to the entire privacy lifecycle: purpose specification; data minimization; transparent notices; **Privacy by Design**; sensitive data handling; sharing along the controller–processor chain; retention and deletion; exercising rights; and privacy impact assessments.

Upon completing this lesson, learners will be able to:

1. Explain the meaning of **vital interests** and distinguish it from **legitimate interests** or an organization's vital commercial interests.
2. Assess the **necessity, urgency, proportionality, and processing scope** of a scenario involving protecting life or health.
3. Distinguish the basis for processing ordinary personal data from **additional conditions** when data falls into special/sensitive categories.
4. Build decision-making, evidence recording, and cross-party coordination workflows for emergency situations.
5. Design systems enabling use or sharing of **the right data, with the right recipient, at the right time**, followed by stopping, reviewing, and managing data lifecycle.
6. Identify cases that **fail to qualify** for invoking vital interests, even when business goals seem important.
7. Apply this knowledge to an online learning platform and learner-related scenarios.

> **Legal boundary:** Terminology, scope, and applicability conditions differ across legal frameworks. The EU's GDPR provides a **vital interests** basis in Article 6(1)(d); processing special categories of data carries dedicated requirements under Article 9. Vietnamese law also regulates scenarios involving protecting life and health in defined situations. In real deployment, verify **currently effective texts, definitions, conditions, and corresponding obligations where processing is regulated**. Never treat one statute's wording as the default rule for every other law.

## 2. Nature of the Vital Interests Basis

### 2.1. The Protected Subject Is a Human Being

This basis focuses on the life-or-death interests of **the data subject or another natural person**. For example, a classroom coordinator may need to share the location and situation details of an injured attendee with paramedics to protect that person. Processing may also be carried out to protect a **third party**, provided applicable legal conditions are met.

Do not equate an individual's vital interests with:

- Revenue or conversion-rate growth targets.
- Preventing customer churn.
- Protecting brand value, reputation, or market share.
- Operational convenience or lacking time to finish a consent UI.
- Ensuring a feature launches on schedule.
- Profiling users to predict marketing opportunities.

Such goals may rely on other lawful bases if legally permitted, yet **never automatically become vital interests in the sense of protecting human life/health**.

### 2.2. Process Only What Is Genuinely Necessary

The key factor is **necessity**: without processing that specific information, the ability to protect the vital interest would be materially impaired. Consider less intrusive alternatives that remain sufficiently effective in context.

For instance, if a learner collapses during a hands-on workshop, paramedics need **location, observed condition, and relevant emergency contact details**. They generally do not need the learner's entire grade history, list of viewed courses, ad behavior, or search history.

In other words, the vital interests basis not only answers **"why can we process?"**, but also ties to **"exact which data and within what scope is processing necessary?"**.

### 2.3. Scenarios Need Not Wait Until Every System Fails

Do not assume processing is only considered after proof that harm has already occurred. Responding to or preventing a **serious and factually grounded threat** may also relate to vital interests. However, a vague prediction, unreliable inference, or distant preventive aim does not justify expanding data scope.

Decisions must rest on severity and immediacy of the threat, usefulness of the data, context, time limits, and specific statutory conditions.

## 3. Distinguishing Vital Interests, Legitimate Interests, and Consent

Several terms sound linguistically similar yet differ significantly in law.

| Concept | Core Question | Illustrative Example | What Not to Infer |
| --- | --- | --- | --- |
| **Vital interests** | Is processing needed to protect a human being's life-or-death interests? | Providing needed info to emergency responders in a critical incident | Does not cover every important business interest |
| **Legitimate interests** | Does the processor/controller or third party have a legitimate interest weighable against individual rights under the applicable framework? | Certain security, anti-fraud, or service governance activities when conditions are met | Not synonymous with "vital interests"; requires balancing test where mandated |
| **Consent** | Is there a valid, freely given, specific, informed choice expressed under applicable conditions? | Learner proactively enables an optional feature | Consent is not the solution for all situations, especially when the person lacks capacity to choose |
| **Contract performance** | Is processing needed to fulfill specific contractual duties with the individual? | Saving progress to deliver an online learning service | Does not permit unrelated analytics or sharing |
| **Legal obligation** | Is there a rule obligating the party to process data? | A reporting duty specified in statute | Cannot label an internal procedure a legal obligation |
| **Public task / official authority** | Does the activity serve a public task under statutory conditions? | Certain public health activities prescribed by law | Does not automatically apply to private companies |

The table only provides orientation and does not mean every basis exists or shares identical conditions across countries.

### 3.1. The Same Data May Serve Multiple Purposes

For example, a learner's contact phone number is used to:

- Verify the account.
- Send class schedule reminders.
- Contact family during a medical emergency.
- Send advertisements.
- Analyze service usage trends.

These are **activities with distinct purposes**. If a life-saving emergency arises, it must not serve as justification for the remaining activities. Each purpose requires independent assessment of basis/conditions, notice, rights, and retention limits.

### 3.2. Do Not Change Bases to "Legitimize" Past Conduct

A feature continuously collecting health data for advertising cannot be retroactively legitimized simply by renaming the purpose to "protecting user health." Records of basis and purpose must reflect **actual activities**, not post-complaint relabeling.

## 4. GDPR Example: Two Layers of Conditions to Distinguish

GDPR is a helpful example because it separates identifying a **general processing basis** from conditions governing **special categories of data**.

### 4.1. Article 6(1)(d): Vital Interests

GDPR Article 6(1)(d) covers cases where processing is **necessary in order to protect the vital interests of the data subject or of another natural person**. This is one of the lawful bases for processing personal data within GDPR scope.

Key points to remember:

- Must prove the **necessity** of the specific processing.
- The interest relates to **a natural person**, not merely commercial interests of the organization.
- Check whether a more appropriate basis exists in actual circumstances. GDPR Recital 46 notes that vital interests should in principle only be relied upon where processing cannot be manifestly based on another legal basis.
- One need not wait until an individual loses capacity to consent before considering Article 6(1)(d). The condition of inability to give consent is articulated specifically in a separate exception for special category data.

**Note on phrasing:** Recital 46 helps interpret the basis's scope; do not turn this observation into a mechanical rule requiring attempts and rejections of all other bases before calling an ambulance. In emergencies, organizations need pre-prepared workflows enabling rapid, reasonable, and documented judgment.

### 4.2. Article 9(2)(c): Special Categories of Data

For **special categories of personal data** under GDPR, Article 9 sets additional safeguards. A condition under **Article 9(2)(c)** may apply when:

1. Processing is **necessary** to protect the vital interests of the data subject or another natural person; and
2. The data subject is **physically or legally incapable of giving consent**.

Consequently, **one cannot merely cite Article 6(1)(d) and assume any health or biometric information is lawfully processed**. When data is a special category within GDPR scope, both an Article 6 basis and an appropriate Article 9(2) condition—potentially another condition depending on circumstances and relevant law—must be assessed together.

Example: a learner is unconscious and paramedics need an essential health detail already on file. The organization must examine necessity and statutory conditions, where **incapacity to give consent** is particularly critical if relying on Article 9(2)(c).

### 4.3. Non-Article 9 Data Still Requires Protection

Email, phone numbers, IP addresses, or location do not automatically qualify as **special categories** under GDPR Article 9. However, they are still personal data, and detailed location history can pose severe risk. Evaluate the full **purpose, necessity, safeguards, rights, and linking/inference potential**.

### 4.4. Do Not Copy GDPR Rules Verbatim Everywhere

Vietnamese law has its own classification of personal data and dedicated provisions for processing in situations protecting life/health. Elements such as **emergencies, decision authority, proving necessity, notice duties, processing records, and party accountability** must be checked against currently effective texts. Do not infer that meeting GDPR Articles 6/9 satisfies every obligation in Vietnam or other countries.

## 5. Framework for Reviewing a Vital Interests Scenario

Not every "seemingly important" scenario belongs in an emergency flow. A practical review framework comprises six layers.

### 5.1. Layer 1: Threat to Whom?

- Who shows signs of a threat to life or serious harm to health?
- Is any third party in danger?
- Is the threat identified from real events and credible sources, or mere speculation?
- Does the situation carry an actual time constraint?

**Insufficient:** "We want to boost active learner rates to protect their career futures." That may be a worthwhile educational goal, yet not automatically a vital interests situation.

### 5.2. Layer 2: How Does Data Help Protect?

- Is location or contact info needed for responders to arrive?
- Is specific medical info needed to avoid improper treatment?
- Is passing details to a guardian or emergency contact needed?
- Without that information, how is rescue action impaired?

A field might be helpful yet **not vital**. For example, full course history is unnecessary for locating an injured person.

### 5.3. Layer 3: Are Less Intrusive Options Available?

Consider:

- Using current location instead of months of GPS history.
- Providing essential action guidance rather than full medical records.
- Calling emergency services with a situational description instead of exporting the entire account profile.
- Sending details directly to an authorized specialist contact rather than posting in a broad chat channel.
- Sharing only content required to resolve the emergency, omitting marketing/analytics data.

In time-critical emergencies, do not turn documentation requirements into barriers delaying rescue. Pre-prepared procedures enable both rapid action and data bounding.

### 5.4. Layer 4: Which Legal Conditions Apply?

Check:

- Is there a lawful basis for the personal data processing activity?
- If special/sensitive data is involved, are there **additional conditions**?
- Is the person capable of consenting or not, and how does that matter for the invoked provision?
- Does transferring to paramedics, relatives, vendors, or competent authorities have an appropriate basis/condition?
- Are there dedicated documentation, notice, or processing limit obligations under applicable law?

### 5.5. Layer 5: Who May Do What?

Define **who has authority to activate**, **who executes actions**, **recipients**, and **post-incident auditors**. An "emergency administrator" role must not freely query any user without concrete cause.

### 5.6. Layer 6: When to Stop and Review?

- Has the incident been handed off to specialists or competent authorities?
- When must special access cease?
- Have temporary permissions and shared links been revoked?
- Is temporary data or exported output handled under valid policies/exceptions?
- Should the data subject be notified or responded to when appropriate and safe?
- Who verifies the activity is not reused for other purposes?

## 6. Emergency Decision Flowchart

~~~mermaid
flowchart TD
    A[Serious threat to a human being detected] --> B[Prioritize contacting appropriate emergency responders]
    B --> C{Is personal data genuinely needed for response?}
    C -->|No| D[Do not collect or share unnecessary data]
    C -->|Yes| E[Identify purpose, subject, and minimum data]
    E --> F[Check basis and conditions under applicable law]
    F --> G{Conditions met and proper authority?}
    G -->|Unclear| H[Escalate to specialist contact per emergency workflow]
    H --> F
    G -->|Yes| I[Share only with parties needed to protect the person]
    I --> J[Record minimal audit trail and protect info]
    J --> K[Halt special access/sharing when need ends]
    K --> L[Post-audit, retention/deletion, and handle rights appropriately]
~~~

**Operational note:** This diagram is not meant to replace calling emergency services or following responder instructions. For immediate threats, contacting emergency services and following established safety protocols come first; recording and review must never introduce unnecessary delay in life-saving action.

## 7. Scenarios That May Qualify

### 7.1. Learner Loses Consciousness at a Hands-On Session

A learner suddenly faints in a training room. Support staff need to provide **room location, condition description, emergency contact info if available, and genuinely necessary relevant details** to emergency responders.

**Scope to consider:** location, time, sufficient identification to prevent misidentifying the person, and emergency-relevant data. **Not needed by default:** full learning records, marketing emails, click history, or months of stored surveillance video.

If records include health information, apply corresponding legal supplemental conditions. Do not assume all support staff may read full medical files.

### 7.2. Direct Threat to Another Person's Life

In situations with credible signs of serious, immediate danger to others, an organization may need to share appropriate information with competent authorities/units to protect people, per applicable law and procedures.

This **does not mean** an organization can build a system tracking all learners indefinitely merely against an unspecified possibility. Distinguish **responding to a specific threat** from **mass preventive surveillance**.

### 7.3. Contacting a Guardian or Emergency Contact

A child experiences a serious medical event during an educational activity. The organizer may need to contact paramedics and appropriate responsible persons. The necessity of sharing a contact number differs from dropping the child's entire profile into a broad coordination chat group.

Note specific requirements for children's data, guardians, and legal representatives under each legal framework.

### 7.4. Natural Disasters or Special Humanitarian Events

Needs may arise to process minimal information for search, rescue, emergency care, or assisting endangered persons—for example, a list of people stranded at a site and details helping rescue teams locate them.

GDPR Recital 46 mentions situations potentially involving monitoring epidemics, humanitarian emergencies, natural disasters, or man-made disasters. However, do not treat all processing for "public health" or research as automatically belonging under vital interests; assess appropriate bases/conditions and specialized rules.

## 8. Scenarios Where Vital Interests Should Not Be Invoked

| Proposal | Why Not a Typical Case | Assessment Direction |
| --- | --- | --- |
| Log every learner's location every minute "just in case" | Continuous tracking lacking concrete threat or necessity | Consider event-based response, contact info, and safety workflows |
| Use course history to infer medical diagnoses | Uncertain predictions, stigma risk, fails to prove vital threat | Separately assess purpose, accuracy, sensitive data rules, and impact |
| Send individual profiles for health ads | Commercial purpose, not direct rescue | Examine other lawful bases and purpose limits if any |
| Retain all learners' medical info indefinitely | Fails to prove data minimization and retention limits | Determine genuinely needed data, retention schedule, and exceptions |
| Share list of ill persons company-wide | Overbroad recipients beyond response needs | Provide only needed info to assigned personnel |
| Use emergency data to train general models | Secondary purpose distinct from initial rescue | Assess independently; process only with suitable basis/conditions |
| Treat every service outage as life-threatening | Routine learning platform downtime does not inherently pose mortal risk | Assess real human impact and basis for data processing |
| Use vital interests because obtaining consent takes time | Procedural convenience does not satisfy conditions | Prepare suitable bases and workflows by design |

An activity may be socially beneficial or generally support safety while still **failing to meet the conditions** of this specific basis.

## 9. Privacy by Design for Emergency Workflows

**Designing privacy in from the start** prevents two extremes: either systems fail to support timely rescue, or any employee can access full data by clicking "emergency."

### 9.1. Minimal Data Design

An "emergency contact" feature should consider only genuinely relevant fields:

| Need | Potentially Needed Info | Avoid by Default |
| --- | --- | --- |
| Identify person in distress | ID/name sufficient to distinguish the person in context | Full learning activity history |
| Identify response location | Specific incident location | Long-term GPS history |
| Reach the right contact | Properly provided emergency contact number | Entire contact book or marketing lists |
| Relay info to responders | Observed signs, essential medical info when justified | Full medical history or private messages |
| Coordinate internally | Incident ID, handoff status, assigned owner | Broadcasting name, photo, and condition on wide dashboards |

A free-text "health condition" field can encourage entering unnecessary info. Unless needed for normal operations, avoid pre-collecting it or let users provide specific support details under proper conditions.

### 9.2. Restrictive Defaults

- Do not pre-enable continuous location tracking merely because an emergency feature exists.
- Do not allow general staff to view emergency files of all learners.
- Do not dump medical data into logs, analytics, tickets, or test environments unnecessarily.
- Do not automatically broadcast incident details to unrelated partners or relatives.
- Do not use data collected during rescue for behavioral analytics or marketing.

### 9.3. Collect Only When a Valid Situation or Need Exists

For highly intrusive data like precise location, design **event-triggered** collection when the user requests assistance or when a situation is verified within a workflow. Actual needs may differ from dedicated health wearables or emergency alert services; each system must assess its own purpose, legal conditions, and impact.

## 10. Emergency Access Controls and Break-Glass Mechanisms

**Break-glass access** enables exceptional access in emergencies when normal permissions are insufficient. This mechanism must be both **fast** and **accountable**.

### 10.1. Recommended Components

1. **Accessor identification:** individually authenticated accounts; avoid shared passwords.
2. **Valid role:** personnel assigned response duties or incident handlers.
3. **Specific purpose:** incident ID, threat type, and reason access is required.
4. **Narrow scope:** only relevant records and strictly needed fields.
5. **Time limit:** special privileges expire when the emergency ends or at a preset timeout.
6. **Minimal yet sufficient logging:** who, when, which record, which action, incident reference.
7. **Post-incident audit:** verify proper purpose usage, address abuse, restore normal permissions.
8. **Anomaly alerting:** alert on broad, repeated, or unlinked access.

### 10.2. Sample Authorization Rule

~~~text
Emergency access request:
    actor must be authenticated
    actor must hold an authorized response role
    an actual incident requiring handling must exist
    essential record and data categories must be specified
    system grants minimal, time-bounded access
    system records access evidence at necessary level
    post-incident: revoke access and audit
~~~

This is a **principles model**, not code replacing legal condition assessment. If an operation expands beyond scope, provide an approval or coordination mechanism without delaying rescue.

### 10.3. Emergency Logs Also Need Protection

Audit logs of break-glass actions may contain personal identifiers, record IDs, or incident descriptions. Never write raw medical contents or intimate details into logs just to prove access. Enforce access controls, integrity protection, and retention schedules per purpose/obligation.

## 11. Sharing with Paramedics, Family, and Third Parties

During an emergency, data sharing often happens rapidly, yet must still target **the right recipient and right purpose**.

### 11.1. Who Needs to Receive?

- Emergency medical units or appropriate specialist authorities.
- Personnel directly coordinating on-site.
- Emergency contacts or responsible persons when appropriate.
- Technical support vendors if they genuinely need to process data per task and instructions.

Not by default:

- Every employee in the organization.
- All participants in the class.
- Analytics or advertising vendors.
- Broad chat channels whose members lack response roles.
- Commercial partners with no role in the incident.

### 11.2. Sharing Necessary Details Does Not Mean Transferring Full Profiles

For instance, contacting paramedics may require saying "learner in room B2, unconscious, needs immediate aid," without attaching a list of all courses, grades, or admissions files.

Distinguish **actionable output** from **source data**. Often organizers only need to know "escort learner to medical room per instructions," without detailed medical diagnoses.

### 11.3. Questions Before Transmission

| Question | Example Check |
| --- | --- |
| Does the recipient have actual authority and duty? | Verified emergency response contact |
| Are specific fields needed? | Location, sufficient ID, emergency symptoms |
| Is the channel appropriate for the context? | Phone/dedicated hotline or suitable secure system |
| Is there risk of misdelivery or over-broadcasting? | Recipient list, chat group permissions |
| Might the recipient use data for other purposes? | Strictly emergency response per role and applicable law |
| Where did data travel after sending? | Tickets, files, vendor systems, call recordings |
| When ended, how are copies and access handled? | Revoke links, delete/restrict per policy |

In emergencies, normal communication channels may be constrained. Pre-prepared procedures should establish proper channels to avoid ad-hoc workarounds mid-response.

## 12. Controller, Processor, and Real-World Accountability

An educational organization may act as **controller** for learner records. Hosting providers, LMS platforms, or notification services may act as **processors** for processing on behalf under instructions; roles must be determined by actual facts and applicable law.

| Role | Responsibilities to Clarify in Scenario |
| --- | --- |
| Data subject | Person whose data is involved; rights and interests protected by law |
| Controller | Determines purpose, basis/conditions, scope, recipients, workflows, and accountability |
| Processor | Executes assigned tasks, supports emergency actions, protects data per valid obligations/instructions |
| Subprocessor | Participates only in permitted scope under corresponding bindings |
| Independent recipient | May hold separate duties and obligations; assess receiving role/basis |
| Response team, on-site staff | Need task-aligned info channels and access; must not self-expand purposes |

**Data Processing Agreements (DPAs)** and SOPs should anticipate emergency support needs: contact channels, authorized requesters, security, response SLAs, and logging duties. One cannot rely on a line saying "processor will assist when needed" if UIs or APIs do not support rapid scoped action.

A processor may also carry **direct statutory duties** in specific scenarios; do not infer all processing is permitted merely because the controller issued an instruction. Verify effective regulations and applicable terms.

## 13. Pre-Collecting Emergency Contact Data: Benefits and Limits

Many platforms ask learners for an **emergency contact** at signup. This is **collection prior to any incident**, distinct from **using data once an emergency occurs**.

Evaluate independently:

- Is collecting contact details truly needed for a purely online learning service?
- Do learning activities involve physical attendance, equipment handling, or relevant risks?
- Under which mechanism and notice is a third party's contact info provided?
- Can this field be offered as an **optional or context-driven** feature rather than mandatory for all learners?
- Which staff may view contact numbers? Are they ever used for marketing?
- How is contact info reviewed, updated, or deleted when purpose ends or accounts close?

**Do not infer:** because a phone number might be needed in an emergency, pre-collecting full medical charts, GPS, or contact lists from every learner is automatically lawful. Initial collection basis and emergency-use basis must be assessed per concrete activity.

## 14. Scenarios Involving Health Data and Special Categories

### 14.1. Why Health Data Requires Additional Conditions

Health information can heavily affect privacy, reputation, educational opportunities, or discrimination risks. In several frameworks, it is sensitive or special category data governed by dedicated conditions.

**Example:** A learner is unconscious and the system holds an allergy alert relevant to emergency care. Providing minimal info to medical responders may be necessary, yet the organization must check legal conditions matching the data category, recipient, and learner status—not merely cite "good intentions."

### 14.2. Never Infer Illnesses from Browsing History

An analytics system sees a learner reading many mental health articles and tags them "likely ill." That label may be wrong and cause harm if used for decisions or shared.

Merely relating to health does not imply an **immediate threat to life**. Do not build "automated emergency triggers" on weak inferences or surveil learners broadly while citing vital interests. Evaluate necessity, reliability, consequences, basis, sensitive data conditions, human oversight, and less intrusive support options.

### 14.3. Persons Facing Difficulty Making Choices

An emergency may leave an individual unconscious or unable to express intent. **Inability to consent is not an unlimited processing license.** Assess genuinely needed data level, response purpose, and corresponding legal conditions.

Once the person regains capacity to receive information, review transparency duties, rights handling, and next steps under applicable law—never assume the organization can keep data forever simply because an emergency occurred.

## 15. Children and Vulnerable Persons

Where learners are children or require special support, certain processing decisions also involve rules on **age, legal representatives, heightened protection, and suitable communication methods**.

Example: a child has a medical incident at an in-person session. Staff may need to coordinate with paramedics and an appropriate guardian. This does not turn every piece of a child's data into "special data" under every law, yet **vulnerable subject status** must factor into risk assessment and sharing scope.

Prepare:

- Procedures to contact guardians appropriately without delaying rescue.
- Minimal-access contact lists.
- Guidance forbidding posting photos, diagnoses, or private child details in unnecessary channels.
- Retention and deletion procedures for incident files.
- Handling requests from children or representatives per law and practical context.

## 16. Transparency During and After an Incident

During an urgent incident, delivering full pre-processing notice may be infeasible. Nonetheless, **transparency remains an obligation to evaluate**, depending on law, exceptions, and context.

### 16.1. Prepare Notices by Design

A service with emergency response scenarios can explain in its privacy notice:

- Categories of data that may be used to handle severe safety incidents.
- Functional recipients, such as emergency responders or emergency contacts.
- Purpose, processing conditions, and scope limits.
- How data is retained, protected, and how rights work under law.

Avoid overly broad wording like "we reserve the right to use any data if deemed necessary." An accurate notice only has value if the system genuinely bounds operations.

### 16.2. Once the Incident Stabilizes

The responsible team should check:

1. Must the individual be informed of data used/shared under applicable law?
2. Do valid exceptions apply regarding timing, scope, or form of notice?
3. Must any recipients confirm halting processing or returning/deleting data?
4. Did systems generate secondary data like recordings, access logs, photos, or tickets?
5. Which rights can the individual exercise over incident data and info?

Do not issue identical blanket promises if laws prescribe exceptions or limits regarding safety and security.

## 17. Exercising Data Subject Rights

Data used to protect vital interests **does not lose all rights protections**. Depending on the applicable framework, individuals may have rights to be informed, access, rectification, erasure, restriction, objection, or others with corresponding limits/exceptions.

An access request may ask: "During the incident on that day, who viewed my record and what info was shared?"

To answer with evidence, the organization needs **appropriate processing traces** without sprawling copies of sensitive data. Records can store incident ID, timestamp, data category, recipient role, action, and outcome; sensitive content should be retrieved via authorized channels rather than embedded in general logs.

### 17.1. Deletion Requests After Emergency Response

A learner requests deletion of incident-related data. The organization must distinguish:

- Temporary data whose purpose ended may need deletion.
- Information in operational records kept under a valid obligation if applicable.
- Audit logs may have dedicated security or accountability purposes with separate retention and controls.
- Copies at vendors, tickets, and communication channels must be reviewed.
- Legal exceptions and technical feasibility must be evaluated, recorded, and explained properly.

**Hiding an item in the UI does not equal deletion.** Nor should one promise "immediate deletion of all info" when part of a record must be validly retained; responses must describe exact scope and basis.

## 18. Retention and Deletion: What When the Emergency Ends?

An emergency-response basis only explains why **specific processing operations** may be necessary in context; it does not prove a need to retain data forever.

~~~mermaid
flowchart LR
    A[Threat detected] --> B[Minimal info for response]
    B --> C[Share with right recipients]
    C --> D[Response complete or handed off]
    D --> E[Revoke privileges, halt emergency flow]
    E --> F[Classify retained records vs. temporary data]
    F --> G[Delete, restrict, or keep under valid basis]
    G --> H[Post-audit and evidence]
~~~

| Storage Location | Retention Question |
| --- | --- |
| Learner profile | Which info must remain to run the service or per obligations? |
| Emergency response system | Which data was only needed during the incident, and when deleted? |
| Privileged access audit logs | Which traces are needed for accountability and for how long? |
| Support tickets | Are health details or photos attached? |
| Messaging / chat channels | Are copies of emergency info sitting in broad groups? |
| Vendors | How long do they retain and are there deletion/return confirmations? |
| Backups | What is the copy lifecycle and restore control? |

A proper retention schedule considers **any new purpose, legal obligations, sensitivity, rights, deletion capability, and copies**. Never use "there was an emergency" as justification for unbounded retention.

## 19. Recording Decisions for Accountability Without Obstructing Rescue

In emergencies, responders may lack time to complete lengthy reports. Therefore, design a **two-phase** process:

1. **During response:** record minimal facts needed for execution and traceability, or auto-log securely upon access.
2. **Post-stabilization:** complete the assessment record, data types used, recipients, basis, exceptions, retention decisions, and remediation steps if any.

### 19.1. Decision Log Template

~~~yaml
# Learning template; not a mandatory legal form.
incident_id: emergency-illustration-001
trigger: credible_immediate_threat_to_person
person_at_risk: linked_to_restricted_case_record
purpose: enable_appropriate_emergency_response
processing_necessity: documented_against_actual_need
legal_basis: assessed_under_applicable_law
special_data_condition: separately_assessed_if_relevant
data_used:
  - minimally_required_identity
  - incident_location
  - essential_emergency_details
recipients:
  - verified_emergency_response_contact
authorized_by: approved_emergency_role
access_start: recorded_in_secure_audit
access_end: recorded_and_reviewed
copies_and_deletion: reviewed_against_retention_policy
post_incident_review: required
privacy_notice_and_rights: assessed_after_stabilization
~~~

Fields like **assessed_under_applicable_law** must be populated with **actual conclusions and evidence**. Never leave them as default values and consider the record finished.

### 19.2. Avoid Logging Sensitive Content Into the Audit System Itself

Rather than writing full medical charts into audit logs, log **the category of info accessed, who accessed it, when, record subject reference, and incident basis**. Specialized data should reside only in separately protected systems when genuinely necessary.

## 20. Security Incident Response During Emergency Sharing

An emergency response can trigger secondary risks: misdelivering a file externally, exposing shared links, staff exceeding privileges, or messaging tools retaining copies of sensitive data.

Prepare a response workflow:

1. **Confirm leak scope:** data categories, affected persons, timing, actual recipients.
2. **Stop further exposure:** revoke privileges/links, halt flows, contain copies if possible.
3. **Preserve minimal evidence:** avoid sending full sensitive data to broad investigation channels.
4. **Assess human harm:** stigma, safety threats, fraud, privacy loss, or misuse.
5. **Check notification duties:** timelines, conditions, and contacts under applicable law.
6. **Coordinate with recipients/processors:** demand scope confirmation, controls, deletion, or restriction per appropriate obligations.
7. **Fix root causes:** permissions, recipient verification procedures, notice templates, break-glass UI, temporary data policies.
8. **Post-incident review:** check anomalous access and recurrence risk.

**Sharing data for rescue may be valid yet still suffer a security failure.** Lawful basis and information security are two separate questions; good intentions do not erase prevention and response duties.

## 21. When Should a PIA/DPIA Be Conducted?

A **Privacy Impact Assessment (PIA)** and, where required by frameworks, a **Data Protection Impact Assessment (DPIA)** identify risks to individuals before building processing systems. Emergency workflows must also be designed beforehand rather than waiting for an incident to see where data goes.

Signals requiring close scrutiny:

- Collecting precise location or health data to aid response.
- Processing children's / vulnerable persons' data.
- Privileged access to sensitive records.
- Building continuous monitoring systems to detect unspecified threats.
- Automated analytics predicting self-harm risk or medical conditions.
- Sharing across many vendors or jurisdictions.
- Using cameras, audio, biometrics, or sensitive sensor data.
- Creating emergency databases capable of linking many individuals and long-term records.

### 21.1. Risk Register Template

| Activity | Potential Harm | Recommended Control |
| --- | --- | --- |
| Break-glass rights granted to all staff | Unauthorized access to health records | Restricted roles, incident ID, privilege expiry, post-audit |
| Continuous GPS logging against potential danger | Behavioral tracking, itinerary exposure | Event-triggered collection if sufficient, reduce granularity |
| Pre-collecting full learner medical histories | Unnecessary exposure of sensitive data | Ask minimal support info, verify processing conditions |
| Sharing profiles in broad chat groups | Hard to retract data, excessive viewers | Dedicated response channel and content limits |
| Model tagging medical risk from learning behavior | Misdiagnosis, stigma, unfounded intervention | Verify necessity/reliability, bound inference, separate review |
| Vendor retains data post-incident | Secondary misuse or later breach | Contracts, retention limits, deletion confirmation, monitoring |
| Recording zero audit trail | Difficult to prove proper access or detect abuse | Protected minimal audit metadata |

Good assessments document **harm likelihood, severity, mitigations, residual risk, approver, and verification method**. Avoid introducing mass surveillance merely for an insufficiently grounded hypothetical emergency.

## 22. End-to-End Scenario: Online Class Combined with In-Person Lab

### 22.1. Context

A hypothetical platform **SafeLearn** offers online lessons and on-site labs. The system stores learner names, class IDs, emails, schedules, and some accessibility/support info provided under appropriate conditions. During an in-person lab, staff find a learner **unconscious**.

The operations team proposes:

1. Opening read access to all learner profiles for all instructors.
2. Posting the full health record in the general chat group.
3. Calling emergency services and providing room location, observed state, and genuinely needed info.
4. Emailing marketing so they can track "interest in safety programs."
5. After the incident, keeping the exported profile file on a staff member's personal laptop.

### 22.2. Evaluating the Options

| Proposal | Assessment | Course of Action |
| --- | --- | --- |
| Open all profiles to all instructors | Overbroad scope, untied to task | Case/incident-scoped break-glass with bounded permissions |
| Post full health record to broad chat | Fails to prove necessity or right recipients | Transfer only essential medical info to specialist contacts under suitable conditions |
| Call EMS, provide rescue-sufficient data | Aligns better with protecting human life | Prioritize rescue, verify channel, minimize data |
| Send incident data to marketing | Secondary purpose unrelated to response | Never use vital interests to justify marketing |
| Keep exported file on personal laptop indefinitely | Increases leak risk and violates retention | Retrieve or handle per policy, valid exceptions, and evidence |

### 22.3. Redesigned Workflow

~~~mermaid
flowchart TD
    A[Staff finds learner unconscious] --> B[Prioritize calling emergency services]
    B --> C[Authorized coordinator identifies relevant record]
    C --> D[Minimal incident-scoped access if needed]
    D --> E[Provide location and essential info to responders]
    E --> F[Hand off and confirm end of special access]
    F --> G[Review access logs and generated copies]
    G --> H[Retain, restrict, or delete per basis and policy]
    H --> I[Transparency, rights, and post-audit as applicable]
~~~

### 22.4. Operational Questions

- If the learner cannot confirm identity, which details must be cross-checked to avoid pulling the wrong record?
- If the network goes down, is there a way to contact responders without pre-exporting all data?
- If an employee with emergency privileges views someone else's profile, who detects and handles it?
- If emergency info contains health data, which conditions does applicable law impose?
- If responders ask for a piece of info not on file, may the organization infer it from learning data?
- After the learner recovers, how are transparency duties and requests to view used data handled?

## 23. Emergency Operations Procedure Template

An internal procedure can be structured in three phases.

### Phase A: Pre-Incident Preparation

- Identify emergency types the service may encounter, scope, and involved subjects.
- Review processing bases/conditions under applicable law.
- Design minimal data, permissions, channels, and contacts.
- Build bounded, secure, audited break-glass procedures.
- Map potential vendors/sharing points.
- Drill appropriate scenarios, including offline and misdirected recipients.
- Design post-audit docs, rights workflows, and retention schedules.

### Phase B: Action During Incident

- Prioritize human life safety and contact responders.
- Identify data genuinely needed to help.
- Access/share via appropriate personnel and channels.
- Do not send excess data or open broad unnecessary access.
- Record minimal evidence using pre-prepared mechanisms.

### Phase C: Once Incident Stabilizes

- Halt/revoke emergency privileges.
- Verify who accessed and who received data.
- Handle copies and retention schedules.
- Assess notice obligations, rights, and exceptions.
- Post-audit the process and fix weaknesses.

Procedures must be enforced via **UIs, APIs, permissions, configurations, and tests**—not just a signed document.

## 24. Quick Assessment Checklist

### A. Purpose and Conditions

- [ ] Is there a serious, factually grounded threat to a specific person's or group's life/health?
- [ ] Have individual vital interests been distinguished from business interests?
- [ ] Is the specific data necessary for protective action?
- [ ] Were lower-data alternatives remaining effective for rescue evaluated?
- [ ] Has a lawful basis under applicable law been identified?
- [ ] If sensitive/special data is involved, were dedicated additional conditions checked?
- [ ] Is "unable to consent" not assumed to be a license to process arbitrary info?
- [ ] Is the emergency purpose prevented from reuse in marketing/analytics?

### B. Recipients and Technical Measures

- [ ] Defined authorized activators, accessors, and post-incident auditors?
- [ ] Data scope, individuals, and privilege durations kept minimal?
- [ ] Appropriate, reliable contact channels to responders available?
- [ ] Health info kept out of broad groups?
- [ ] Clear roles/instructions for participating processors and subprocessors?
- [ ] Verifiable audit metadata without duplicating sensitive data?
- [ ] Avoided creating continuous tracking flows merely for a generic fallback scenario?

### C. Termination and Rights

- [ ] Endpoint exists to halt special processing and revoke privileges?
- [ ] Copies reviewed across systems, chats, tickets, exports, and vendors?
- [ ] Retention/deletion policies and handling of valid exceptions in place?
- [ ] Post-incident transparency and rights execution obligations determined?
- [ ] Incident workflow exists for misdelivery or break-glass abuse?
- [ ] Screened need for PIA/DPIA on the processing architecture?
- [ ] Accountable owner and post-audit evidence established?

## 25. Misconceptions to Avoid

| Misconception | Key Reminder |
| --- | --- |
| "Vital interests are important company interests." | Focus is life-or-death interests of human beings. |
| "With vital interests, any available data can be used." | Must prove necessity and limit scope. |
| "Anything health-related can be processed under vital interests." | Health data and purposes require dedicated conditions; not inherently life-threatening. |
| "GDPR Article 6(1)(d) suffices for all special data." | When Article 9 applies, an appropriate Article 9(2) condition is required. |
| "GDPR Article 9(2)(c) is unrelated to consent capacity." | This condition requires the subject to be physically or legally incapable of consenting. |
| "Lack of consent lets us pick vital interests." | Absence of consent does not create a vital interests basis. |
| "To prevent danger, we must track everyone continuously." | Mass surveillance requires separate assessment of necessity, basis, and risk. |
| "Once rescued, notices and rights no longer matter." | Transparency/rights duties and exceptions must be checked under law. |
| "Emergency responders get full records by default." | Share only info genuinely needed for the task. |
| "Because it's an emergency, no logs or audits are needed." | Proportionate traces are needed to detect abuse and demonstrate accountability. |
| "Processed in emergency means keep copies forever." | Retention requires its own purpose and basis where needed. |
| "GDPR compliance covers all rules in Vietnam." | Frameworks differ in definitions and obligations; verify current effective law. |

## 26. Self-Check Questions

**Question 1.** A platform wants to email ads for a first-aid course arguing "this content protects health." Can vital interests be invoked to email all learners?

**Guidance:** Not automatically. This is marketing; marketing basis and conditions must be evaluated separately. Health-related content does not turn advertising into saving lives from imminent danger.

**Question 2.** A learner faints at a hands-on session. Staff call paramedics, providing room location and necessary observed signs. Is this a scenario worth evaluating under vital interests?

**Guidance:** Yes. Must analyze necessity, basis, and conditions under applicable law, especially if special health data is used; do not delay appropriate rescue action.

**Question 3.** Why must GDPR Article 6(1)(d) and Article 9(2)(c) be distinguished?

**Guidance:** Article 6 provides the general processing basis; Article 9 imposes a separate condition regime for special categories of data. Article 9(2)(c) adds the condition regarding the subject's ability to give consent.

**Question 4.** An organization logs every student's GPS every minute across all online sessions to guard against emergencies. Is the vital interests basis automatically met?

**Guidance:** No. Must prove purpose, threat, necessity of continuous tracking, processing conditions, less intrusive solutions, and impact assessment.

**Question 5.** Post-rescue, the system leaves health record access enabled for all support staff for a month. What is the issue?

**Guidance:** Special privileges must be bounded to assigned personnel, data, and duration; must be revoked when need ends and audited.

**Question 6.** A learner asks who viewed their record during the incident. Can the organization say "it was an emergency so no accountability is needed"?

**Guidance:** Not by default. Check duties/rights and exceptions under law; appropriate audit metadata enables accurate responses.

**Question 7.** If emergency data was shared with processors and subprocessors, what should happen post-incident?

**Guidance:** Locate where data exists, processing scope, rights, retention, contractual duties, and return/deletion or restriction options under suitable bases.

**Question 8.** Why is concluding "all medical charts can be processed whenever consent is absent" wrong?

**Guidance:** Data category, context, basis, and special conditions must be concretely evaluated. Absence of consent does not create a vital interests situation.

## 27. Comprehensive Case Study Exercise

**Prompt:** A learning platform offers both online classes and on-site center labs. The system stores email, phone number, schedule, accessibility info, some emergency contacts, and access events. During a lab, Learner A loses consciousness. Operations wants to trigger the assistance workflow, while Product proposes keeping incident data to build a health-risk prediction model across all learners.

Prepare an assessment covering:

1. **Threat and person to protect:** identify specific threat, person in distress, factual details, and rescue steps not to delay.
2. **Lawful basis:** separate response purpose from model-training purpose; cross-check applicable legal conditions, especially health data.
3. **Minimization:** specify exact fields needed for paramedics, emergency contacts, and on-site staff.
4. **Flow diagram:** where data originates, where it goes, who receives it, which vendors participate?
5. **Access control:** break-glass activator role, record scope, privilege expiry, and post-audit.
6. **Transparency and rights:** when and how to inform the learner/representative; rights and exceptions to check.
7. **Retention/deletion:** classify temporary data, incident records, audit logs, and copies in messaging channels/vendors.
8. **PIA/DPIA:** at least three risks to learners; mitigations and residual risk.
9. **Secondary purpose:** explain why the rescue basis does not authorize using data to train health models.
10. **Evidence:** records required to prove proper purpose, met conditions, controls, and reviews.

**Passing criteria:** The plan ensures **timely rescue action** while defining **accurate purpose, basis/conditions, minimal data, recipients, rights, retention limits, and accountability**. Never use the "emergency" label to legitimize continuous tracking, indefinite retention, or expanding purposes into advertising and AI.

## 28. Key Takeaways

**Processing to protect vital interests** highlights situations where personal data must be processed to protect human life-or-death interests, typically life and health. It is not a default basis for commercial gains, convenience, or arbitrary healthcare-related activities.

When evaluating this basis, define **the threat, necessity, legal basis/conditions, data categories, recipients, and termination point**. If sensitive/special data is processed, verify corresponding supplemental conditions. **Privacy by Design** prepares response flows, bounded break-glass access, audit and post-review mechanisms, retention/deletion schedules, and rights execution ahead of time. The ultimate goal is **protecting people in time without expanding data usage beyond what is genuinely necessary**.
