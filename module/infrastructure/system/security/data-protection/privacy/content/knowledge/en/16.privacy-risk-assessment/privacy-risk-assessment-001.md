# What Is Privacy Risk?

> **Chapter:** Privacy Risk Assessment  
> **Scope:** Understand privacy risks across the entire personal data lifecycle: purpose, collection, use, sharing, retention, deletion, and exercising data subject rights. From there, learn to identify, analyze, mitigate, and monitor risks in accordance with Privacy by Design, data minimization, transparency, and PIA/DPIA impact assessment methodologies.

## Learning Objectives

After this lesson, learners can:

1. Define **privacy risk** from the perspective of **the individual whose data is processed**, not only from the organization's loss perspective.
2. Distinguish privacy risk from **security threat, security risk, compliance risk, data breach, vulnerability, risk factor, adverse consequence**, and **impact**.
3. State a specific risk using the structure **processing activity → cause/condition → problematic event → consequence to the individual**.
4. Analyze risk across the dimensions of **purpose, data category, linkability, scale, duration, recipients, subject groups, and ability to exercise rights**.
5. Assess **likelihood and severity** using a transparent methodology, explain uncertainties, and distinguish inherent risk from residual risk.
6. Select risk mitigation measures such as **non-collection, purpose limitation, access restriction, shorter retention periods, transparency, system separation, and sharing controls**.
7. Create a risk register, assign owners, track control evidence, and recognize when a **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** is needed under applicable conditions.
8. Connect risk assessment to Java/Spring Boot APIs and services: data flow, DTOs, logging, authorization, retention, and technical testing.

## 1. What Is Privacy Risk?

**Privacy risk** is the possibility that a data processing activity, system design, or way data is used leads to **adverse consequences for an individual's rights, interests, or life**, considering both the likelihood of that situation occurring and the severity of the consequences if it occurs.

This definition must be applied according to the assessment framework in use. In legal contexts, the scope may be described as risk to the **rights and freedoms of natural persons**; in privacy governance research, consequences are also viewed in terms of practical forms of harm to individuals or communities.

**Example:** An application needs a region code to find the nearest service point, yet continuously enables precise GPS tracking, retains history for years, and shares it with advertising SDKs.

Even when:

- The system uses HTTPS and encrypts data at rest.
- No hacker has broken in.
- There has been no database leak incident.

…users can still suffer **excessive location tracking, inference of home address or daily routines, cross-service behavioral linkage, and loss of informational self-determination**. These are **privacy risks** that can arise from processing activities intentionally designed by the organization, without waiting for a cyberattack.

### 1.1. The Most Important Question

> “If this processing activity proceeds as intended, or deviates in a reasonably foreseeable way, what adverse outcomes could happen to *the person whose data it is*, why, and how serious would it be?”

If you only ask “Will the company be fined?” or “Could the system be hacked?”, the assessment will miss many privacy risks.

### 1.2. Do Not Equate Risk with a Breach That Has Already Happened

A risk can be recorded **before an adverse event occurs**. For example, a new project intends to make student lists and learning progress public by default. The fact that no one's data has been exposed yet does not make the risk disappear. Assessing early to **change the design before deployment** is the major value of Privacy by Design.

Conversely, if data has already been exposed in practice, that is an **event/incident that has occurred** and may require response, remediation, and assessment of notification obligations under applicable law; it should not merely be put into a future risk list while ignoring incident response.

## 2. How Does Privacy Risk Differ from Security Risk and Compliance Risk?

| Concept | Primary focus to protect/assess | Example | Key takeaway |
| --- | --- | --- | --- |
| **Privacy risk** | Rights, interests, self-determination, and adverse impacts on individuals | Tracking location more than needed, using data beyond expectations, discriminatory profiling | Can exist even when the system is not under attack |
| **Security threat** | Actor/situation that can cause loss of confidentiality, integrity, or availability | Attacker using stolen credentials | A source of danger, not the entirety of privacy consequences |
| **Security risk** | Impact and likelihood of a security event affecting assets/systems/data | Database leak due to public bucket misconfiguration | Can cause privacy harm, but not every security risk is a privacy risk |
| **Compliance risk** | Risk of failing to meet laws, regulations, contracts, or policies | Failing to meet notice obligations or retention limits | An organization may be penalized even before individual harm is measured; privacy harm can also arise beyond explicitly written statutory rules |
| **Data breach** | A data security breach incident within the applicable statutory definition | Customer data accessed without authorization | May be the materialization of a risk; not a prerequisite for privacy risk to exist |
| **Privacy impact** | Consequence, change, or effect on an individual | Loss of control over a profile; denial of service due to inaccurate data | An impact can be a component for assessing severity |

**Comparative example:** An organization collects and publishes event attendees' phone numbers on a page anyone can view.

- **Privacy risk:** attendees may face unwanted contact, harassment, or identity linkage.
- **Security risk:** crawlers scrape data in bulk, or a public configuration makes the access scope broader than intended.
- **Compliance risk:** notice, purpose, or legal basis for processing may fail to meet applicable regulations.
- **Risk treatment:** reduce public fields, set private-by-default, enforce authorization, provide notice/choice where required, and control searchability.

These aspects are related but **cannot replace one another**. A checklist of encryption and firewalls is not enough to conclude that privacy risk is low.

## 3. Components of a Risk Statement

A good description should not simply say “PII exposure”, “non-GDPR compliant”, or “high risk”. Answer four layers.

| Component | Question | Example |
| --- | --- | --- |
| **Processing activity** | What is the system doing with what kind of data, in what context? | Collecting precise location to display stores |
| **Risk source or risk factor** | What condition makes the risk possible? | External SDK, continuous collection, long retention, broad access |
| **Problematic event** | What could happen? | Location history is linked across services |
| **Adverse consequence to individuals** | How are users affected? | Routines tracked, home address or sensitive places inferred |

**Template:**

> “When [processing activity] uses [data category] in [context], due to [cause or design], [problematic event] may occur, causing [subject group] to suffer [specific consequence].”

**Full example:**

> “When the mobile app continuously collects precise location to power the store locator feature, because the analytics SDK receives data accompanied by a device identifier and the data is retained long-term, movement history can be linked to a personal profile, causing users to have their home address, daily routines, or sensitive locations inferred and losing control over how their data is used.”

This statement is more useful than “Risk: privacy / Severity: high” because readers know **what needs to change in the design**.

### 3.1. Distinguish Cause, Event, and Consequence

Certain phrases are often mixed up:

- “Public bucket” is a **technical condition** that can create risk.
- “Unauthorized person downloads ID document photos” is the **problematic event**.
- “Victim suffers identity impersonation or intimidation” is the **consequence**.
- “No IAM policy” is a **vulnerability/contributing condition**.
- “Company gets fined” is an **organizational compliance consequence**, not a substitute for analyzing the impact on victims.

A complete risk statement should connect these components so decision-makers see the causal relationship.

## 4. Who Is Affected?

A risk assessment needs to identify **data subjects** and affected individuals, rather than merely calling everyone “user”.

They may include:

- Account-holding customers and unauthenticated guests.
- Students, parents, teachers, or survey participants.
- Employees, job applicants, and individual partners.
- Patients, caregivers, or individuals whose data appears in medical records.
- People mentioned in someone else's data, such as contact lists, group photos, or support tickets.
- People who do not directly use the service but have data captured by cameras, sensors, or SDKs.
- Vulnerable groups or people lacking genuine choice in an essential service.

**Why does this matter?** The same event can have very different consequences depending on the context.

For example, publishing the appointment schedule of someone using a health service can cause different harm than publishing de-identified aggregate statistics. For children, publishing school, class, or progress details can have long-term impacts and increase targeting risks.

### 4.1. Do Not Look Only at Financial Damage

Privacy harms can include:

| Impact category | Example |
| --- | --- |
| **Loss of self-determination** | Individuals do not know or cannot control data being used for new purposes |
| **Surveillance/tracking** | Location or interaction history allows reconstruction of daily life |
| **Discrimination, exclusion** | Inaccurate or biased profiling models reduce access to services |
| **Reputation and social relationships** | Sensitive records made public lead to stigma or conflict |
| **Economic harm** | Fraud, impersonation, adverse pricing based on profiles |
| **Physical safety** | Exposure of location for someone needing protection or sensitive travel info |
| **Psychological and dignity harm** | Feeling watched, embarrassment, anxiety, loss of trust in the service |
| **Obstruction of rights** | Unable to view, correct, or delete inaccurate data; no point of accountability |
| **Long-term harm** | Children's data or health information retained and reused for years |
| **Group/collective impact** | Linking data about a group creates risks of stigma or targeting |

You do not need to wait for harm to be confirmed by a court before recording a risk. However, when assessing severity, you must state a **plausible, realistic impact mechanism**, avoiding unfounded extreme assumptions.

## 5. Why Can a Lawful Activity Still Create Privacy Risk?

A processing activity may have an assessed legal basis and still require risk mitigation measures.

**Example:** An organization has grounds to send order data to the assigned carrier. Even so, if the API also sends purchase history, fraud scores, and all past addresses, the level of collection and sharing may exceed delivery needs.

Similarly:

- Having **consent** does not mean any data can be collected for any future purpose.
- Having a **contract** does not mean all analytics, advertising, or data linkage is necessary for that contract.
- Having a **public task** does not mean every department can view every record.
- Having **grounds for retention** does not mean keeping every field and every copy indefinitely.
- Having **encryption** does not mean excessive tracking becomes less intrusive.

**Privacy risk assessment** helps identify residual impacts and question necessity, proportionality, recipient limits, accuracy, and lifecycle, **in addition to** checking processing grounds.

## 6. The Data Lifecycle and Risk Emergence Points

A diagram that only draws the database will miss many sources of risk. Follow the entire **data lifecycle**.

```mermaid
flowchart TD
    PURPOSE[Define purpose and legal basis] --> COLLECT[Collect / receive from other sources]
    COLLECT --> TRANSFORM[Validate, link, infer]
    TRANSFORM --> STORE[(Database / file / cache)]
    STORE --> USE[API / algorithms / staff processing]
    USE --> SHARE[Partners / SDKs / other systems]
    USE --> NOTICE[Transparency and rights mechanisms]
    SHARE --> ARCHIVE[Archive / backup / log]
    STORE --> ARCHIVE
    ARCHIVE --> DISPOSE[Delete / minimize data / retain within limit]
    NOTICE --> DISPOSE
    PURPOSE -.-> REVIEW[Risk assessment / PIA-DPIA]
    COLLECT -.-> REVIEW
    USE -.-> REVIEW
    SHARE -.-> REVIEW
    DISPOSE -.-> REVIEW
```

### 6.1. Risks from Purpose Definition

- Purposes that are too vague, such as “serving all business needs”.
- A project that starts with a delivery purpose but plans to reuse data to rank buyer risk without assessment.
- No accountable owner deciding which data categories are needed.

### 6.2. Risks from Collection

- Forms requiring ID documents when only an email is needed.
- Precise GPS collected when a region code is sufficient for the feature.
- SDK collecting data immediately on app launch before processing conditions are met.
- Data about non-users collected from contact lists or photos.

### 6.3. Risks from Combination and Inference

- Combining purchase history with location to infer sensitive habits.
- Automated scoring having bias or lacking explainability.
- Data claimed to be “anonymous” being re-identifiable via public sources.
- A pseudonymous identifier still enabling long-term tracking.

### 6.4. Risks from Storage and Access Permissions

- Staff viewing records outside their duties.
- DB, files, or buckets misconfigured as public.
- Logs/APM storing raw request bodies, documents, or tokens.
- Draft files, caches, queues, and archives lacking deletion schedules.

### 6.5. Risks from Sharing and Secondary Use

- Partners receiving more fields than necessary.
- Recipients using data for unassessed independent purposes.
- Subcontractors or cross-border access not yet inventoried.
- SDKs loading directly on the client and sending info to unclear third parties.

### 6.6. Risks from Lack of Transparency and Difficulty Exercising Rights

- Users do not know who receives data, how long it is kept, or whom to contact.
- Withdrawing consent only updates the UI while a worker still sends newsletters.
- Deletion requests marked complete while recipients have not processed them.
- Inaccurate information cannot be corrected in an automated decision system.

### 6.7. End-of-Lifecycle Risks

- Data whose purpose has expired remains in archives.
- Legal hold applied too broadly with no review date.
- Backup restore resurrects validly deleted data.
- Vendor contract ends but copies are not returned or deleted within the proper scope.

Privacy risk can be **created by ordinary design decisions**, not only by abnormal incidents.

## 7. Factors That Increase or Decrease Risk

Privacy impact cannot be deduced solely from database size. A small set of health data made public can cause severe consequences; an aggregate metric may carry less risk, depending on re-identification capability.

| Factor | Assessment question | Possible effect |
| --- | --- | --- |
| **Sensitivity and context** | Does data reveal health, location, children, or private relationships? | Can increase consequence level |
| **Precision/granularity** | Continuous GPS or city only? Full date of birth or age bracket? | High detail can increase inference capability |
| **Linkability** | Is there a persistent ID to join multiple sources? | Increases tracking, re-identification, profiling |
| **Scale** | How many individuals, records, systems, and jurisdictions? | Increases scope of impact; does not replace individual severity |
| **Duration** | How long is data kept; who can use it in the future? | Long retention creates more opportunities for misuse |
| **Recipients and onward transfer** | Which parties receive it, who can reuse it, are there subcontractors? | Harder to control and increases spread |
| **User choice** | Can optional features be declined while still using the core service? | Lack of autonomy, risk of coercion |
| **Redress/correction capability** | Can data be corrected/deleted/rectified and prevented from reuse? | Hard to remediate increases long-term consequences |
| **Automation** | Do algorithms significantly affect decisions? | Data errors or bias can heighten consequences |
| **Transparency** | Do users understand and know how to exercise rights? | Reduces ability to detect/remedy errors |
| **Technical measures** | Are authz, field restriction, encryption, monitoring, retention effective? | Can reduce likelihood or impact level |
| **Power imbalance** | Does the user have real choice or depend on an essential service? | Can make loss of self-determination greater |

Do not use the table as mechanical addition. **Interaction between factors** matters greatly: precise GPS + persistent advertising ID + long retention can create higher inference risk than each factor alone.

## 8. Separating Threat, Vulnerability, Problematic Event, and Harm

This is a suitable way of thinking to bridge technical assessment with privacy, not a mandatory legal format.

```mermaid
flowchart LR
    ACT[Processing activity] --> EXP[Condition / design choice]
    EXP --> EVENT[Problematic event]
    EVENT --> HARM[Adverse impact on individuals]
    CONTROL[Risk mitigation measures] -.-> EXP
    CONTROL -.-> EVENT
    CONTROL -.-> HARM
    HARM --> RISK[Assess likelihood and severity]
```

**Example 1 — leak due to security flaw**

- Activity: storing identity verification records.
- Condition: bucket misconfiguration and lack of download controls.
- Event: outsider downloads scanned ID documents.
- Consequence: identity fraud, harassment, loss of safety.
- Controls: private storage, least-privilege IAM, block public access, encryption, audit, and retention limits.

**Example 2 — processing that works as coded but is overly intrusive**

- Activity: displaying students' learning progress.
- Condition: all progress is public by default.
- Event: classmates or strangers access and compare personal data.
- Consequence: stigma, pressure, loss of control over information.
- Controls: private by default, scoped sharing, visible only to relevant people, notice, and ability to change settings.

**Example 3 — decision based on inaccurate data**

- Activity: automated scoring to determine service support levels.
- Condition: biased historical data, hard to correct, and no appropriate human review.
- Event: inaccurate assessment outcome affects a decision.
- Consequence: exclusion, difficulty exercising rights, or disproportionate disadvantage.
- Controls: assess data necessity, quality, fairness, explainability, feedback mechanism, and review by an accountable person.

**Security** controls usually focus on preventing unauthorized access; **privacy** controls must also reduce the impact of intended processing, overuse, or unfair decision-making.

## 9. Running Example: A Learning Platform with Behavioral Analytics

Suppose a learning platform stores:

- Learner accounts, contact info, and courses.
- Completed lessons, quiz scores, and interaction history.
- Security logs, web/app access data.
- Third-party analytics tools and content recommendation features.
- A progress leaderboard that Product proposes making public.

**Original purpose:** deliver learning content, save progress, and help learners resume. **New purposes:** product statistics, course advertising, public ranking, and a dropout-risk prediction model.

### 9.1. Data Flow Map

```mermaid
flowchart TD
    STUDENT[Learner] --> FRONT[Web / Mobile]
    FRONT --> API[Learning API]
    API --> DB[(Profile & Progress DB)]
    API --> LOG[(Log / APM)]
    DB --> RANK[Optional leaderboard]
    DB --> MODEL[Recommendation / prediction]
    FRONT --> SDK[External Analytics SDK]
    DB --> BACKUP[(Backup / archive)]
    DB --> DSAR[Access / rectification / erasure rights]
    DB --> EXPORT[Export to approved recipients]
    REG[Data inventory + risk register] -.-> API
    REG -.-> MODEL
    REG -.-> SDK
    REG -.-> RANK
    REG -.-> BACKUP
```

Risks **do not sit only in `DB`**. The frontend may send data before the backend knows; `MODEL` may generate new inferred data; `RANK` may expose data publicly; `BACKUP` may keep records too long.

### 9.2. Identification Matrix

| Activity | Problematic situation | Impact on learners | Initial measures |
| --- | --- | --- | --- |
| Store progress | Staff outside duties view history | Loss of control, personal info exposure | Role + object authorization, restricted logs |
| Public leaderboard by default | Learning results viewed or compared by others | Stigma, pressure, reputational impact | Private by default; open only under appropriate conditions |
| Analytics SDK sends ID and URL | Vendor links multiple learning sessions | Tracking beyond expectations | Data minimization, SDK gate, review purpose/basis |
| Dropout prediction model | Inaccurate conclusions affect opportunities | Prejudice or unfair access to support | Data quality checks, explainability, monitoring, and right to rectify |
| Backups keep all data indefinitely | Copies persist after purpose ends | Extended exposure time, hard to exercise rights | Retention schedule, deletion, post-restore checks |
| Export reports to partners | Sending names/emails when only counts are needed | Learners receive unwanted contact | Aggregation and per-consumer data contracts |
| Rejecting deletion requests without grounds | Subject lacks control over no-longer-needed data | Prolonged impact, difficult to exercise rights | DSAR workflow and per-dataset exception review |

### 9.3. Writing a Risk Statement for the Leaderboard

> “When learning progress and rankings are made public immediately upon account creation, others can look up results and compare learners beyond expectations, leading to psychological pressure, stigma, or reputational harm, especially for younger learners.”

**From risk statement to control:**

- Do not auto-create a public profile upon registration.
- Limit fields if a leaderboard exists: consider non-identifying display names, group rankings, or aggregate results.
- Assess purpose, legal basis, and choice under applicable law; do not merely add an opt-in toggle while ignoring other conditions.
- Provide viewer authorization and revocation/hiding mechanisms.
- Test new accounts, strangers, search, and caching.
- Review risks for younger learners and the possibility of identity inference even when using nicknames.

## 10. Determining Inherent Risk and Residual Risk

**Inherent risk** is the assessment level before accounting for the effectiveness of proposed or currently applied controls under the organization's methodology. **Residual risk** is the level after accounting for controls that have **been implemented and have evidence of effectiveness**.

The scope of assumptions must be clearly stated. For example, some organizations define inherent risk as “assuming existing controls are absent,” while others examine the current state prior to additional measures. Without documenting the method, two scores cannot be compared.

### 10.1. Example of Design Changes Reducing Risk

**Initial:**

- Collect precise GPS every minute.
- Retain 24-month history as proposed by business.
- Use a fixed ID, shared across multiple SDKs.
- Users have no way to disable it.

**Redesigned:**

- Collect approximate location only when the user chooses to find a service point.
- Do not retain movement history if the purpose only requires the result at query time.
- Restrict or remove unnecessary SDKs.
- Contextual notice and access controls.
- Measure outcomes using aggregate counts where appropriate.

The first measure—**not collecting and not retaining unnecessary data**—usually reduces harm scope more strongly than merely encrypting an oversized dataset. Encryption remains important, but it does not make technically authorized surveillance less intrusive if the system continues storing detailed tracking.

### 10.2. Controls Must Be Verified in Operation

A control marked `PLANNED` cannot automatically reduce residual risk. Evidence is required:

- The API actually omits excess fields.
- The SDK does not transmit before conditions are met.
- Strangers cannot view learning progress.
- The data retention job has executed and handles errors.
- Deleted data does not return after a backup restore.
- The vendor receives only the right fields and has restrictions on onward use.

If testing has not been done or gaps remain, explicitly record the uncertainty instead of assuming the risk has been reduced.

## 11. Assessing Likelihood and Severity

Many organizations use qualitative scales like `Low / Medium / High / Very High` or numeric 1–5 scales. **No single scoring table automatically proves legal compliance.**

### 11.1. Likelihood

This can represent the probability that a **problematic event** will occur within the assessed scope and timeframe. It may be influenced by:

- Does the processing flow run by default and continuously?
- Is the data easily linkable/public and exposed to many recipients?
- Are there practical controls preventing the event?
- Is there any relevant incident history or test result?
- Can users detect and prevent or correct errors?
- How long is data kept and what is the deployment scale?

**Do not use the formula “few hackers care so privacy risk is low”** for scenarios where the product itself actively publishes data.

### 11.2. Severity/Impact

Severity must consider **consequences to the data subject**, not just operational cost:

- Type of harm and recoverability.
- Sensitivity of information and context.
- Persistence or irreversibility.
- Impact on essential rights, opportunities, reputation, and safety.
- Characteristics of vulnerable groups.
- Scale of affected individuals and severity for each individual.

Data that is non-sensitive in isolation can become sensitive when combined across multiple sources. Therefore, **column data type in the schema is not the sole variable** determining impact.

### 11.3. Illustrative Qualitative Scale

| Score | Likelihood (illustrative) | Severity to individuals (illustrative) |
| --- | --- | --- |
| **1** | Rare under assessed conditions and timeframe, with strong proven controls | Limited, easily remediated, little lasting impact |
| **2** | Low probability but reasonably plausible | Inconvenience or narrow loss of control, correctable |
| **3** | Likely to occur under some realistic conditions | Significant impact on individuals/groups, requiring remediation effort |
| **4** | Likely due to design or broad processing scope | Severe, prolonged impact or affects critical rights/interests |
| **5** | Very likely / observed repeatedly in similar contexts | Particularly severe or hard-to-reverse impact |

This is a **reference scale for learning how to reason**, not a legal standard, statistical probability, or universal organizational scale. Words like “rare” or “severe” must be **defined in the risk methodology** and calibrated for the domain, subject group, timeframe, and context.

### 11.4. Illustrative Score Matrix

A common calculation for discussion is:

```text
Illustrative score = Likelihood (1..5) × Severity (1..5)
```

For example, the risk of a default-public leaderboard could be **assumed for practice**:

- Likelihood = 4, because strangers can view it when no access restriction exists.
- Severity = 3, due to impact on privacy and reputation of learners in the hypothetical scenario.
- Illustrative score = `4 × 3 = 12`.

After changing to private-by-default, testing permissions, and limiting search:

- Likelihood might tentatively be assessed = 1.
- Severity remains = 3 if a single exposure still carries similar impact.
- Illustrative score = `1 × 3 = 3`.

**Warning on score multiplication:** `4 × 3 = 12` **does not mean 12% or mathematical probability**; 1–5 scales are usually ordinal scales, and multiplication is merely a defined internal prioritization aid. It does not by itself determine DPIA thresholds, lawful processing rights, fines, or risk acceptance levels. A low score also does not permit ignoring legal obligations or a very severe low-likelihood consequence.

### 11.5. Do Not Conflate Event Likelihood with Consequence

If an event is nearly certain to occur but consequences are usually mild, prioritization may differ from a rare event with exceptionally severe consequences. Do not make decisions from a single product number. **Record likelihood, severity, uncertainty, reasonably worst-case impact scenario, and residual risk separately.**

## 12. How to Assess When No Data Exists to Compute Probability

In privacy risk assessment, historical statistics on psychological harm, loss of autonomy, or linkage risk are often unavailable. Do not fabricate a probability like `0.012%` to make a report look precise.

Useful sources of evidence:

- Data flow diagrams and actual network inspection results.
- API schemas, response field lists, access permissions, and recipient counts.
- Data subject types, sensitivity levels, and realistic life scenarios.
- User journey testing results, notice comprehension, and ability to exercise rights.
- Privacy/security review results, pen tests, or authorization testing where appropriate.
- Vendor contracts and processing restrictions.
- Incident history, data errors, complaints, and DSAR outcomes.
- Retention periods, archive/backup policies, and disposition test results.
- Sourced assumptions and the assessor's **confidence level**.

**Qualitative judgment with clear reasoning** can be used; what matters is a consistent methodology and that decision-makers understand the uncertainties.

### 12.1. Example of Reporting Without Creating False Precision

**Poor:**

> “Privacy risk = 0.03421; impact nearly 0 because there were no incidents this month.”

**Better:**

> “Likelihood is currently assessed as medium because the SDK sends a persistent ID on every app launch; no evidence yet of vendor onward-use restrictions. Severity could be high because the data enables long-term interaction history linkage. Assessment confidence is low–medium due to not yet inspecting network traffic in the mobile build. Need to block the SDK until review, network testing, and reassessment are complete.”

A sound assessment points out **unknowns that affect the decision**, rather than just picking numbers.

## 13. How Do PIA, DPIA, and Privacy Risk Assessment Differ?

These terms are related but not completely identical.

| Term | Practical understanding | Notes |
| --- | --- | --- |
| **Privacy risk assessment** | Activity of identifying and analyzing privacy risks of a purpose, feature, system, or change | Can be part of ongoing risk management |
| **Privacy Impact Assessment (PIA)** | Structured process for examining privacy impacts and mitigation measures of a processing activity | Definitions, templates, and obligations may vary by organization/law |
| **Data Protection Impact Assessment (DPIA)** | Type of impact assessment required under data protection law under corresponding conditions | Under GDPR, DPIA ties to envisaged processing likely to result in high risk under Article 35; other frameworks have their own conditions |
| **Security risk assessment** | Examining threats to assets, systems, confidentiality, integrity, and availability | An important input, but does not cover all privacy impacts |
| **Vendor risk assessment** | Reviewing supplier risks, contracts, controllability, and onward processing | Must connect back to data subjects' rights and impacts |

A project can conduct privacy risk screening first, then decide whether a full PIA/DPIA is needed based on **applicable thresholds and requirements**. Do not claim every form mandates a DPIA, nor treat a “no DPIA required” result as a license to skip risk governance.

### 13.1. Signs That Often Warrant Closer Review

- Collecting or linking sensitive data at large scale.
- Systematic tracking of behavior, location, or monitoring.
- Scoring/profiling or automated decisions significantly affecting individuals.
- Children's data or vulnerable groups in high-risk contexts.
- Transferring or sharing data with new recipients for independent purposes.
- Combining multiple datasets to infer information not directly provided.
- Making data public or enabling bulk lookup.
- Projects making it hard for subjects to exercise rights, withdraw choices, or lack real choice.
- Expanding retention periods, processing geographies, or access groups.

This list is a **trigger for review**, not an automatic legal conclusion. When reality meets statutory assessment conditions, a full assessment must be completed before processing begins at the time required by law.

### 13.2. Temporal Scope and Applicable Law

Assessment obligations and templates can vary by country, industry, organizational role, and laws in force. For instance, referencing GDPR Article 35 only helps explain how the law uses the concept of **high risk to the rights and freedoms of individuals**; **do not apply it mechanically in Vietnam** or claim an educational score threshold equals a statutory criterion.

When in doubt, assess together with Legal/Privacy/DPO or the appropriate focal point. This lesson teaches **methodology for identifying and treating risk**, not legal conclusions for a specific organization.

## 14. Step-by-Step Privacy Risk Assessment Process

### Step 1 — Define the Activity and Decision Needed

Do not vaguely assess “CRM system risk”. Specify:

- Feature or change: e.g., adding a leaderboard or analytics SDK.
- Purpose and legal basis already assessed or awaiting verification.
- Data categories: collected, generated, inferred, stored, and shared.
- Data subjects: learners, customers, non-service users.
- Temporal scope, geography, scale, historical data.
- Decision point: **enable / pause / redesign / limit pilot**.

### Step 2 — Map Data Flows and Inventory Copies

Include:

- Direct collection points and data received from third parties.
- Frontend SDKs, backend APIs, databases, object storage, and search.
- Logs/APM, caches, message queues, analytics, exports, archives, and backups.
- Employees, partners, subcontractors, and remote access paths.
- Onward reuse for new purposes, automation, and inference.
- Pathways for exercising access, rectification, deletion, objection/consent withdrawal where applicable.

**If you do not know where data is going, you cannot fully assess privacy risk.** That is a finding to record in the risk register, not a reason to guess “only in the main DB”.

### Step 3 — Identify Problematic Situations

Brainstorm using questions:

- Does collection exceed functional need?
- Do users know and have real choice in optional activities?
- Who can view or infer information that subjects do not expect?
- Can it be linked with other sources to identify or profile?
- Can inaccurate, biased, or uncorrectable data lead to adverse decisions?
- Can data persist longer and be reused beyond the purpose?
- How might recipients retain or onward-share it?
- If a subject withdraws consent, requests deletion, or closes an account, which systems still process data?

### Step 4 — Analyze Consequences for Specific Groups

For each event, determine:

- Who is affected?
- What data or capabilities are needed for harm to occur?
- Realistic/plausible consequences, persistence, and difficulty to remediate?
- Do vulnerable groups suffer greater impact?
- Is there cumulative risk when data from multiple places is linked?
- Are there independent exceptions or legal conditions to verify?

Avoid “impact = company loses reputation” if the goal is assessing data subject privacy. Organizational impact can be recorded **in a separate section** to support governance decisions.

### Step 5 — Estimate and Prioritize Risks

Select the qualitative method or scoring scale defined by the project, recording:

- Likelihood, severity, and assessment rationale.
- Data limitations/uncertainties.
- Inherent risk per internal definition.
- Existing controls and testing evidence.
- Residual risk after implemented measures.
- Risk level requiring decision and approval scope.

Do not infer that a low score means processing is lawful or exempt from mandatory obligations.

### Step 6 — Treat Risks Through Design Changes

Prioritize in this direction:

1. **Avoid:** drop unnecessary purposes, fields, or features.
2. **Minimize at source:** reduce fields, precision, frequency, and collection duration.
3. **Limit use/sharing:** DTOs, data contracts, purpose gates, recipient allowlists.
4. **Protect access:** authorization, appropriate encryption, monitoring, and log minimization.
5. **Ensure rights and transparency:** notice, preferences, consent if applicable, DSAR.
6. **Manage lifecycle:** retention, deletion, archive, backup, and vendors.
7. **Verify effectiveness:** integration tests, network tests, authz tests, user behavior tests, restore tests.

**“Transferring risk” to a vendor does not erase data subject rights and impacts.** Contracts can allocate responsibilities, but processing activities and practical safeguards must still be ensured.

### Step 7 — Approve and Monitor Residual Risk

Residual risk may require:

- Narrowing pilot scope.
- Restricting user types or disabling for vulnerable groups.
- Pausing release for additional assessment.
- Mitigation actions with completion dates and owners.
- Risk acceptance per authorization hierarchy, **but never accepting non-compliance with law**.
- Re-review after changes to purpose, data flow, vendor, retention, or technology.

**Risk acceptance is not a “legal liability waiver”.** If processing fails mandatory conditions, it must be remediated or stopped within the corresponding scope rather than signing off on a score.

## 15. Risk Register: Turning Assessment into Trackable Work

A risk register should show **what can cause harm, to whom, why, which controls exist, who is accountable, and current status**.

| Field | Meaning |
| --- | --- |
| `risk_id` | Stable identifier to track across reviews |
| `processing_activity_id` | Processing activity associated with the risk |
| `data_subject_groups` | Subject groups that could be affected |
| `data_categories` | Data categories, including inferred/linked data where relevant |
| `risk_scenario` | Statement of condition → event → consequence |
| `risk_source` | Design, vendor, technology, data, people, operational conditions |
| `likelihood`/`severity` | Rating and rationale, not just numbers |
| `inherent_risk` | Level per published definition |
| `existing_controls` | Existing measures and evidence of operation |
| `treatment_plan` | Risk reduction actions, assignee, target milestone |
| `residual_risk` | Remaining level after verifying controls |
| `risk_owner` | Person accountable for decisions and monitoring |
| `legal_privacy_review` | Legal conclusions/conditions and required references |
| `review_trigger` | When reassessment is required |
| `decision_status` | DRAFT / IN_REVIEW / MITIGATING / VERIFIED / SUSPENDED… |
| `evidence_refs` | Links to verified tests, data flows, and policies |

### 15.1. Illustrative YAML of an Unapproved Risk

```yaml
risk_id: PR-LEARN-001
processing_activity_id: public-learning-leaderboard
data_subject_groups:
  - learners
  - potentially-minor-learners
data_categories:
  - learning_progress
  - leaderboard_display_name
risk_scenario: >-
  If the leaderboard displays results publicly by default,
  unauthorized people can compare or link learners,
  leading to stigma, pressure, or loss of data control.
risk_source: default-public-visibility
assessment_scope: initial-feature-design
likelihood:
  value: 4
  rationale: public endpoint planned for all new accounts
severity:
  value: 3
  rationale: significant potential social impact in example scenario
inherent_score_example: 12
existing_controls: []
treatment:
  - private-by-default
  - role-and-object-authorization
  - limit-displayed-fields
  - review-choice-and-notice
control_evidence: pending-integration-tests
residual_risk: NOT_YET_VALIDATED
risk_owner: learning-product-owner
legal_privacy_review: required
approval_status: DRAFT
review_triggers:
  - public-profile-feature-change
  - new-recipient
  - handling-minors
```

This is **instructional data**, not an actual PIA/DPIA outcome or a claim that an activity universally carries a risk score of 12. `approval_status: DRAFT` and `residual_risk: NOT_YET_VALIDATED` deliberately prevent misinterpreting controls as already deployed.

### 15.2. A Complete Risk Register Row Needs “Risk to Whom?”

If the same risk is written as “company may be fined,” add another risk statement describing **consequences to individuals**. A privacy risk register can reference compliance/legal registers, but should not turn into a mere fine-management table.

## 16. Choose Controls by Root Cause, Not Score-Chasing

### 16.1. Control → Risk Type Matrix

| Dominant risk | Directly effective controls | Insufficient if used alone |
| --- | --- | --- |
| Overcollection | Drop fields, progressive collection, reduce precision | Encrypt all fields while still collecting everything |
| Use beyond purpose | Purpose catalog, purpose review, pipeline separation | Merely stating “lawful purpose” in policy |
| Overly broad public exposure | Privacy by Default, authorization, search/export limits | Hiding frontend button while endpoint remains public |
| Unauthorized access | IAM, object-level authz, audit, appropriate encryption | Privacy notice only |
| Tracking and re-identification | De-identification, limit linkage, aggregation, retention limit, SDK controls | Replacing email with UUID and calling it anonymous |
| Out-of-scope sharing | Recipient contract, field allowlist, policy gate, vendor review | Signing an NDA or sending over HTTPS only |
| Inaccurate data affecting decisions | Data quality, correction, human oversight, and explainability | Only improving overall model accuracy |
| Inability to exercise rights | Data inventory, DSAR workflow, metadata, propagation, and testing | Only creating a request intake email |
| Excessive retention | Retention/disposition job, archive policy, backup lifecycle | Only writing retention period in docs |
| Lack of transparency | Layered notice, just-in-time notice, updated recipients, contact channel | “I have read” checkbox with unclear info |

**A measure can reduce likelihood without reducing severity.** For example, encryption reduces the chance outsiders read stolen data; however, if the intrusive event is the organization itself using GPS to build tracking profiles, encryption does not solve the root cause.

### 16.2. Testing Control Effectiveness

For `private-by-default`, you must actually create a new account and verify:

- Can outsiders see the profile in search or via direct URL?
- Does the API or GraphQL return sensitive fields through another query?
- Does mobile cache retain previously public data?
- Do partners or SDKs receive out-of-scope data?
- During migration to a new version, is the private default preserved?

Having `privacy.visibility=private` in config alone does not prove the control works.

## 17. Java/Spring Boot: Data Structures for Risk Assessment

The goal of the code here is **managing human-reviewed assessments**, not writing an algorithm that automatically determines individual rights or legal conclusions.

The snippets illustrate Java 17 and Spring Boot; registry/repository/authorization components are described as **hypothetical application interfaces**, not pre-built libraries.

### 17.1. Data Types with Rationale and Review Status

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public enum RiskDecisionStatus {
    DRAFT, UNDER_REVIEW, MITIGATION_REQUIRED,
    VERIFIED, SUSPENDED
}

public record RiskDimension(
    int value,
    String rationale
) {}

public record PrivacyRiskRecord(
    UUID riskId,
    String processingActivityId,
    String affectedSubjectGroup,
    String adverseConsequence,
    RiskDimension likelihood,
    RiskDimension severity,
    List<String> plannedControls,
    String controlEvidenceReference,
    String accountableOwner,
    RiskDecisionStatus status,
    Instant reviewedAt
) {}
```

Do not store `score=HIGH` without a scenario and rationale. `reviewedAt` only reflects review timestamp; governance policy must verify **authorized approver and approval content** during state transitions.

### 17.2. Illustrative Scoring Function and Range Validation

```java
public final class RiskScore {

    public static int illustrativeScore(
            RiskDimension likelihood,
            RiskDimension severity) {
        validate(likelihood, "likelihood");
        validate(severity, "severity");
        return likelihood.value() * severity.value();
    }

    private static void validate(
            RiskDimension dimension, String name) {
        if (dimension == null
                || dimension.value() < 1
                || dimension.value() > 5
                || dimension.rationale() == null
                || dimension.rationale().isBlank()) {
            throw new IllegalArgumentException(
                "Missing or invalid " + name + " assessment");
        }
    }

    private RiskScore() {}
}
```

**Design limitation:** Multiplication is only useful if internal methodology chooses it to **prioritize discussion**. The function cannot determine true severity, statutory high risk, whether DPIA is required, or whether risk acceptance is permitted.

### 17.3. Gate: Do Not Mark Residual Risk Verified Without Evidence

```java
public final class RiskReviewGuard {

    public void requireEvidenceBeforeVerified(
            PrivacyRiskRecord record) {

        if (record.status() == RiskDecisionStatus.VERIFIED) {
            if (record.controlEvidenceReference() == null
                    || record.controlEvidenceReference().isBlank()
                    || record.accountableOwner() == null
                    || record.accountableOwner().isBlank()
                    || record.reviewedAt() == null) {
                throw new IllegalStateException(
                    "Verified risk requires owner and control evidence");
            }
        }
    }
}
```

This is only a **minimum metadata check**. A string `"test-done"` does not prove tests ran or passed; it must link to controlled evidence, verified approval authority, and validity conditions. Do not let code automatically transition to `VERIFIED` because a build job succeeded.

### 17.4. Do Not Expose Risk Records Containing Broad PII via API

A risk register may contain incident descriptions, affected groups, and data references. It **can also be sensitive data** if specific learner or patient names are written in it.

A DTO for an internal dashboard:

```java
import java.util.UUID;

public record PrivacyRiskSummaryResponse(
    UUID riskId,
    String processingActivityId,
    String status,
    String accountableTeam
) {}
```

Do not expose APIs to all employees by default. Risks involving children or medical data may require separate permissions for detailed records; dashboards should display only the fields needed for tracking.

### 17.5. Do Not Automatically Infer “consent=true” Means Zero Risk

If a processing flow is assessed based on consent, recording `GRANTED` status is only **one potentially necessary condition**. Risk can still arise from excessive data volume, new recipients, default sharing, missing withdrawal mechanisms, or disproportionate profiling.

Similarly, `HTTPS_ENABLED` or `DATA_ENCRYPTED` is not a `privacyRiskZero` flag. Risk review must evaluate **data flows and human impact**.

## 18. SQL for Risk Register and Control Schedule

This PostgreSQL example allows tracking risks, controls, and verification actions. This is an **illustrative schema**, not yet including full role, tenant, policy, version history, and retention constraints.

```sql
CREATE TABLE privacy_risk (
    risk_id UUID PRIMARY KEY,
    processing_activity_id TEXT NOT NULL,
    scenario TEXT NOT NULL,
    affected_subject_group TEXT NOT NULL,
    likelihood SMALLINT CHECK (likelihood BETWEEN 1 AND 5),
    severity SMALLINT CHECK (severity BETWEEN 1 AND 5),
    likelihood_rationale TEXT,
    severity_rationale TEXT,
    accountable_owner TEXT NOT NULL,
    assessment_status TEXT NOT NULL,
    last_reviewed_at TIMESTAMPTZ,
    next_review_at TIMESTAMPTZ
);

CREATE TABLE privacy_risk_control (
    control_id UUID PRIMARY KEY,
    risk_id UUID NOT NULL REFERENCES privacy_risk(risk_id),
    control_name TEXT NOT NULL,
    implementation_status TEXT NOT NULL,
    evidence_reference TEXT,
    control_owner TEXT NOT NULL,
    verified_at TIMESTAMPTZ
);

CREATE TABLE privacy_risk_review (
    review_id UUID PRIMARY KEY,
    risk_id UUID NOT NULL REFERENCES privacy_risk(risk_id),
    assessed_at TIMESTAMPTZ NOT NULL,
    reviewer_reference TEXT NOT NULL,
    notes TEXT NOT NULL,
    decision_status TEXT NOT NULL
);
```

### 18.1. Query to Find Controls Missing Evidence

```sql
SELECT r.risk_id, r.processing_activity_id,
       c.control_name, c.implementation_status
FROM privacy_risk AS r
JOIN privacy_risk_control AS c
  ON c.risk_id = r.risk_id
WHERE c.implementation_status = 'IMPLEMENTED'
  AND (c.evidence_reference IS NULL OR c.verified_at IS NULL);
```

This query reminds us that a control **declared as implemented** still lacks verification traces. Having `verified_at` does not automatically guarantee the control is sound; reviewers must check test results, scope, and validity period.

### 18.2. Query for Overdue Risk Reviews

```sql
SELECT risk_id, processing_activity_id,
       accountable_owner, next_review_at
FROM privacy_risk
WHERE next_review_at IS NOT NULL
  AND next_review_at < CURRENT_TIMESTAMP
  AND assessment_status NOT IN ('RETIRED', 'CLOSED');
```

There must be rules to update when data flows or purposes change, **not only on a fixed schedule**. Do not retain names or personal information indefinitely in the risk register; instructional details and evidence must follow access, retention, and deletion policies.

## 19. Java/JUnit Tests for Technical Rules

Unit tests can ensure rules **do not silently accept missing data or mark completion without evidence**.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PrivacyRiskAssessmentTest {

    @Test
    void illustrativeScoreIsDeterministic() {
        var likelihood = new RiskDimension(
            4, "Public by default in proposed design");
        var severity = new RiskDimension(
            3, "Significant adverse impact in example");

        assertEquals(12,
            RiskScore.illustrativeScore(likelihood, severity));
    }

    @Test
    void missingRationaleIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> RiskScore.illustrativeScore(
                new RiskDimension(4, ""),
                new RiskDimension(3, "Impact described")));
    }

    @Test
    void cannotClaimVerifiedWithoutEvidence() {
        var risk = new PrivacyRiskRecord(
            UUID.randomUUID(),
            "learning-leaderboard",
            "learners",
            "Progress could be disclosed publicly",
            new RiskDimension(4, "Public endpoint"),
            new RiskDimension(3, "Social pressure"),
            List.of("private-by-default"),
            null,
            "learning-team",
            RiskDecisionStatus.VERIFIED,
            Instant.parse("2026-11-30T00:00:00Z")
        );

        assertThrows(IllegalStateException.class,
            () -> new RiskReviewGuard()
                .requireEvidenceBeforeVerified(risk));
    }
}
```

Unit tests only check a **slice of code**. They do not prove the scoring method is scientifically sound, that legal obligations are met, or that the real system does not leak data. API, IAM, network, retention, recipient, data subject rights, and misuse tests are still required.

## 20. When Must a Risk Be Reassessed?

A risk register should not be a document signed once and filed away.

Useful triggers:

- Change in **purpose** or legal basis for processing.
- Adding new data fields, inferred data, or tracking features.
- Changing partners, subcontractors, processing regions, or SDK technology.
- Increasing user count, data categories, or automation scope.
- Allowing public exposure, export, or lookup with broader permissions.
- Changing retention periods or backup/restore practices.
- Adding child users or a group with special risks.
- Incidents, complaints, improper access findings, or DSAR errors.
- Controls removed, tests failing, or evidence becoming stale.
- Relevant laws/policies changing and verified.

**Risk can increase without adding a single new field.** For example, the same dataset previously used internally is now shared with a partner capable of linking millions of profiles.

### 20.1. Risk Owner, Control Owner, and Approver

- **Risk owner:** accountable for business risk outcomes, choices, and monitoring.
- **Control owner:** operates a specific control, such as authorization tests or retention jobs.
- **Privacy/Legal:** assesses legal obligations and conditions, quality of individual rights impact analysis.
- **Security:** reviews threats/vulnerabilities and necessary security controls.
- **Data Steward/Architecture:** data flows, copies, sources, recipients, and lifecycle.
- **QA/SRE:** test evidence, real-world results, and operational risks.
- **Authorized Approver:** decides on release, delay, or processing scope per policy and obligations.

Do not hand all privacy risks to Security just because “there is data”. Risks stemming from **purpose, user experience, sharing policies, and algorithmic decisions** require Product, Legal, Privacy, Data, and relevant owners to participate.

## 21. Assessing Risk for Data Obtained from Third Parties

Privacy risk can arise when an organization **does not collect data directly from the subject**, e.g., buying/receiving lists, combining public sources, or using vendor-generated data.

Check:

1. Are the source and sharing conditions verified?
2. Could the person whose data it is expect this processing?
3. Is there sufficient information to explain purpose and source under applicable obligations?
4. Does the recipient truly need identifiable data, or only aggregate statistics?
5. Is the data inaccurate, stale, or lacking correction mechanisms?
6. Is there potential to infer sensitive attributes beyond declared fields?
7. Do subjects have a channel to exercise rights when they have no account on this system?
8. Are onward recipients and retention periods restricted?

**Public data does not mean zero privacy risk.** Large-scale aggregation and reuse of public data can lead to unforeseen impacts, especially when identification or profiling is possible.

## 22. Analyzing Three Scenarios to Practice Reasoning

### Scenario A — Strong Encryption, Excessive Collection

An app only needs a district code to suggest locations, yet collects GPS every minute. Data is strongly encrypted and has never leaked.

**Risk statement:** overly detailed and prolonged location collection increases the ability to reconstruct travel routes and track habits if data is exploited internally or shared for other purposes.

**Treatment:** reduce precision, query location only when the user opens the feature, avoid keeping history, restrict SDKs, and review legal basis/purpose.

**Lesson:** good technical security **does not eliminate the risk of an overly intrusive design**.

### Scenario B — Pseudonymized Data That Remains Linkable

An organization replaces email with a fixed UUID but shares search history with timestamps to a partner. The partner holds many other datasets for matching.

**Risk statement:** pseudonymized identifiers combined with behavioral sequences and external sources can lead to re-identification or profile linkage, causing individuals to be tracked beyond expectations.

**Treatment:** limit data, duration, persistent IDs, and recipients; consider proper aggregation/anonymization or on-source computation; test re-identification potential in context.

**Lesson:** `UUID` or `hash(email)` does not by default render data anonymous.

### Scenario C — Consent Recorded, Withdrawal Ineffective

A user opts into a newsletter, then withdraws in the app. The DB updates to `WITHDRAWN`, but the email worker reads an old list and keeps sending.

**Risk statement:** slow state synchronization and lack of send-time checks can cause continued data processing outside valid choices, depriving individuals of control over their information.

**Treatment:** transactional outbox, event versioning, idempotent consumers, sender checking fresh consent, alerts, and recipient reconciliation.

**Lesson:** privacy risk is not just missing notice UI, but the **actual behavior of the entire distributed system**.

## 23. Common Mistakes in Privacy Risk Assessment

| Mistake | Why it is wrong | Remediation |
| --- | --- | --- |
| Listing only hackers and database breaches | Misses processing harms occurring by design | Examine normal use, data linkage, and automation |
| Counting only fines or company losses | Does not reflect individual rights and harms | Write risk statements and impacts per data subject |
| One score for the entire product | Masks specific risks per feature | Assess by activity, field, and flow |
| “Has consent so risk = 0” | Consent does not replace data minimization/other conditions | Check purpose, data, withdrawal, recipients |
| “Encrypted so privacy risk is gone” | Encryption does not fix excessive use | Remove/reduce collection, limit purpose and retention |
| Likelihood and severity scores without rationale | Cannot be compared or verified | Record assumptions, sources, and uncertainties |
| Treating multiplied scores as real probability | Creates false precision | State it is only an illustrative prioritization method |
| Setting DPIA threshold at score 15 | Does not reflect applicable statutory criteria | Check regulations and actual processing characteristics |
| Listing planned controls and reducing residual risk | Controls not yet proven to work | Test and store evidence before reassessing |
| Ignoring data in SDKs and vendors | Data flow misses recipients | Inventory actual traffic, logs/network/contracts |
| Treating hashes as anonymous data | Can still be re-linked | Assess re-identification capability |
| Ignoring vulnerable groups | Can underestimate consequences | Analyze subject groups and choice |
| Calling every purpose “service improvement” | Cannot determine necessity | Separate purposes and map fields |
| Risks logged without owners | No one implements/reassesses | Risk owner, control owner, due date, status |
| Signing risk acceptance to bypass law | Risk acceptance does not override legal conditions | Remediate or stop processing if invalid |
| Not reassessing when changing vendors or SDKs | Risk can grow even if schema stays the same | Review triggers tied to releases and data flows |
| Asking only Product, not affected users | Easy to miss expectations and real harm | Consultations, usability, and impact checks where appropriate |
| Marking “deleted” when only dispatching a job | Recipients/backups may still process | Track confirmations and test post-restore |

## 24. Practice Exercises

### Exercise 1 — Distinguishing Risks

**Context:** A mobile app collects GPS every minute, encrypts data, and has no attack history. The app only needs location to find the nearest transaction point.

**Task:** State the privacy risk, security risk, and compliance risk **separately**, and write a four-part risk statement.

**Hint:** Privacy risk can arise from continuous collection itself and behavioral inference; security is only one dimension. Evaluate purpose, precision, duration, recipients, and choice.

### Exercise 2 — Learning Leaderboard

**Context:** New learners are placed on a public leaderboard by default. Some learners are underage, and some groups cannot easily opt out.

**Task:** Identify the subject groups, causes, problematic event, adverse consequence, three mitigation measures, and how to confirm residual risk.

**Hint:** Do not just test the “Hide profile” button; test API/search, cache, nicknames, and public events before the user changes settings.

### Exercise 3 — Scoring and Explaining

**Context:** A team assigns likelihood=4, severity=3 to a hypothetical scenario, then proposes controls to reduce likelihood to 1.

**Task:** Calculate the illustrative multiplied score, explain why it is not a probability, and list evidence needed before recognizing the new level.

**Hint:** 12 and 3 are internal priority indices, not 12% or 3%. Check actual controls, context, remaining consequences, and independent obligations.

### Exercise 4 — Pseudonymized Database

**Context:** A dataset `user_uuid, timestamp, route, purchase_category` is shared with an advertising partner. No direct names or emails are included.

**Task:** Analyze linkage/re-identification risks, risk-increasing factors, and less intrusive alternatives.

**Hint:** Persistent IDs, time series, and external sources can link back to individuals; reduce IDs, duration, granularity, or use aggregate/on-source computation.

### Exercise 5 — Risk Register and Control Evidence

**Context:** A team records the risk “data leak”, low likelihood, high severity; control “encryption in place”, with no data flow or test evidence.

**Task:** Rewrite the scenario, add register fields, and distinguish inherent/residual risk.

**Hint:** Must specify data, affected people, event, consequence, and real controls; encryption does not address all purpose/permission risks.

### Exercise 6 — Unpropagated Consent Withdrawal

**Context:** A user unsubscribes from a newsletter; app status updates properly, but SMS and email vendors still hold old lists.

**Task:** State the privacy harm, data flows to check, blocking measures, and integration tests.

**Hint:** Event/outbox/consumer, purpose-based permissions, pre-send checks, idempotency, reconciliation, and honest status feedback.

### Exercise 7 — Retention and Restore

**Context:** User data was deleted from the DB upon a valid request. An old backup was restored to fix a bug and brought the data back into analytics.

**Task:** Identify the risk, consequences, controls in backup/restore design, and verification methods.

**Hint:** Retention schedules, copy governance, re-applying deletion decisions before use, restore testing, and data lineage.

### Exercise 8 — Automated Decisions

**Context:** A platform uses interaction data and usage history to predict “ineligible candidates” for a support program; results automatically reject applications without explanation.

**Task:** State at least three privacy impacts beyond data leaks, assessment conditions to check, and risk reduction measures.

**Hint:** Accuracy, bias, out-of-purpose inference, correction mechanisms, and human review; impact assessment and related rights under applicable law.

## 25. Pre-Release Privacy Risk Assessment Checklist

- [ ] Correctly identified **processing activity, purpose, and applicable legal basis/conditions**.
- [ ] Identified affected groups, including non-account holders and vulnerable groups where applicable.
- [ ] Inventoried sources, data types, inferred data, copies, recipients, and processing jurisdictions.
- [ ] Data flow covers web/mobile SDKs, APIs, DBs, caches, queues, logs/APM, analytics, vendors, archives, and backups.
- [ ] Each risk statement clearly states **activity → cause → event → consequence to individuals**.
- [ ] Privacy risk is not conflated with cybersecurity or organizational fines.
- [ ] Assessed risks from processing **as designed** as well as incidents/purpose drift.
- [ ] Distinguished likelihood, severity, scope, duration, sensitivity, and linkability.
- [ ] Likelihood/severity include methodology, assumptions, evidence sources, and confidence levels.
- [ ] Illustrative scores are not treated as probabilities, legal thresholds, or DPIA exemptions.
- [ ] Evaluated **non-collection/non-sharing options**, not just adding encryption.
- [ ] Controls cover purpose, fields, recipients, access, retention, transparency, and rights.
- [ ] Distinguished `PLANNED` controls from `VERIFIED` controls with evidence.
- [ ] Residual risk reassessed after real controls, noting remaining uncertainties.
- [ ] Risk owner, control owner, status, due date, approver, and review triggers assigned.
- [ ] PIA/DPIA screening performed per regulations and risk level, without inventing statutory score thresholds.
- [ ] Changes to vendors, SDKs, data scope, technology, permissions, or retention have review triggers.
- [ ] Data subject rights channels and recipients are included in the mitigation plan.
- [ ] If processing fails mandatory conditions, risk acceptance is not used instead of remediation.
- [ ] Practical tests exist: network, exact-field DTO, object authorization, consent/choice, deletion/restore, and vendor checks.
- [ ] Risk register and assessment docs are also permission-restricted, minimized, and subject to appropriate retention.

## 26. Summary

1. **Privacy risk is the risk of adverse consequences to individuals from data processing activities**, not merely the risk of hackers breaking in or the company being fined.
2. **Risks can emerge when systems operate exactly as designed**—such as excessive collection, public-by-default settings, continuous tracking, inaccurate data affecting decisions, or missing rights pathways.
3. **Good assessment starts with people and data flows**: who is affected, where data travels, what events can cause harm, and what the consequences are.
4. **Likelihood and severity require explanation, not just scoring**. Inherent and residual risks must be separated; planned controls cannot automatically reduce risk.
5. **The strongest controls are often design changes**: dropping unnecessary data, separating purposes, reducing fields, restricting recipients/access, shortening retention, and enforcing rights.
6. **PIA/DPIA ties to risks and legal conditions**, not a scoring exercise to rubber-stamp a product.
7. **Risk assessment is a living process**: update it whenever purposes, technology, recipients, user groups, data, or systems change.

> **Self-check question:** “If this feature runs from day one for users who do not know any configuration settings, *what data is processed, who can use it, what reasonably plausible adverse consequences could happen to individuals, which controls have truly been tested, and what risks still remain?*”
