# Data Subject

> **Chapter:** Data Subjects and Scope  
> **Module Scope:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparency, data subject rights, *Privacy by Design*, sharing management, retention, deletion, and privacy impact assessment.  
> **Lesson Objective:** Identify **who the data subject is**, when information relates to an individual, how to distinguish the data subject from data processing parties, and how to bring the individual's perspective into system design.

## 1. Who is the data subject?

**A data subject is the individual to whom personal data relates or refers.** In common data protection frameworks, this is a **natural person** who is identified or identifiable, directly or indirectly, based on information and the processing context. Detailed legal scope, including data about deceased persons and special cases, depends on the applicable regulations; this lesson focuses on individuals in routine processing activities.

This concept answers the question **“Who is the information about or who can it be linked to?”**. It is not synonymous with the data provider, account owner, payer, application user, or the organization holding the data.

For example, someone buys a conference ticket for a colleague. The buyer enters their own email to receive the invoice but enters the colleague's name as the attendee. The system may be processing personal data of **two different data subjects**: the buyer and the attendee. If a support staff member notes that an attendee needs special assistance, that note may also relate to the attendee even though it was not provided directly by them.

Identifying the right data subjects matters because a single record can affect multiple people: who needs to be informed, who may have the right to request access or correction, what access permissions are appropriate, who is affected by retention/sharing, and who must be considered in a privacy impact assessment.

### Expected outcomes after this lesson

After studying, you should be able to:

1. Identify data subjects across registration flows, transactions, logs, behavioral analytics, user-generated content, and third-party data.
2. Explain why nameless data can still be personal data when indirect identification is possible.
3. Distinguish the data subject from the party determining processing purposes, the party processing on behalf of another, authorized representatives, contacts, and account owners.
4. List affected subject groups and their processing touchpoints across the entire data lifecycle.
5. Perform initial design of how to notify, receive, and handle data-related requests without disclosing other people's information.
6. Recognize easily overlooked cases: children's data, employees, job applicants, people in photos, people in emails/documents, and inferred data.

## 2. Identifying data subjects by **linkage**, not by field name

A field that looks merely “technical” can still relate to a person. Depending on the context, personal data can identify directly via full name, identification number, email, or photo; it can also identify indirectly when combined with device, activity history, location, timestamps, account, or information reasonably accessible to the processing party.

| Data or situation | Potential data subject | Why does it need consideration? |
| --- | --- | --- |
| Personal account registration email | User of the email address | An email often links to an identified or identifiable person. |
| Customer code `C-1048` | Corresponding customer | The code contains no name, but a lookup table can identify the person. |
| Cookie or device ID | Person whose behavior is tracked | A persistent identifier combined with data can single out, link, or identify an individual. |
| Course viewing history by account | Learner | The data describes the learner's behavior and preferences, even when system-generated. |
| Lobby CCTV recording | Identifiable people in the footage | Passersby or unregistered visitors can still be data subjects. |
| CV received by a recruiting company | Candidate; possibly also referrer | CVs and interview notes reflect individuals; referrer information also needs consideration. |
| Proxy purchase order | Buyer and recipient | Recipient's address and phone number relate to a person who did not directly interact. |
| Work email `ten@congty.example` | Employee using the email | Information tied to an organization can still identify an individual. |
| Summary table “120 registrations/month” | Not necessarily still identifying individuals from this table | Must assess aggregation method, group size, and linkability with other data. |
| Prediction data “high churn risk” tied to account ID | Person assigned the prediction label | Inferred data can also relate to an individual, even when the label is model-generated. |

**Having no name does not mean there is no personal data.** Conversely, not all information is personal data in every circumstance. It is necessary to check the link to an individual, combinable auxiliary data, means of identification, and the context of the processing party.

### Three practical tests

1. **Direct identification:** From the field itself, can someone be identified? For example, an account number tied to a person's name, or a clear face in a photo.
2. **Indirect identification:** When combined with available or reasonably accessible data, can the record be linked to an individual? For example, `user_id` with a users table, location with timestamp and access history.
3. **Relating to a person:** Does the information describe, evaluate, predict, or have the potential to be used to affect a specific individual? For example, credit score, bonus level, learning history.

The three tests are **analytical tools**, not a single formula with legal validity in every country. Unclear cases should have their rationale documented and be reviewed by privacy/legal contacts under the applicable framework.

## 3. Common points of confusion when naming a “data subject”

### 3.1. The data subject is not necessarily the person who enters the data

A customer enters a relative's delivery information; an employee adds a customer's phone number into the care system; a manager comments on an employee's performance; a camera automatically records visitors entering and leaving. In each case, **the person the data reflects** is the subject of concern, even if the information was provided by someone else or generated automatically.

### 3.2. A subject does not necessarily have an account or contract

Unauthenticated website visitors, un-hired applicants, people referred in a contact list, people appearing in photos, or partners mentioned in support tickets can all become data subjects. Therefore, privacy inventory scope cannot be limited only to the `users` table.

### 3.3. A single record may contain data of **multiple** subjects

For example, a support conversation has a sender, a recipient, and someone mentioned; a CSV file contains customer data and responsible employee information; a group photo has multiple people. When handling an access request or providing a data copy, it is necessary to consider **the rights and interests of others**, rather than returning all unreviewed data.

### 3.4. An individual in relation to an organization is still an individual

Data of employees, candidates, contractors, corporate representatives, or sales contacts can still be personal data when relating to an identifiable person. Data solely about a legal entity, such as company revenue not tied to an individual, is not automatically personal data. Shared email addresses like `support@congty.example` may differ from emails named after an individual; the content and who can be identified in practice must be examined.

### 3.5. Pseudonymization differs from anonymization

- **Pseudonymization:** Replacing a name or email with `subject_7f3` or a random code while a mapping key or way to link back still exists. If the code can still be tied to an individual, the data generally still needs to be treated as personal data.
- **Anonymization:** Processing data so that individuals can no longer be identified according to applicable legal and technical criteria. Deleting a single name column is not enough to conclude data is anonymized; re-identification potential from other data must be assessed.

### 3.6. Subjects may belong to groups requiring special consideration

Children, people needing assistance, patients, workers in imbalanced power relationships, or individuals tracked at large scale may face higher risks depending on context. How rights are exercised, representative verification, notice design, choices, or additional requirements must be based on applicable regulations. **Do not assume guardian or representative consent is sufficient in all circumstances.**

## 4. Distinguishing roles around a data subject

In a project, multiple roles may appear simultaneously. Misnaming roles easily leads to notifying the wrong person, handing data to the wrong party, or applying the wrong request workflow.

| Role | Identifying question | Example in a medical appointment booking service |
| --- | --- | --- |
| **Data subject** | Which individual is the data about or related to? | Patient with booking details and visit history. |
| **Data provider** | Who directly enters, submits, or collects the information? | Patient fills it out themselves; or a relative registers on their behalf. |
| **Account holder** | Whom does the login account belong to? | Relative using a family account. |
| **Representative / authorized person** | Who has grounds to represent the individual under law or valid authorization? | Guardian or authorized person within permitted scope. |
| **Controller / party deciding processing** | Who determines the purposes and means of processing under the applicable legal framework? | Organization operating the booking service in the corresponding role. |
| **Processor / party processing on behalf** | Who processes on instructions of the party deciding processing when meeting that role's conditions? | Infrastructure provider managing appointment schedules under contract. |
| **Data recipient** | To whom is the data transferred or granted access? | Appointment notification sender, relevant specialist facility. |
| **Internal responsible party** | Who designs, protects, operates, and handles requests? | Product, Security, Engineering, Legal/Privacy, and Support. |

Legal terms and roles such as controller/processor or equivalent roles are not completely identical across all data protection regimes. **Having data does not automatically make someone the party deciding processing purposes; holding a system does not automatically make one the “subject” of the data in the system.** One individual can also hold multiple roles in different situations.

### Relationship diagram

```mermaid
flowchart TD
    S["Individual A: data subject"]
    F["Individual B: provider /<br/>representative if grounded"]
    O["Operating organization:<br/>determines purposes and scope"]
    P["Vendor:<br/>processes within assigned scope"]
    S -->|"Data relating to A"| O
    F -->|"May submit data about A"| O
    O -->|"Bounded processing instructions"| P
    S -.->|"Data-related requests"| O
    P -.->|"Supports request execution and controls"| O
```

The diagram only illustrates common flows. Direct rights, obligations, and relationships between parties depend on contracts, actual processing decision-making, and applicable regulations.

## 5. Data subject scope changes with business activities

An inventory of **subject groups** should be maintained alongside the dataset inventory. An organization does not only process customer data; it may also process data of many others whom the product team does not see on the main UI.

| Subject group | Where does data usually appear? | Easily overlooked risks |
| --- | --- | --- |
| Customers and app users | Forms, accounts, payments, usage activity, contact history | Collection beyond purpose; third-party SDKs; retaining data after service termination. |
| Unauthenticated visitors | Cookies, IP, device, web analytics, on-site cameras | Assuming no account means no personal data. |
| Delivery recipients, gift recipients | Orders, addresses, phone numbers, delivery notes | No mechanism to notify or handle requests from people without an account. |
| Employees and collaborators | HR, timekeeping, performance reviews, access systems | Excessive monitoring; unnecessary cross-department data sharing. |
| Candidates and referrers | CVs, recruiting emails, evaluations, attachments | Retaining CVs too long; referrer info omitted from inventory. |
| Partner representatives or contacts | CRM, contracts, signatures, work emails | Treating all B2B data as outside personal data protection scope. |
| Learners, parents, teachers | LMS, learning results, class records, communications | Children's data, learning scores, guardians, and cross-access permissions. |
| People in photos, video, audio | CCTV, recorded meetings, uploaded content | Third parties appearing in files despite never directly registering. |
| People mentioned in free-form content | Chat, support tickets, notes, audio recordings | Unstructured data is hard to locate, export, and delete. |

**When designing a new feature, also ask:** “Who else might appear in the data besides the person directly using the feature?”. This question is especially important for proxy-entry forms, contact lists, photos, tickets, and attachments.

## 6. Identifying subjects across the entire data lifecycle

The data subject is the reference point to check **every action** on personal data, from before collection until processing ends.

| Stage | Subject-centric question | Designable evidence / controls |
| --- | --- | --- |
| **Purpose specification** | Who does the data relate to? Why is processing needed for a specific purpose? | Catalog of subject groups, purposes, data types, and owners. |
| **Collection minimization** | Can this be done without identifying individuals, or with less data? | Minimal forms, clear optional fields, aggregation mechanisms. |
| **Transparency notice** | Which individuals need to be informed, and what do they know about how data is processed? | Context-appropriate notices, plain language, contact channels. |
| **Use / analytics** | Are individuals tracked, inferred, or profiled beyond the stated purpose? | Purpose controls, access controls, review of inferred data. |
| **Data sharing** | Whose data goes to which recipient; what does that party use it for? | Data flow map, recipient catalog, appropriate agreements and permissions. |
| **Retention** | How long does data relating to an individual need to exist and why? | Purpose-based retention schedules, expiration conditions, grounded exceptions. |
| **Exercising rights** | Which records relate to the requester; which rights/exceptions apply? | Verification process, data discovery, scoped access/correction/deletion/restriction. |
| **Deletion / anonymization** | Where does data remain after deleting the primary record? Can it be re-identified? | Handling primary stores, logs, caches, replicas, vendors, backups; restore testing. |
| **Impact assessment** | What could cause harm or disadvantage to affected people? | Risk assessment, mitigations, decision owners, review plan. |

This is the **Privacy by Design** perspective: identifying subjects, purposes, and impacts right at design time, rather than waiting until a request or incident occurs.

## 7. What rights do data subjects have?

Subject rights depend on applicable laws, data types, purposes, legal bases for processing, and valid exceptions. The rights below should not be presented as a list that **always applies identically** in every country.

| Common right group | Meaning in product operations | Examples of user inquiries |
| --- | --- | --- |
| Information and transparency | Understand who processes, which data, purposes, recipients, and how to contact. | “Why does the app need my location?” |
| Access / viewing data | Know about or receive data within the scope of the right when eligible. | “Can I see the profile stored about me?” |
| Rectification / updating | Correct inaccurate data as prescribed by applicable law. | “The phone number in my profile is wrong.” |
| Erasure / deletion | Request deletion in appropriate cases, considering retention obligations and exceptions. | “I stopped using the service; what data can be deleted?” |
| Withdrawing consent | Withdraw consent when processing relies on consent and withdrawal applies. | “I no longer want to receive newsletters.” |
| Objecting or restricting processing | Request stopping/restricting processing activities where law and context permit. | “Stop using this history for ad profiling.” |
| Data portability, receiving a suitable copy | Receive data in an appropriate format when the right applies. | “Can I get my data to move to another service?” |
| Rights related to automated decisions and complaints | Access safeguards or protection channels in corresponding contexts. | “Why did an automated score affect me?” |

**The legal basis for processing is not automatically consent.** An activity may fall under another basis under applicable law; how rights are verified and requests handled must align with actual operations. Response timelines, forms, and exceptions must be confirmed by Legal/Privacy under the corresponding regulations.

### Subject request intake workflow

```mermaid
flowchart TD
    A["Receive request"] --> B["Classify request and verify<br/>identity / appropriate authority"]
    B --> C["Identify involved persons, data scope,<br/>and applicable conditions"]
    C --> D{ "Sufficient grounds and info<br/>to fulfill?" }
    D -->|"Not yet"| E["Request minimal supplementation /<br/>escalate to authorized contact"]
    E --> C
    D -->|"Yes"| F["Execute across relevant systems<br/>and recipients"]
    F --> G["Review others' data,<br/>verify results"]
    G --> H["Respond and retain audit evidence<br/>at necessary level"]
```

In this workflow there are two opposing risks: **wrongfully rejecting or obstructing a genuine rights holder** and **disclosing data to an impersonator**. Therefore, verification should be proportionate to risk; do not automatically demand sensitive ID photos when a lower-data authentication method is sufficiently reliable. When multiple people appear in the same document, others' rights and data must be considered before disclosure.

### Representatives, children, and third-party stakeholders

A requester may be the subject themselves or a valid representative, under conditions permitted by law or authorization. Someone who knows a password, pays for a service, or is a relative **does not automatically** gain full access to another individual's data. Processes should verify representation authority and scope, prioritizing safe, low-data methods, especially when children or sensitive data are involved.

## 8. Practical example: one order, three data subjects

An e-commerce platform stores an order:

- **An** places a gift order; the account and purchase history belong to An.
- **Bình** is the recipient; Bình's name, phone number, and delivery address are entered by An on Bình's behalf.
- **Chi** is a support agent; the agent's name and handling notes appear in the order-related ticket.

One order row can link to An and Bình; one ticket can contain data of all three people. When designing the system, the project team needs to separate **business roles** from **the identities of the people the data reflects**.

```mermaid
flowchart LR
    A["An: buyer"] --> O["Order #O-128"]
    B["Bình: recipient"] --> O
    O --> T["Support ticket #T-56"]
    C["Chi: support agent"] --> T
    O --> S["Shipping service"]
    T --> L["Support archive"]
```

| Question | Answer from the data subject perspective |
| --- | --- |
| Who are the subjects in the order data? | An and Bình; depending on data fields, others may be included. |
| Who provided Bình's phone number? | An. Yet Bình is still the person to whom the phone number relates. |
| What if Bình requests to correct the phone number? | Receive and verify appropriately, check scope of rights and accuracy, update where necessary without disclosing An's private purchase history. |
| What if An requests a copy of the order? | Determine what can be provided; consider masking or limiting Bình's and Chi's data per applicable law and context. |
| What if the delivery purpose is completed? | Review retention period per purpose, shipping partner, exported files, and related info; delete/restrict when eligible. |
| What if Chi leaves an evaluative note about Bình? | Assess whether this is personal data relating to Bình, who may view it, how long it is kept, and how rights apply. |

**Lesson:** The “account → order” relationship is not enough to fully implement data subject rights. The system needs to know **the linkage between records, purposes, and the reflected individuals**, while preventing one person from accessing data belonging to others.

## 9. Turning subject identification into verifiable data design

### 9.1. Subject – data – purpose map

An organization can build a *data subject inventory* alongside a *data inventory*. For each processing activity, record at least:

| Inventory field | E-learning app example |
| --- | --- |
| Subject group | Learners, teachers, parents or guardians, support staff |
| Specific purpose | Provision learning accounts, verify course completion, send operational notifications |
| Data category | Learner ID, email, learning results, necessary access logs |
| Data source | Entered by learner, provided by school, system-generated from learning activity |
| Identifier / linkage key | `learner_id`, relationship to guardian account if any |
| Processing systems | LMS, learning database, notification system, logs |
| Parties with access / sharing | Assigned teachers, authorized staff, scoped vendors |
| Notice, basis, and rights | Context-verified documentation/conclusions from Legal/Privacy contacts |
| Retention and end of processing | Purpose-based expiration conditions; deletion, anonymization, or valid continued retention |
| Request handling contact | Support/Privacy team, data owners, and engineering team |
| Specific risks | Children, academic scores, over-sharing, inferences about learning ability |

The inventory must reflect the **actual system**; do not pull data only from forms. A user-created record may contain others' information, and system-inferred data may still relate to an individual.

### 9.2. Technical design: separating subjects from business roles

In a system where multiple people relate to a single record, an illustrative relational model can be used:

```text
Order
  id: O-128
  buyer_subject_ref: subject_A
  recipient_subject_ref: subject_B
  purpose: fulfill_order

SupportTicket
  id: T-56
  order_ref: O-128
  assigned_staff_subject_ref: subject_C
  purpose: customer_support
```

The `subject_A/B/C` identifiers here are merely illustrative notation. **Do not infer that every system must create a centralized identity table for everyone**: identifier storage must fit the architecture, risk, and data minimization principle. Real systems also need role/context-based access control; linked information does not mean An can view all of Bình's or Chi's data.

When building APIs for data rights, do not assume `requester_user_id == subject_id` suffices for every situation. There are subjects without accounts, recipients entered by proxy, or valid representatives. Conversely, an account holder might also not be permitted to retrieve another subject's data. **Identity, relationship, authority, and data scope** must be verified before execution.

### 9.3. Do not let the data model create cross-access capability

Example of authorization rules at pseudocode level:

```pseudo
function handleSubjectAccessRequest(request):
    requester = verifyIdentityWithProportionateChecks(request)
    scope = validateAuthorityAndApplicableRights(
        requester,
        request.targetSubject,
        request.requestedData
    )
    if scope.isNotAuthorized:
        return safeResponseWithoutDisclosingThirdPartyData()

    records = findRelatedRecordsAcrossApprovedSystems(scope)
    records = applyExceptionsAndProtectOtherSubjects(records, scope)
    result = fulfillApplicableRequest(records, scope)
    recordMinimalAuditEvidence(result)
    return secureResponse(result)
```

This is **pseudocode for design responsibilities**, not an algorithm sufficient to automatically satisfy all legal obligations. Verification steps, processing scope, exceptions, response deadlines, and evidence must follow applicable regulations and organizational procedures.

## 10. How do sensitive data, inference, and large-scale processing affect scope?

“Data subject” answers **who**; data type and context answer **impact level**. The same individual may have ordinary contact email, health data, precise location, financial information, or behavioral inference labels processed. Which categories count as sensitive and what extra protections apply depend on the legal framework, but actual impact on the individual must always be considered.

Indicators requiring deeper evaluation include:

- **Contextually sensitive data:** health records, financial info, biometrics, data that could cause severe harm if leaked or misused.
- **Inference and profiling:** the system assigns labels, scores, or predictive probabilities to a person; generated labels can still reflect the individual.
- **Multi-source linkage:** data initially appearing weakly identifying can pinpoint a person when joined with location, timestamps, behavior, or other stores.
- **Scale or systematic nature:** tracking many people, over long periods, across multiple contexts can heighten risk.
- **Affected groups vulnerable to disadvantage:** children or people dependent on a service may have less practical control.

When such indicators appear, Product, Security, Engineering, and Legal/Privacy should jointly assess **necessity, proportionality, data-reduction options, transparency, access controls, retention, and risks to individuals**. Some contexts require a PIA/DPIA or other measures under applicable law; do not assume every processing activity uses the same assessment template.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Only someone who created an account is a data subject.” | Overlooking guests, delivery recipients, people in photos, people mentioned by name. | Inventory subject groups across **all sources and processing activities**, not just the users table. |
| “I only store user IDs so there is no personal data.” | Missing re-linking and tracking capabilities. | Assess mapping keys, combinable data, and identifiability in context. |
| “The person entering the data decides everything about that data.” | May disclose or process beyond authority regarding others. | Verify whom the data reflects, representation authority, and processing scope. |
| “Employee info at another company is corporate data.” | Failing to recognize personal data in CRM, contracts, or emails. | Check whether fields tie to an identifiable person. |
| “Predictive model data is not personal data.” | Ignoring impact of labels, scores, or decisions relating to individuals. | Inventory inferred data and its intended use. |
| “A deletion request only needs `DELETE FROM users`.” | Data persists in logs, caches, orders, tickets, replicas, and vendors. | Trace subject–data links across stores; consider deletion conditions and exceptions. |
| “Anyone with a verified email can view all related data.” | Exposing others' info in orders, conversations, group photos. | Check authority, restrict scope, redact other subjects' info when needed. |
| “Aggregated data is always completely anonymous.” | Small groups can be re-identified or combined with other sources. | Assess group size, granularity, auxiliary data, and inference risks. |

## 12. Scenario exercises

### Exercise A — Classifying subjects in a recruiting system

A recruiting system stores candidate CVs, referrer emails, interviewer notes, screening-tool scores, and HR staff login logs.

**Requirements:**

1. List all data subject groups, including people without recruiting accounts.
2. For each data type, mark the creation source: provided by the subject, provided by another person, or inferred/generated by the system.
3. Point out three places where data of multiple subjects can arise simultaneously.
4. Describe how to handle an access request from a candidate while considering referrer and evaluator information.
5. Propose two changes to reduce collection or data-sharing risk.

**Suggested answer:** At a minimum consider candidates, referrers, interviewers, and HR staff; inferred screening scores may relate to candidates; CVs/notes/emails may contain multiple people's info. Answering the request requires verification and applying rights scope, exceptions, and third-party data protection under the applicable framework.

### Exercise B — Is an identifier truly anonymous?

A dashboard displays events containing `visitor_93af`, click timestamps, device type, and viewed pages. The analytics team says the data is “anonymous” because there is no name or email. However, another system stores a mapping table linking `visitor_93af` to accounts with emails.

**Requirements:** Analyze whom the data may relate to, why removing the email column is insufficient, and propose three risk-mitigation measures. Consider retention limits, access controls on the mapping table, reducing granularity or aggregating events, and deletion capability when users have the right to request it.

**Suggested answer:** When the system can link the ID to an account, one should not conclude the data is anonymized; the subject is the individual tied to the account. Identification and linkability can be reduced, grounded retention limits applied, access restricted, and aggregated analytics considered if sufficient for the purpose.

### Exercise C — Designing a rights flow for a person without an account

An unregistered delivery recipient wants to correct their delivery phone number. They provide the order ID forwarded by the buyer. Support can look up the order, but the order also contains the buyer's payment details and purchase history.

**Requirements:** Design an appropriate verification flow for the recipient correction request; describe **what information must not be returned** merely because the requester knows the order ID; identify which teams must be involved if the correction affects the shipping partner. Do not assume every request must be approved before verifying legal conditions or authority.

**Suggested answer:** Verify the relationship to the delivery information using proportionate means; process only relevant data within the scope of rights; do not disclose payment method, order value, or the buyer's private data; update relevant data recipients where permitted and necessary.

## 13. Checklist when adding a new data type or feature

Before launching a new form, SDK, analytics activity, support channel, or vendor, check:

- [ ] Have **all subject groups** been listed, including people without accounts and people mentioned by third parties?
- [ ] Have direct, indirect, pseudonymous, and inferred personal data been identified?
- [ ] Have the purpose and necessity of each data category been specifically described by Product?
- [ ] Have options to avoid collecting or reduce personal identifiability been considered?
- [ ] Have Legal/Privacy verified obligations, legal bases, notices, and rights under the applicable framework?
- [ ] Is it known where data comes from and goes, including logs, analytics tools, third parties, and replicas?
- [ ] Has handling been defined for when **the requester differs from the account holder** or when **one record contains multiple people**?
- [ ] Are verification, access control, data masking, and representation authority checks proportionate?
- [ ] Have retention periods, deletion conditions, and handling of data in secondary systems been defined?
- [ ] Has impact on high-risk subjects been assessed, and is there an owner tracking residual risk?

The checklist aims to surface items needing attention; checkmarks alone do not prove compliance or replace review by authorized personnel.

## 14. End-of-lesson self-check questions

1. Why can a person without an account still be a data subject?
2. A device ID contains no name but can be linked to activity history. How would you evaluate it?
3. The buyer and recipient are different people. Who is the data subject of the order data?
4. How does a data subject differ from the party deciding processing purposes?
5. Why can AI-generated predictive data still be personal data?
6. When receiving an access request for a ticket containing three people's information, what must you check before providing it?
7. An app stores user data in logs, analytics stores, and vendors. How do those locations affect rights execution and deletion?
8. Can the exact same rights, deadlines, and procedures be applied to every individual in every country? Why or why not?

**Self-review guidance:** A satisfactory answer must identify the **specific individual or group of individuals reflected**, indicate identifiability in context, distinguish provider from subject, account for others' data, describe purpose and lifecycle, and clearly specify legal conditions needing verification rather than asserting them unilaterally.

## 15. Key takeaways

**A data subject is the human being to whom information relates**, even when they did not enter the data themselves, are not logged in, or do not appear by full name in the record. Protecting privacy starts by accurately identifying every person who may be affected, then specifying purposes, minimizing collection, providing transparent notices, fulfilling rights under applicable regulations, and controlling data use, sharing, retention, and deletion across the entire system.

When facing a new data field, ask in order: **“Who does it relate to? How can they be identified? What is it processed for? Who has access? How can that person be informed and exercise their rights? When and how does processing end?”**. Answering these six questions with evidence is the foundation for applying *Privacy by Design* and conducting meaningful privacy impact assessments.
