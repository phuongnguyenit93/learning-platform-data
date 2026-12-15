# Scoping Affected Data Subjects

> **Chapter:** Data Subjects and Scope  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the personal data lifecycle: purpose specification, collection minimization, transparent notices, data subject rights, Privacy by Design, sharing, retention, deletion, and privacy impact assessment.  
> **End-to-End Scenario:** An e-commerce platform integrating shipping services, customer care, and behavioral analytics.  
> **Output:** A table defining affected subject groups, data processing boundaries, risks, controls, and items needing verification.

## 1. Why must affected subject scope be defined?

When starting a personal data processing project, asking “How many users does the app have?” is usually **insufficient**. Data may relate to buyers, delivery recipients entered by others, unauthenticated visitors, support staff, people appearing in photos, people mentioned in free-form text, and even people about whom the system generates assessments or scores.

**Scoping affected subjects** is the work of identifying, describing, and verifying **the groups of individuals whose data is processed or who may face impact from a processing activity**, along with lifecycle points where impact arises. This is foundational for data inventorying, risk analysis, notice design, fulfilling subject rights, and privacy impact assessments (PIA/DPIA) when required.

For example, a “send a gift to a friend” feature has one logged-in user yet collects two addresses: the buyer's email and the recipient's address. Inventorying only logged-in accounts misses the recipient. If the app further shares recipient info with a carrier, saves it in exported files, and uses it for ad recommendations, affected scope extends well beyond the checkout screen.

A well-defined scope must answer:

1. **Who?** Which individuals or groups have data involved?
2. **Why?** For which specific purpose is data processed; who decides that purpose?
3. **Where?** Which systems, channels, units, countries, or environments does data enter and exit?
4. **When?** At which step does impact begin, how long does it last, and when does processing end?
5. **How?** How can individuals be identified, tracked, inferred, shared, evaluated, or subjected to decisions affecting them?
6. **How controlled?** How can data be minimized, made transparent, subject rights supported, access/sharing restricted, and deletion verified?

### Lesson goals

You will be able to create a subject-group inventory tied to each data flow; find **direct, indirect, and overlooked** groups; identify expected and unintended impacts; document what is verified versus still uncertain; and translate outcomes into Privacy by Design requirements, tests, and impact assessment inputs.

## 2. Distinguishing “data subjects” from “affected persons”

**A data subject** is an identified or identifiable individual to whom personal data relates under the applicable legal framework. **Affected person** is a helpful phrasing to look more broadly at processing consequences: it may include data subjects and, in some cases, people experiencing indirect consequences.

The two sets do not necessarily overlap completely. A decision based on person A's data can alter benefits or circumstances of relative B. However, **merely because B experiences impact does not automatically make B a data subject of every dataset used**. To determine legal rights and duties toward B, check whether data relates to B, the actual processing activity, and corresponding regulations. In impact assessments, record broader effects without conflating roles.

| Group to consider | Example | How to record in scope |
|---|---|---|
| **Direct subjects** | Account registrant providing email | Record directly collected data, purpose, rights, and notice channel. |
| **Subjects whose info is provided by others** | Gift recipient whose phone number is entered by buyer | Record indirect source, where data is used, transparency approach, and suitable rights support. |
| **Subjects appearing incidentally in data** | Passersby in photos, people named in tickets | Record where unstructured data is stored, identifiability, and access controls. |
| **Subjects observed or inferred by system** | Visitors with tracking IDs; people labeled “churn risk” | Examine behavioral data, identifiers, predictive labels, and linkability. |
| **People potentially facing indirect consequences** | Family members affected by one person's evaluation score | Record under stakeholder impact; verify separately whether personal data about them is processed. |
| **Groups not yet specifically identified by name** | People in camera footage not yet named | Identify by group and context; do not exclude from scope merely because full names are unknown. |

There is no need to collect extra identifying info to “prove” every affected group. Often it suffices to know **the group, relationship to the processing flow, purpose, and risks**. Trying to build a complete list of everyone's names upfront can conflict with data minimization.

## 3. Setting assessment boundaries across six dimensions

Scope should not be described merely as “all customers”. For each feature or processing activity, set boundaries across these six dimensions:

| Scope dimension | Questions to answer | Examples |
|---|---|---|
| **Activity / purpose** | Which activity is being assessed? Are there secondary purposes? | Ordering, shipping, invoicing, behavioral analytics, marketing. |
| **Individual groups** | Who provides, is mentioned, observed, inferred, or impacted? | Buyers, recipients, employees, unauthenticated guests. |
| **Data types and sources** | Directly entered, sent by another party, sensor-captured, or system-inferred? | Forms, partner APIs, cameras, logs, predictive models. |
| **Flows and involved parties** | Where does data go, to whom, via what mechanism? | Shipping API, CRM, notification vendor, analytics warehouse. |
| **Time and state** | When collected, how long kept, how ended, where do copies remain? | After order completion, closed files, rotating backups. |
| **Context and impact level** | Which groups face higher disadvantage or lack control? | Children, employees, people without accounts, profiled individuals. |

Scope documents must clearly separate **in scope**, **out of scope with rationale**, and **unverified**. Never mark a group “out of scope” merely because their data is hard to locate or because they cannot log in to submit requests.

### Three types of scope commonly forgotten

**Scope outside the UI:** data appearing in logs, caches, queues, backups, CSV files, test environments, analytics warehouses, or support systems. People in those records still need consideration.

**Scope outside the organization:** data sent to shipping, payment, email, analytics, storage, or sub-vendors. Determine roles, purposes, receipt scope, processing locations, and end-of-lifecycle controls; do not assume vendors only do what marketing brochures describe.

**Scope beyond initial purpose:** data collected to complete a transaction may later be reused for metrics, advertising, model training, or risk scoring. Every added purpose can change affected groups, risk levels, notices, and processing conditions.

## 4. Seven-step workflow to determine scope

This workflow applies to new designs, reviews of running systems, and feature changes. Use a **shared scoping sheet** with an owner; each step produces verifiable output.

### Step 1 — Write the purpose and describe the processing activity

Start with concrete verbs: “receive delivery address”, “send shipping waybill”, “predict delivery time”, “store support history”, rather than overly broad phrases like “improve experience”. Distinguish core purposes needed to deliver functionality from auxiliary purposes.

**Output:** list of activities, purposes, owners, expected data, and assumptions; note which decisions need Legal/Privacy confirmation under applicable law.

### Step 2 — Draw actual data flows, not just screen flows

Trace: **source → collection → transmission → processing → storage → access → sharing → retention → deletion**. Ask Engineering and Operations about SDKs, APIs, queues, logs, caches, replicas, manual exports, and auxiliary parties. Cross-check design docs against sample payloads and current configs.

**Output:** data flow diagram showing every system, dataset, owner, and recipient; unclear points must be flagged.

### Step 3 — For each dataset, ask “whom does the data relate to?”

Do not guess subjects from table names. Examine relationships in records: who is creator, user, mentioned person, recipient, photographed person, profiled person, or someone identifiable when joining identifiers.

One record can relate to **multiple subjects**. For instance, ticket “Customer An reports courier Bình contacted late” relates to both An and Bình; the ticket submitter is not necessarily the sole subject.

**Output:** list of subject groups tied to each dataset and specific relationship (buyer, recipient, employee, named person, etc.). Flag many-to-many links, indirect sources, and unstructured data.

### Step 4 — Find observed, inferred, or indirectly involved subjects

Inspect data generated **after collection**: evaluation scores, preference profiles, segments, predictions, anti-fraud logs, location data, device IDs. Assess indirect identifiability when joining multiple sources, even without names/emails in the dataset.

Separate groups experiencing broader impact without established personal data relating to them; record them for risk assessment rather than asserting legal rights unilaterally.

**Output:** additional groups, inferred data forms, potential consequences, and confidence level of conclusions.

### Step 5 — Examine circumstances, asymmetry, and consequences for individuals

The same data field can pose different risks across groups. Employee access history may touch workplace monitoring; children's learning data may require special care; continuous location can reveal daily routines; automated risk labels can affect service access opportunities.

Ask: who is least likely to know or object to processing; who does not directly use the service; who could suffer substantial harm if info is exposed, inferred, or misapplied?

**Output:** impact descriptions per group, risks, priority levels, and measures to consider. Do not infer specific legal mandates solely from group names; check applicable regulations.

### Step 6 — Determine outreach, transparency, and rights fulfillment

For each subject group, establish whether they receive appropriate notices, have contact channels, how requests are verified, how relevant records are located, how representatives are checked, and how others' data is protected from exposure. Accountless groups need options other than a “Delete Account” button.

Also inspect third parties and secondary stores so valid requests are handled consistently with error tracking and responses. Rights, exceptions, and deadlines depend on actual legal context.

**Output:** matrix of subject group – info channel – applicable rights – verification method – owner – executing systems.

### Step 7 — Finalize scope, log open items, and create update triggers

Hold a verification review with Product, Engineering/Data, Security, Legal/Privacy, and Operations/Support when needed. Record verified scope, assumptions, unclear groups, residual risks, controls, owners, and triggers forcing re-evaluation: changing purpose, adding fields, adding SDKs, vendors, subject groups, or retention periods.

**Output:** reviewed scope version with evidence, review milestones, and authorized decisions. A “completed” document does not mean all risks vanished.

### Workflow diagram

~~~mermaid
flowchart TD
    A["Purpose and processing activity"] --> B["Map sources, flows, and storage"]
    B --> C["Subject groups in each dataset"]
    C --> D["Indirect groups, inferred data,<br/>non-account individuals"]
    D --> E["Impact, vulnerability,<br/>and risks"]
    E --> F["Notices, rights, sharing,<br/>retention, and deletion"]
    F --> G["Evidenced scope,<br/>open items, and owners"]
    G --> H{"Change in purpose,<br/>data, or recipients?"}
    H -->|"Yes"| A
    H -->|"No"| I["Monitoring and periodic review"]
~~~

## 5. Techniques to uncover overlooked subject groups

### 5.1. Read relationships instead of only reading the users table

An orders table may reference buyer, recipient, seller, ticket creator, and courier. Examine **record – role – individual** links even when a role lacks a dedicated ID field. Names in notes or delivery phone numbers can still relate to an individual.

Build a minimal relationship table:

| Dataset | Relationship to individuals | Source | Account required? |
|---|---|---|---|
| Orders | Buyer, recipient, courier | Buyer and delivery partner | No for recipient / courier |
| Support tickets | Requester, mentioned person, support agent | Submitter, note-taking staff | Not everyone mentioned has an account |
| Analytics events | Person associated with device/session | SDK, browser, server | No |
| Recruiting files | Candidate, referrer, evaluator | CV, recruiter, screening tool | No |
| Photos and recordings | Identifiable people in content | Camera, uploads, audio capture | No |

### 5.2. Trace unstructured data

Images, video, PDFs, emails, chats, change histories, and free-form notes often hold multi-person info. There is no need to read all production data to auto-“detect names” without appropriate purpose and safeguards; first inspect **content types, storage locations, access levels, and likelihood of third-party data**. Use mock data to design tests.

### 5.3. Check indirect identifiability

Visitor IDs, IP addresses, device IDs, locations, event sequences, and time-series data can identify or link a person when combined with other sources. **Pseudonymization does not mean anonymization.** If a mapping table or reasonable means to link records to individuals still exists, treat it as potentially relating to subjects.

For aggregated data, check tiny groups, outliers, or matching capability against external data. Never conclude “no individuals” merely because reports hide names.

### 5.4. Follow decisions generated from data

Do not ask only whose data entered as input; ask **what the system decides, ranks, prices, recommends, or denies about whom**. A fraud score tied to an account may affect the account holder. If that score alters delivery terms or entitlements of the recipient, record the consequence for the recipient and verify whether their data is processed.

### 5.5. Check partners and post-transaction activities

An order finishes, yet data may linger in shipping platforms, analytics warehouses, accounting exports, chat history, or backups. Data subjects do not vanish simply because business status moved to “Completed”. Assess scope across the **entire lifecycle**, including copies and deletion.

## 6. End-to-end example: gift-delivery e-commerce platform

Suppose a feature lets **buyers order gifts for others**. The buyer enters the recipient and delivery address; the system sends necessary info to a carrier, stores delivery status, and logs support tickets. Product also wants to measure delivery success rates and recommend offers.

~~~mermaid
flowchart LR
    B["Buyer<br/>(account holder)"] --> O["Order"]
    R["Recipient<br/>(may lack account)"] -.-> O
    O --> D["Delivery carrier"]
    O --> CRM["Support system"]
    D --> O
    CRM --> T["Tickets and notes"]
    O --> AN["Analytics warehouse"]
    T --> AN
    AN --> K["Reports / analytics"]
    V["Ops staff"] --> CRM
~~~

**Dashed line** on the recipient indicates data linkage coming from the buyer, without implying the recipient interacted directly with the system.

### Initial scoping table

| Subject group | Data / source | Direct or indirect involvement | Purpose and processing points | Risks to assess |
|---|---|---|---|---|
| **Buyers** | Email, account, purchase history, payment; supplied by them or payment vendor | Direct and generated data | Ordering, invoicing, support, analytics if conditions met | Reusing history for ads, transaction leaks, over-retention |
| **Gift recipients** | Name, phone, address; entered by buyer | Indirect data, may lack account | Delivery, delivery contact, delivery confirmation | Lack of transparency, hard to request correction/deletion, over-broad sharing |
| **Couriers** | Staff ID, status, timestamps, routes, delivery notes | Sent by partner or system-generated | Delivery coordination, service quality | Excessive monitoring, unfair scoring, long-term location storage |
| **Support agents** | Work account, action logs, response notes | Operational generated data | Handling requests and accountability checks | Access/monitoring beyond need, exposing private details |
| **Others mentioned in tickets** | Names, phones, situations described by submitter | Indirect, unplanned | Free-form support content | Exposed or retained without clear reason |
| **Unauthenticated website visitors** | IP / session ID / events if collected | System-observed, potentially indirectly identifiable | Operations, anti-abuse, analytics if enabled | Unexpected tracking, cross-profile linking |

**Note:** The “direct/indirect” column here describes how data enters the system; it **does not divide subjects into people with rights and people without rights**. Rights and obligations must be reviewed per applicable rules, roles, and specific processing activities.

### Analyzing a request from an accountless person

A gift recipient wants to correct their delivery phone number. They know the order ID but do not own the ordering account. Product/Support need an appropriate intake channel; Security helps design proportionate verification; Engineering locates records across the ordering system and carrier; Legal/Privacy determine scope of rights and applicable conditions.

Do not expose the buyer's purchase history, payment details, or other addresses merely because the requester knows the order ID. Simultaneously, do not force the recipient to create an account and submit excessive personal info if a low-data, trustworthy verification method exists. If the request is valid and the delivery flow can still change, know **which systems and recipients need updating**, how completion is verified, and how to respond.

### When changing purpose to marketing

The buyer's email may be used to send invoices. Using order history to build ad segments is **an activity requiring separate identification and assessment**. A recipient's phone number collected for delivery does not thereby become usable for advertising. Purpose changes may require reviewing legal basis, notices, rights, sharing, retention, and impact assessment by context. Whenever that happens, update the scoping table, including groups with inferred data.

## 7. Assessing impact levels for each group

An inventory tells **who may be involved**. Impact assessment goes further to ask **what could happen to them**. Consider consequences of both overly broad normal-function processing and misuse/data leaks.

| Risk | Potential consequence for individuals | Indicator / control examples |
|---|---|---|
| **Lack of transparency** | Unaware data is collected, inferred, or shared; hard to exercise rights | Review indirect sources, notice channels, places explaining purposes |
| **Collection beyond need** | Tracked or exposed extra data not serving purpose | Drop excess fields, lower event granularity, limit tracking |
| **Linking and re-identification** | Behavior joined across contexts, potentially inferring identity or sensitive info | Limit join keys, separate purposes, control access |
| **Inaccurate inference / scoring** | Misclassified, losing opportunities, or receiving unfair treatment | Check quality, impact testing, appropriate review mechanisms |
| **Wrongful disclosure** | Recipient, staff, or ticket-mentioned data viewed by wrong people | Relationship-based permissions, masking, verification on copy exports |
| **Out-of-scope sharing** | Data used by recipient for unexpected purposes | Inspect payloads, contracts, and vendor usage |
| **Over-retention or incomplete deletion** | Personal traces linger and get reused beyond needed time | Retention schedules, secondary-store deletion, job and backup monitoring |
| **Difficulty exercising rights** | Accountless users cannot find request paths or face wrongful refusal | Dedicated request channels, condition checks, tracking workflows |

### Which groups need priority deep review?

Beyond headcount, weigh **identifiability, data sensitivity, power asymmetry, difficulty of control, tracking scale, decision impact, and reversibility of harm**. Children, people with health data, monitored employees, scored individuals, and people without accounts may need special attention depending on context.

A qualitative scale can be used:

- **Low impact:** limited effect, easily remediable, minimal data, few recipients.
- **Medium impact:** causes inconvenience or notable impact on choices, expectations, privacy; requires measures and monitoring.
- **High impact:** can cause severe disadvantage, hard to reverse, significant entitlement impact, or exposure of highly sensitive info.

Impact must be assessed **from the affected person's perspective**, not solely from business operational damage. Likelihood, severity, and evidence certainty should be recorded separately. A small group suffering severe harm can still outweigh a large group with minor annoyance in priority.

This is a learning orientation framework; it does not replace organizational risk assessment methodologies, mandatory PIA/DPIAs, or legal criteria.

## 8. From scope to Privacy by Design requirements

Once subject groups are mapped, translate findings into designable and testable requirements:

### 8.1. Purpose specification and minimization

For each group, ask whether personal data is **genuinely needed** for the feature or whether aggregated data, short-lived pseudonyms, or coarser data suffices. For example, evaluating delivery success rates can use order totals by region and status without exporting all recipient addresses to analytics.

### 8.2. Notices and contact channels

Directly interacting groups can be informed in forms; groups entered by others may need different approaches under applicable conditions. The goal is avoiding a design where transparency and rights exist only behind login. Verify duties and exceptions under regulations rather than assuming one format fits all cases.

### 8.3. Access rights and separating multi-person data

A buyer can view progress of their order, yet does not automatically get to view the recipient's entire profile or delivery history. Support agents need only fields matching their duty; notes may be masked or restricted by context. Test APIs against **relationships among requester, record, and each subject**, rather than relying solely on account-owner permissions.

### 8.4. Limiting sharing

Each recipient should receive only data needed for the defined purpose, with clear roles and conditions. A shipping carrier may need the delivery address, while a statistics platform does not automatically need exact street addresses or phone numbers. Verify actual fields in payloads, subprocessors, and how access ends.

### 8.5. Retention, deletion, and leftover data

Design periods by **purpose and data category**, with start triggers, verifiable exceptions, and expiry actions. For valid deletion or correction requests, the system must locate links to the individual in primary stores, analytics tools, logs, caches, exports, and relevant processors. For backups incapable of immediate selective deletion, enforce rotation policies, access limits, and safeguards preventing disallowed data reactivation after restore.

### 8.6. Impact assessment

When affected groups expand, data grows more sensitive, tracking intensifies, or automated decisions carry significant impact, bring changes into privacy risk assessments. Legal/Privacy must decide when PIA/DPIA or other legal obligations trigger. Scoping is a key input: **impact cannot be fully assessed without knowing who may be affected**.

## 9. Role allocation to confirm scope

| Role | Contributed information | What needs confirmation |
|---|---|---|
| **Product / Business** | Purposes, user flows, non-direct users, product decisions | Benefiting/affected groups, necessary data, secondary purposes |
| **Engineering / Data** | Architecture, schemas, APIs, join IDs, logs, inferred data, and vendors | Flow diagrams, storage, recipients, ability to locate records per person |
| **Legal / Privacy** | Processing roles, bases, rights scope, transparency, exceptions, impact assessments | Obligations to verify per group and points needing decisions |
| **Security** | Permissions, trust boundaries, re-identification potential, unauthorized access | Safeguards and technical risk scenarios across groups |
| **Operations / Support / QA** | Request workflows, vendors, copies, real system behavior | Operational execution, permission tests, retention/deletion, and spotting exceptions |

Each team documents evidence for what it knows and hands uncertain items to responsible owners; **no single team should guess the entire scope** solely from UI screens or schemas. Specific responsibility matrices and approval authority depend on organizational structure.

## 10. Scoping documentation templates

### 10.1. Intake information sheet

The YAML template below depicts an **educational document structure**, not a legal standard or mandatory form. Values are examples and must be replaced for the audited system.

~~~yaml
feature: "Gift delivery for accountless recipients"
purpose:
  - "Process orders and deliver gifts"
  - "Support delivery incidents"
owners:
  product: "<contact>"
  engineering: "<contact>"
  privacy: "<contact>"
  security: "<contact>"
scope:
  included_processes:
    - "checkout"
    - "fulfillment"
    - "customer_support"
    - "retention_and_deletion"
  excluded_processes:
    - name: "marketing_personalization"
      reason: "Different purpose, not included in this change"
      review_trigger: "If product wants to add personalization"
  subject_groups:
    - group: "buyer"
      data_source: "direct"
      relationships: ["order", "account"]
      data: ["email", "order_history"]
    - group: "recipient"
      data_source: "provided_by_buyer"
      relationships: ["order", "delivery"]
      data: ["name", "phone", "delivery_address"]
    - group: "support_agent"
      data_source: "system_generated"
      relationships: ["support_ticket"]
      data: ["staff_id", "action_log"]
data_recipients: ["shipping_provider", "support_system"]
storage_locations: ["orders_database", "ticket_system", "backups"]
retention: "<purpose, expiry conditions, and exceptions to verify>"
notice_and_rights: "<channels and handling per subject group>"
risk_assessment: "<impacts and measures per group>"
open_questions:
  - question: "How long does the shipping provider store phone numbers after delivery?"
    owner: "<vendor contact>"
    status: "unverified"
review_triggers: ["new_data_field", "new_recipient", "new_purpose"]
~~~

This document describes **groups and relationships**, without requiring collecting real identities of all individuals. When completing it, fill in evidence sources: processing docs, flow inspections, configs, contracts, or test results.

### 10.2. Subject – activity – impact matrix

One row corresponds to one **subject group in one processing activity**. The same group may have multiple rows if purposes, recipients, or consequences differ.

| Info field | How to fill |
|---|---|
| Subject group | Group name, description, and how the group enters the flow |
| Activity / purpose | Concrete verb and processing outcome |
| Source, data, and identifiability | Direct/indirect/observed/inferred; linkability |
| Relationships to other subjects | E.g., buyer–recipient, learner–teacher, candidate–referrer |
| Systems / recipients | Entry points, storage, transmission, vendors, copies |
| Transparency and rights | Channels, verification method, handling ownership, legal points to check |
| Risks to individuals | Scenario, impact level, likelihood, remaining unknowns |
| Controls | Data reduction, permissions, purpose limits, sharing, retention/deletion |
| Evidence and owner | Links to docs, test cases, decisions, review milestones |

**Example complete row:**

| Group | Activity | Data and source | Impact | Measures / evidence |
|---|---|---|---|---|
| Accountless recipient | Transfer data to shipping carrier for delivery | Name, phone, address entered by buyer | Limited info visibility; hard to request fixes; risk of non-delivery reuse | Share only needed fields; verify contract, retention limit; accountless request flow; test payloads and deletion |

### 10.3. Recording unverified scope

Never conclude “no issues” when evidence is missing. Record via the formula: **unknown → risk if wrong assumption → verifier → expected evidence source → deadline for conclusion**.

Example: “Unknown whether analytics SDK collects persistent device ID → could add unauthenticated visitors and increase tracking capability → Engineering inspects real requests, Privacy reviews purpose and notices → conclusion needed before release.”

## 11. Edge cases requiring careful analysis

### 11.1. Non-users whose data sits in the system

Delivery recipients, candidate referrers, people in photos, or people mentioned in documents can all be data subjects. Check notice and rights obligations by context; do not assume everyone must create an account or receive identical notices.

### 11.2. One record about multiple people

Group photos, proxy orders, chats, and support tickets can relate to multiple individuals. When one person requests access or deletion, the system must assess rights scope, retention duties, and others' interests. **Do not include full third-party data in exports** simply because all sit in the same record.

### 11.3. Aggregated datasets and tiny groups

A “revenue by region” report may not identify individuals if aggregated properly, whereas “sole employee at branch A” can easily deduce the person involved. Assess identification criteria and joinability with other data; never slap a permanent “anonymous” label on every aggregate.

### 11.4. Inferred profiles and automated decisions

A risk score tied to an account can be data relating to an individual even if model-generated. Scope includes the scored person, input data types, how scores are used, and expected consequences. When scoring or profiling has substantial effects, examine accuracy, fairness, transparency, and special rights or requirements under applicable rules.

### 11.5. Employee data and imbalanced power relations

Access logs, location, timekeeping, or productivity tracking can significantly affect employees. Never use a blanket consent checkbox as default justification for every processing activity. Evaluate purpose, appropriate basis, proportionality, permission limits, and how workers are informed under applicable law.

### 11.6. Geographic borders and vendors

Residents in different places may fall under different protection regimes or rights. Scope should record individual groups, relevant regions, processing/storage locations, and recipients; verify legal transfer or notice rules before deciding. IP addresses or server locations alone do not fully determine applicable law.

### 11.7. Individuals who have left the system

Users who closed accounts, former employees, rejected candidates, and inactive customers may still have data in archives, backups, or vendors. They do not automatically drop out of assessment scope; verify whether retention still has purpose, basis, duration, and suitable deletion mechanisms.

## 12. Practice exercises with guided answers

### Scenario A — Recruiting system with a CV ranking tool

A company receives candidate CVs, enters referrer emails, interview notes, and uses a tool scoring role fit. Data is shared with the recruiting software vendor and stored internally.

**Requirements:**

1. List direct, mentioned, inferred, or indirectly impacted subject groups.
2. Name at least four data types, sources, and processing points.
3. Analyze distinct risks for candidates, referrers, and interviewers.
4. Propose controls to limit sharing, protect notes, and locate data upon valid requests.
5. Write three questions Legal/Privacy must verify before deploying scoring.

**Guidance:** At a minimum examine candidates, referrers, interviewers, and recruiters. Inferred scores tied to candidates can relate to individuals and affect career opportunities. Check necessity, explainability, permissions, vendors, retention limits, and applicable rights/conditions. Never conclude a scoring tool is compliant merely because the vendor holds a security certificate.

### Scenario B — Online learning platform for children

Students use a practice app; teachers receive reports, parents manage accounts, and the platform offers optional audio recording for pronunciation practice. The data team wants to use those recordings to improve models.

**Requirements:**

1. Diagram subject groups and data relationships: students, parents/guardians, teachers, support staff.
2. Separate the purpose of providing speaking practice from the purpose of improving models.
3. Point out places where one person's info may hold others' data.
4. Propose two data-reduction options before deciding to store raw audio long-term.
5. Note items needing clarification regarding children, representation, notices, retention, deletion, and impact assessment.

**Guidance:** Do not assume a parent's account authorizes all processing of a child; authority and obligations must check applicable rules. Audio capture may pick up voices of people nearby. Consider local processing, storing only needed features, or deleting recordings after completing the purpose if appropriate; separately assess model-improvement use.

### Scenario C — Dashboard “without people's names”

A dashboard stores device IDs, event sequences, and high-precision locations. The analytics team claims there are no data subjects because names/emails were stripped. However, internal CRM can link device IDs to accounts.

**Requirements:** Identify subject groups, linkability, impact if the dashboard is misaccessed or shared externally, and state three design changes to reduce risk.

**Guidance:** Assess indirect identification and contextual linking. Reduce location/event granularity, restrict mapping keys, use aggregated reports when sufficient for purpose, control access, and set retention limits. Removing names while keeping mapping tables does not anonymize data.

### Scenario D — Checking deletion for an accountless group

A parcel recipient asks to delete their phone number after successful delivery. The system has order records, shipping platform, analytics warehouse, and app logs.

**Requirements:** Identify places likely holding recipient data; describe proportionate verification; distinguish deletable data from data requiring retention-exception review; note owners and completion verification.

**Guidance:** Do not delete only the field in the orders table. Inspect carriers, export files, analytics warehouses, logs, backups, and active retention grounds; fulfill/explain per applicable rights and conditions while protecting the buyer's private data.

## 13. Pre-release scoping checklist

- [ ] Business purposes and each processing activity are written concretely without bundling secondary purposes.
- [ ] Cataloged subject groups whose data is involved, including accountless individuals.
- [ ] Accounted for proxy-entered people, mentioned people, people in photos/audio, employees, and inferred subjects.
- [ ] Distinguished data subject groups from people experiencing indirect consequences who may not have data involved.
- [ ] Direct, indirect, observed, pseudonymous, and inferred data examined in context of identifiability.
- [ ] Reviewed APIs, SDKs, logs, caches, data warehouses, export files, vendors, and backups.
- [ ] Each subject group mapped to purpose, storage locations, recipients, expiry trigger, and suitable rights channel.
- [ ] Verification and request-handling plans exist for accountless individuals or valid representatives.
- [ ] Reviewed risks for children, employees, low-control groups, sensitive data, or high-impact decisions.
- [ ] Included measures for collection minimization, privacy defaults, permissions, sharing limits, and deletion.
- [ ] Missing-evidence items assigned an owner, resolution deadline, and release-blocking criteria if needed.
- [ ] Defined when assessment must reopen if purposes, groups, fields, or vendors change.

### Completeness metric

A scoping document is **review-ready** when someone else can pick a random group of individuals and trace: **involved data → source → purpose → flow → recipients → impact → notices/rights → duration and deletion → evidence and accountable owner**. If uncertainties remain, display “unverified” with next steps instead of hiding behind vague statements.

## 14. Self-check questions

1. Why is a table containing only buyer accounts insufficient to scope affected subjects in a delivery activity?
2. Is someone experiencing consequences from a decision based on a relative's data automatically a data subject of that dataset?
3. What four sources can introduce personal data even if that person never filled out a form themselves?
4. Why must logs, caches, analytics warehouses, and vendors be checked when defining scope?
5. When a single record holds three people's data, what issues must be resolved before giving one person a copy?
6. Which subjects can model-generated predictive scores relate to, and what consequences may follow?
7. What must be recorded when it is unknown whether a vendor SDK collects device IDs?
8. What triggers updating scope before releasing a previously assessed feature?

**Self-review guidance:** (1) Because recipients, couriers, and people involved in support also exist; (2) Not automatically—must check whether data relates to them and record consequences separately; (3) Proxy entry by others, sensors/cameras, system generation/inference, partner submissions, or free-form content; (4) Those remain processing points or copy locations; (5) Identity verification, rights/representation, exceptions, and protecting others' data; (6) Labeled person and impacted people—must assess identifiability conditions and consequences; (7) Log open item, risk, person checking payloads, and deadline; (8) Changing purpose, data, groups, flows, recipients, or retention time.

## 15. Conclusion and next steps

Scoping affected subjects is an ongoing practice, **starting from purposes and data flows and moving toward human beings**, rather than merely counting accounts. It uncovers individuals rarely visible in initial designs, such as delivery recipients, people mentioned in documents, people observed via SDKs, or people whose traits are inferred by models.

In your next project, choose **one real feature and one data flow**, populate a scoping table with mock data, flag unverified items, and organize a review with Product, Engineering, Security, and Legal/Privacy. The outcome forms the basis for collection minimization, transparent notices, exercising rights, sharing limits, retention, deletion, and appropriate privacy impact assessments. Never let someone slip out of scope merely because the system has not given them a name.
