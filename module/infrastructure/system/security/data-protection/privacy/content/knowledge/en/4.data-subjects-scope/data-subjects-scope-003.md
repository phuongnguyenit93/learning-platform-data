# Children and Vulnerable Groups

## 1. Learning objectives

After this lesson, you can:

1. Explain why processing personal data of **children and people in vulnerable circumstances** requires more careful privacy assessment.
2. Identify risks arising from power asymmetry, notice comprehension, service dependency, tracking, profiling, and data sharing.
3. Distinguish age determination, representation verification, and obtaining consent from ensuring substantive interests and privacy.
4. Apply **Privacy by Design** throughout purpose specification, collection, use, transparency, access control, retention, deletion, and rights fulfillment.
5. Build a checklist and privacy impact assessment for a product with users in these groups.

> **Key message:** The same data processing activity can affect different people very differently. For children and people in vulnerable circumstances, good design must minimize data volume and risk from the start, present information understandably, provide genuinely meaningful choices, ensure rights can be exercised safely, and evaluate consequences for affected individuals.

## 2. Properly understanding data subjects and vulnerability

### 2.1. Who is the data subject?

**A data subject** is the individual to whom personal data relates. In a learning app, the student is the subject of assignment, progress, and interaction data; the parent is the subject of account data, contact numbers, and communications with teachers; the teacher is also the subject of work profile data and platform activity. One record can relate to **multiple people** simultaneously.

For example, messages between a student and a parent contain information of both the sender and anyone mentioned. One person having account access does not automatically grant them full authority over all data in the conversation.

### 2.2. “Vulnerable groups” is not a fixed label

In a privacy context, a person may be more easily affected when they have difficulty understanding, controlling, or objecting to how data is processed, or when consequences of data misuse are more severe for them. Vulnerability depends on **context, timing, service type, and relationships between parties**, not solely on a single personal trait.

| Context / person potentially needing heightened protection | Factors increasing risk | Questions to ask |
|---|---|---|
| **Children and adolescents** | Capacity to grasp long-term consequences is still developing; dependence on family, school, or platform | Do children truly understand what data is collected, used, and shared? |
| **Older adults with limited digital support** | May face hard-to-use UIs, scams, or reliance on helpers | Can the user control their choices and rights requests? |
| **Persons with disabilities or accessibility barriers** | Notices, forms, authentication, or support fail to fit accessibility needs | Are there equivalent ways to read, understand, and exercise rights? |
| **People facing language, digital literacy, or connectivity barriers** | Hard-to-understand jargon, confusingly designed choices, lack of access to support | Is information presented in an appropriate language and channel? |
| **Patients or people needing care services** | Dependence on providers; health data can be highly sensitive | Is information collected or shared beyond care needs? |
| **Employees, students, benefit recipients** | Asymmetric power relationships; hard to refuse without fearing loss of benefits | Is the choice genuinely voluntary in this context? |
| **People in crisis, violence, or displacement** | Exposing location, residence, or relationships can cause immediate danger | Does displaying, notifying, or sharing data inadvertently put the person at risk? |

These are **situations requiring examination**, not an assertion that everyone in those groups lacks self-determination capacity. Design must respect dignity, autonomy, support needs, and individual diversity; avoid using the label “vulnerable” to strip away control by default.

### 2.3. Factors that increase impact level

- **Hard to refuse:** Services tied to school, work, healthcare, welfare, or essential needs.
- **Hard to notice:** Users do not know they are being tracked, data is inferred, or sold/transferred to others.
- **Hard to remediate:** Data has become public, copied, or causes lasting harm to reputation, opportunity, and personal safety.
- **Hard to exercise rights:** Users cannot read notices, log into accounts, prove identity via offered methods, or reach support.
- **Linkability:** Academic, health, location, family, and behavioral records are tied together under one identifier.

One person may face multiple factors at once—for example, a teenager with a disability using a learning app on a shared family phone. Factors should not be evaluated in isolation while ignoring their combined impact.

## 3. Why do children require a tailored approach?

### 3.1. Evolving capacity for self-determination

Children need protection suited to their age and maturity, while also having their voice, privacy, and ability to participate in decisions affecting them respected. A long notice full of legal jargon can be hard even for adults, let alone sufficient for children unfamiliar with the consequences of sharing location, photos, or interaction history.

Support needs do not mean children must undergo unlimited surveillance. For instance, continuous location sharing with all family members may be framed as a “safety” feature, yet still requires examining necessity, abuse risk, ability to turn off or limit, and impact on the child's privacy.

### 3.2. Age thresholds and representative roles depend on applicable regulations

Legal systems may set different **age thresholds, information duties, consent conditions, parental/guardian roles, and rights-exercising mechanisms**, depending on where the service is offered, where users live, and the types of activity and data. Do not hardcode a global age threshold or assume every case simply requires a parent's signature.

When designing a product, determine:

1. Which regulations apply to children and the specific processing activity?
2. When can children decide for themselves, when is an authorized representative needed, and when must other factors be combined?
3. Is there an age-verification or representative-status check **proportionate** to risk without excessive collection?
4. Which information must be explained directly to children in suitable language?
5. Might fulfilling a representative's request expose data or endanger the child in conflict-of-interest situations?

**Important:** Verifying a representative, obtaining consent (when required), and processing data appropriately are **three separate tasks**. A nominal confirmation step does not automatically authorize all collection, tracking, or advertising uses.

### 3.3. Privacy needs change as children grow up

Children mature over time and have different privacy needs by age group. A system may need to revisit prior choices, representative access rights, and previously collected data when a user transitions to a new age tier or becomes eligible to self-manage their account under applicable rules.

For example, instead of letting parents by default view every conversation of a user from childhood into adulthood, the system needs a design that reviews viewing permissions, notices, and data management suited to age, safety needs, and legal obligations. Do not assume reaching a certain age milestone automatically requires deleting all data or transferring all rights; decisions must tie to specific data types and rules.

## 4. Specific privacy risks

### 4.1. Tracking, profiling, and inference

Video watch history, academic results, active hours, social interactions, and location can paint a deep portrait of habits, psychology, or family circumstances. Inferences from data can be wrong, biased, or cause lasting effects when used to rank, recommend content, limit opportunities, or target ads.

For example, a learning app labels students “lacking focus” simply because they do assignments late at night. That conclusion may ignore shared devices, network conditions, or family caregiving hours. Storing and sharing inferred labels alongside identity can create risks far beyond the raw data.

### 4.2. Pressuring or manipulative choice design

Interfaces using countdown timers, hard-to-find decline buttons, confusing wording, or rewards in exchange for data can undermine meaningful choice. Children and people facing information barriers may feel this impact more acutely.

For example: a prominent “Agree to share location at all times” button while “Only while using feature” is buried across several settings layers. Such layout can push users into allowing broader processing than actually needed. Proper design provides clear, fair, purpose-aligned choices that are easy to change when rules allow.

### 4.3. Information disclosure increasing real-world harm

Publishing student lists, locations, class schedules, identifiable photos, relatives, or contact info can create risks of harassment, grooming, scams, or stalking. For people experiencing violence, shelter addresses or support worker names can also be especially dangerous if exposed to the wrong person.

**Scenario:** A safety app sends an email saying “Your domestic violence support request has been logged” to an inbox the user shares with someone else. The system may not have been breached, yet the message content and notification channel itself created risk. **Communication channel safety** and user privacy must be examined before sending sensitive notifications.

### 4.4. Discrimination and exclusion

Data about disability, economic status, medical conditions, language, or learning ability can be used to make decisions affecting users. Even when predictive models do not directly use sensitive data, proxy variables like neighborhood, device type, and online hours can still produce unfair impacts.

When designing profiling or automated decisions with significant consequences, evaluate input data, quality, explainability, feedback mechanisms, and impact across groups; do not treat model outputs as certain truth about an individual.

## 5. Scope of data to review

Data of children and vulnerable groups does not consist only of names, birth dates, or health records. **Generated data, inferred data, and data relating to others** must also be reviewed.

| Data category | Examples | Potential impact |
|---|---|---|
| Identity and contact | Full name, portrait photo, phone number, student ID, guardian email | Easy profile linking and locating individuals; unwanted contact |
| Age and family info | Date of birth, age, representative relationship, family address | Identifying children and related members; inferring family circumstances |
| Location, time, schedule | GPS, school location, travel schedule, presence timestamps | Exposing routines and safe locations of users |
| Communication content | Messages, audio recordings, images, support request contents | May disclose info about multiple people, including very private info |
| Behavioral and learning records | Usage duration, learning results, watch history, teacher feedback | Inferences about ability, behavior, emotional state, or personal circumstances |
| Health and support data | Accessibility needs, health conditions, provided accommodations | Risk of stigma, exposing personal conditions, or misuse |
| Technical data | IP, cookies, device ID, advertising ID, logs | Tracking and linking activity even when profile hides full name |
| Inferred results | Risk tiering, ability predictions, behavioral labels | May be inaccurate, hard to contest, and create long-term effects |

**Note:** A piece of data may be non-sensitive in isolation yet become sensitive when combined with identity or context. For instance, “meeting point at 5 PM” in an ordinary app differs from the same detail in a service helping someone find a safe shelter.

## 6. Privacy by Design for children and vulnerable groups

### 6.1. Designing from purpose and actual need

A feature must be evaluated before development: whom does it serve, what benefit does it bring, does it require identifying individuals, is there a lower-data solution, and where will data be stored and transferred? Privacy protection must exist across product requirements, data models, architecture, UI, and operations.

| Need | Potentially excessive collection | Risk-reducing option |
|---|---|---|
| Confirm user is in an eligible age group | Storing ID photos for all accounts | Evaluate proportionate age verification; store only minimal result/status if sufficient |
| Provide personalized practice exercises | Logging every interaction with a persistent ID for multiple purposes | Store only needed progress; restrict analytics and retention periods |
| Ensure students receive class notices | Broadcasting the whole class email/phone list | Use private channels, avoiding exposing recipient lists |
| Support users with disabilities | Requiring detailed medical diagnosis disclosure | Let users pick accessibility features without storing medical causes when unnecessary |
| Provide emergency support | Continuous location tracking at all times | Identify needed data and timing; avoid storing detailed history when inappropriate |

### 6.2. Privacy-protective defaults

For products involving children, defaults should restrict public profiles, contact from strangers, location sharing, behavioral tracking, or unnecessary personalization. Specific levels and options must rest on service type, safety requirements, and applicable regulations.

Helpful design mechanisms:

- Collect only data needed for the feature being used; avoid turning on auxiliary collection right at account creation.
- Restrict profile discoverability, contact info display, and social network linking.
- Notify when a choice expands sharing; avoid making refusal or changing choices difficult.
- Separate data for core functionality from data for statistics, marketing, or research when appropriate.
- Reduce precision, frequency, and retention of location, device, and behavioral data if the task does not need high granularity.

**Privacy by default does not mean turning off all safety functions.** For example, risk-detection or support-contact features may need to process certain data, but must have a specific purpose, bounded scope, clear accountability, and abuse-review mechanisms.

### 6.3. Role-based control, not curiosity-based access

In a learning platform, teachers may need to view learning progress of their assigned class, while marketing staff do not need student lists with detailed behavioral data. Tech support may need system error details, without reading private message contents to fix a UI bug.

Apply **least privilege**, role separation, broad-query restrictions, appropriate access logging, and access reviews when users change classes, leave school, end service relationships, or change representative status. For data carrying high harm risk if disclosed, consider stronger access controls and exception-approval workflows.

## 7. Determining age and representation authority proportionately

### 7.1. Distinguishing tasks

| Task | Question | Risk when done improperly |
|---|---|---|
| **Estimating / determining age group** | Does the service need to know a user's age tier to apply suitable features and protections? | Unnecessarily collecting full birth date or ID docs; misidentifying age |
| **Verifying representative status** | Does the confirming person have authority to represent the child in that activity? | Impersonators gaining access or decision power over the child's data |
| **Managing consent when applicable** | Who has authority to decide, for what purpose, how, and how can it be withdrawn? | Invalid, vague consent or use for out-of-scope purposes |
| **Informing and involving the child** | Is the child given explanations and a suitable channel to express views? | Focusing only on adults while ignoring the child's experience and privacy |
| **Deciding access level** | Which data may the representative view, for how long, and in what context? | Exposing private info or increasing risks to the child |

No single age-verification method fits every service. For example, a general educational content site carries a different risk level than a service processing health data or involving private communications between minors and strangers. Verification methods must be chosen based on risk level and applicable legal requirements.

### 7.2. Do not turn verification into a new collection source

If a service only needs to know a user is within an allowed age group, requiring everyone to upload full ID document photos can create new storage risks. Evaluate age-tier confirmation methods, trusted verification services, or verified tokens following minimization principles, depending on context and regulations.

If processing proof documents is mandatory, restrict fields, authorized viewers, retention period, reuse, and data returned from vendors. Data relating to parents/guardians is also personal data requiring protection, not “free” data merely because it is used to protect children.

### 7.3. Illustrative decision flow, not an age law

```mermaid
flowchart TD
    A[Design data processing feature] --> B{Need to determine age group?}
    B -- No --> C[Avoid collecting age if unneeded]
    B -- Yes --> D[Assess risk level and applicable rules]
    D --> E[Choose minimal age-determination method]
    E --> F{Representative or consent required?}
    F -- Yes --> G[Verify appropriately and manage decision scope]
    F -- No --> H[Apply controls by age group and purpose]
    G --> H
    C --> I[Review transparency, rights, and security]
    H --> I
```

**Do not infer specific age thresholds or permission requirements from the diagram.** The organization must determine actual obligations in the relevant jurisdiction and processing activity. What matters is minimizing data right at verification and revisiting when features, conditions, or age change.

## 8. Transparency, accessibility, and meaningful choice

### 8.1. Layered notices suited to the reader

A long policy document is insufficient if users do not grasp core information. Provide short explanations right at collection points, with links to detailed descriptions when needed. For children, use short sentences, concrete examples, and clear icons; for people with accessibility barriers, support suitable reading and interaction methods.

Example when an app requests location to suggest the nearest study center:

> “The app uses your current location to find the closest study center. You can enter a location manually. We do not need to save location history to display this result.”

Explanations must reflect **how the system actually operates**. If map providers, SDKs, or logs still record IP/location, the product team must evaluate and reflect that accurately in disclosures; never promise “not stored” without verifying the entire flow.

### 8.2. Creating fair choices

- Agree and decline buttons for secondary purposes must be visible, understandable, and operable in line with applicable requirements.
- Do not bundle distinct purposes into a single choice that obscures what the user is permitting.
- Provide easy-to-find paths to view, change choices, and exercise rights under regulations.
- Avoid using pressure, inappropriate rewards, or fear-inducing wording to push data sharing beyond need.
- When decisions significantly affect children or dependents, consider suitable explanations and feedback support.

### 8.3. Accessibility does not mean collecting diagnoses

Allowing larger text, keyboard navigation, screen readers, captions, translations, or alternative authentication helps many people exercise rights. Do not by default demand medical records just to toggle a UI accessibility option that does not require such data.

## 9. Managing the entire data lifecycle

| Stage | Privacy decision | Practical measures |
|---|---|---|
| **Purpose specification** | Does the purpose have clear benefit and proportionality to impact on children/vulnerable groups? | Document purpose, needed data, data-reduction options, and owners |
| **Collection** | Whom is data asked from, who has authority to decide, is there a less intrusive way? | Collect right fields, timing, and user groups; clear notices; proportionate verification |
| **Use and inference** | Is data used to rank, profile, or predict beyond original purpose? | Purpose limitation, restricting data linkage, impact review of inferences |
| **Access** | Who needs to view identifying, sensitive, or private info? | Role-based permissions, access reviews, query and export monitoring |
| **Sharing** | Do partners need personal data, at what granularity, and for how long? | Minimize fields, restrict reuse, vet partners and obligations for requests/incidents |
| **Retention** | Does it need to be kept until adulthood or after service ends? | Purpose/obligation-based periods; reviews, auto-expiry, and copy protection |
| **Deletion / anonymization** | Which data can be deleted or de-identified when no longer needed? | Flow-based deletion, managing logs, analytics stores, backups, and recipient data |
| **Exercising rights** | Can users submit requests safely, accessibly, without exposing info? | Proportionate verification, compliant handling, alternative support when hard to operate |

### 9.1. Sharing data with schools, parents, and partners

Separate the roles: what data does the school need to teach and manage classes? What data does the representative need to fulfill legal responsibilities? What fields does the analytics vendor need for statistics? Do not assume that because data relates to a child, **every party connected to the child has the right to view every record**.

Pay special attention to private communications, counseling info, risk reports, support needs, and conflicts between users and representatives. Design processes to review access, verify requesters, and handle situations where a child's safety is threatened, per appropriate laws and safeguarding procedures.

**Example:** A learning reporting tool sending class-wide aggregated progress charts to admins may suffice for administration. Sending all student private messages, location data, and family profiles to a reporting vendor typically requires separate justification and assessment, and cannot be deemed necessary merely because the partner signed an NDA.

### 9.2. Retention: avoid keeping an entire childhood of data by default

Data can accumulate over years: assignments, photos, class recordings, behavioral evaluations, locations, interaction logs, and representative lists. Long retention increases profile-combining capability and consequences if leaked or misused.

Retention policy design should specify **data category → purpose → retention condition/period → systems/recipients → deletion or de-identification method → owner**. Some records may have to be retained under legal obligations; in such cases limit purpose, access, and period rather than using it as a pretext to keep all data indefinitely.

### 9.3. Deletion and copies

Deleting data from a screen does not guarantee it has vanished from databases, reports, support tools, logs, archives, backups, or vendor systems. Maintain a data flow map and expiry/deletion workflows aligned with technical capabilities and applicable obligations. For periodic backups, protect, restrict use, and prevent deleted data from being unintentionally restored after fulfilling a deletion request.

When an individual transitions to another age tier, changes guardians, leaves school, or stops receiving support, review access permissions, purposes, data needing retention, and request-handling mechanisms.

## 10. Data subject rights and representation scenarios

Depending on applicable rules, data subjects may have rights to be informed, access, rectification, deletion, restriction/objection to processing, consent withdrawal, or other related rights. Which rights apply, conditions, exceptions, and resolution deadlines must be determined under the specific legal regime.

For children or people with representatives, workflows must determine **who is requesting, which rights they may exercise, for which data, and whether limits exist to protect the rights/interests of the person whose data it is**. Do not assume all family members or caregivers share identical viewing rights.

### 10.1. Sufficient verification without creating new risk

If someone requests a copy of health data, sending it to the wrong person is a major risk. Yet forcing everyone to submit full ID photos over insecure email also creates risk. Select proportionate verification methods, prioritize authenticated channels when appropriate, minimize new verification data, and provide alternatives for people with interaction difficulties.

### 10.2. Request handling workflow

```mermaid
flowchart TD
    A[Receive request] --> B[Explain and support accessibility]
    B --> C[Verify requester and representation authority if any]
    C --> D[Classify data, rights, and applicable conditions]
    D --> E{Risk of exposing to wrong person or causing harm?}
    E -- Yes --> F[Escalate to appropriate safeguarding process]
    E -- No --> G[Fulfill request within valid scope]
    F --> G
    G --> H[Respond securely and log handling]
```

The diagram is a sample governance flow. Some situations require holding, partial refusal, or urgent handling under law, safeguarding duties, and stakeholders' interests. Do not fully automate access decisions for data carrying serious harm risk without appropriate review mechanisms.

### 10.3. Multiple subjects' data in the same record

A message, counseling note, or class photo may contain info about multiple people. When answering access/deletion requests, consider the rights and legitimate interests of others; redacting data, splitting sections, or using alternative response methods under applicable rules may be necessary.

## 11. Security and safety must support privacy

Privacy asks **whether data should be processed, for what purpose, and within what boundaries**. Security helps protect confidentiality, integrity, and availability of information permitted to be processed. Both must work together, especially when data could endanger someone if leaked or misused.

Key measures include authentication and role-based access control, appropriate encryption, key management, device and API protection, secure logging, export limits, reviewing stale accounts, and incident detection/response processes. Also restrict logs, avoid logging unnecessary sensitive content, and control even technically privileged personnel.

### 11.1. When safety goals and privacy seem to conflict

For example, a platform wants continuous child location tracking to “protect” them. Clearly evaluate which threat scenario is addressed, what precision and tracking duration are needed, who can view it, whether the mechanism can be abused, whether less intrusive options exist, and when it must stop. More surveillance does not automatically equal more safety.

In some user-protection activities, organizations may need to process sensitive info or emergency contacts under applicable obligations and procedures. However, solutions must be **necessary, proportionate, accountable, and access-restricted**, rather than broadly expanding viewing rights.

### 11.2. Incident response must account for human impact

When signs of a leak involving student data or people in danger appear, incident assessment must examine what content was exposed, identifiability, real-world contact/stalking risk, and safe notification methods. A notice sent over the wrong channel can cause further harm; security, privacy, child-safeguarding, and operations leads must coordinate per scenario.

## 12. Privacy Impact Assessment (PIA/DPIA)

A **Privacy Impact Assessment (PIA)** helps identify and reduce impact on individuals when designing or changing processing activities. Some legal regimes require a **Data Protection Impact Assessment (DPIA)** or equivalent assessment record in certain cases. Naming, mandatory criteria, and timing depend on applicable regulations; do not infer them solely from the system having child users.

When reviewing processing of children's and vulnerable groups' data, ask:

1. **Purpose:** What need does the service solve? Is it essential or hard to refuse?
2. **Subjects:** Who is directly and indirectly affected? Are there children, dependents, people with accessibility barriers, or people facing safety risks?
3. **Scope:** Which fields, precision, frequency, duration are collected; is there sensitive or inferred data?
4. **Rights and transparency:** Can users understand, choose, and exercise rights in practice? Are representative roles appropriate?
5. **Sharing and linking:** Who receives data? Can multiple sources be joined to build personal profiles?
6. **Impact:** If leaked, misused, misclassified, or accessed by the wrong person, what are the concrete consequences?
7. **Alternatives:** Can collection be stopped, processed on-device, reduced in detail, aggregated, or bounded by time or recipients?
8. **Accountability:** Who approves, monitors, measures effectiveness, takes feedback, and reviews upon changes?

### 12.1. Illustrative risk assessment table

| Activity | Expected impact | Risk-reduction solution | Further verification needed |
|---|---|---|---|
| Publishing student photos and names on a leaderboard | May create social pressure and expose data to many people | Prefer private progress; limit audience and purpose | Do users understand and have suitable choices? |
| Collecting continuous precise coordinates | Exposes residence/routines, increases stalking risk | Access only when needed, sufficient precision, short retention | Does data exist in logs, SDKs, or map partners? |
| Inferring “dropout risk” from digital behavior | May mislabel, affecting opportunities and treatment | Check necessity, accuracy, contestability, and oversight | Who uses results and what decisions follow? |
| Sharing personal support files across many roles | Exposes private info and sensitive circumstances | Need-to-know permissions, data masking, access logs | Are there misuse or conflict-of-interest scenarios? |
| Retaining entire interaction history from childhood | Accumulates long-term profile, increasing breach severity | Purpose-based expiry, deletion/de-identification, and periodic review | What do replicas, analytics stores, and vendors still hold? |

The table above is an **example of risk identification**, not a substitute for assessing actual data, impact severity, likelihood, and organizational obligations. Prioritize eliminating or reducing unnecessary processing before relying solely on encryption and permissions.

## 13. Practical scenario: Online learning platform for students

A platform provides lessons, quizzes, messaging with teachers, and progress reports for parents. The product team wants to add an “optimize learning” feature by recording minute-by-minute online time, recognizing emotions via camera, storing location history, and sending the full profile to a third-party analytics tool. The engineering team assures everyone that all data is encrypted.

### 13.1. Issue analysis

**On purpose:** Do lessons and progress reports require camera emotion recognition or detailed location history? If the goal is simply knowing which lessons are hard, could voluntary feedback questions, exercise metrics, or aggregated statistics be used?

**On rights and roles:** Do students understand continuous camera and behavioral capture? Which data may schools, teachers, parents, and partners view? Have representation requirements been evaluated by age, activity, and applicable law?

**On impact:** Emotion prediction can be inaccurate, label learners, and cause discrimination; location and activity schedules can threaten safety if leaked. Camera data may also capture other people appearing in the frame.

**On security:** Encryption is a necessary measure when appropriate, but does not answer whether collecting and sharing that data is necessary, proportionate, and transparent.

### 13.2. Redesigning with Privacy by Design

| Item | More suitable approach | Benefit |
|---|---|---|
| Measuring lesson difficulty | Collect exercise results and short feedback when needed; prefer per-lesson aggregation | Reduces minute-by-minute behavioral monitoring |
| Detecting support needs | Let learners/teachers proactively request support; examine necessity before using cameras | Reduces collection of potentially sensitive data or flawed inferences |
| Progress reports | Report only learning-related info to appropriate roles | Reduces exposure of private content, avoids out-of-purpose linking |
| Analytics partner integration | Send aggregated metrics or de-identified data if purpose is met | Reduces number of parties holding personal info |
| Location | Do not collect if learning features do not need it; if needed, use only at appropriate times | Reduces residence/routine exposure risk |
| Retention | Set separate retention periods for exercises, reports, logs, and support data | Avoids accumulating unnecessary profiles over years |
| Subject rights | Age-appropriate notices, support channels, and suitable representative verification flows | Increases comprehension and practical control |

### 13.3. Example of minimal payload design

Suppose the goal is solely knowing **completion rate per lesson** to adjust content. An event sent to the statistics system can be bounded as follows:

```json
{
  "event": "lesson_finished",
  "lesson_code": "L-028",
  "day": "2026-11-30",
  "count": 1
}
```

To analyze completion counts per lesson, aggregation can happen server-side before sending data externally. Avoid automatically adding full name, birth date, student ID, location, or camera images when the purpose does not need them. Still check IPs, cookies, SDKs, session info, and logs as they can introduce identifiability or tracking despite a minimal payload.

### 13.4. Decision-making workflow

1. Product describes learning outcomes to improve and data genuinely needed to measure them.
2. Privacy/legal specialists identify obligations, rights and representation scope, impact assessments, and notices.
3. Engineers choose architectures that minimize collection, segregate permissions, and bound retention; security reviews threats, logs, and partners.
4. Design tests comprehension and usability for learners, parents, and users with diverse accessibility needs.
5. The organization records decisions, owners, and monitoring methods; reviews again upon new features, partners, or purposes.

**Lesson from the scenario:** For children, evaluate learning needs, psychological impact, privacy, safety, and autonomy together. A “personalization” feature does not prove all collected data is helpful or appropriate.

## 14. Coordinating responsibilities and operational controls

| Role | Common responsibilities |
|---|---|
| **Product / business owners** | Justify need, purpose, and value; consider less intrusive alternatives |
| **UX and accessibility design** | Understandable notices, fair choices, support channels fitting diverse needs |
| **Engineers and architects** | Inventory data flows, minimal collection, data isolation, permissions, retention/deletion, and API protection |
| **Security** | Threat modeling, access controls, appropriate monitoring, and incident response |
| **Privacy / legal / compliance** | Review bases, transparency, subject rights, representation, sharing, and impact assessments |
| **Care / support / user safety** | Receive requests via secure channels, handle sensitive situations, and escalate appropriately |
| **Vendors / partners** | Process only within permitted scope, apply safeguards, and cooperate on requests/deletion/incidents per agreements and law |

No single team can solve the whole problem. Technical permissions, consent text, child-support mechanisms, and impact assessments must align with **how the product actually works**.

### 14.1. Useful tracking metrics

Track the percentage of data fields with clear purposes, number of inventoried sharing flows, configured retention periods, fulfilled rights requests, access reviews, accessibility of privacy experiences, and user-impacting incidents. Do not turn this measurement into an excuse to expand individual tracking; prefer aggregated operational metrics where sufficient.

## 15. Pre-launch feature checklist

- [ ] Have direct and indirect data subjects been identified, including children, representatives, and people who may appear in content?
- [ ] Have vulnerability factors been evaluated situationally, avoiding labeling or assuming users lack decision-making capacity?
- [ ] Are purposes and collected fields justified as necessary, with de-identification or non-collection options considered where possible?
- [ ] Have applicable rules for age, representation authority, processing basis, and consent mechanisms (when needed) been identified?
- [ ] Is the age/representation verification method proportionate to risk without creating an excessive data store?
- [ ] Are notices clear, understandable, offering accessible alternatives and user-appropriate choices?
- [ ] Have defaults for public profiles, location, tracking, connections, and sharing been evaluated in users' interests?
- [ ] Have inferred data, profiling, and automated decisions been reviewed for necessity, accuracy, and impact?
- [ ] Is access by teachers, caregivers, parents, employees, and partners scoped by role and context?
- [ ] Have logs, devices, SDKs, analytics systems, backups, and recipients been checked to prevent unexpected data flows?
- [ ] Are there suitable retention/deletion schedules and handling plans when users change age, roles, or end service?
- [ ] Are there rights-fulfillment workflows and safe support channels, even when requesters or representatives have conflicts of interest?
- [ ] Have privacy impact assessments and necessary obligations been reviewed before release or feature expansion?
- [ ] Are there owners, incident reporting flows, affected-person protection plans, and post-launch review schedules?

## 16. Common misconceptions

**“With parental consent, any data about children can be collected.”** Incorrect. Appropriateness also requires evaluating purpose, necessity, scope, transparency, security, and other legal requirements; representation and consent conditions vary by applicable regime.

**“Knowing the exact age is always better.”** Incorrect. Many features only need an age tier or eligibility status, so keeping birth dates or ID photos may exceed need.

**“Older adults or people with disabilities cannot make decisions about their own data.”** Incorrect. Vulnerability depends on context and real barriers. Accessibility support must respect individual autonomy and dignity.

**“Replacing a name with a student ID makes data anonymous.”** Incorrect if the ID can be traced back to identity or joined with learning records, behavior, and family info.

**“More surveillance protects children better.”** Not necessarily. Excessive monitoring can create new risks; safety need, proportionality, and usage limits must be demonstrated.

**“Only sensitive data causes danger.”** Incorrect. Names, class schedules, locations, and family ties can create severe risks in certain circumstances when combined.

**“A complete legal notice means users understand.”** Incorrect. Presentation must suit age, language, and accessibility, alongside meaningful choice design.

**“Encryption guarantees privacy.”** Incorrect. Encryption does not fix excessive collection, misuse, overly granular profiling, or unbounded sharing.

## 17. Self-check questions

1. Why should the same notice and verification method not be used for young children, teenagers, and adults across all features?
2. A product demands ID photos from all students just to categorize content by age group. What would you ask before approving this design?
3. When a parent requests all private messages between a student and a counselor/support worker, what factors must be evaluated before granting access?
4. Why can location data or class schedules be dangerous even when not categorized as health or biometric data?
5. A learning platform wants to use cameras to infer emotions. Name three ways to reduce collection or impact before discussing encryption.
6. How can people facing language barriers or disabilities exercise privacy rights without having to disclose unnecessary extra sensitive data?

**Answer guidance:** (1) Comprehension, representation rights, autonomy needs, and risks differ; legal conditions may also differ. (2) Actual purpose, risk level, legal obligations, and options to only determine age tier or eligibility status. (3) Requester identity, authority, content type, student's/stakeholders' rights and interests, risk of harm, and applicable rules. (4) They can expose residence, schedules, and create stalking risk. (5) Collect voluntary feedback, use exercise results, aggregated stats, process only at needed moments, or drop the feature if necessity cannot be shown. (6) Accessible UI, plain-language notices, translations/support channels, alternative authentication, and proportionate assistance.

## 18. Key takeaways

- **Vulnerability is a matter of context, power relations, and impact**, not a fixed label to restrict a group's rights.
- **Children need heightened protection and respect for their voice commensurate with their development.** Age thresholds, representation rights, and consent conditions must be determined under applicable regulations.
- **Privacy by Design** starts by asking whether data genuinely needs to be collected, before choosing collection level, explanation methods, access rights, sharing, and security controls.
- **Valid sharing, bounded retention, properly scoped deletion, and safe rights responses** are lifecycle-wide tasks, especially critical for data capable of causing long-term harm.
- **Privacy impact assessments** must consider the real circumstances of affected people, including inferred data, potential conflicts of interest, and less intrusive processing alternatives.
