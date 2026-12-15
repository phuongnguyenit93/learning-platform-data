# Privacy risk

In the **Privacy assurance** chapter, **privacy risk** is the likelihood that a data processing activity, a system characteristic, or an event related to information about people causes an **adverse impact on individuals or groups**. Impacts may include unexpected disclosure, loss of control, excessive tracking, discrimination, sensitive inference, denial of opportunity, or consequences that are difficult to remedy because data is used out of context.

For example, an online learning platform that is not attacked at all can still create privacy risk if it collects more detailed learning interaction history than necessary, automatically flags "high dropout risk", and then displays this prediction to people who have no need to know. Every access may be technically authorized, yet **the purpose, level of collection, notice, accuracy, and consequences for learners still present privacy issues**.

This lesson belongs to module **SECURITY_SECURITY_ASSURANCE**, aiming to build an evidence-based approach to assessing whether a system meets security objectives: from risk analysis, requirements, and security controls to testing, auditing, finding remediation, and maintaining assurance in development and operations. Therefore, the focus is not merely defining privacy risk, but **turning a scenario affecting people into protection requirements, controls with owners, verification checks, evidence, and a conclusion with clear boundaries**.

> **Overarching principle:** information security is a critical precondition for privacy, yet **a system well protected against attacks can still process data in a way that violates privacy**. Privacy assurance must evaluate both **technically authorized** data processing and unauthorized behavior.

## 1. Learning outcomes

After this lesson, you can:

1. Explain privacy risk, privacy event, and privacy harm, and distinguish them from information security risk, compliance risk, and business risk.
2. Identify privacy risk across **all data processing activities**, not only during breaches or attacks.
3. Analyze **data, purpose, actors, affected individuals, data flows, recipients, and the data lifecycle**.
4. Outline threat/privacy modeling by asking questions about linkability, identifiability, detectability, disclosure, tracking, or lack of transparency.
5. Build a privacy risk scenario with causes, activity/event, impact mechanism, affected groups, and consequences.
6. Analyze likelihood and severity with explicit assumptions, avoiding false "objective" scores.
7. Select controls based on data minimization, purpose limitation, transparency, access control, retention, accuracy, user choice, and vendor governance where applicable.
8. Construct **Claim–Argument–Evidence** and verify design, implementation, and operating effectiveness.
9. Coordinate Data Owner, Privacy/Legal, Product, Engineering, Security Assurance, and risk owners in risk treatment.
10. Write a risk register, assessment, finding, remediation, and retest for an online learning platform feature.

## 2. What is privacy risk?

### 2.1. From processing activity to human impact

A privacy risk typically arises from the interaction between:

- **Processing activity:** collecting, creating, labeling, using, storing, matching, sharing, inferring, deciding, deleting.
- **Context:** why processing occurs, the relationship between the organization and the people whose data is used, power dynamics, or their reasonable expectations.
- **Data subjects and data:** directly identifying information, linkable data, sensitive data, derived data.
- **Problematic conditions:** disproportionate to purpose, lack of awareness/control, inaccuracy, overly broad sharing, excessive retention, flawed inference models.
- **Harm:** negative impact on individuals or groups, including consequences that do not occur immediately.
- **Uncertainty:** assumptions and limitations regarding whether the event can occur and what the consequences may be.

A scenario can be described conceptually as:

~~~text
Privacy risk scenario =
  Processing context
  + Data and affected population
  + Privacy event or problematic processing
  + Mechanism leading to adverse effects
  + Potential individual/group harms
  + Likelihood, severity and uncertainty
~~~

This is an **analytical structure**, not a standardized quantitative formula. You should not mechanically add the items above and claim an "exact risk score".

### 2.2. Example: learning behavior analytics feature

An application records when learners open each lesson, video watch duration, number of exercise retries, and quiz scores. Product wants to identify learners who need support.

**Possible legitimate purpose:** helping learners study effectively.

**Privacy risks to analyze:**

- Learners are unaware of the granular level of tracking and feel compelled to change their behavior.
- Prediction outputs infer sensitive traits or personal circumstances that were not requested.
- An inaccurate metric causes instructors to assume a learner lacks ability.
- Reports are shared with people or vendors outside the purpose scope.
- Data is retained for many years and later reused in another admissions/hiring context.
- Small groups are identified even though the dashboard only shows aggregate numbers.

**What must be verified:** approved purpose and boundaries; minimized data collection; permissions, accuracy, notice, retention, sharing controls, and impact review process. Enabling TLS/MFA alone is insufficient.

### 2.3. What is a privacy event?

A **privacy event** is an event or condition during processing that can lead to privacy impacts, for example:

- The system reveals that a learner is taking a psychological support course even though the recipient has no need to know.
- User records from two sources are linked into a profile more detailed than expected.
- A classification algorithm causes an individual to be treated adversely due to inaccurate data.
- An opt-out mechanism for data collection is not enforced.
- The data retention period expires, yet copies remain usable.
- A public chart of a very small group allows members to be inferred.
- A third party processes data for a new purpose without review.

An event may stem from **errors, misuse, operational changes, intended design, or organizational decisions**. Therefore, you must interview business stakeholders and inspect data flows, not just read vulnerability scanner outputs.

## 3. How does privacy risk differ from security risk?

| Analysis dimension | Information security risk | Privacy risk |
|---|---|---|
| **Primary focus** | Assets, services, information, and the affected organization | Individuals/groups affected by data processing |
| **Objective** | Confidentiality, integrity, availability, and related security properties | Appropriate control, limiting privacy impact, processing aligned with context and obligations |
| **Risk sources** | Threat actors, vulnerabilities, control failures, incidents | Also valid-but-excessive processing, inference, purpose misuse, lack of transparency, inaccurate data |
| **Examples** | Unauthorized API access; database encrypted by ransomware | Overly deep tracking collection; sharing sensitive predictions; profiling without review mechanism |
| **Common controls** | AuthN/AuthZ, encryption, patching, monitoring, backup | Data minimization, purpose limits, transparency, user choice, accuracy, retention, and security controls |
| **Evidence** | Negative tests, IAM exports, logs, incident/recovery records | Data map, purpose, notice, data-flow tests, choice, deletion, impact reviews, security tests |
| **Impact** | May include loss of CIA, service outage, financial and reputational damage | May include loss of autonomy, unfair judgment, reputational harm, stigma, intrusion into private life |
| **Relationship** | A security breach can lead to privacy harm | Privacy risk can exist even when CIA controls operate properly |

Three points should not be confused:

1. **Not every security incident is automatically a personal data incident:** the data, data subjects, and obligations must be identified.
2. **Not every privacy risk requires a hacker:** a system designed for surveillance can create impact even when all technical permissions are valid.
3. **Not every privacy risk is "solved" by encryption:** encryption does not fix an improper processing purpose or unfair prediction when system users are already authorized to view the data.

### 3.1. Privacy risk and compliance risk

**Compliance risk** reflects the risk that an organization fails to meet legal, regulatory, contractual, or policy obligations. **Privacy risk** focuses on adverse impacts on people caused by processing activities. They overlap, but they are not identical.

An organization can satisfy a documentation checklist and still need to assess contextual privacy harms. Conversely, a low evaluated privacy harm level **is not a reason to skip mandatory legal requirements**. Obligation analysis must be reviewed by Legal/Privacy or the assigned function under the applicable legal framework.

### 3.2. Privacy impact and organizational impact

A privacy incident can cause fines, litigation, reputational damage, and costs to the organization. However, when scoring privacy risk, do not let business losses **overshadow the impact on individuals**. For example, data from a small group of learners from which health conditions are inferred could severely affect that group, even if the business suffers no major financial loss.

A risk register can record **both individual impact and organizational impact**, but the prioritization method must be transparent rather than mixing them into a single unexplained score.

## 4. Types of privacy harms to identify

Privacy harm is not just "data leakage".

| Harm category | Manifestation | Example in a learning platform |
|---|---|---|
| **Loss of control/autonomy** | Individuals cannot choose, understand, or limit impactful processing | Tracking learning behavior beyond the stated purpose |
| **Unexpected disclosure** | Information reaches an inappropriate person or context | Parents/instructors view private notes without authorization |
| **Linkage and inference** | Combining multiple sources to infer personal attributes | Combining location, study schedule, and submissions to predict private circumstances |
| **Misjudgment/profiling** | Inaccurate classification or inference creates adverse consequences | Learner labeled "lacking effort" due to data error |
| **Discrimination/lost opportunity** | Data is used for unfair treatment | Only one group has opportunities restricted by an inference model |
| **Surveillance and chilling effect** | Users alter behavior because they feel every action is monitored | Afraid to open personal support materials |
| **Manipulation/purpose abuse** | Using data to target or exert pressure | Personalized content exploiting a learner's weaknesses |
| **Safety or reputational risk** | Data exposes residence, schedule, or sensitive information | Leaking study schedule along with contact details |
| **Difficulty correcting errors** | Individuals cannot know, request correction, contest, or rectify decisions | Inaccurate information propagates across derived data |
| **Cumulative consequences** | Many small processing activities combine to build a very detailed picture of life | Grades, video, chat, and access logs merged together |

Impact severity depends on **context, data type, affected group, scale, abuse potential, persistence, and reversibility**, not merely on "whether name or email is present".

### 4.1. Groups likely to suffer heavier impact

In some cases, children, people with limited decision-making capacity, people in dependent relationships, or groups vulnerable to stigma may experience more severe impacts from the same processing activity. Actual conditions must be examined, avoiding unsubstantiated inferences of sensitive traits about individuals.

Seemingly ordinary data such as study time or clicks can become sensitive if it infers health issues, religion, standard of living, or family circumstances. The inference itself and the accuracy of conclusions must be assessed as part of privacy risk.

## 5. Personal data, identifiability, and linkability

### 5.1. Not just names or identification numbers

Risk sources may include:

- **Direct identifiers:** name, account, email, phone number, or codes that can directly attach to an individual depending on context.
- **Indirect identifiers / quasi-identifiers:** combinations of class, birth year, region, activity schedule, device, session ID.
- **Behavioral data:** access history, view counts, grades, exercise submission history, interactions.
- **Free-form content:** essays, messages, support requests; may contain unpredictable sensitive information.
- **Location/device data:** network address, geolocation, or device fingerprint when collected.
- **Inferred data:** labels, segments, risk scores, capability predictions.
- **Relational data:** who belongs to which class or group, who interacts with whom.

Evaluating identifiability must consider **other data that a using party could reasonably combine**, not just a single column in isolation.

### 5.2. Pseudonymization differs from anonymization

**Pseudonymization** replaces or separates direct identifiers with a code, while still allowing re-linking via a key/mapping table or additional information. It can help reduce exposure, but **does not by default render data non-personal**.

**Anonymization** aims to ensure data can no longer be linked to an individual under the corresponding criteria and assessment context. You cannot claim data is anonymized merely by:

- Removing the `fullName` field.
- Hashing email without safeguards against guessing/brute-forcing.
- Replacing names with sequential IDs.
- Aggregating data in groups that are too small.
- Dropping a few columns while keeping highly distinctive behavioral data.

For each technique, you must analyze **linkability, singling out, inference, and re-identification risk** based on context, objective, access rights, and changes in auxiliary data. No single technique guarantees absolute anonymization in every situation.

### 5.3. Derived data still carries risk

A dropout prediction algorithm may use data with names removed, yet the output is re-attached to `learnerId` for display to a counselor. At that point, the prediction result clearly affects the individual. Assurance must evaluate **the entire flow: source → transformation → model → result → recipient → decision**, not only the privacy of input data.

## 6. Data lifecycle and privacy risk

Privacy risk changes across each stage:

~~~mermaid
flowchart TD
    A["Define purpose and required data"] --> B["Collect / receive data"]
    B --> C["Store, identify, link"]
    C --> D["Use, infer, make decisions"]
    D --> E["Share, export, integrate vendor"]
    E --> F["Retain, back up, reuse"]
    F --> G["End of purpose, archive/delete"]
    B --> H["Notice, choice, individual rights"]
    D --> H
    E --> H
    G --> I["Lifecycle-wide evidence and review"]
    I --> A
~~~

| Stage | Privacy questions | Suggested evidence |
|---|---|---|
| **Design/purpose** | Why process? Is there a less intrusive alternative? | Purpose specification, risk assessment, design decision |
| **Collection** | Is too much data or silent collection occurring? | Input schema, instrumentation inventory, test payload |
| **Linking/storage** | Is data bound to the right person/tenant; is combinability controlled? | Data mapping, IAM, partition tests, key controls |
| **Use/inference** | Do models or usage rules cause unintended consequences? | Model/data review, use-case test, human review workflow |
| **Disclosure/sharing** | Are recipients and data within scope, with downstream controls? | Contract, API scopes, export tests, access logs |
| **Retention** | Is data kept too long, replicated in many places, or used beyond purpose? | Retention schedule, system/backup/vendor inventory |
| **Deletion/exit** | Can processing stop, and can valid deletion/retention be verified? | Deletion requests, job logs, data return/erasure evidence |
| **Operation/change** | Have permissions, data flows, models, purposes, or laws changed? | Change records, reassessments, incident/finding history |

A key nuance: **privacy harm can arise before data is stored** (for example, excessive observation), or after the original copy is deleted (for example, an inaccurate conclusion shared earlier). Therefore, deletion is an important control, but it does not erase all consequences that have already occurred.

## 7. Defining assessment context and boundaries

### 7.1. Purpose first, technology second

A privacy risk assessment should begin with:

1. **Business purpose:** what is the desired outcome and who benefits?
2. **Necessity:** is it necessary to process this data type, or is there a less intrusive option?
3. **Proportionality:** are the scale, granularity, duration, and sharing scope proportionate?
4. **Data subjects:** which individuals/groups are affected?
5. **Roles and responsibilities:** data owner, product owner, controller/processor under applicable law, vendor, assessor.
6. **Processing operations:** collection, transformation, inference, combination, export, storage, deletion.
7. **Trust boundaries:** client/backend, tenants, cloud, vendor, humans vs. systems.
8. **Decision and remedies:** does the data affect any rights or decisions, and how can individuals know or request review?
9. **Assumptions:** unknowns, limitations of the data map and legal assessment.

### 7.2. Data inventory is a prerequisite for assessment

A data inventory/catalog may record:

- Dataset/data product ID, purpose, data owner, system owner.
- Source and data types, sensitivity level, storage/processing region.
- Valid users, related individual groups, data subjects/tenants.
- Data flows: sources, ETL, logs, cache, storage, backup, recipients.
- Third parties/subprocessors and shared responsibility.
- Legal/policy references within applicable scope.
- Data minimization, retention, deletion, access requirements.
- Evidence of rights, notice, choice, and individual requests where applicable.
- Change triggers, findings, and scope gaps.

Even a low-risk system must know **what data is being processed**. However, keep metadata and source references rather than creating a catalog containing an unnecessary copy of all personal data.

### 7.3. Hidden processing and shadow data

Inventory gaps commonly appear in:

- Analytics SDKs automatically sending events not in the initial requirements.
- Application logs containing personal payloads.
- Test datasets copied from production.
- Support tools or chatbots storing conversation contents.
- Old ETL jobs continuing to sync after a feature is retired.
- Third-party services independently registered by a product team.
- Free-form user input data assumed by the system to be "non-sensitive".
- Model summaries/predictions copied to another table.

If these paths have not been inspected, the privacy assurance conclusion should record **insufficient coverage** rather than excluding them to report a "comprehensive pass".

## 8. Data flow diagram for a learning scenario

~~~mermaid
flowchart LR
    U["Learner"] --> WEB["Web / Mobile client"]
    WEB --> API["Learning API (Java)"]
    API --> DB[("Learner records")]
    WEB --> SDK["Analytics SDK"]
    API --> EVT["Learning events"]
    EVT --> PIPE["ETL / feature pipeline"]
    PIPE --> WH[("Analytics warehouse")]
    WH --> MODEL["Progress / dropout model"]
    MODEL --> DASH["Counselor dashboard"]
    WH --> VENDOR["External analytics provider"]
    DB --> BACKUP[("Backup")]
    API --> LOG["Audit / app logs"]
    VENDOR --> SUB["Vendor subprocessors"]
~~~

### 8.1. Trust boundaries and critical questions

- **Web/mobile → API:** what data is sent, are there user controls, event tracking, and clear purpose?
- **API → DB:** are permissions enforced by tenant, class, and data type?
- **Client → SDK:** does the SDK automatically collect IP, device, content, or identifiers beyond scope?
- **ETL → warehouse:** can IDs link back to original profiles; how tightly are query permissions restricted?
- **Warehouse → model:** is selected data necessary, and could it generate sensitive inferences?
- **Model → dashboard:** who sees individual labels, do they understand limitations, and is there a feedback/correction mechanism?
- **Warehouse → vendor → subprocessor:** what data is shared, where is it used/stored, and for what purpose?
- **DB/ETL → logs/backups:** how long does personal data remain in logs/backups?
- **Termination:** how are derived data, model artifacts, exports, and vendor copies handled?

A DFD helps **identify where privacy events can arise**, but **does not prove** current runtime scope or configuration. It must be cross-checked against event payloads, SDK settings, network/integration inventory, DB schemas, policies, and test results.

## 9. Questioning methods to uncover privacy risks

### 9.1. Data-dimension analysis

For each processing activity, ask:

- Is the data **necessary** to achieve the stated objective?
- Are we collecting too **many fields, people, duration, or frequency**?
- Can data subjects **know, understand, and anticipate** how it is used?
- Which sources is data **combined** with; can a person be identified even if names are removed?
- Can processing results be **misinferred** or cause unfair judgment?
- Which **recipients and permissions** can access output data?
- Do affected people have a **way to detect, complain, correct errors, or request action** under applicable conditions?
- Is data **retained or reused** beyond the period or purpose?
- If the feature fails, what is the impact on individuals?
- To what extent can exported/inferred data be **retracted or its consequences remediated**?

### 9.2. LINDDUN as an analytical prompt

A method commonly referenced in privacy threat modeling is **LINDDUN**, with its privacy threat categories:

| Category | Question for the learning system |
|---|---|
| **Linkability** | Can seemingly separate learning events be linked into a single learner's profile? |
| **Identifiability** | Can an individual be identified from a dataset or combination of datasets? |
| **Non-repudiation** | Does recording and retaining behavioral evidence make an individual unable to deny an activity in a way that creates privacy risk? |
| **Detectability** | Can others detect that a learner exists in a sensitive dataset, course, or group? |
| **Disclosure of information** | Is data disclosed outside authorized people/scope? |
| **Unawareness** | Are data subjects aware of and able to understand meaningful processing activities? |
| **Non-compliance** | Does the processing activity fail to meet applicable requirements? |

This is a **thinking prompt tool**, not a fixed checklist guaranteeing coverage of all privacy harms. The *non-repudiation* category in LINDDUN should be understood from the **aspect of losing plausible deniability of behavior causing privacy impact**, unlike information security goals where non-repudiation may be considered a positive property.

### 9.3. Using abuse cases and stakeholder journeys

You can supplement with:

- **Abuse case:** an authorized staff member exports learner profiles for personal use.
- **Unintended use case:** the Product team uses study schedules to infer likelihood of participating in a sensitive activity.
- **User journey:** a learner wants to study privately, but progress is made public by default.
- **Data lifecycle walk-through:** a user requests data deletion, yet exports and model features still exist.
- **Change review:** an SDK update adds new collected information types, or a vendor changes purpose.

Not every scenario must be executed by a malicious adversary. **Processing designed and executed as functionally intended can still create privacy risk**.

## 10. Structure of a privacy risk scenario

A verifiable scenario should describe:

1. **Risk ID** and discovery source.
2. **Activity/purpose:** feature and reason for processing.
3. **System and data scope:** environment, dataset, fields, flows, processing regions.
4. **Affected people:** individuals/groups and contextual factors to consider.
5. **Privacy event/problematic processing:** what could happen or is happening.
6. **Causes/conditions:** design, missing control, inaccurate data, vendor change.
7. **Path to harm:** how processing leads to consequences for real people.
8. **Harms:** potential impacts and difficulty of remediation.
9. **Likelihood, impact, uncertainty:** reasoned assessment, not false certainty.
10. **Existing controls/evidence:** controls in place and how far they have been verified.
11. **Treatment options:** reduce scope, redesign, stop processing, add user choice/controls.
12. **Owner, approval, due date, review triggers**.

### 10.1. Comparing weak vs. strong entries

**Insufficient:** "May violate privacy because AI is used."

**Clearer:**

> The system uses learner access history and submissions to predict dropout risk. Prediction labels are displayed to support staff across multiple units, even though only a subset need to know. If a prediction is wrong or viewers use it outside counseling purposes, learners may face adverse judgment, pressure, or lost opportunities. Currently there is no evidence of role limits, accuracy by group, or a data correction mechanism.

This scenario helps define **specific tests**: checking role/purpose, field minimization, explaining prediction limitations, handling inaccurate data, logging, and review processes.

## 11. Analyzing privacy risk with likelihood and impact

### 11.1. Distinguishing inherent and residual risk

- **Inherent risk:** risk level before considering the effectiveness of proven controls.
- **Residual risk:** remaining risk after considering controls actually implemented and tested.
- **Target risk:** desired level or handling threshold under policy, defined by the organization.

You cannot reduce inherent risk to residual risk merely because a control is **proposed** or has a policy PDF. Controls must be tested in the corresponding scope. If evidence is missing, uncertainty must be recorded, potentially limiting the conclusion rather than assigning a low residual score.

### 11.2. What should likelihood consider?

- Volume and frequency of processing activities.
- Ability for data to be linked or re-identified.
- Number of people/roles/vendors with potential access.
- Sharing surface, export paths, default permissions, misconfiguration likelihood.
- History of issues/complaints, incidents, and similar findings.
- Degree of automation, scale, and difficulty of detection.
- What preventive, limiting, detective, and corrective measures have been verified?

For scenarios where **default processing causes impact** (such as excessive tracking), "likelihood" may be nearly certain because the feature works by design. Focus should then shift to **frequency, exposure level, scope, and impact**, rather than applying the same logic as the probability of a hacker exploiting a CVE.

### 11.3. What should severity/impact consider?

- Sensitivity of the information and surprise factor when used/disclosed.
- Degree of interference in decisions, opportunities, reputation, safety, or private life.
- Scale of affected individuals/groups, including severe harm to **a single person**.
- Persistence and propagation potential of the data/labels.
- To what extent errors can be corrected, deleted, or practical impact reduced.
- Context of power imbalance and autonomy.
- Uncertainty regarding accuracy and how downstream parties will use the data.
- Ability to combine with other sources to generate new information.

**Small scale does not default to low risk** if the impact on one individual can be severe.

### 11.4. Illustrative matrix, not an automatic conclusion

Qualitative categorization can be used:

| Likelihood \ Impact | Low | Medium | High |
|---|---|---|---|
| **Low** | Low | Low/Medium | Medium/High, review impact |
| **Medium** | Low/Medium | Medium | High |
| **High** | Medium | High | High/Very High |

The table above only **illustrates how to structure discussion**, not a scoring standard or deterministic calculation. Level boundaries, escalation thresholds, risk appetite categories, and obligations must be defined by the organization. When impact is hard to measure, it is better to record **uncertainty ranges and assumptions that could alter the decision**.

### 11.5. Risk matrix does not replace ethics and legal assessment

A "Medium" risk score does not automatically permit using personal data if the activity is restricted by law/contract or conflicts with mandatory internal principles. Risk treatment assessment must have a dedicated **legal/policy constraints** gate. Conversely, merely ticking legal conditions does not prove privacy harms have been adequately reduced.

## 12. Step-by-step privacy risk assessment

An operational workflow:

1. **Define scope:** identify product, feature, data, purpose, affected people, environment, lifecycle.
2. **Identify obligations:** clarify internal rules, contracts, and applicable laws with Privacy/Legal.
3. **Map processing:** draw DFD, data inventory, lineage, vendors/subprocessors, data subjects, retention.
4. **Find privacy events:** brainstorm harms even when access is authorized; use LINDDUN or equivalent prompts.
5. **Estimate risks:** record causes, likelihood, severity, uncertainty, and assumptions.
6. **Inspect existing controls:** distinguish design, implementation, and operating evidence.
7. **Choose treatments:** avoid, reduce, restrict, redesign, change method, stop activity, add controls.
8. **Assign responsibility:** business/product/data owner, privacy/security, engineer, vendor, risk decision authority.
9. **Verify and decide:** test, review evidence, record residual risk, findings, authorized decision.
10. **Monitor and reassess:** trigger review when data flows, models, recipients, SDKs, vendors, purposes, or incidents change.

~~~mermaid
flowchart TD
    A["Processing purpose and context"] --> B["Data inventory / DFD / affected people"]
    B --> C["Privacy events and harms"]
    C --> D["Likelihood + severity + uncertainty"]
    D --> E["Select requirements / controls"]
    E --> F["Implement, test, and gather evidence"]
    F --> G{"Sufficient evidence and appropriate?"}
    G -->|"Yes"| H["Residual risk / assurance claim"]
    G -->|"Fail"| I["Finding + fix + retest"]
    G -->|"Missing"| J["Evidence gap / narrow scope"]
    I --> F
    J --> B
    H --> K["Authorized decision"]
    K --> L["Monitoring, changes, complaints, incidents"]
    L --> B
~~~

### 12.1. When is a separate impact assessment needed?

Depending on law, processing type, and risk, an organization may need a **data protection impact assessment or privacy impact assessment**, sometimes called a DPIA/PIA. Whether it is mandatory, its minimum content, who approves it, and when it is performed depend on the **applicable legal framework**, and cannot be concluded merely from technology labels like "AI", "cloud", or "analytics".

A good PIA/DPIA may include purpose, necessity/proportionality, data flows, parties involved, risks to people, mitigation measures, consultation, and residual risk. **It does not replace runtime testing**; measures documented in the assessment must still be implemented and tested.

## 13. Risk owners and decision authority

| Role | Typical responsibilities |
|---|---|
| **Business/Product owner** | Objectives, features, value, risks to users, and design choices |
| **Data owner** | Data scope, classification, assigned purpose, retention, and sharing |
| **Privacy/Legal/DPO where applicable** | Interpreting obligations, advising on impact assessments, individual rights/incident workflows, appropriate oversight |
| **Security/GRC/Assurance** | Risk methodology, security requirements, evidence standards, testing/assessment, escalation |
| **Engineering/Architecture** | Data minimization, API/data flows, technical controls, tests, and remediation |
| **Data Science/Analytics** | Feature selection, models, data quality/bias, monitoring output impact |
| **Platform/Operations** | Access, cloud, logging, encryption, backup, retention execution |
| **Vendor/Procurement owner** | Due diligence, contracts, subprocessors, data-sharing conditions, and offboarding |
| **Risk owner / delegated authority** | Treatment and residual risk decisions within delegated authority |
| **Independent reviewer/auditor** | Independent verification of claims/evidence per assigned mandate |

**Do not default to assigning "all privacy risks" to Legal.** Product/Data must be accountable for how data is used, Engineering must enforce controls, and specialized functions collaborate to evaluate obligations. A Product confirmation that "this is a useful purpose" does not replace reviewing impact on individuals.

### 13.1. Risk acceptance is a bounded decision

A risk owner may have authority to accept an **internal residual risk** when policy allows, with scope, conditions, duration, and monitoring mechanisms. However, **acceptance does not permit violating mandatory obligations or turning a control failure into a pass**. If a processing activity is not permitted under applicable conditions, the organization must modify or stop it based on authorized advice and decision.

## 14. From privacy risk to security and privacy requirements

### 14.1. Requirements must be verifiable

A requirement to "respect privacy" has directional value but is not sufficient for testing. Specify:

- Which data is in scope and why is it processed?
- Who can access or receive outputs, under which role and purpose?
- What is the granularity, frequency, maximum retention, and excluded fields?
- What notice/choice/request mechanisms apply?
- When data is inaccurate, deleted, opted out, or an account terminates, what does the system do?
- Are there **bulk export, logs, backups, analytics, or vendor** paths requiring control?
- Which specific tests and runtime evidence prove compliance?

### 14.2. Risk → requirement matrix

| Privacy risk | Verifiable requirement | Control owner | Verification |
|---|---|---|---|
| Tracking beyond purpose | Emit only events in approved catalog, containing no unnecessary fields | Product + Frontend/Data | Event-schema/payload inspection, SDK/network tests |
| Unnecessary profile linking | Source datasets may only be joined under approved purpose/keys | Data Engineering | Query review, lineage, permission tests |
| Personal data leaked via API | Object/tenant/field-level authorization on all export paths | Backend | Negative tests, worker/file traces |
| Inaccurate prediction causing adverse decision | Process to review model limits, accuracy, feedback/correction rights where applicable | Product + Data Science | Validation report, workflow test, review logs |
| Users unaware of processing scope | Information and interactions display the running version per applicable requirements | Product + Privacy | Notice/version mapping, UI tests |
| User choices not enforced | Preference updates and stops in-scope activities per policy | App/Data | Choice-to-actual-data-flow test |
| Expired data still usable | Retention/deletion scoped to primary, cache, warehouse, vendor per policy | Operations + Vendor owner | Job records, spot checks, exception review |
| Re-identification from small groups | Aggregate publishing rules with specific thresholds and risk assessment | Analytics | Aggregation/edge tests, inference review |
| Sharing beyond vendor purpose | Contract/data flow/permissions allow only necessary datasets | Vendor owner + Backend | Data mapping, token scope, payload test |
| Unable to investigate impact | Sufficient audit events, log health checked, no excessive PII logged | SecOps | Synthetic event, pipeline health, incident drills |

These are **internal control examples**, not automatically carrying the force of a legal standard everywhere. Each requirement needs criteria, thresholds, approvers, and cadence based on risk/context.

## 15. Privacy by design and privacy by default

### 15.1. Privacy by design

**Privacy by design** embeds privacy requirements into requirements discovery, design, data, interfaces, testing, and operations, avoiding treating privacy as a post-deployment approval document after broad rollout.

For example, before adding an analytics SDK:

- Data owner defines purpose and necessary event types.
- Product evaluates whether aggregate data suffices or individual tracking is required.
- Privacy/Legal reviews obligations and learner expectations in context.
- Engineering decides schemas, permissions, transformations, and PII exclusion.
- QA/Security Assurance builds event tests and evidence collection.
- Vendor owner evaluates recipients, retention, and subprocessors.
- Release governance verifies changes have approvals and appropriate tests.

### 15.2. Privacy by default

**Privacy by default** aims for default configurations that minimize risk and avoid excessive processing/sharing when users have not actively opted in or no other appropriate condition applies. For example:

- Do not make learner progress/grades public to other users by default.
- Do not enable tracking fields unnecessary for core functionality.
- Do not grant bulk export permissions to everyone with the `TEACHER` role.
- Do not retain export files indefinitely without purpose.
- Do not automatically share detailed profiles with a vendor merely because an integration is connected.

Specific conditions for defaults, choices, and notices must follow **policy, contracts, and applicable laws**; not every processing activity has the same consent or opt-out mechanism. In particular, do not treat a single checkbox as proof that all privacy obligations are met.

## 16. Data minimization: reducing risk by design

### 16.1. Three questions on necessity

**Data minimization** requires examining whether the data type, granularity, and volume processed are truly necessary for the defined purpose.

1. **Need to collect?** If only counting learners completing a lesson, is it necessary to record every second of video watched or message contents?
2. **Need to attach identity?** If only viewing completion rates, is it necessary to send `learnerId` or real email to a partner?
3. **Need to retain and share how long?** Can calculation happen at the source, sending aggregate numbers instead of raw events, and deleting events sooner?

The argument "collect everything because storage is cheap and might be useful later" **does not replace an approved purpose**. Retained data increases linkability, reuse, leakage, or out-of-context misuse.

### 16.2. Reducing data at every processing point

| Location | Way to reduce risk | Evidence to verify |
|---|---|---|
| **Frontend/SDK** | Do not collect events/fields outside purpose catalog | Network payload, SDK config, schema tests |
| **API** | Use DTO allowlists, check role/tenant and fields | Response/request tests, authorization |
| **ETL** | Strip redundant fields before copying or exporting | Transform version, lineage, output compare |
| **Analytics** | Use aggregated level instead of individual when sufficient for purpose | Query review, group-size/inference test |
| **Vendor API** | Send minimal subset, restrict scope and duration | Token permissions, data contract, actual payload |
| **Logs** | Trace activity without storing submission contents or secrets | Synthetic event, log inspection |
| **Backup/archive** | Apply appropriate scope and retention period | Backup inventory, retention/test |
| **ML/features** | Select attributes serving the goal, review inference | Feature registry, model review, version |

### 16.3. Minimization does not mean deleting all logs

For security assurance, an organization may still need event metadata to investigate access and policy enforcement. For example, an export log may record actor ID, tenant, dataset ID, decision, request ID, timestamp, and outcome; it does not need to record actual grade tables or bearer tokens.

The goal is **sufficient to trace and detect without creating another sensitive data store**. Privacy and Security should jointly inspect both telemetry utility and over-logging risk.

## 17. Transparency, user expectations, and choice

### 17.1. Meaningful notice

A link to a very long Privacy Policy document does not prove users can **understand the processing affecting them**. Consider:

- Are processing purposes phrased accurately against actual features and data flows?
- Are data types, inference levels, recipients, and usage limits appropriately described?
- Does information appear at the time users need to understand it, per applicable obligations?
- Have new features been reflected in the notice/version for the right release?
- Do users have channels to ask questions or exercise valid rights/requests per process?
- Does the UI mislead users about the level of monitoring or sharing?

### 17.2. Do not equate all processing with consent

Legal frameworks may establish **different lawful bases or processing conditions**. Not every activity relies on an opt-in checkbox; choosing the appropriate mechanism belongs to Privacy/Legal under applicable law, contract, and context.

However, if a product provides a choice or withdrawal mechanism for a specific activity, **the system must genuinely enforce that state**. For instance, preference showing "off" while the SDK still emits events that should stop is a control discrepancy, even if the UI toggle changed color.

### 17.3. Verifying UI and data flow

A privacy assurance test can:

1. Record the notice/choice version matching the release build.
2. Have a simulated user change choices in a controlled environment.
3. Observe browser/mobile SDK, API, queue, warehouse, and vendor within scope.
4. Verify which event types must stop and which have separate processing conditions.
5. Check propagation, retries, and multi-device usage scenarios.
6. Record expected/actual results and limitations, not just a screenshot of the settings page.

UI design can contain **dark patterns**: making refusal difficult, using vague wording, or obscuring impact. UX/Product/Privacy should assess actual comprehension and choice, not just the existence of a button.

## 18. Accuracy, profiling, and decisions affecting individuals

### 18.1. Risk when data is technically accurate but contextually wrong

A system with strong MFA, encryption, and access control can still cause harm if a prediction model relies on incomplete data or users treat outputs as certain truth.

For example, a learner watches videos offline so telemetry is missing. The model concludes "not engaging" and the dashboard displays the label "high dropout risk". A counselor uses this label to judge the learner as lacking effort. The privacy risk lies in **accuracy, usage context, and consequences of the conclusion**.

### 18.2. Questions for profiling

- Does the prediction affect the learner's opportunities, treatment, or rights?
- Is there missing data or behavioral groups not accurately reflected?
- Are the model's purpose and limitations clearly described to output users?
- Is a metric treated as fact rather than a signal requiring review?
- Are human review, explanation, or data correction available where appropriate?
- Do changes to model, features, or recipients trigger a new privacy assessment?
- Are there signs of disparate impact across groups that require valid evaluation?

### 18.3. Controls and evidence

| Risk | Control | Evidence |
|---|---|---|
| Incomplete/inaccurate input data | Data quality and coverage checks | Quality report, validation tests |
| Predictions overused | Purpose-limiting policy and review workflow | Workflow review, decision records |
| Individual labels widely visible | Role/object/tenant/purpose access | Effective permissions, negative tests |
| No way to correct source data | Correction/request process under applicable conditions | Test request and audit trail |
| Labels retained too long | Retention/deletion and lineage | Data map, deletion tests |
| Sensitive feature added without review | Change gate and feature registry | Approval, diff, model review |

Do not infer "no privacy impact" from a high overall accuracy metric. Consider the **severity when the model is wrong**, the purpose, and who is affected.

## 19. Retention, deletion, and reuse limits

### 19.1. Retention tied to purpose

A retention schedule should specify **what data, why it is kept, for how long, where, who approved it, what happens upon expiry, and which exceptions are permitted**. Specific timeframes must be based on needs and applicable obligations; there is no default day count for every dataset.

Expired data can persist in primary DBs, caches, logs, object storage, analytics warehouses, feature stores, backups, export files, or vendors/subprocessors. Lack of data lineage makes locating those copies difficult.

### 19.2. Deletion differs from deactivation

Hiding a profile or disabling an account **does not automatically** delete all copies or revoke all prior sharing. Conversely, some data must be retained under valid obligations for a period, with restricted access and purpose.

Separate:

- **Authorized request:** verify the requester and data scope.
- **Execution:** identify source/destination systems and execute per rules.
- **Exceptions:** data required to be kept, cyclic backups, legal holds, or valid technical limitations.
- **Verification:** reconcile actions, downstream acknowledgments, and verify state.
- **Communication/record:** report outcomes and incomplete parts per process, protecting the request record.

### 19.3. Data deletion evidence

A record can link **request ID → subject mapping → datasets → primary/warehouse/vendor targets → results → exceptions → reviewer**. If a vendor does not respond or a job errors, do not mark the result as "all data deleted"; open an evidence gap/finding per criteria, retry, and escalate.

## 20. Privacy-enhancing controls and limitations

| Technique/measure | Helps reduce risk | Limitations |
|---|---|---|
| **Access control** | Restricts unauthorized users or services | Authorized users can still misuse for wrong purpose |
| **Encryption** | Reduces exposure if stored/transmitted data is accessed unintentionally | Those with decryption rights can still read it; does not fix purpose |
| **Data minimization** | Reduces data volume and granularity | Must check all sources/destinations |
| **Pseudonymization** | Reduces direct identifier exposure | Can be re-linked; mapping needs protection |
| **Aggregation** | Avoids individual-level reporting when sufficient for goal | Small groups and filters can reveal individuals |
| **Differential privacy (where appropriate)** | Limits certain statistical inference risks under a formal model | Requires choosing parameters/budget, threat model, and verification; not a universal solution |
| **Purpose-based controls** | Limits use outside objective | Requires enforcement and audit |
| **Transparency/choice workflows** | Improves awareness, choice, error correction where applicable | UI is insufficient if pipeline does not enforce |
| **Retention/deletion** | Reduces time/copies available for reuse | Cannot reverse harms already occurred |
| **Data accuracy/human review** | Reduces bias or out-of-context label use | Reviews can still lack coverage |
| **Vendor governance** | Reduces third-party sharing/retention risk | Contracts/certifications do not prove runtime |
| **Monitoring/incident response** | Detects and limits impact upon deviation | Late detection does not automatically fix harm |

### 20.1. Why is encryption not enough?

A database may be fully encrypted, yet Product still allows staff without counseling duties to view inferred psychological labels about learners. Data is accessed via technically valid permissions, yet processed beyond purpose. Encryption does not solve that problem; purpose limits, roles, field-level controls, minimization, and review are required.

### 20.2. Verifying pseudonymization

When replacing emails with pseudonyms, ask:

- Where is the mapping table or linkage key, and who has access?
- Is the code guessable or reversible using common data?
- Are course, timestamp, and event patterns enough to identify someone?
- Does the vendor have auxiliary data or join capabilities?
- Is derived data re-attached to `learnerId` in a later step?
- Does retention/deletion policy apply to derived copies?

Do not claim "anonymized" simply from removing names. Conclusions should describe **which risk attributes were reduced and which possibilities remain**.

## 21. Privacy risk from vendors and fourth parties

### 21.1. Inspecting the entire data-sharing relationship

A certified SaaS vendor can still receive data beyond purpose if the buyer grants overly broad OAuth scopes or sends entire entities via API.

Key questions:

1. **Purpose:** what does the vendor process data for; do they use it themselves to develop products/train models?
2. **Data:** fields, volume, frequency, linkability, and sensitivity.
3. **Location:** where data is stored/processed and transfer obligations where applicable.
4. **Subprocessors:** which parties access data, change mechanisms, and flow-down requirements.
5. **Controls:** authorization, tenant isolation, encryption, logging, minimization.
6. **Retention/deletion:** duration, copies, and disposal methods upon termination.
7. **Incident:** contact channels, notification conditions, and cooperation per contract/obligations.
8. **Rights/requests:** how data subject requests within scope are supported.
9. **Assurance evidence:** scope, period, exceptions in reports, and buyer responsibilities.
10. **Exit:** how to cut data flows, revoke tokens, return data, and verify deletion/retention.

### 21.2. Shared responsibility

| Area | Buyer typically does | Vendor typically does per terms |
|---|---|---|
| Purpose and data sent | Decides necessity/scope, configures APIs and permissions | Processes only within agreed purpose/terms |
| Credentials/integration | Protects tokens, scopes, jobs, network | Protects vendor endpoints, infrastructure, and controls |
| User access | Configures buyer tenants and permissions | Manages support access, isolation, and vendor service |
| Retention/deletion | Defines objectives, requests, reconciles | Executes handling/return/deletion per obligations |
| Incident | Assesses impact and affected subjects | Notifies and cooperates per agreement |
| Assurance | Tests buyer-side payloads/configs | Provides evidence within vendor's responsibility scope |

The table describes a common pattern. **Legal roles and actual boundaries must be determined by the specific service, contract, and applicable regulations**. A vendor's audit report does not replace testing the data flows your own application sends.

## 22. Risk register: recording scenarios and decision rationale

### 22.1. Required fields

A privacy risk record should capture **risk ID, processing purpose, datasets, affected people, recipients, event, causes, path to harm, likelihood, severity, uncertainty, existing controls, evidence, treatment, owner, residual risk, findings, and review triggers**.

### 22.2. YAML example

This is an **internal governance template**, not an actual audit result or mandatory legal form.

~~~yaml
risk_id: PRIV-LEARN-001
title: "Dropout risk label displayed outside support group"
system: "Learning Analytics"
processing:
  purpose: "Support struggling learners"
  datasets: ["learning-events", "progress-summary"]
  derived_data: "dropout-risk-label"
  recipients: ["approved-counselors", "analytics-provider"]
affected_people:
  groups: ["learners-in-scope"]
privacy_event: >
  Prediction label is viewed or used outside counseling purpose,
  or treated as a certain conclusion.
possible_harms:
  - "Adverse judgment due to inaccurate inference"
  - "Loss of control over learning information"
  - "Stigma or impact on opportunities"
inherent_risk:
  likelihood: "Pending assessment"
  severity: "Pending assessment"
  uncertainty: "Insufficient data on recipients and actual usage"
required_controls:
  - id: PRIV-CTRL-01
    owner: "Product and Backend"
    statement: "Role/purpose restriction for individual labels"
  - id: PRIV-CTRL-02
    owner: "Data Science and Product"
    statement: "Model limitations and review process"
  - id: PRIV-CTRL-03
    owner: "Data Owner"
    statement: "Approve purpose, retention and sharing scope"
evidence_expected:
  - "Access policy and negative tests"
  - "Model validation and review records"
  - "Data flow, notice and retention verification"
  - "Vendor scope and export payload tests"
assessment:
  status: "Insufficient evidence until reviewed"
  limitations: ["No inference on unknown recipients"]
residual_risk:
  level: "Pending control effectiveness assessment"
  authority: "Authorized risk owner"
actions:
  - "Inventory recipients and export paths"
  - "Run role, tenant and data-minimization tests"
review_triggers:
  - "New feature, vendor, recipient or purpose"
  - "Complaint, incident or control finding"
~~~

Do not copy placeholder statuses into "Pass". In real implementation, link IDs to the data catalog, risk register, test reports, and evidenced decisions.

## 23. Privacy assurance: from risk to evidence-backed claims

### 23.1. Risk assessment differs from assurance

**Privacy risk assessment** identifies and evaluates the potential for processing activities to cause impact. **Privacy assurance** verifies whether designed requirements/controls are **implemented and operating effectively within scope**.

A signed PIA proves due diligence occurred; it **does not prove** the SDK stopped sending unnecessary fields, model labels only reach authorized people, or the vendor processed deletions.

### 23.2. Claim–Argument–Evidence

**Claim:**

> Within the defined production progress analytics pipeline scope, data is collected and shared per approved categories; individual-level prediction labels are visible only to roles with assigned duties, and retention and recipient data are managed per requirements during the assessment period.

**Argument:**

1. Data Owner/Product/Privacy have defined purpose, data types, and recipients.
2. Event/schema allowlists are enforced at SDK, API, and ETL.
3. Role/tenant/object/purpose restrictions protect labels in dashboards, APIs, and exports.
4. Model outputs have usage limits and accuracy/error-correction evaluations.
5. Vendor scope and retention/deletion are controlled across relevant paths.
6. Controls are tested and monitored, and anomalies are logged, remediated, and retested.

**Evidence:**

- Data map, purpose review, threat/privacy assessment.
- Event catalog, web/mobile SDK capture tests, backend schema tests.
- Effective permissions, negative tests for dashboard, API, and export.
- Model validation and user/support review workflows.
- Vendor contract, token scopes, actual payloads.
- Retention/deletion evidence, backup/vendor exceptions.
- Log health, change records, complaints/findings/retests.
- Reviewer conclusion with scope, period, provenance, and limitations.

### 23.3. Distinguishing three layers of effectiveness

| Layer | Question | Evidence | Do not assume |
|---|---|---|---|
| **Design** | Are requirements designed to mitigate the right harms? | Data flow, risk assessment, policy, architecture review | Not necessarily implemented |
| **Implementation** | Are controls present on the assessed build and processing paths? | SDK/API config, payload tests, IAM/retention rules | Not necessarily operating throughout the period |
| **Operating** | Do controls continue operating across releases, user requests, vendor changes? | Access/deletion/choice history, periodic tests, monitoring | Does not prove outside scope and period |

If an old mobile version has not been tested, the conclusion must not cover it. If vendor retention lacks evidence, record **insufficient evidence** for that portion, even if internal APIs pass.

## 24. Evidence quality and acceptance criteria

| Attribute | Question | Failing example |
|---|---|---|
| **Relevance** | Does the artifact prove a claim about purpose, data, permissions, or retention? | TLS report used to prove purpose limitation |
| **Scope** | Were web, mobile, batch, tenant, vendor, and required environments covered? | Testing staging only |
| **Completeness** | Are population, datasets, and downstream complete? | Omitting logs, backups, feature store |
| **Freshness/period** | Does evidence match the release/period under conclusion? | Outdated notice version |
| **Provenance** | Are source, tool, collector, time, and query clear? | File with unknown origin |
| **Integrity** | Can it be reconciled to the original and unauthorized edits detected? | Excel sheet edited with no history |
| **Reliability** | Are tools/collectors working and properly scoped? | SDK monitor stopped while dashboard shows green |
| **Representativeness** | Do samples cover relevant groups and risk paths? | Sampling only opted-in users |
| **Repeatability** | Can another reviewer reproduce how it was executed? | "Visually inspected" with no method |
| **Confidentiality** | Does evidence expose extra PII or secrets? | Attaching raw learner profiles to an open ticket |

### 24.1. Minimum metadata

- Evidence ID, risk/requirement/control/claim IDs.
- Purpose, dataset, affected people, recipients in scope.
- Environment, tenant, app/SDK/vendor version, and build/deployment.
- Data-flow path, inspected systems.
- Event time, collection time, assessment period, timezone where needed.
- Method, fixtures, samples, population, tool/query/version.
- Expected/actual, limits, errors, exceptions.
- Control owner, evidence producer, reviewer.
- Storage location, classification, retention, integrity/provenance.
- Finding/remediation/retest and reassessment triggers.

Automating metadata collection is helpful, but the evidence pipeline must be checked for **coverage, reliability, and operational health**.

## 25. Privacy controls test matrix

| Test ID | Requirement | Test/inspection | Expected outcome |
|---|---|---|---|
| PR-T01 | Collect only approved events | Observe web/mobile network and SDK | No fields/events sent outside allowlist |
| PR-T02 | Do not log submission contents to analytics | Submit fixture containing sensitive fields | Payload/logs do not expose unnecessary content |
| PR-T03 | Prediction labels visible only to authorized duties | Counselor and regular actor call API | Role/object/tenant restrictions enforced |
| PR-T04 | Vendor receives only approved data | Compare payload and data contract | No out-of-scope fields |
| PR-T05 | No cross-purpose source joins | Attempt unauthorized query | Data policy/enforcement denies |
| PR-T06 | User choices enforced | Change preference then observe SDK/queue | Stops/adjusts corresponding in-scope data flow |
| PR-T07 | Notices match processing | Compare notice, release, and data map | Purposes/recipients match reality |
| PR-T08 | Retention enforced | Create expired fixture and run job | Deleted/retained per policy, with logs |
| PR-T09 | Requests propagate downstream | Exercise valid workflow | Targets ack, process, or record valid exceptions |
| PR-T10 | Dashboard avoids tiny cohorts | Edge-case queries and filters | Inference restricted per criteria |
| PR-T11 | Model outputs not misused | Use labels outside approved workflow | Blocked or reviewed per design |
| PR-T12 | Data correction works | Submit correction request in scope | Received/processed/traced |
| PR-T13 | Vendor exit stops data transfer | Revoke tokens, trigger scheduled job | No new data transmitted |
| PR-T14 | Useful logging without PII leakage | Generate synthetic event | Necessary audit present, no raw secrets/PII |
| PR-T15 | SDK changes trigger review | Add prohibited test field | Gate/assessment detects change |
| PR-T16 | Evidence health monitored | Disable collector in test | Reports error instead of false pass |
| PR-T17 | Revoked user cannot access labels | Revoke then call API with old session | Behavior matches policy and timeframe |
| PR-T18 | Feature store not overlooked | Review lineage after deletion event | Derived data handled or documented exception |

### 25.1. Test limitations and sampling

An HTTP 403 does not prove a worker cannot export files; a deletion status of `Success` does not prove backups/vendors processed it; an event-schema test only supports the tested SDK version. Thus evidence requires **fixtures, method, version, build, environment, scope, side effects, and expected/actual**.

For model impacts or choice workflows, sampling only frequent users may miss groups on old devices or with missing data. Sampling must state **population and assumptions**, avoiding generalizing to the whole population without sufficient coverage. There is no fixed sample percentage right for every risk assessment.

## 26. Java example: minimizing analytics export data

### 26.1. Anti-pattern: sending the entire entity

A common mistake is passing the whole learner entity to a vendor to avoid selecting fields:

~~~java
// Anti-pattern: sending the entire entity containing personal data.
analyticsClient.send(learnerEntity);
~~~

If the model adds email, phone number, or support notes in a later version, the vendor may receive new data even though the purpose is only progress statistics. Having "API uses HTTPS" does not solve **data minimization and purpose limitation**.

### 26.2. Outlining an allowlist DTO and scope

The illustrative code below expresses a design approach. This is **not a complete production template** because it lacks auth framework, transactions, outbox implementation, monitoring, and legal/policy evaluation steps.

~~~java
public record ProgressAnalyticsEvent(
        String pseudonymousLearnerId,
        String courseId,
        int completedLessons,
        Instant observedAt
) {}

public void publishProgress(
        AuthenticatedPrincipal actor,
        long learnerId,
        long courseId) {

    // Decisions must rely on server-verified
    // identity and relationships.
    if (!analyticsPolicy.canPublishProgress(
            actor, learnerId, courseId)) {
        throw new AccessDeniedException(
                "Analytics sharing not permitted");
    }

    var progress = progressService.findApprovedSummary(
            learnerId, courseId, actor.tenantId());

    // Use only fields approved in the data contract.
    // Pseudonymization does not equal anonymization.
    var event = new ProgressAnalyticsEvent(
            pseudonymService.forPurpose(
                    learnerId, "learning-progress"),
            progress.publicCourseId(),
            progress.completedLessons(),
            Instant.now()
    );

    analyticsOutbox.enqueue(event);
}
~~~

### 26.3. What this code does not prove

- **Necessity:** does the purpose truly require a pseudonymous learner ID and timestamp?
- **Policy:** does `analyticsPolicy` verify purpose/permissions from an approved source?
- **Completeness:** are there frontend SDKs, batch jobs, or logging paths still sending raw data?
- **Linkability:** can the pseudonym easily link back to accounts or auxiliary sources?
- **Revocation/choice:** when data usage conditions change, how are queued events handled?
- **Vendor:** do the API and partner restrict fields, scope, retention, and downstream sharing?
- **Event time:** does `Instant.now` reflect the required event time or should a trusted source timestamp be used?
- **Monitoring:** can deviations in data schema or permissions be detected?

To conclude a privacy control is effective, you cannot merely code-review one function. You must confirm transmitted data across **web, mobile, backend, outbox, worker, warehouse, and vendor** in scope.

### 26.4. Pseudo-unit tests

~~~java
@Test
void analyticsPayloadUsesOnlyApprovedFields() {
    var event = fixtures.approvedProgressEvent();
    String json = analyticsSerializer.toJson(event);

    assertTrue(json.contains("completedLessons"));
    assertFalse(json.contains("email"));
    assertFalse(json.contains("phoneNumber"));
    assertFalse(json.contains("privateSupportNotes"));
}

@Test
void unrelatedActorCannotPublishLearnerData() {
    var outsider = fixtures.actorOutsideLearnerScope();
    var learner = fixtures.learnerInAnotherTenant();

    assertThrows(AccessDeniedException.class,
        () -> analyticsService.publishProgress(
            outsider, learner.id(), learner.courseId()));

    assertFalse(analyticsOutbox.hasEventFor(learner.id()));
}
~~~

These fixture/service names are illustrative, not standalone runnable code. Testing a few JSON keywords does not prove the full schema; tests in a production-grade pipeline must compare **field allowlists against actual payloads**, verify side effects, logs, build/deployment mapping, and schema change cases.

## 27. Case study: predicting learners needing support

### 27.1. Context

An online learning platform wants to identify learners who may be struggling early. Product proposes:

1. Collecting video watch duration, exercise schedules, retry counts, and quiz results.
2. Combining study schedule data with contact information.
3. Generating a risk score / "needs support" label.
4. Displaying the label on dashboards for academic advisors and some instructors.
5. Sharing data with a vendor to improve the model.
6. Retaining raw events for many years for future products.

The purpose may provide real benefits, but it does not automatically prove every field, recipient, and usage is necessary.

### 27.2. Risk scenarios

| Risk ID | Privacy event | Harm |
|---|---|---|
| PR-01 | Overly granular study tracking | Feeling surveilled, loss of autonomy |
| PR-02 | Offline data missing, inaccurate score | Learners judged adversely |
| PR-03 | Label visible to people without duty | Embarrassment, stigma, out-of-context disclosure |
| PR-04 | Report cohort too small with detailed filters | Individual or attributes inferred |
| PR-05 | Vendor receives both email and submission contents | Leakage/secondary exploitation and excess |
| PR-06 | Raw events kept indefinitely | Increased linkability and out-of-purpose reuse risk |
| PR-07 | Learners unaware of label, unable to fix bad data | Lack of transparency and recourse |
| PR-08 | Events linked with external sources | Profile deeper than expected |
| PR-09 | Risk score becomes basis for automated decisions | Impacts opportunities and unfair treatment |
| PR-10 | Deletion only removes DB, feature store keeps data | Continued processing past permitted point |

### 27.3. Detailed evaluation of one scenario

**PR-03 — Individual label displayed too broadly**

- **Data:** derived risk label linked to learner ID.
- **People:** learners in scope, especially those misinferred and facing consequences.
- **Event:** broad `TEACHER` or support roles read labels outside counseling purpose.
- **Cause:** coarse dashboard roles, API missing object/purpose conditions, exports containing sensitive fields.
- **Harm:** impacts evaluation, opportunities, trust, and private life.
- **Likelihood:** examine actual number of authorized actors, access volume, export paths, and control effectiveness.
- **Severity:** examine irreversibility of propagated labels, consequences in the academic relationship, sensitivity, and reliability.
- **Controls:** role/object/purpose access, field limits, model review, purpose, logging, and correction.
- **Evidence:** effective permissions, negative API tests, dashboard/export tests, model limitations, review records.
- **Unknowns:** how many more recipients exist; does the vendor store labels or join sources?

Do not rate "low risk because the label is just a number" if that number can lead to significant consequences for learners.

### 27.4. Comparing design options

| Option | Business value | Privacy trade-off | What must be verified |
|---|---|---|---|
| A. Collect identifiable raw events | Rich analytics signals | Deep tracking, high linkability and retention | Necessity, use restrictions, access, model harms |
| B. Use time-bounded aggregate metrics | Reduces exposure and excess data | May lose some signals | Goal effectiveness and re-identification risk |
| C. Show suggestions directly to the learner | Reduces sharing inferred results with staff | May reduce proactive intervention | UX, understanding, privacy choice |
| D. Restrict labels to counselors with review | Balances support with protection | Still retains individual-level labels | Role/purpose access, validation, monitoring |
| E. Do not deploy or defer | Eliminates new processing paths | Misses part of support goal | Alternatives, risk decision |

**Actual risks and benefits must be weighed**, rather than assuming the option collecting the most data is necessary just because the model might be more accurate.

### 27.5. Evidence plan

1. Confirm purpose and lawful/policy requirements with responsible units.
2. Inventory events, features, raw and derived datasets, recipients, and vendors.
3. Test actual data capture on web/mobile, not just SDK docs.
4. Check minimization in API, ETL, warehouse, and vendor payloads.
5. Negative tests for role, tenant, object, field, and bulk export.
6. Review validation and consequences of model errors, plus user feedback workflows.
7. Test retention, correction, and deletion across feature store and recipients in scope.
8. Check logs/monitoring are meaningful without over-collecting PII.
9. Link deployments to code/data contracts and control owner approvals.
10. Record limitations and open findings upon deviations.

### 27.6. A scoped assurance conclusion

> **Claim:** Assessed analytics pipelines transmit only approved fields; individual inferred labels are visible only to authorized counselors per policy.
>
> **Evidence:** event/schema tests, runtime access controls, design review, and data map for the specified release.
>
> **Limitations:** Legacy mobile SDK and vendor retention lack sufficient evidence; the assessment does not cover those paths.
>
> **Actions:** inspect SDK, obtain vendor evidence, update residual risk, and reassess before expansion.

A scoped conclusion like this is far more valuable than an ungrounded "100% private" claim without clear method and scope.

## 28. Incidents, complaints, and actual privacy harms

### 28.1. Privacy issues can start outside the SOC

Signals may originate from:

- Learners reporting someone knows information they did not expect shared.
- Counselors discovering inaccurate prediction labels causing harm.
- Data correction/deletion requests not processed properly.
- Product learning an SDK collected extra fields after an update.
- Vendor changing subprocessors or reporting an incident.
- Data Engineering finding derived datasets retained past retention.
- Security discovering cross-tenant API access.
- Auditors noticing a new purpose was never reviewed.

Therefore, **multiple detection and intake channels** are needed, not just vulnerability scans.

### 28.2. Response process

1. **Triage:** record signal, data types, scope, and potentially affected people.
2. **Preserve evidence:** protect logs, configs, schemas, data flows; avoid over-copying PII.
3. **Contain:** disable events, revoke tokens, restrict permissions, pause models/dashboards if needed.
4. **Assess harms:** Product/Data Owner/Privacy/Security evaluate context, impact, and uncertainty.
5. **Review obligations:** Legal/Privacy determine legal, contractual, notification, and coordination duties where applicable.
6. **Remediate:** fix root cause, handle transferred data, improve purpose/choice/quality.
7. **Retest:** verify runtime, downstream, and unintended side effects.
8. **Learn:** update requirements, risk register, tests, vendor controls, and triggers.

Having no access logs **does not prove no access occurred** when log coverage is unverified. Having a vulnerability **does not prove real data was exposed**. Conclusions must state what is known and unknown.

## 29. Findings, evidence gaps, and residual risk

### 29.1. Classifying assessment status

| Status | Meaning | Example |
|---|---|---|
| **Pass/Supported** | Control meets criteria within scope/period, valid evidence | No events outside allowlist in tested version |
| **Fail/Unsupported** | Proven deviation | SDK sends private notes outside purpose |
| **Insufficient evidence** | Lacks data or coverage to conclude | Vendor lacks deletion/subprocessor evidence |
| **Not applicable** | Substantiated irrelevance to scope | No vendor transfer in verified scope |
| **Exception/risk acceptance** | Internal deviation with valid conditional, time-bound decision | Legacy path temporarily bounded under authority |

An exception/acceptance **does not turn a fail into a pass or waive mandatory obligations**. Rules of the audit program or applicable legal framework must be followed.

### 29.2. Example SDK finding

**Finding:** Mobile SDK sends the `support-note-text` field from the support screen to analytics, while the data contract only permits progress.

**Evidence:** network payload with fixture, app/SDK version, schema, data map, expected/actual, timestamps. No need to put real learner notes into the ticket.

**Privacy harm:** private information transmitted to a vendor out of context, potentially retained or reused.

**Actions:** verify affected versions and data flows; disable field, patch SDK; investigate data sent/stored at vendor; assess obligations; retest event capture, logs, queue, and vendor API; update data map, risk, and regression tests.

If how the vendor actually stored or used the data is unknown, report **uncertainty** rather than claiming all data was exposed or completely unaffected.

### 29.3. Residual risk and limits of authority

A risk acceptance record needs **purpose, data, affected people, harms, likelihood/impact/uncertainty, controls and evidence, alternatives, duration, monitoring, authorized approver, legal/policy conditions, and review triggers**.

High remediation cost alone does not justify accepting severe impacts on people. Decisions should not rely solely on business financial loss.

## 30. Continuous privacy assurance in SDLC and operations

### 30.1. Reassessment triggers

- Adding tracking events, SDKs, identifiers, or data fields.
- Reusing old data for a new purpose.
- Adding bulk export APIs, reports, dashboards, or new permissions.
- Changing AI models, features, data granularity, or output viewers.
- Expanding user groups, tenants, regions, or recipients.
- Changing vendors, subprocessors, sharing policies, or storage regions.
- Changing retention, deletion workflows, backups, or derived data stores.
- Incidents, complaints, data quality issues, or privacy findings.
- Relevant changes to obligation/contractual frameworks.
- Evidence pipeline losing observability or controls drifting.

### 30.2. Embedding privacy into the delivery lifecycle

| Stage | Activities | Evidence |
|---|---|---|
| Discovery | Purpose, affected people, less intrusive options | Product decision, initial risk record |
| Architecture | Data flows, trust boundaries, data contracts, vendor review | DFD, schema, architecture review |
| Development | Minimization, safe logging, purpose checks | Code/schema review, tests |
| CI/CD | SDK payload checks, AuthZ, schema/drift tests | Test results by build and artifact |
| Release | Review changes, notice/choice if applicable, residual risk | Approval, deployment mapping |
| Operations | Monitoring, access review, retention/deletion, vendor checks | Events, jobs, audits/reviews |
| Complaints/incidents | Assess harms, contain, correct, and retest | Case record, affected datasets, actions |
| Periodic assurance | Review evidence freshness, scope, and findings | Assessment report, limitations |
| Decommission | Stop processing, revoke, and dispose of copies | Exit/retention/deletion records |

**Continuous assurance** does not mean running every test every minute. Frequency follows volatility, impact, needs, and obligations; key triggers must re-initiate assessment.

### 30.3. Health checks for the evidence pipeline itself

A dashboard reporting "no out-of-scope data" may be wrong if the collector stopped running. You must:

- Verify inventoried sources are sending inspection data.
- Detect empty outputs or anomalous schema errors.
- Run synthetic disallowed-field tests in controlled environments.
- Match SDK/build versions to the active test suite.
- Check for false negatives and data loss in the pipeline.
- Protect evidence containing PII/secrets and change history.
- Never conclude Pass from a count of 0 without proving the collector is working.

## 31. Metrics for a privacy risk program

| Metric | Governance value | How it can be misinterpreted |
|---|---|---|
| % processing activities with purpose/owner/data map | Governance coverage | Denominator misses shadow data |
| % high-impact processing assessed | Risk assessment coverage | Completing a form does not prove controls |
| % privacy requirements with valid evidence | Assurance level | Stale/wrong-scope evidence may still be counted |
| Number of overdue critical privacy findings | Outstanding risk | No testing yields few findings |
| % data-changing releases with privacy review | Change governance | Out-of-band deployments missed |
| % choice/deletion workflows tested end-to-end | Rights/choice executability | API success says nothing about vendor/backup |
| % vendor data flows with scope/retention evidence | Clarity of responsibility and sharing | Vendor report does not prove buyer config |
| Number of datasets past retention or ownerless | Data lifecycle hygiene | Incomplete discovery under-reports |
| % fixes retested on right build/environment | Remediation quality | Ticket Done does not replace testing |
| Time to triage privacy complaints/incidents | Response capability | Fast does not ensure harm reduced |
| Number of data minimization drifts detected | Detecting schema/SDK changes | 0 drift when scanner fails misleads |
| % model changes with human-impact review | Inference impact coverage | Paper review does not replace runtime |
| Number of overdue high-risk evidence gaps | Uncertainty needing action | Gaps must not be treated as Pass |

Executive reporting needs **key privacy harms, affected groups, scope, period, confidence, findings, and residual risk**, rather than a "100% privacy compliant" label based solely on completed forms.

## 32. Illustrative roles and RACI

R = Responsible, A = Accountable per delegation, C = Consulted, I = Informed.

| Activity | Product/Data owner | Privacy/Legal | Engineering/Data | Security Assurance | Risk owner |
|---|---|---|---|---|---|
| Purpose and necessary data | A/R | C | C | C | I |
| Identify harms and risk scenarios | R | A or C per org | R supporting | C | I |
| Determine legal requirements | C | A/R | C | C | I |
| Design minimization/retention/choice | A on purpose | C | R technical | C | I |
| Implement API/SDK/pipeline controls | C | C | A/R | C | I |
| Collect evidence and execute tests | C | C | A/R technical | C/review | I |
| Assurance conclusion | C | C | C | A/R or independent assessor | I |
| Fix failures and retest | A on impact | C | A/R technical | R verification | I |
| Accept internal residual risk | C | C on mandatory conditions | C | C | A/R |
| Coordinate privacy incident/obligations | C | A/R per process | R technical input | C | I |
| Monitoring and review | A on purpose | C | R | A/R on program | I |

This table is **illustrative** and does not replace your organization's RACI. Clear accountability is needed for each decision; **risk acceptance does not replace legal review**, and control operators cannot act as their own independent assessors.

## 33. Common misconceptions

**"Privacy risk only exists when hackers attack."** Authorized processing can still over-track, infer sensitive traits, or cause adverse judgment.

**"Data is encrypted, so privacy is assured."** Encryption does not fix an improper purpose, overly broad roles, or inaccurate prediction labels.

**"Without names, data is anonymized."** Linkability, re-identification, and auxiliary data must be evaluated.

**"One consent checkbox covers all processing."** Obligations depend on context; choices must actually be enforced where applicable.

**"Having a Privacy Notice on the website means all flows are transparent."** Must cross-check SDKs, vendors, releases, and actual purposes.

**"A signed DPIA or PIA means the system passes."** Assessment documents do not replace implementation/operating tests.

**"Few people affected means low risk."** Even a single individual can suffer severe impact.

**"Analytics is just technical info."** Events, timestamps, devices, and behavior can build a highly detailed profile.

**"AI-generated labels are not personal data."** If attached to or affecting an individual, inferred data still requires contextual assessment.

**"Hashing IDs guarantees non-identifiability."** Hashes can be brute-forced or linked; threat modeling is required.

**"A certified vendor can receive any data."** Certifications have scope; the buyer must still restrict what is sent.

**"Deleting the account removes all copies."** Must check warehouse, vendors, backups, logs, and retention exceptions.

**"No complaints means no harm."** Affected people may be unaware or unable to complain.

**"Passing in staging proves production passes."** Version/build, configs, paths, and runtime evidence are needed.

**"Missing evidence definitely means control fail."** It is a distinct status, though it also cannot be reported as Pass.

**"Once the risk owner signs off, no further monitoring is needed."** Acceptance does not erase obligations or findings.

**"Only Legal is responsible for privacy."** Product, Data, Engineering, Vendor, Security, and governance all have roles.

**"Collecting and retaining the maximum data is always beneficial."** Excess data increases risk and cost, and may exceed purpose.

## 34. Practical exercises

### Exercise A — Privacy risk without a security breach

An app has strong SSO, MFA, and encryption. It tracks every second of video watching, sends analytics to advisors, and uses it to label learners "lacking focus"; learners do not understand the processing.

Do the following:

1. Identify three privacy harms that require no hacker.
2. Distinguish existing security controls from missing privacy controls.
3. Identify data flows, purposes, subjects, recipients, and retention.
4. Propose two less intrusive design options.
5. Write a claim, tests, and evidence.
6. List obligations Privacy/Legal must check.

**Hint:** AuthN and encryption do not justify the tracking depth or inference.

### Exercise B — Privacy modeling with LINDDUN

A vendor receives pseudonymous learner ID, `courseId`, timestamp, and completion events, while also holding another access dataset.

Analyze linkability, identifiability, detectability, disclosure, and unawareness. Propose data minimization, time limits, mapping protection, roles, transparency, and inference testing. State assumptions and how to avoid unsubstantiated "anonymized" claims.

### Exercise C — Risk register for AI

Product wants to predict dropout likelihood from grades, study frequency, support chats, and tuition data; labels are sent to instructors and a vendor.

Create a risk register with purpose, population, data types, harms, risk likelihood/severity/uncertainty, existing controls, missing evidence, treatment choices, owners, approval, and reassessment triggers. Consider at least two options to reduce data or restrict sharing.

### Exercise D — End-to-end user choice

An app has an optional tracking toggle. The user turns it off, the API returns the right status, yet the SDK still emits some events afterward.

Design tests identifying permitted/prohibited events per policy across web/mobile, SDK, queue, retries, vendor, timing/consistency; record expected/actual and evidence. Explain how to separate optional analytics from security-necessary events under applicable conditions.

### Exercise E — Deletion with derived data

A valid data request deletes the profile from the primary DB, yet the warehouse retains feature vectors, the vendor retains events, and backups are within their retention cycle.

Describe the workflow from request to downstream, distinguishing valid deletion/retention, evidence per target, exceptions, unverified parts, and honest status reporting. Assign owners and re-check triggers.

### Exercise F — Assurance report with findings and gaps

A hypothetical review shows:

- 40 processing activities in inventory; only 30 have reviewed owners/purposes.
- 15/20 activities rated high impact have privacy assessments.
- Mobile SDK is proven to send an out-of-scope support note field.
- Vendor has not provided sufficient info on subprocessors and deletion.
- Production APIs all use TLS, but legacy web has not had payloads checked.
- 12 negative access tests pass on the new API.

Classify **control failures, evidence gaps, and governance gaps**, state privacy harms, propose containment/remediation/retest, and conclude a claim with scope/period. Can "100% privacy compliant" be reported? Who must approve residual risk and perform legal review?

### Exercise G — Small-group data aggregation

A dashboard publishes completion rates by class, including classes with one or two learners. Filters can change dates and outcomes.

Analyze the possibility of inferring individuals via filter combinations and external sources; propose aggregation controls, risk-based small-group suppression, inference tests, data owner review, and evidence needed before calling data "anonymous".

### Exercise H — Go/no-go with an AI vendor

A vendor pitches a learner essay analysis service. The vendor's assurance report only covers infrastructure, not the new AI feature. Product wants to deploy immediately.

Analyze report scope, data necessity, purpose, model impact, retention/subprocessors, buyer rights, contractual/legal conditions to review, payload and permission tests, limited rollout or deferral options, and role responsibilities.

## 35. Privacy risk assurance implementation checklist

This checklist verifies **program completeness** and does not by itself prove every privacy risk has been addressed.

- [ ] Purpose, scope, data subjects, affected groups, owner, and processing context exist.
- [ ] Data inventory/lineage covers collection, linking, inference, sharing, storage, and deletion.
- [ ] SDKs, APIs, logs, caches, backups, data lakes, and vendors are in data flows where relevant.
- [ ] Privacy harms are distinguished from information security/compliance/business risk.
- [ ] Harms are evaluated even when processing is technically authorized.
- [ ] Linkability, inference, re-identification, and derived data are analyzed.
- [ ] Risk scenarios include causes, events, affected people, harms, and uncertainty.
- [ ] Likelihood/severity are reasoned, not treating scores as absolute truth.
- [ ] Necessity, proportionality, and less intrusive designs are considered.
- [ ] Legal and contractual obligations are reviewed by authorized functions.
- [ ] Data minimization is tested at client, backend, ETL, and vendor.
- [ ] Transparency/choice where applicable is tested against actual data flows.
- [ ] Appropriate accuracy, profiling, human-impact review, and correction requirements exist.
- [ ] Object/tenant/role/purpose access and negative tests exist.
- [ ] De-identification/aggregation has a threat model, not assumed anonymous.
- [ ] Retention/deletion has rules, owners, downstream evidence, and exceptions.
- [ ] Vendors have scope, shared responsibility, assessment, and exit controls.
- [ ] Each critical risk has a treatment owner, requirements, controls, and tests.
- [ ] Claim–Argument–Evidence links privacy harms to control effectiveness.
- [ ] Design, implementation, and operating evidence exist for the right scope/period.
- [ ] Evidence has provenance, completeness, reliability, integrity, and limitations.
- [ ] Build/config/SDK version/deployment mapping is attached to technical conclusions.
- [ ] Pass, Fail, Insufficient evidence, N/A, and exception are distinguished.
- [ ] Findings include impact, containment, remediation, retest, and proper risk decision.
- [ ] Risk acceptance does not erase control failures or mandatory obligations.
- [ ] Incident/complaint channels and review triggers exist for data/purpose/vendor/model changes.
- [ ] Metrics cover privacy harms, evidence gaps, findings, and risk-based handling.
- [ ] Executive reports clearly state **what is proven, what is unproven, and which residual risks remain open**.

## 36. Takeaways

- **Privacy risk is the risk of adverse impact on individuals/groups from data processing activities**, not only attacks or leaks.
- Information security supports privacy, yet **passing security controls does not guarantee appropriate privacy processing**.
- Analysis must examine **purpose, data, affected people, context, data flows, linkability/inference, recipients, retention, and consequences**.
- Pseudonymization or hashing **does not automatically make data anonymous**.
- Individual privacy impact and organizational impact must be clarified separately; **small groups can still suffer severe impact**.
- A good risk scenario describes **event/processing → pathway to harm → likelihood, impact, uncertainty → controls and residual risk**.
- PIA/DPIA and legal obligations must follow the **actual applicable framework**; an approved document is not runtime evidence.
- Controls may include minimization, purpose restrictions, transparency, choice, accuracy, access, retention, security, and vendor management **depending on the risk scenario**.
- Assurance requires **Claim–Argument–Evidence** and testing design, implementation, and operating effectiveness with clear sources, scope, period, and limitations.
- **Control failures and evidence gaps are distinct statuses**; both must be handled transparently, never turned into Pass.
- A mature program maintains the loop **processing context → privacy harms → requirements/controls → tests/evidence → assessment → decision → continuous monitoring/reassessment** across development and operations.
