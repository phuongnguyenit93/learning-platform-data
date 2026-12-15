# Foundational Terminology to Master

**Chapter:** Privacy Orientation  
**Scope:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle.

Privacy is not merely about keeping passwords secret or stopping attackers from reading data. A system can be well secured yet still violate privacy if it collects excessive information, uses data outside disclosed purposes, or keeps data longer than necessary. To design and operate systems responsibly, teams must first align on basic terminology.

After this lesson, learners will be able to:

- Distinguish **personal data**, **sensitive data**, **pseudonymized data**, **anonymized data**, and **aggregated data**.
- Identify who is a **data subject**, who decides processing purposes, and who merely processes data on instruction.
- Explain **processing purpose**, **processing basis**, **consent**, **privacy notice**, and **data subject rights**.
- Apply **Privacy by Design**, **Privacy by Default**, **data minimization**, **retention period**, **data deletion**, and **privacy impact assessment** to real-world scenarios.

> **Legal note:** Exact terms, data classifications, rights, and obligations can differ across legal systems and processing contexts. The definitions below provide a foundation for recognizing issues and asking the right questions; in real deployments, verify against applicable regulations, organizational policies, and stakeholder agreements.

## 1. Which Data Relates to a Person?

Imagine an online learning platform storing login email, learning progress, quiz scores, IP addresses, and action history. Not every field contains a full name, yet many fields can still link to a specific person when combined with other sources.

| Term | Core meaning | Examples and points of distinction |
|---|---|---|
| **Data** | Information recorded as numbers, text, images, audio, or other forms. | Course name, view count, email, and quiz score are all data; not all of them are personal data. |
| **Personal data** | Information relating to an identified individual or one identifiable by reasonable means, directly or indirectly. | Personal email, mapped learner ID, account-linked location, user-tied learning history. |
| **Direct identifier** | Information capable of pointing to an individual without much additional data. | Full name paired with contact details, national ID number, personalized email. |
| **Indirect identifier** | Information linkable to a person via auxiliary data or combining multiple signals. | Device ID, cookie, IP address, learning event sequence traceable to an account. |
| **Sensitive personal data** | Data categories whose processing may significantly affect individual rights and interests; exact scope varies by law. | Health data, biometrics used for identification, precise location, or financial info may need heightened safeguards depending on the case. |
| **Data subject** | The individual to whom the personal data being processed pertains. | Learners, instructors, or employees whose info resides on the platform. |
| **Data attribute / field** | A specific unit of information in a record. | email, course_id, completion_rate, last_login_at; personal nature must be judged in linking context. |
| **Inferred data** | Conclusions, assessments, or predictions derived from existing data. | A "dropout risk" label inferred from login frequency; when tied to a learner, this can still be personal data. |
| **Profiling** | Using data processing to analyze or predict an individual's traits, preferences, behavior, or capabilities. | Ranking engagement levels to personalize content recommendations. |
| **Aggregated data** | Data combined into group statistics across multiple records. | "70% of learners completed Lesson 1"; still verify whether individuals can be deduced if groups are too small. |

**Identification rule:** never judge a column in isolation. A random code might not reveal a name right away, yet if the system keeps a mapping table connecting that code to an account, the record still relates to an individual. Conversely, broad aggregated statistics that cannot reasonably link back to individuals may fall outside personal data scope under corresponding rules.

### Personal Data Does Not Mean Secret Data

Information already appearing publicly, such as an author's name on a community forum, can still be personal data. **Public** describes accessibility; **personal** describes connection to a human being. Public visibility does not automatically permit copying, combining, or reusing for arbitrary purposes.

Exercise special care when processing information about children and vulnerable groups: check consent or representative conditions, notice language, intended uses, and safeguards appropriate to applicable law.

## 2. How Do Privacy, Security, and Data Governance Differ?

| Concept | Central question | Example |
|---|---|---|
| **Privacy** | Should this info be collected, used, or shared, for what purpose, and what choices and rights do affected people have? | Do we need date of birth just to recommend a course? |
| **Personal data protection** | Which principles, duties, and measures safeguard personal data during processing? | Establishing processing bases, access rights, retention limits, and deletion request workflows. |
| **Information security** | How do we protect confidentiality, integrity, and availability of information and systems? | Encryption, multi-factor authentication, access monitoring, backup recovery. |
| **Data governance** | Who owns accountability and defines data standards, quality, lineage, and lifecycle? | Data catalogs, accountable owners, classification rules, and retention policies. |

These domains reinforce each other yet answer distinct questions. For instance, a tightly encrypted and access-restricted dataset can still violate minimization if it collects details unnecessary for its stated purpose.

## 3. Who Is Accountable for Data Processing?

**Personal data processing** is a broad concept: collecting, recording, organizing, storing, retrieving, using, analyzing, sharing, modifying, restricting, erasing, or destroying can all constitute processing. No commercial sale of data is needed for an activity to count as processing.

| Term | Core role / responsibility | Illustrative scenario |
|---|---|---|
| **Data controller** | Decides **why** and the essential **how** personal data is processed. | The platform operator decides to collect learning progress to track course completion. |
| **Data processor** | Processes data on behalf of the controller, within assigned scope and instructions. | A cloud infrastructure provider storing learning records under contract and instruction. |
| **Joint controllers** | Two or more parties jointly decide purposes and means of processing under an applicable legal mechanism. | Two institutions co-design a learner analytics program and jointly decide which data is used. |
| **Data recipient** | Person or organization to whom data is disclosed or transferred; insufficient info alone to conclude controller vs. processor status. | A notification vendor receiving email addresses to deliver messages. |
| **Third party** | A party distinct from primary actors in a processing relationship, per applicable law or agreement. | An independent ad network receiving learner data to define its own advertising purposes. |
| **Authorized user / internal staff** | Individuals accessing or processing data within assigned duties. | Support agents allowed to view account details necessary to resolve tickets. |
| **Data protection contact / DPO** | Person or team advising on and monitoring compliance and coordinating data protection requests, per applicable mechanisms. | Point of contact engaged for rights requests or risk assessments. |

**How to distinguish controller and processor:** ask "who decides the purpose of processing?" first, then "who executes whose instructions?" The same vendor can act as a processor for customer-hosted data while acting as a controller for its own account and billing data. Contract labels must match actual operations; merely attaching a role title is insufficient.

### When Sharing Data with Partners

**Sharing / disclosure** makes data accessible to another party. **Transfer** emphasizes moving data or control/access within a specific relationship. **Cross-border transfer** arises when data movement or access crosses territorial boundaries under applicable law.

Before sharing, determine recipient, purpose, data categories, role, processing basis, safeguards, data subject rights, and transfer rules if any. Using cloud services does not absolve the purpose-deciding entity of data governance accountability.

## 4. Why Process: Purpose, Basis, and Consent

This terminology group causes the most confusion during product design.

| Term | Accurate understanding |
|---|---|
| **Processing purpose** | A specific, explainable outcome the organization seeks via processing. "Improve experience" is usually too broad without clarifying actual activities. |
| **Purpose limitation** | Collecting for specified purposes and re-evaluating before reusing for new, incompatible purposes. |
| **Processing basis / lawful basis** | Condition under applicable rules authorizing processing in concrete circumstances; not automatically consent in every situation. |
| **Consent** | A data subject's indication of agreement to specific processing, meeting voluntariness, clarity, informed, and formal requirements under applicable law. |
| **Withdrawal of consent** | Ability to stop consent-based processing prospectively, subject to legal mechanisms and limits. Withdrawal usually does not retroactively invalidate prior lawful processing. |
| **Privacy notice** | Accessible info stating who processes, what is collected, why, with whom shared, how long kept, and what rights and contact channels individuals have. |
| **Transparency** | Presenting actual processing clearly, intelligibly, timely, and suitably for the audience. |
| **Opt-in / opt-out** | Choice mechanisms; legal validity depends on purpose, data type, and applicable law. Not every opt-out substitutes for prior consent requirements. |

For instance, a learning platform needs email to create and manage accounts; it also wants to send course promotion newsletters. Those two activities have **different purposes**, so **processing basis and notice presentation** must be assessed separately for each. Never bundle newsletter signup into a mandatory condition for using learning features without valid justification.

A consent prompt for a newsletter, if relying on consent, might read:

> I agree to receive emails introducing new courses. I can stop receiving these emails anytime via the unsubscribe link or account settings.

This wording must accompany sender identity and appropriate processing details; it does not replace a full privacy notice. Avoid pre-checked boxes, ambiguous options, or refusal paths noticeably harder than acceptance when meaningful consent is required.

**Distinguish three questions:** "Why process?" is **purpose**; "On what authority is it allowed?" is **basis**; "What was explained to users?" is **transparency**. Providing notice does not equate to obtaining valid consent; having consent does not authorize unlimited processing.

## 5. The Personal Data Lifecycle and Accompanying Principles

Privacy must be considered **before collection** and across every use or system change, not only right before deletion.

~~~mermaid
flowchart LR
    A["Define purpose and basis"] --> B["Minimal collection"]
    B --> C["Controlled usage"]
    C --> D["Share when appropriate"]
    C --> E["Retain and protect"]
    D --> E
    E --> F["Review duration"]
    F --> G["Delete / destroy / anonymize appropriately"]
    F -->|"Valid grounds remain"| E
~~~

| Stage | Terms and questions to ask | Learning platform example |
|---|---|---|
| **Design** | **Privacy by Design**: build privacy requirements into product decisions, data models, APIs, and architecture from the start. | Check if recommendations can use learning progress instead of collecting birth date or precise location. |
| **Defaults** | **Privacy by Default**: for each purpose, restrict data, access, duration, and sharing scope by default to what is necessary. | Learner profiles do not automatically publish study histories to the whole class. |
| **Collection** | **Data minimization**: capture only fields adequate, relevant, and necessary for the specified purpose. | Tracking progress needs lesson ID and status, typically not national ID numbers. |
| **Use** | **Purpose limitation** and **accuracy**: process within appropriate scope; correct erroneous data when needed. | Do not automatically route technical support data into ad campaigns. |
| **Access / sharing** | **Least privilege** and **need to know**: right person, right data, right task only. | Tech support agents do not automatically view detailed quiz grades for all learners. |
| **Retention** | **Retention period** and **storage limitation**: define duration and justification for keeping data. | Set different retention limits for technical logs vs. learning records. |
| **Termination** | **Deletion / destruction** or **anonymization** when suitable: stop holding identifiable data once valid grounds or needs end. | Delete personal data upon valid request and address replicas, secondary systems, and backups per policy. |

### How Long Should Data Be Kept?

A **retention policy** sets principles and durations per data category, tied to purposes, valid duties, and ability to meet individual requests. A **retention schedule** turns that policy into an operational table: record type, owner, duration trigger, review point, and deletion or archival method per rules.

Avoid applying one generic retention period to all fields. Anti-abuse logs, learning progress, billing records, and newsletter lists have different purposes and storage conditions. When deleting from the primary database, inspect caches, exports, analytics warehouses, partner services, and backup expiration cycles. **Removing from the UI** is insufficient to claim all copies are gone.

## 6. Pseudonymization, Anonymization, Encryption: Similarities and Differences

These techniques reduce risk, yet their effects and protection levels differ.

| Technique / state | Characteristics | What not to assume |
|---|---|---|
| **Pseudonymization** | Replaces or separates identifiers; needs extra info to re-attach to a specific person, e.g., a separate mapping table of user_id to identity. | Pseudonymized data generally remains personal data to parties reasonably able to re-link it. |
| **Anonymization** | Processed so an individual is no longer identifiable by means reasonably likely to be used, considering both data and context. | Simply dropping name or email columns is insufficient to call data anonymous; assess re-identification risk. |
| **Encryption** | Transforms data into unreadable ciphertext without the proper decryption key, protecting confidentiality. | Parties holding the key can decrypt; encryption does not convert personal data into anonymous data. |
| **Hashing** | Produces a digest from input via an algorithm; typically one-way by design. | Hashing emails or IDs does not guarantee anonymity because original values can be guessed or matched. |
| **Aggregation** | Combines records into group totals, ratios, or statistics. | Small groups, many filter dimensions, or auxiliary datasets can reveal info about individuals. |
| **Masking** | Hides portions of displayed values, e.g., h***@example.com. | Original values may still exist in storage and must be governed as personal data. |

**Example:** A course recommendation service receives random learner codes and lesson completion history. If another server still keeps the mapping linking codes to accounts, that is **pseudonymization**. If only outputting "completion counts per course," check cohort size, filtering capabilities, and auxiliary sources before concluding the report is **anonymous**. Pseudonymized, encrypted, and aggregated data can all still fall within personal data governance scope.

## 7. Data Subject Rights and How to Respond

**Data subject rights** are rights individuals can exercise regarding processing of data about them. Specific rights, exercise conditions, exceptions, and response deadlines depend on applicable rules.

| Common right | Practical meaning | Example to support |
|---|---|---|
| **Right to be informed** | Know processing activities, processors, and legally required info. | View privacy notice prior to or at collection time. |
| **Access** | Request confirmation or copies of personal data processed within permitted scope. | Learner wants to view progress data stored on their account. |
| **Rectification** | Request correction of inaccurate info or updating incomplete info. | Update wrong contact email or profile details. |
| **Erasure / deletion** | Request removal of data when conditions are met; legal exceptions or retention duties may apply. | Request closing account and erasing data lacking retention grounds. |
| **Withdraw consent** | Revoke prior choice for consent-based activities. | Stop receiving promotional emails previously opted into. |
| **Object / restrict processing** | Object to certain activities or request temporary processing restriction where permitted by law. | Request reviewing use of data for marketing profiling. |
| **Data portability** | Receive or transfer data within legally prescribed scope and format. | Export eligible data to move to another service when conditions apply. |

**DSAR / DSR (Data Subject Access Request / Data Subject Request)** typically denotes access requests or broader individual rights requests. Upon intake, ensure a clear contact point, proportionate verification to avoid disclosing to the wrong person, scope identification, condition/exception review, coordination across systems and vendors, timely response per applicable rules, and appropriate audit logging of request handling.

Never promise "everything deleted instantaneously" if records must remain for valid obligations, disputes, or unexpired backup cycles. Explain exact processing scope and expected timing under applicable policy.

## 8. Controls, Risks, and Governance Documentation

| Term | What is it used for? | Practical question |
|---|---|---|
| **Data inventory** | Catalogs data categories, storage locations, users, purposes, flows, and retention limits. | Which analytics stores, support tools, and vendors hold copies of emails? |
| **Data flow mapping** | Depicts how data travels from sources through systems and recipients. | How does learning data move from app to API, datastore, and partners? |
| **Record of Processing Activities (RoPA)** | Records processing activities and related governance info within required scope. | For recommendations, who owns it, what data is processed, why, and where is it stored? |
| **Privacy Impact Assessment (PIA)** | Identifies initiative impacts on individuals, clarifies design choices and mitigations. | Does the new feature build profiles or sensitive inferences about learners? |
| **Data Protection Impact Assessment (DPIA)** | A structured assessment that may be legally mandated for high-risk processing under applicable law. | If using facial recognition for exam proctoring, are a DPIA and extra conditions needed? |
| **Privacy risk** | Likelihood and severity of harm to individuals resulting from data processing practices. | Could flawed profiling unfairly misclassify learners? |
| **Security incident** | Event threatening or compromising system or information security. | Compromised admin account or misconfigured access rules. |
| **Personal data breach** | Security incident involving accidental or unlawful destruction, loss, alteration, disclosure, or unauthorized access to personal data per applicable definition. | Misconfigured public bucket exposing learner profiles. |
| **Data Processing Agreement (DPA)** | Establishes instruction scope, responsibilities, safeguards, and support duties between processing parties. | Which data and purpose limits must the email tool vendor contract include? |
| **Technical and Organizational Measures (TOMs)** | Measures like access controls, encryption, audits, training, vendor checks, and deletion workflows. | Who can access data, and is access logged and reviewed? |

**Privacy risks are not only hacks.** A product that automatically exposes student grades to the entire class causes harm even without server intrusion. Likewise, using learning history to infer personal traits and sending them to advertisers raises purpose, transparency, and subject-rights issues even if transit is encrypted.

When an incident involving personal data occurs, evaluate data scope, affected headcount and groups, harm potential, remediation steps, notification obligations, and statutory deadlines. Never equate every technical glitch with a confirmed data breach, nor dismiss a privacy incident simply because no external attack occurred.

## 9. Applied Scenario: Course Recommendations on a Learning Platform

**Product requirement:** "Display next courses matching recent learning progress." The development team proposes collecting full profile info, date of birth, precise location, web browsing history, grades, progress, and email address.

Start by turning the requirement into verifiable decisions:

| Decision area | How to apply terminology |
|---|---|
| **Purpose** | Recommend courses based on progress and completed courses; document separately if used for marketing. |
| **Data minimization** | Test with learner ID, completed course list, and completion status; no clear basis for precise location or external browsing history. |
| **Basis and transparency** | Identify appropriate processing basis; explain which data drives recommendations and what choices exist if required by law or product. |
| **Access control** | Recommendation engine receives only needed fields, isolates identifiers, and restricts access to contact info. |
| **Sharing and vendors** | Inventory services training or running recommendations; define roles, instructions, flows, contracts, and processing locations. |
| **Retention / deletion** | Set retention limits for event data and recommendation profiles; define how valid erasure/restriction requests and replicas are handled. |
| **Risks and impact assessment** | Assess wrong inferences, adverse profiling, re-identification, purpose drift. Escalate assessment depth if expanding to sensitive tracking or high-impact decisions. |

A minimal data flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Learning app: learner ID, completed courses, progress"] --> B["Recommendation service: purpose-bound processing"]
    B --> C["App: recommended course list"]
    A --> D["Data catalog and retention rules"]
    B --> E["Access control, logging, and reviews"]
    D --> F["Expiration / valid request: delete or handle appropriately"]
~~~

If **facial monitoring during exams** is proposed later, that is a new decision rather than adding one extra column. Teams must evaluate necessity, less intrusive alternatives, sensitivity, processing basis, notice, safeguards, and whether a PIA/DPIA is appropriate or mandatory. "Useful data for the model" does not automatically mean "permitted and necessary data to collect."

## 10. Misconceptions to Avoid

1. **"Without a person's name, it is not personal data."** False: account IDs, location, IP addresses, and behavioral traces can indirectly identify someone.
2. **"Public data can be used however we want."** False: purpose, basis, rights, and applicable regulations still apply.
3. **"Encryption or hashing means anonymized."** False: data may still be decrypted, linked, guessed, or matched.
4. **"Having a consent checkbox allows any processing."** False: consent must meet conditions, fit specific purposes and scope, and does not replace other duties.
5. **"Posting a privacy policy means we have consent."** False: notice and affirmative acceptance are distinct concepts.
6. **"Collect now in case we need it later."** Conflicts with minimization and purpose limitation; define valid needs before collecting.
7. **"Deleting the account in the UI is enough."** Insufficient: verify operational systems, analytics stores, vendors, caches, and backups.
8. **"Hiring a processor ends our responsibility."** False: roles and duties depend on actual processing alongside applicable rules and agreements.
9. **"Only cyberattacks create privacy risks."** False: over-collection, exposing to wrong audiences, or off-purpose use can also cause harm.

## 11. Starter Checklist for Features Using Personal Data

Before adding data fields, tracking events, reports, or partner integrations, answer in sequence:

1. **Who** are the data subjects and who decides processing purposes and means?
2. **Why** process; is the purpose concrete, appropriate, and backed by a processing basis?
3. **Which data** is genuinely needed; can field count, granularity, or retention time be reduced?
4. **What do affected people know** about this activity; are notices and choice mechanisms clear?
5. **Where does data go**; who accesses it, who receives it, and are there partners or cross-border flows?
6. **Until when is it kept**; how are corrections, deletions, anonymization, replicas, and valid requests handled?
7. **What harms could arise** if data is exposed, misinferred, re-identified, or used out of purpose; is a PIA/DPIA needed?

If any question lacks an answer, log it as a design clarification point. This turns "privacy protection" from a slogan into concrete decisions across the entire data lifecycle.

**Key takeaway:** Personal data is defined by **linkability to human beings**, privacy is protected through **clear purposes, boundaries, and accountability**, and security controls enforce those decisions. Privacy by Design and Privacy by Default start at the moment you choose whether to collect data at all, rather than tacking on a "Delete" button at the end of the pipeline.
