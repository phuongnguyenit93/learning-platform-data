# Right of Access to Data

## 1. What Is the Right of Access to Personal Data?

**The right of access to personal data** is a right that enables individuals to know **whether an organization is processing personal data concerning them**, understand those processing activities, and, within the scope permitted by law, **access that personal data along with related information**.

This is not a right to demand an administrator's password or log directly into a database. It is a mechanism that allows data subjects to see **data about themselves** and check whether processing is transparent, accurate, purpose-aligned, and accountable.

Within the **Data Subject Rights** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, this lesson connects exercising the right of access to the entire privacy protection lifecycle: purpose specification; collection minimization; transparent notice; Privacy by Design; recipient and sharing governance; retention and deletion; related rights; and privacy impact assessment.

Example: A learner asks an online platform: "What information does the system currently store about me, where did it come from, who was it provided to, and why is there a score predicting I am about to drop out?" To answer, the organization may need to search not only the account table but also progress data, inference profiles, relevant logs, analytics warehouses, and external processors, within lawful scope and valid exceptions.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish the **right of access to data** from system IT access, data portability, rectification, erasure, or decision explanation.
2. State the information components typically included in an access request, using **GDPR Article 15** and **Article 12** as legal examples.
3. Design a **Data Subject Access Request (DSAR/SAR)** workflow from intake to response delivery and evidence retention.
4. Verify requesters **proportionately** without demanding excessive personal data without cause.
5. Discover data across multiple sources: databases, SaaS, logs, traces, support emails, warehouses, inferred data, and processors.
6. Filter out others' data, protect legitimate secrets, and distinguish genuine exceptions from invalid refusal reasons.
7. Deliver information **clearly, securely, and in the right format**, while managing deadlines and copies.
8. Measure quality, test, and assess risks when implementing the right of access at scale.

> **Legal scope:** The GDPR content serves only as a structured example. Vietnamese law and other countries' laws have their own rules on the right to be informed, right of access, request scope, response mechanisms, and exceptions. In real operations, verify **current legislation, the organization's role, data types, deadlines, conditions, and obligations in each applicable jurisdiction**. Do not use GDPR deadlines or rules as a universal default across all countries.

## 2. Three Questions the Right of Access Must Help Answer

The right of access typically has three layers:

- **Is processing occurring?** The organization must determine whether relevant personal data is being processed within the scope of the request and applicable law.
- **How is it processed?** Users receive required information, such as purposes, data categories, recipients, sources, retention, and rights.
- **What data about me?** Where prescribed by law, the individual can access or receive **a copy of the relevant personal data**, subject to scope and limits.

The three layers cannot replace one another. An answer saying "We store your email" may omit other data and processing details. A generic policy document also does not necessarily fulfill a request to access **specific** data of an individual.

### 2.1. From the User's Perspective

For example, a learner may want to know:

- What name, email, phone number, or contact details are stored?
- Do grades, progress, login timestamps, and support history still exist?
- Did the data come from me, instructors, a school partner, or an inference system?
- Are there labels like "dropout risk", "priority support", or marketing segments?
- To which training organizations, email providers, or analytics platforms was data shared?
- How long is data retained and how can I request rectification/erasure?

### 2.2. From the Organization's Perspective

The organization must answer using **evidence from systems**, not by guessing from fields displayed on a profile page. A system may hold personal data not shown in the UI: account IDs, interaction events, inferred data, logs, and support notes.

## 3. GDPR Article 15: Right to Confirmation, Access, and Information

Under **GDPR Article 15(1)**, the data subject has the right to obtain confirmation from the controller as to whether or not personal data concerning them is being processed; where that is the case, they have the right to access the personal data and the information listed in the article.

Key items include:

| Content under GDPR Article 15(1) | How to explain to users | Where typically looked up |
| --- | --- | --- |
| **Purposes of processing** | Why the information is used | Purpose register, ROPA/processing activities |
| **Categories of personal data** | E.g., account info, progress, interactions, inferred data | Data inventory, schemas |
| **Recipients or categories of recipients** | Who has received or will receive disclosure, especially in third countries/international organizations | Vendor register, export/share logs |
| **Retention period or criteria to determine it** | How long data will exist or based on what criteria | Retention policy and configurations |
| **Right to request rectification, erasure, restriction, or to object to processing** | Rights exercisable under conditions | Rights handling workflows |
| **Right to lodge a complaint with a supervisory authority** | Where complaints can appropriately be lodged | Legal information |
| **Source of data, if not collected from the individual** | Where the organization obtained the data, based on available info | Import logs, partner records |
| **Existence of automated decision-making, including profiling within scope** | Meaningful information about the logic, significance, and envisaged consequences | Model documentation, feature explanations |

Under **Article 15(2)**, when personal data is transferred to a third country or international organization, there is a right to be informed of **the appropriate safeguards pursuant to Article 46** where applicable.

**Article 15(3)** states that the controller shall provide **a copy of the personal data undergoing processing**. **Article 15(4)** states that the right to obtain a copy shall not adversely affect the rights and freedoms of others.

These items represent categories under the GDPR structure; they do not imply every activity involves AI, cross-border transfers, or the same data types. Answer accurately based on what is actually occurring and explain if a portion does not apply.

### 3.1. A Copy of Data Differs from a Privacy Notice

A privacy notice might state "we collect progress information to deliver courses", whereas an access response must clarify **the progress information about the requester themselves** within the applicable scope, rather than repeating that generic sentence.

Example:

~~~json
{
  "learner_ref": "learner_example_101",
  "completed_lessons": [
    {
      "lesson_code": "SEC-INTRO-01",
      "completed_at": "2026-11-04T10:15:00Z"
    }
  ],
  "progress_status": "in_progress"
}
~~~

The data above is simulated. In a real response, choose a format understandable to the user and protect information of other individuals that may coexist in the data.

### 3.2. Providing Both Processing Information and Specific Data

A good response has two clear parts:

1. **General yet individualized information on the person's processing:** purposes, recipients, retention, rights, sources, and legally required points.
2. **Actual personal data concerning the requester:** extracted information, field explanations, annotations when needed, and processing scope.

Handing over only a massive JSON file without explanations may prevent the user from understanding it; writing only a vague summary email may omit data subject to the right of access.

## 4. Boundaries: The Right of Access Is Not Every Other Right

| Right / Concept | Main purpose | Difference from right of access |
| --- | --- | --- |
| **Access to personal data** | Know and access relevant data along with processing details | Does not by itself grant rights to edit, delete, or operate systems |
| **Rectification** | Fix wrong info or complete incomplete data under conditions | Access may be the step that reveals errors |
| **Erasure** | Request deletion when statutory conditions are met | Access does not automatically delete data |
| **Restriction of processing** | Limit processing activities under conditions | May accompany disputes over data accuracy |
| **Objection** | Object to certain processing with relevant bases/conditions | Does not replace a request to view information |
| **Withdrawal of consent** | End permission for consent-based processing | Does not affect lawfulness of prior processing under GDPR Article 7(3) |
| **Data portability** | Receive and potentially transmit data within GDPR Article 20 scope | Has separate conditions and a distinct dataset; not identical to Article 15 |
| **Decision explanation** | Understand logic, impact, or exercise human intervention rights in certain contexts | May relate to Article 15, though not every request is an algorithmic request |
| **IT system access** | Log in, query databases, grant technical permissions | Not a right to hand admin credentials to data subjects |

### 4.1. Access vs. Portability

Under GDPR Article 20, data portability has specific conditions such as **data provided by the individual**, processing based on certain specified legal grounds, and carried out by automated means. The right of access under Article 15 has a different scope, covering relevant personal data undergoing processing when conditions are met.

Therefore **do not limit DSARs solely to fields eligible for export via a "Download my data" feature**. Self-service tools can be very useful, yet may not cover all data required under an access request.

### 4.2. Access Does Not Automatically Mean Entire Raw Documents

An internal record may contain both data about the requester and data about others, trade secrets, or out-of-scope content. Evaluate **which personal data must be provided**, how to make explanations clear, and valid limitations, rather than defaulting to handing over the entire document or refusing outright.

## 5. Who Can Request and Through Which Channels?

### 5.1. Requests from the Data Subject Directly

Learners may use an account portal, privacy email, support channel, or other methods appropriately published by the organization. Do not assume only requests explicitly titled "DSAR" require handling. A message saying "Show me all personal info you store about me" generally needs to be evaluated as a rights request.

### 5.2. Authorized Representatives

There may be valid representatives acting for an individual, e.g., under authorization or rules concerning minors. Check:

- Does the representative's identity need verification?
- What is the appropriate basis/evidence of authority under applicable law?
- Which data and purposes fall within the authorization scope?
- Is there risk of disclosing the individual's data outside the representation scope?
- Should the independent privacy interests of a child or vulnerable individual be considered?

Do not automatically hand over all of a learner's data to any relative simply because they share a last name or know contact details.

### 5.3. Requests Sent to the Wrong Department

A support agent, instructor, or engineer may receive a request via ordinary channels. Have a workflow to **route to the right point of contact, log the receipt timestamp, and avoid creating extra copies of personal data**. Slow internal forwarding must not cause the organization to miss statutory deadlines.

### 5.4. Do Not Force Users into Exactly One Channel Where Law Disallows Restrictions

A self-service portal can be convenient, but does not automatically allow ignoring valid requests submitted through other channels. Have a process to recognize requests, guide users to secure channels when needed, and avoid unnecessary barriers.

## 6. Overall DSAR Workflow

~~~mermaid
flowchart TD
    A[Receive request] --> B[Classify right and record timestamp]
    B --> C[Verify identity/authority proportionately]
    C --> D[Understand request scope and applicable law]
    D --> E[Consult data inventory and identify relevant systems]
    E --> F[Retrieve data across systems and processors]
    F --> G[Review completeness, others' data, and exceptions]
    G --> H[Compile data and explanatory information]
    H --> I[Verify security of delivery channel]
    I --> J[Send response and guide on follow-on rights]
    J --> K[Store minimal evidence, close case, and improve]
~~~

This is a work framework; specific legal situations may require interim notice milestones, extensions, or different handling. **There is no need to wait for every piece of info before starting review**: teams can prepare sources and assess appropriate verification in parallel.

### 6.1. Assigning Responsibility for Each Step

| Step | Typically accountable contact | Required trail |
| --- | --- | --- |
| Intake | Support / privacy operations | Timestamp, channel, request content |
| Scope & law | Privacy / legal with processing owner | Right to execute, conditions, deadlines |
| Verification | Appropriate identity / support | Minimal verification outcome |
| Data discovery | Data owner, engineering, security | List of sources, search method, results |
| Processors | Vendor management / controller | Request to processor, response |
| Filtering & exceptions | Privacy / legal, data owner | Reason and restricted scope |
| Response | Case owner | Content, channel, timestamp |
| Post-check | Privacy operations / audit | Evidence, errors, and improvements |

A small organization may combine roles, but must know **who holds decision-making authority** and avoid individual engineers sending unreviewed data directly.

## 7. Identity Verification: Secure Enough Without Over-Collecting

The right of access involves private data; **delivering to the wrong person is a personal data breach**. However, demanding excessive identity documents can also intrude on privacy and create added risk.

### 7.1. Risk-Based Assessment

Examples:

- User **already logged in** with appropriate authentication: leverage the existing session and auth method without demanding unnecessary documents.
- Request via email from an unverified address: may require cross-checking information or proportionate additional authentication.
- Request for health, payment, or highly sensitive records: may require a higher identity assurance level.
- Representative: verify both identity and scope-appropriate authority.
- User who lost email/account access: provide a secure recovery path rather than refusing indefinitely by default.

Under **GDPR Article 12(6)**, where the controller has **reasonable doubts concerning the identity** of the natural person making the request, it may request the provision of additional information **necessary** to confirm identity.

### 7.2. Practices to Avoid

- Forcing every requester to submit ID card photos when a less intrusive authentication method is already sufficiently secure.
- Asking for the user's password over email/chat.
- Sending OTP codes or sensitive links over uncontrolled channels.
- Collecting biometric data just to fulfill a request that does not warrant that assurance level.
- Keeping copies of ID documents without a deletion schedule and proper access controls.
- Using verification as an unreasonable delay tactic.

### 7.3. Distinguishing Request Verification from Account Verification

An access request may come from someone who used to have an account but can no longer log in. Do not confuse "unable to log in" with "having no rights". Maintain a feasible verification path that limits data collection and balances the risk of wrong disclosure against wrongfully denying a valid right.

## 8. Request Intake: Scope and Clarification

A request can be broad: "I want all data about me." Do not automatically narrow it to "profile info only" or demand users list exact technical table names.

### 8.1. When Can Clarification Be Requested?

If an organization processes a **large quantity of information** about the individual, asking them to specify the datasets or activities of interest can help deliver what they need. GDPR Recital 63 mentions requesting clarification when the controller processes a large quantity of information concerning the data subject.

However, clarification must not become a **condition that strips away or unreasonably narrows the right of access**, especially since individuals cannot know database table or system names.

### 8.2. Sample Acknowledgement of Receipt

> "We have received your request to access your personal data. To protect your information, we will verify your identity where necessary and locate data within the scope of your right of access. If you wish, you may let us know whether you are particularly interested in your account, learning progress, or other activities; this helps us prioritize, though it does not automatically limit your broad request."

Use templates only when they match the organization's actual workflow and legal obligations.

## 9. Deadlines, Fees, and Refusals Using GDPR as an Example

### 9.1. Response Deadlines

Under **GDPR Article 12(3)**, the controller must provide information on action taken on a request **without undue delay and in any event within one month of receipt of the request**. This period may be extended by **two further months** where necessary, taking into account the complexity and number of requests; the controller must inform the data subject of any such extension and the reasons within **one month** of receipt.

Under **Article 12(4)**, if the controller does not take action on the request, it must inform the data subject of the reasons, the right to lodge a complaint, and the right to seek a judicial remedy under specified conditions within the relevant timeframe.

**Do not treat "one month" as automatically equal to "30 days" in every calendar**, nor treat having multiple systems as an automatic reason for extension. These deadlines are GDPR examples; other laws have their own rules.

### 9.2. Fees and Repetitive Requests

Under **GDPR Article 12(5)**, providing information and taking action on certain rights is in principle **free of charge**. Where requests are **manifestly unfounded or excessive**, in particular because of their repetitive character, the controller may apply options permitted by the article, such as charging a reasonable fee or refusing to act, while **bearing the burden of demonstrating** the manifestly unfounded/excessive character.

Under **Article 15(3)**, for any **further copies** requested by the data subject, the controller may charge a **reasonable fee based on administrative costs**. Do not infer that "any second request allows charging a fee" without evaluating specific conditions.

### 9.3. Distinguishing "Difficult" from "Unfounded"

The fact that data spans multiple systems, resides in logs, or requires reviewing others' data does not by itself prove a request is unfounded. Workflows must distinguish cases genuinely permitted to be restricted by law and record accountable reasons.

## 10. Scoping Data: Places Easily Overlooked

A "Download data" portal often exports only account and progress info. A broad access request may require checking additional sources within legal scope.

| Source | Potentially relevant data | Risk of omission |
| --- | --- | --- |
| Account DB | Name, email, phone, learner ID | Extracting only fields shown in UI |
| Course records | Enrollments, grades, progress, feedback | Forgetting history and auxiliary tables |
| Documents / attachments | Files, submissions, certificates | Querying only tabular data |
| CRM / marketing | Marketing segments, contact history, preference status | Assuming CRM belongs to a vendor so no need to check |
| Support system | Tickets, emails, support notes | Personal data embedded in free-form text |
| Analytics / warehouse | Event IDs, segments, activity sequences | Indirect identifiers or multiple versions |
| Profiling / AI | Features, labels, predictive scores, related outputs | Providing only input data while omitting inferred data |
| Logs / traces | IP, request ID, behavior, error messages | No direct user ID yet linkable |
| Security / audit stores | Login activity, relevant investigations | Exceptions and limits needing separate review |
| External services | Email provider, analytics vendor, cloud | Failing to coordinate with the right processors |
| Device / cache | Local data or synced data | Confusing device-only data with data processed by the organization |
| Backups | Copies with lifecycles distinct from primary stores | Ignoring existence and retrieval limits of copies |

This list represents **sources to evaluate**, not a rule that all data in every source must be exported verbatim for every request. Analyze relevant personal data, processing activities, exceptions, linkability, and corresponding obligations.

## 11. Data Discovery and Mapping Are the Foundation of Access Rights

### 11.1. Flow Diagram

~~~mermaid
flowchart TD
    U[Learner] --> APP[Web/mobile]
    APP --> ID[(Identity/profile)]
    APP --> PROGRESS[(Learning progress)]
    APP --> ANALYTICS[Analytics SDK]
    APP --> SUPPORT[Support tickets]
    PROGRESS --> DW[(Data warehouse)]
    DW --> MODEL[Recommendation model]
    ID --> EMAIL[Email processor]
    APP --> LOG[(Logs/traces)]
    ID --> BACKUP[(Backup)]
    PROGRESS --> BACKUP
~~~

In a DSAR, do not look solely at the direct path from the user to the primary DB. Data also flows through **analytics pipelines, email providers, logs, reports, inference, and backups**. Each flow needs an owner and a method to search data by appropriate identifiers.

### 11.2. Sample Inventory for Access Rights

| Inventory field | Why needed |
| --- | --- |
| Dataset/system | Name of system storing or processing data |
| Controller/processor role | Who decides, who executes, and who must assist |
| Data categories | Types of personal data that may exist |
| Identifiers | User ID, email, profile ID, session/linkage identifiers |
| Sources | Collected directly, imported from partners, or inferred |
| Purposes/legal basis | Purposes and legal bases/conditions for processing |
| Search method | API, approved queries, or support tools |
| Data format | Tables, files, JSON, messages, logs, images/audio |
| Third-party content | Whether others' data exists and redaction is needed |
| Retention | Retention schedule, archive, backup, and conditions |
| Response owner | Who generates and verifies response data |
| Exceptions | Legal limitations that may apply |
| Last validation | Most recent test of retrieval capability |

This table both speeds up DSAR handling and helps detect when the organization collects excessive unnecessary data.

## 12. Finding the Right Individual Across Multiple Identifiers

One person may appear in systems under:

- Current email and previous emails.
- Account ID / learner ID.
- School or partner ID.
- Device / session IDs.
- CRM or email provider IDs.
- Request IDs linked to the account.
- Profile versions after imports, migrations, or account merges.

### 12.1. Do Not Search Only Current Email

If a learner changed their email, searching only the new address may miss data in CRM, support, or older logs. A controlled **identity resolution** model is needed: which identifier links exist, is there evidence, and is it certain they belong to the same person?

**Risk:** Two people with similar names or sharing a family email may be wrongly merged, causing a data leak. Do not use speculative information to decide an account belongs to the requester.

### 12.2. A Mapping That Must Be Protected

~~~text
subject_reference
    -> account_id
    -> known_verified_previous_identifier
    -> vendor_reference
    -> linked_data_sources
~~~

Do not build a "super ID" tracking every behavior just to make DSARs easier. A lookup mechanism can operate on links **genuinely needed for lawful purposes**, with clear permissions, retention limits, and evidence. Privacy by Design must balance rights feasibility against **not unreasonably increasing data linkage**.

## 13. Structured Data, Unstructured Data, and Others' Data

### 13.1. Structured Data

Account, progress, and grade databases typically have clear schemas; they can be queried by account, exported for approved fields, and have internal codes explained.

Example:

~~~json
{
  "account": {
    "email": "learner@example.invalid",
    "language": "vi"
  },
  "learning": [
    {
      "course_code": "PRIVACY-FOUNDATIONS",
      "status": "completed"
    }
  ],
  "preferences": {
    "optional_analytics": "withdrawn"
  }
}
~~~

**Do not export password hashes, auth tokens, API keys, or sensitive security secrets** as a default response; if some part constitutes personal data, evaluate access rights alongside legal limits and rights of others, finding ways to provide useful content without creating risks.

### 13.2. Unstructured Data

Support tickets, internal emails, attachments, messages, text files, images, audio recordings, or logs contain large amounts of free text. They may contain data about multiple people simultaneously.

A sentence in a ticket:

> "Learner A reported unable to view lesson. Instructor B noted another group of learners had a similar issue."

The portion concerning the requester must be assessed; do not automatically send the entire thread containing contact details, private remarks, or data of other learners.

### 13.3. A Document About an Individual Does Not Mean Delivering the Document As-Is

A contract, email, or report may contain personal data about the requester **and** other content. The response should provide data within the scope of the right truthfully, completely, and understandably; sometimes this requires **extracting, creating a separated copy, or redacting others' data**.

Do not use the presence of organizational secrets in a document to automatically refuse all related personal data.

## 14. Inferred Data, Profiling, and AI Within Review Scope

A model may generate:

- "Dropout risk" prediction scores.
- Learning interest clusters.
- Support tier classifications.
- Anti-fraud profiles.
- Embeddings or attributes attached to a profile.
- Automated evaluation outputs in a workflow.

Such outputs may constitute **personal data if they relate to an identified or identifiable individual**. Do not omit them simply because the learner did not enter them.

### 14.1. Access to Inferred Data and Right to Explanation

Distinguish:

1. Does **the actual value or label attached to the person** fall within the personal data scope to be provided?
2. Must **information on purposes, data categories, sources, recipients, and retention** be provided?
3. Does **automated decision-making/profiling** fall under specific information obligations such as GDPR Article 15(1)(h) or other rules?
4. Are there other rights regarding the output or decision, such as rectification, objection, or human review, under applicable conditions?

Do not mistakenly think every simple recommendation score is automatically an Article 22 GDPR decision, nor use the label "just AI" to ignore inferred personal data.

### 14.2. Meaningful Information About the Logic

Where Article 15(1)(h) applies, GDPR refers to meaningful information about the logic involved, significance, and envisaged consequences in referenced automated decision-making cases. Answering "the system uses modern AI" usually does not help users understand.

A better description may state **the main data categories, the model's function, how outputs affect the experience, and how learners can request review**, within legal scope. It is not necessary to publish source code or protected secrets, but algorithmic secrecy cannot be invoked to deny all mandatory information.

### 14.3. Issues with External AI Systems

If a chatbot or AI provider receives learner prompts, conversations, or files, review:

- Is content stored at the organization and the provider?
- Are there logs, caches, transcripts, or analytics copies?
- Does the provider process on the organization's behalf or for its own purposes?
- Is the model retrained on the data?
- Can data or outputs be linked back to the learner?
- How do access scope and exceptions apply?

Do not promise access to "all of the model's knowledge" just because the user's data was once in a processing set; evaluate **actual personal data, linkability, and statutory requirements**.

## 15. Logs, Metrics, Traces, and Security Data

An access request is not necessarily limited to operational databases. Logs may contain IPs, user IDs, paths, request IDs, and error messages with personal data. Traces may carry identifiers and per-request events. Metrics labeled with user IDs can become per-person trails.

### 15.1. Common Difficulties

- Logs lack a consistent subject ID field.
- Data is truncated or time-partitioned.
- Only a request ID links to an account via another system.
- Data mixes multiple people in the same message.
- Security logs contain sensitive investigative information.
- Backends restrict querying by individual.
- Backups exist but cannot immediately retrieve single records.

### 15.2. Retrieval Scope to Consider

Do not assert that **every technical log line must be handed over verbatim**. Determine what relevant personal data is being processed, applicable law, valid limits or exceptions, and the level of copy needed for the user to understand the data.

For instance, logging full tokens in logs is a design flaw to fix; do not place active tokens in an unprotected response file and call it "transparency".

### 15.3. Privacy by Design Lessons

If from the start only route templates, error codes, and controlled request IDs are logged, the DSAR program has less redundant data and risk. Minimization and retention limits reduce retrieval burden, though **data must not be deleted to evade a valid request** when preservation or handling obligations apply.

## 16. Copies, Export Files, and Understandable Formats

### 16.1. Multiple Delivery Formats

- Clear data tables in the user portal.
- CSV files for tabular data.
- JSON for multi-level nested structures.
- PDFs or explanatory documents for data categories.
- Copies or excerpts from emails, notes, and documents.
- A multi-file data package with an index, glossary, and appropriate metadata.

Choice depends on data type and applicable obligations. **A complete ZIP file that the user cannot interpret** may need an accompanying explanatory guide to ensure understandability.

Under GDPR Article 15(3), where the data subject makes the request by electronic means, information shall be provided in a **commonly used electronic form** unless otherwise requested by the data subject, subject to the article's conditions.

### 16.2. Explaining Internal Codes and Fields

| Technical field | User-facing explanation needed |
| --- | --- |
| learner_id | Internal account ID |
| status_code | Learning/enrollment status and meaning of each value |
| recommendation_score | Computed recommendation score, meaning, and usage context |
| consent_version | Version recording the choice |
| created_at | Record creation timestamp and timezone |
| vendor_ref | Identifier at relevant provider, if in scope |

Do not alter actual data to make the story look nicer. When format conversion is needed, preserve necessary values, add separate explanations, and document transformations.

### 16.3. Do Not Assume Data Portability Uses the Same Format

An export for the right of access may prioritize **understandability and security**, while data portability has specific format requirements under applicable legal conditions. If a user requests both, evaluate each right rather than returning one file and treating both as complete.

## 17. Protecting Others' Data in Responses

A group assignment or support ticket may contain personal data of multiple people. GDPR Article 15(4) states the right to obtain a copy shall not adversely affect the rights and freedoms of others. Recital 63 mentions others' rights, including trade secrets or intellectual property in appropriate contexts, yet **this should not be relied upon to refuse all information**.

### 17.1. Group Assignment Example

Learner A requests to see data from a group assessment record. The record has feedback on A as well as personal info of B and C.

A possible approach:

- Provide content constituting personal data concerning A within scope of the right.
- Consider redacting B and C's names/private details if needed to protect their rights.
- Ensure the remaining content **remains meaningful**, not redacted to the point the learner cannot understand data about themselves.
- Document the basis and execution method when applying restrictions.

### 17.2. Do Not Use Redaction to Erase Unfavorable Content

A negative comment about a learner may still be personal data concerning them. Do not redact it simply because the content is inconvenient for the organization. Distinguish **protecting legitimate rights of others** from **evading accountability**.

### 17.3. Data Contributors Also Have Rights

An instructor or support agent may have personal data in a document. When restriction is needed, assess the legitimate level of protection and the impact on the learner's right of access, rather than redacting all names regardless of context.

## 18. Trade Secrets, Security, Disputes, and Exceptions

Limits on the right of access may relate to:

- Rights and freedoms of others.
- Data protected by professional secrecy obligations or legal privilege under relevant law.
- Certain security, investigative activities, or other obligations with specific exceptions.
- Restrictions validly prescribed by law under defined conditions.

**There is no blanket rule:** "if it is an internal document, production database, or algorithm info, the entire request is refused."

### 18.1. How to Decide When Exceptions Apply

1. Identify the **specific legal provision** that may apply.
2. Identify the **actual dataset or fields** affected.
3. Check whether remaining parts, excerpts, or suitable redactions can be provided.
4. Assess the risk of disclosure to others and the impact of withholding.
5. Record the rationale, approver, and scope.
6. Respond with the content and within the timeframe required by law, including information on complaint/remedy rights if applicable.

### 18.2. Refusals Must Be Substantiated

Do not use reasons like "too much effort", "data is too sensitive", "stored in the cloud", or "vendor lacks an export button" to deny rights by default. Those issues may call for **technical solutions, coordination, and exception assessment**, rather than automatically invalidating the request.

## 19. Security When Delivering Data

A DSAR response package may contain more information than the user ever saw in a single session: emails, phone numbers, learning results, marketing status, support records, and inferred data. Hence **delivery** is a high-risk stage.

### 19.1. Do Not Send Over Insufficiently Protected Channels

Measures to consider:

- Authenticated download portal with proper session and permissions.
- Time-limited download links, single-use scope, or download count limits when needed.
- Appropriate encryption in transit and at rest.
- Separating decryption passwords from the file delivery channel when using encrypted archives.
- Carefully checking addresses/recipients before sending.
- Limiting support staff access to full compiled datasets.
- Access and download logging at necessary levels.
- Auto-expiring temporary files after completion per policy.

### 19.2. Do Not Put Full Sensitive Data into Internal Emails

A common habit is support exporting a ZIP and emailing it across departments for review. This creates many **hard-to-control copies**. Use a role-restricted review workspace/workflow with temporary storage, field-masking tools, and post-completion deletion policies.

### 19.3. Integrity and Preventing Misdelivery

Verify the final file matches the right person, right data timestamp, right scope, and contains no others' data outside permitted conditions. Manifests, checksums, and approval steps can be used for high-risk response packages; do not expose keys or security details to recipients.

## 20. Role of Processors and Recipients

A controller may engage processors to store data, send emails, run analytics, provide customer support, or operate AI systems. The DSAR workflow must be able to locate and handle data at those services within accountable scope and applicable law.

### 20.1. Typical Responsibilities

| Entity | Tasks to define |
| --- | --- |
| Controller | Intake, assessment of rights/bases, source coordination, response, and accountability |
| Processor | Assist in retrieval, restriction, security, and data provision per valid instructions/obligations |
| Subprocessor | Assist within permitted scope and related bindings |
| Independent controller | Holds separate obligations for data/purposes it decides |
| Support / instructors | Route requests and provide relevant data per assigned permissions |
| Privacy / legal | Assess exceptions, deadlines, response content, and obligations |

Do not assume every recipient is a processor. An educational partner may determine its own purposes; in that case the organization must clarify roles and how to guide users appropriately.

### 20.2. Contracts Must Support Practical Rights Execution

A DPA/agreement should clarify:

- Workflow for requesting assistance with rights execution.
- How to look up data by appropriate identifiers and prevent misidentification.
- Internal turnaround times so the controller still meets statutory deadlines.
- Export formats and capability to search data in logs/backups.
- Permission limits, encryption, and handover channels.
- Handling subprocessors and incidents.
- Evidence of execution and cleanup of temporary data after requests.

A contract clause stating "vendor assists upon request" does not help if in reality the vendor **cannot query or export relevant data**.

## 21. Data Across Multiple Countries and Recipients Outside the Region

Access requests may raise questions about **recipients in other countries** and **safeguards for data transfers**. Under GDPR Article 15(1)(c), information on recipients or categories of recipients specifically includes those in third countries or international organizations; Article 15(2) relates to appropriate safeguards under Article 46 when data is transferred.

Distinguish:

- Primary **data storage region**.
- **Backup region**.
- **Locations of personnel with remote access**.
- **Partners/vendors and subprocessors**.
- **Export or copy flows** via analytics, reporting, email, and support tools.

Do not declare "no cross-border data transfer" solely because primary servers are located domestically. Conversely, not all remote access from elsewhere is automatically unlawful; evaluate specific conditions and safeguards.

## 22. Deleted Data, Backups, and Technical Limits

### 22.1. If Data Was Validly Deleted

The right of access targets data **undergoing processing** under applicable law. If data genuinely no longer exists under the organization's control and is no longer processed, answer accurately according to the lookup result; do not recreate or re-collect new data merely to build a complete historical dossier.

### 22.2. If Backups Exist

Backups may hold copies from prior points in time; the question is the extent to which data is still processed, retrievability, applicable law, and request scope. Do not assert "backups never count" in all cases, nor assume the entire production system must be restored just to export one record when alternatives exist. You should:

- Inventory backups and their retention durations.
- Determine whether they can be safely queried or restored.
- Assess legal obligations and practical technical feasibility.
- Control restoration so it creates no extra risk or reactivates deleted data.
- Document decisions and valid exceptions if any.

### 22.3. If Systems Lack Metadata

For example, a business cannot tell which partner received data because a legacy system only had a `shared=true` flag. Do not **fabricate a recipient list** in the response. Find available evidence, determine legally required info, log the gap, fix the architecture, and communicate truthfully within permitted scope.

## 23. Privacy by Design for Accessibility of Rights

DSAR fulfillment capability should be designed **before putting a product into operation**, rather than writing ad-hoc query scripts when users make requests.

### 23.1. Designing on Minimization Principles

- Reduce data that does not serve the purpose.
- Name fields clearly and maintain glossaries.
- Assign an owner to each dataset and system.
- Scope identifiers by purpose, avoiding unreasonable cross-tracking.
- Provide a reliable way to locate data by verified identifiers.
- Provide mechanisms to filter others' data and exceptions.
- Separate permissions for **retrieval**, **compilation**, and **delivery**.
- Enforce lifecycles for temporary files and exported data.
- Govern processors and support request channels.
- Verify export capability whenever adding a new SDK, vendor, or source.

### 23.2. Reference Architecture

~~~mermaid
flowchart TD
    R[DSAR intake and case management] --> V[Identity/authority verification]
    V --> O[Least-privilege orchestrator]
    O --> A[Account/profile adapter]
    O --> B[Learning progress adapter]
    O --> C[Support/CRM adapter]
    O --> D[Analytics/AI adapter]
    O --> E[Vendor request adapter]
    A --> F[Access-restricted staging]
    B --> F
    C --> F
    D --> F
    E --> F
    F --> Q[Review: scope, redaction, exceptions]
    Q --> P[Secure response package]
    P --> L[Delivery, audit, and cleanup]
~~~

**The orchestrator** must not hold unlimited admin rights across all stores just to speed up DSARs. Use restricted service accounts, logging, purpose-bound execution per case, export limits, and access reviews. Staging must have an appropriate deletion schedule rather than becoming a second data lake.

### 23.3. Exporting by Data Contract Instead of Copying Databases

Each system can expose an adapter returning necessary personal data and metadata in a standardized format:

~~~json
{
  "dataset": "learning_progress",
  "subject_ref": "learner_example_101",
  "data_categories": ["completed_lessons", "current_progress"],
  "items": [
    {
      "lesson_code": "PRIVACY-INTRO",
      "status": "completed"
    }
  ],
  "source": "learning_platform",
  "purpose": "provide_learning_progress",
  "data_owner": "learning_team"
}
~~~

Simulated example; a real response must identify recipients, retention, exceptions, and other details in appropriate sections. Do not expose internal hostnames, internal keys, or infrastructure secrets unnecessary for users to understand their data.

## 24. Pseudocode: Orchestrating an Access Request

~~~text
function handleAccessRequest(request):
    case = record_request_and_applicable_deadline(request)
    identity = verify_requester_and_authority_proportionately(request)
    if not identity.sufficient:
        request_only_necessary_additional_verification()
        track_case_until_resolved_under_applicable_rules()
        return

    scope = interpret_request_under_applicable_law(request)
    sources = data_inventory.find_relevant_sources(identity.subject, scope)

    results = []
    for source in sources:
        authorized_connector = connector_with_least_privilege(source)
        records = authorized_connector.find_personal_data(identity.subject)
        results.append(records)

    response = review_personal_data_scope(results)
    response = protect_rights_of_others_and_apply_lawful_limits(response)
    response.add_required_processing_information()
    verify_completeness_and_correct_recipient(response)
    securely_deliver(response, identity.authorized_channel)
    retain_minimal_case_evidence()
    delete_temporary_export_under_policy()
~~~

This is a **workflow illustration**. In production, do not run a job that automatically exports all info prior to identity verification, do not call external services with broad permissions without safeguards, and do not assume one generic redaction function suffices for every dataset.

### 24.1. Protecting Against Late-Arriving Data

While a DSAR is underway, data may change. Define **a scope cutoff/snapshot timestamp**, consistent query mechanisms, and how changes are explained if they impact the response. Do not falsify history or alter source data to make the export look consistent.

### 24.2. Preventing Misuse of Internal Tools

Someone authorized to operate DSAR workflows must not arbitrarily run queries like "all learners with low scores" outside a case. Enforce bindings to case IDs, subject references, source scopes, access logs, and approval workflows for particularly sensitive sources.

## 25. Sample DSAR Processing Record

~~~yaml
# Teaching template, not a mandatory schema.
case_id: dsar-illustration-001
right: access
request_received_at: 2026-11-30T02:00:00Z
jurisdiction_and_deadline: to_be_assessed_under_applicable_law
requester:
  reference: learner_example_101
  identity_verification: verified_using_proportionate_method
  representation: none
scope:
  request: all_personal_data_within_applicable_right
  clarification: not_required
systems_reviewed:
  - account_profile
  - learning_progress
  - support_tickets
  - analytics_if_applicable
  - recommendation_data_if_applicable
  - third_party_processors
other_sources_to_assess:
  - logs_and_traces
  - archives_and_backups
response:
  processing_information: prepared_from_verified_inventory
  personal_data_copy: reviewed
  third_party_data_review: complete
  lawful_limitations: documented_if_any
delivery:
  channel: authenticated_secure_portal
  status: pending_delivery
temporary_exports:
  cleanup: after_case_completion_per_policy
accountable_owner: privacy_operations
final_review: required
~~~

Entries like **to_be_assessed_under_applicable_law** or **pending_delivery** must be completed with real facts before closing a production case; they are not proof that the right has been fulfilled.

### 25.1. What Should Case Records Retain?

- Timestamp, channel, request type.
- Verification and authority outcomes at the necessary level.
- Scope/basis and any actual clarification steps.
- Sources queried, processors contacted.
- Outcomes of exception and third-party protection reviews.
- Timestamp and channel of response delivery.
- Challenges, complaints, and next steps.
- Temporary data deletion schedule and case record access permissions.

**There is no need to keep a full copy of every export package indefinitely** solely to prove a reply was sent. Choose a level of evidence sufficient for accountability obligations while limiting access and retention.

## 26. How Should an Understandable Access Response Be Structured?

A response package may include:

1. **Introduction:** confirms scope and data cutoff timestamp in the response.
2. **Processing activities:** purposes, legal bases/conditions where needed, data categories.
3. **Data sources:** direct, indirect, and relevant sources.
4. **Recipients:** parties/recipients or categories within obligation scope.
5. **Retention periods:** durations or criteria per data category.
6. **International transfer details:** where required by law and applicable.
7. **Rights:** rectification, erasure, restriction, objection, complaint, and related rights under law.
8. **Automated decision-making/profiling:** legally required content where applicable.
9. **Copy of personal data:** organized by purpose or system, with field explanations.
10. **Withheld portions:** transparent description of limits/exceptions and reasons to the extent permitted by law.
11. **Contact channel:** how to request clarification, correct inaccurate info, or exercise other rights.

### 26.1. Sample Introduction

> "We have reviewed the datasets associated with your verified account within the scope of your request. The package includes information on processing purposes, data categories, sources, recipients, retention, and a copy of personal data within the scope of provision. Technical fields are explained in the glossary. If you notice inaccurate information or need clarification, you may contact us through the channel listed at the end of this response."

Do not use the template verbatim if the organization **has not yet verified sufficient sources** or is applying exceptions requiring different explanations.

### 26.2. Note on Third-Party Data

If a portion is redacted to protect others, include an appropriate note such as "certain identifying information of other individuals has been restricted under applicable conditions". Do not disclose the protected content itself within the explanation.

## 27. End-to-End Scenario: Learner Requests All Data

### 27.1. Hypothetical Context

The **StudyHub** platform has:

- Account profiles and email change history.
- Learning progress, submissions, certificates.
- Support ticket system.
- Analytics SDK and data warehouse.
- AI recommendation system generating a "dropout risk" label.
- External email delivery service.
- Login logs and backup stores.

Learner **M** sends: "I want to know all data stored about me, why I was placed in the low-engagement group, and which parties have that data."

A support agent plans to reply with a screenshot of the account profile, since that is the only data visible in the admin UI.

### 27.2. Why Is That Insufficient?

A profile screenshot can omit:

- Progress/submissions and data versions.
- Support emails or notes about M.
- Analytics data linkable to M.
- Inferred labels/scores and the systems generating them.
- Email providers or partners receiving data.
- Relevant logs and retention periods.
- Information on purposes, sources, rights, and automated decisions needing assessment.

### 27.3. Phased Handling

**Phase 1 – Intake and Verification**

Log the request, check applicable law, and verify the requester using an appropriate method. Do not ask M for a passport if the login session and current authentication method suffice for the risk of the information to be provided.

**Phase 2 – Discovery**

Use the inventory to locate relevant systems. Identify old account IDs, previous emails, and partner IDs that can be reliably linked.

**Phase 3 – Collection**

Retrieve progress, tickets, analytics, AI labels, and processor info under assigned permissions. Review logs and backups within scope/conditions. Do not grant broad database query rights to every support agent.

**Phase 4 – Review**

Check instructor notes containing info about other learners; others' data is protected by law. Determine whether the "low-engagement" label is personal data about M and describe the label's function.

**Phase 5 – Response**

Provide processing info, a copy of in-scope personal data, label/code glossaries, recipients, retention periods, and rights. Use a secure channel; explain scope or valid limits.

**Phase 6 – Post-Check**

Record completion status, clean up temporary exports, update the inventory if missed sources were discovered, and add test cases to avoid recurrence.

### 27.4. Outcome Matrix

| Source | Data about M | Evaluation action |
| --- | --- | --- |
| Account | Email, learner ID, language preference | Export relevant data, explain codes |
| Learning | Completed lessons, progress, assessments | Provide within scope of right, check others' data in group work |
| Support | Relevant tickets and notes | Review third-party content, extract/redact validly |
| Analytics | Events linked to account/device | Check actual personal data and necessity |
| Recommendation | Scores/labels about M | Check inclusion in data scope and profiling/logic info if applicable |
| Email processor | Send history and recipient data | Coordinate per role/contract |
| Security logs | Logins, IPs, and events | Evaluate personal data, limits, and security factors |
| Backup | Historical copies | Evaluate obligations, retrievability, and valid exceptions |

### 27.5. Decisions Requiring Substantiation

- If M cannot view the full assessment document containing others' data, where exactly does the boundary lie?
- If the "dropout risk" label is an automated inference, how will the organization explain its purpose, usage, and consequences?
- If the CRM only holds an old email, is there sufficient evidence it belongs to M?
- If a vendor does not support per-account export, what solution can be built within the applicable deadline?
- If certain sources have validly expired, how to respond truthfully without fabricating data?

There is no default answer of "everything allowed" or "nothing allowed"; handle according to applicable rights and legal conditions.

## 28. Security Incidents Can Occur Inside the DSAR Workflow Itself

Notable risks include:

- Sending the response file to the **wrong email** due to picking the wrong contact.
- Confusing two people with similar names during verification.
- Using unauthenticated, non-expiring download links.
- Support staff leaving ZIP files in a shared folder.
- Export packages containing IDs and details of other learners.
- DSAR query scripts writing full data into debug logs.
- Sending DSAR requests to vendors accompanied by excessive unnecessary data.
- Temporary files persisting longer than policy schedules.
- Restoring old data causing deleted or corrected info to reappear.

### 28.1. Actions When Misdelivery Is Detected

1. Identify the document, recipient, timestamp, and access exposure.
2. Revoke links / lock access or restrict further access where possible.
3. Preserve minimal evidence without creating additional copies.
4. Assess the data, impact severity, and affected individuals.
5. Determine notification obligations and incident handling per law/contracts.
6. Remediate verification, file labeling, permissions, review, and channels.
7. Conduct a post-mortem to reduce recurrence risk.

The rights execution workflow must **protect the requester**, not create a new data breach vector.

## 29. Privacy Impact Assessment of the DSAR System

A **PIA** or **DPIA** may need screening when designing an access-rights system that operates at large scale, automatically links data across many sources, handles sensitive data, processes children's data, or creates significant risk.

### 29.1. Why Does a Rights Fulfillment System Carry Risk?

A DSAR system may be built as a tool aggregating data from dozens of sources into one personal dossier. It enables rights execution yet can also create **surveillance and aggregation capabilities** exceeding need if left unconstrained.

| Activity | Risk to individuals | Mitigation measures |
| --- | --- | --- |
| Automated multi-ID merging | Wrongly merging profiles, leaking others' data | Linkage confidence thresholds, manual check on ambiguous cases |
| Unrestricted centralized querying | Staff viewing data outside cases | Least privilege, case ID binding, audit, and review |
| Long-term storage of central exports | Increased damage if data leaks | Temp files with TTL, encryption, scheduled deletion |
| Excessive document verification | Collecting highly sensitive ID data | Proportionate verification, no redundant copies retained |
| Unredacted exports | Leaking others' data | Review and legal redaction rules |
| Delivering results via public links | Unauthorized access to personal data | Authenticated, expiring links with recipient checks |
| Processors lacking DSAR controls | Missed requests, data scattered widely | Contracts, APIs, roles, and secure channels |
| Automated rejection due to search errors | Users blocked from exercising rights | Error monitoring, human review, and accountability |

A PIA/DPIA is not merely scoring "high/medium/low": it must describe **purposes, data categories, systems, authorized persons, risks to individuals, safeguards, residual risk, and approvers** per law/process.

## 30. Measuring Effectiveness of an Access Rights Program

Measure both **workflow compliance** and **outcome quality**, not just closed ticket counts.

| Metric | Question |
| --- | --- |
| On-time response rate | Are statutory/process milestones met for each scope? |
| Verification success rate | Can valid requesters easily exercise rights while staying secure? |
| System coverage | Do sources with personal data have adapters/search workflows? |
| Requests uncovering missing sources | Did the inventory miss vendors, logs, warehouses, or AI? |
| Packages needing correction for others' data | Are filters/redaction accurate? |
| Vendor error rate | Do processors assist within appropriate timeframes? |
| Recipient comprehension | Do users understand fields, inferred labels, sources, and rights? |
| Misdelivery incidents | Is the delivery process secure? |
| Temp file lifetime | Are temp files cleaned up per policy? |
| Repeat requests due to incomplete answers | Can explanations and response structure be improved? |

Do not collect additional sensitive behavioral profiles solely to measure these metrics. Prefer **aggregated reporting by request type and system**, accessing specific cases only when investigation is required.

## 31. Implementation and Testing Checklist

### A. Workflows, Rights, and Law

- [ ] Clear, easy-to-find intake channel with an assigned owner.
- [ ] Process to recognize requests even when users do not use the exact term "DSAR".
- [ ] Identified applicable law, scope of rights, deadlines, and exceptions.
- [ ] Identity/representative verification proportionate to risk.
- [ ] Mechanism for appropriate clarification requests without arbitrarily narrowing rights.
- [ ] Handling procedures for repetitive requests, refusals, or fees under legal conditions.
- [ ] Response workflow when no data is found or limitations apply.

### B. Data and Recipients

- [ ] Data inventory includes owners, data categories, purposes, sources, recipients, and retention.
- [ ] Lookup mechanisms include old emails / reliably linked IDs where needed.
- [ ] Databases, tickets, files, analytics, AI/profiling, and logs assessed.
- [ ] Workflows exist for unstructured data and others' data.
- [ ] Processors/subprocessors and independent controllers have clear role assignments.
- [ ] Cross-border storage/access locations and related safeguards identified where applicable.
- [ ] Archive/backup review workflows align with law and practical feasibility.

### C. Protection and Response

- [ ] Retrievers hold least-privilege permissions scoped per case.
- [ ] User data is not dumped broadly into DSAR tool logs.
- [ ] Response packages contain explanations and appropriate actual personal data.
- [ ] Obscure fields/codes have accurate glossaries.
- [ ] Reviewed rights of others, legitimate secrets, and specific exceptions.
- [ ] Recipient checks, secure channels, and link expiration enforced.
- [ ] Deletion deadlines set for temporary files and minimal response evidence.
- [ ] Do not promise immediate deletion/rectification merely because a user requested access.

### D. Maintenance and Improvement

- [ ] Tested scenarios with multiple devices, email changes, and representatives.
- [ ] Tested mixes of structured and unstructured data.
- [ ] Tested unresponsive vendors and unqueryable sources.
- [ ] Tested cases where two individuals' data was mistakenly merged.
- [ ] Re-evaluation workflow when adding new SDKs, AI, stores, or changing retention.
- [ ] Screened for PIA/DPIA when systems aggregate high-risk data.
- [ ] Measured completeness, timeliness, security, and user comprehension.

## 32. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Users have a right of access so they must get SQL access to the database." | The right of access to personal data is not system admin access. |
| "The profile page already displays all data." | CRM, tickets, logs, analytics, AI, and processors may also exist. |
| "Downloading a privacy policy file is enough." | Access rights also cover specific personal data being processed. |
| "Inferred data is not personal data because the user did not enter it." | Labels/scores linked to an identifiable person can be personal data. |
| "All raw logs must be sent verbatim in full." | Must assess personal data, scope of right, rights of others, and exceptions. |
| "If a document contains others' data, refuse everything." | Assess how to provide relevant data while still protecting others. |
| "Data sits with a vendor so the controller need not look for it." | Assess roles/responsibilities, contracts, and rights-assistance flows. |
| "An access request always equals data portability." | GDPR Article 15 and Article 20 have different scopes/conditions. |
| "If a request is too broad, the user must know table names." | Handle reasonable scope, clarify appropriately without creating unreasonable barriers. |
| "Whenever in doubt, demand ID documents in all cases." | Verification relies on reasonable doubt and necessity; do not collect excessive data. |
| "Encrypted or pseudonymized data is no longer personal data." | Linkability/identifiability must be evaluated in context. |
| "Any second request allows charging a fee." | Fees/exceptions must meet statutory conditions; GDPR sets specific rules. |
| "Backups are always outside the scope of rights." | Assess obligations, retrievability, and valid exceptions. |
| "Just emailing a ZIP file completes the task." | Must reach the right person, securely, completely, and understandably. |
| "Not finding data means it does not exist." | Check search limitations and unmapped sources. |
| "The right of access means data must be deleted." | This is distinct from an erasure request, with separate conditions. |
| "Internal info is confidential so nothing needs to be provided." | Check personal data scope and statutory limits, do not refuse mechanically. |
| "DSAR files can be kept forever as proof." | Exports hold substantial personal data; restrict retention and access. |

## 33. Self-Check Questions

**Question 1.** A learner asks "What data do you have about me?", and support sends a profile page screenshot. Is that sufficient?

**Hint:** Not by default. Check other personal datasets, processing info, and legal scope; the profile page is just one source.

**Question 2.** How does the right of access differ from data portability?

**Hint:** The right of access includes confirmation of processing, personal data, and related information under Article 15 scope; Article 20 portability has distinct conditions and datasets.

**Question 3.** What types of information does GDPR Article 15 specify beyond a copy of data?

**Hint:** Purposes, data categories, recipients, retention, other rights, complaints, data sources, and certain automated decision-making info where applicable.

**Question 4.** A learner requests access via an unverified email. Should the full results be sent to that email immediately?

**Hint:** No. Appropriate identity verification is needed; misdelivery risk can be severe. Yet do not demand excessive documents if a safer option exists.

**Question 5.** An assessment report contains data of learners A and B. Can A's entire request be refused?

**Hint:** Not automatically. Check data concerning A, feasibility of extracting/redacting B's info, rights of others, and valid exceptions.

**Question 6.** Under GDPR Article 12(3), what are the default deadline and extension conditions?

**Hint:** Without undue delay and within one month of receipt; extendable by up to two months where necessary due to complexity/number, with notice and reasons given within the first month.

**Question 7.** Should an AI dropout risk score be ignored during a DSAR because it was "machine-generated"?

**Hint:** No. Inferred scores relating to an individual can be personal data, and profiling/automated decision obligations may apply.

**Question 8.** The system has data in logs without a direct user ID. What should be done?

**Hint:** Check linkable identifiers, data mapping, actual data, rights, and exceptions; do not automatically conclude logs are irrelevant.

**Question 9.** Should full exported DSAR files be kept for years "as evidence"?

**Hint:** Not by default. Retain only necessary evidence with an appropriate legal basis, permissions, and retention schedule; temporary exports must be tightly managed.

**Question 10.** A vendor says it has no export button for user data. Can the controller refuse immediately?

**Hint:** Not automatically. Check obligations, contracts, technical capabilities, alternatives, and genuine exceptions; vendor gaps are issues to remediate.

**Question 11.** If a learner requests fixing an error found in the received dataset, is this still only an access request?

**Hint:** The new request may involve the right to rectification; have a workflow to classify and execute the corresponding right under law.

**Question 12.** Why is sending a file to the right email via a non-expiring public link still risky?

**Hint:** The link can be forwarded or leaked, enabling unauthorized access. Channel and download permissions must match sensitivity.

## 34. Comprehensive Case Study Exercise

**Prompt:** The online learning platform **OpenStudy** has accounts, progress, assignment scores, CRM, analytics, a dropout risk prediction model, support tickets, login logs, an email provider, and backup stores. Learner A changed emails twice, used two devices, and previously did group work with learner B. A writes:

> "Please give me a copy of my data, explain why the system considers me at risk of dropping out, which parties have received my data, and retention durations. I also want to know whether classmate B's information appears in the group assignment."

An employee plans to run a script joining the new email across all tables and send a ZIP via a public download link. The analytics vendor says it can only export by device ID; data from the old device is not clearly mapped.

### Tasks

1. **Intake:** identify which parts of the request belong to the right of access and which require assessing others' rights.
2. **Legal:** using GDPR Articles 12/15 as an example, state the required info and deadlines to review; cross-check actual applicable law.
3. **Verification:** design a way to authenticate A and verify old/new emails without requesting excessive data.
4. **Identity resolution:** handle two devices, two old emails, and the risk of misidentifying individuals.
5. **Inventory:** list internal systems and recipients requiring assessment.
6. **AI data:** examine the predictive label, sources, purposes, impact, and logic info where obligations apply.
7. **Others' data:** decide how to protect B in the group document while fulfilling A's rights properly.
8. **Logs/backups:** explain how to assess scope, search, technical limits, and valid exceptions.
9. **Processors:** how to request assistance from analytics/email vendors; how to handle unreliably linked device IDs.
10. **Delivery:** choose a secure channel, format with glossaries, and recipient check steps.
11. **Post-check:** specify temporary file cleanup, evidence, retention, and adapter improvements.
12. **Impact assessment:** list at least three risks of centralizing data from all systems into one DSAR tool.
13. **Testing:** propose test cases for misdelivery, ID mismatch, B's data leaking into A's package, unresponsive vendor, backup restore, and package missing AI data.

### Passing Criteria

The solution must demonstrate a **broad data map properly scoped to the individual**, secure and proportionate verification, grounded handling of inferred data and others' data, an understandable response, secure delivery, processor coordination, and evidence. Do not solve the exercise by granting direct database query access to the learner or sending raw files over a public link.

## 35. Key Takeaways

**The right of access to personal data** enables individuals to know what data about them is processed and understand related processing activities. It is a right concerning **information and personal data**, not technical infrastructure access.

An effective rights-execution system combines **legal bases and deadlines, proportionate identity verification, data inventory, multi-source discovery, processor coordination, protection of others' data, clear responses, and secure delivery**. Privacy by Design builds this capability from the architecture up, reducing redundant data and controlling temporary copies; impact assessments and testing prevent turning a rights workflow into a new source of risk. The ultimate goal is to **give users a truthful, useful, and safe view of their own data, with verifiable accountability**.
