# Harm to Individuals

**Chapter:** Privacy Risk Assessment  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose definition and collection minimization to transparent notice, data subject rights, Privacy by Design, sharing management, retention, deletion, and privacy impact assessments.

An online learning platform develops a feature to predict learners at risk of dropping out. Data includes progress, login timestamps, and certain support activities. The business team sees a benefit: early study reminders and higher completion rates. The security team sees a danger: prediction data accessed without authorization. But **what harms could learners suffer even if nobody attacks the system?**

If the predicted score is interpreted as “lack of discipline” and sent to an enterprise manager, learners may face adverse evaluations, lose training opportunities, or hesitate to ask for support. If the predicted score is wrong, harm can arise from **data processing executed accurately by technical procedures yet misaligned in purpose, context, or control**. This is why privacy risk assessment must be **human-centered**.

**Harm to individuals** is an actual or potential adverse consequence for a person resulting from data processing activities related to them, including consequences to **safety, finances, reputation, social relationships, emotions, opportunities, fairness, autonomy, and informational control**. Privacy risk assessment investigates **what could happen, by what pathway, to whom, how severely, and which measures can reduce the risk**.

> **Legal and academic boundary:** There is no single harm scoring table suitable for every law, industry, and group of people. Types of rights, PIA/DPIA requirements, risk-level criteria, and incident notification duties must be determined under the actually applicable legal regime. This lesson presents analytical frameworks and hypothetical scenarios; scoring scales are **internal discussion tools**, not legal thresholds or scientific formulas that precisely measure human harm.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why **privacy risk to individuals** differs from an organization's legal, financial, or reputational risk.
2. Distinguish **processing activity**, **risk event**, **harm pathway**, **harm**, and **residual risk**.
3. Identify **tangible and intangible**, direct and indirect, short-term or cumulative harms.
4. Examine the role of **context, power relationships, data recipients, redressability**, and vulnerable groups.
5. Assess severity, likelihood, and uncertainty by **stating rationale and evidence**, avoiding false precision.
6. Translate assessment findings into **Privacy by Design** controls, PIA/DPIA, data subject rights, and post-deployment impact monitoring.

## 2. Risk Assessment Starts with the Affected Person

Organizations often ask: “If data leaks, how much will the company be fined?”, “Will the service go down?”, “How many customers will complain?”. These can be important governance questions, but they are **not enough to assess risk to individuals**.

| Perspective | Typical question | Example |
|---|---|---|
| **Organizational risk** | What does the organization lose or what liabilities does it face? | Incident response costs, service disruption, contract loss, reputation, legal liabilities. |
| **Risk to individuals** | What consequences might the person whose data it is suffer? | Identity impersonation, harassment, excessive surveillance, denied opportunities, exposure of private info, or inability to correct false conclusions. |
| **Group/societal risk** | How might an activity affect a group or public trust? | A class or employee group avoids seeking help out of fear their behavior is being ranked. |

The two perspectives may relate, yet they are **not proportional**. Exposure of data involving just one learner may cause little financial loss to the company, yet inflict severe consequences on that learner. Conversely, a costly operational incident may cause no significant privacy impact if no personal data is involved.

### A Question to Shift Perspective

Instead of only asking:

> “Can the system lose data?”

Ask as well:

> “If someone without permission sees this information, or someone with permission uses it outside the expected context, **who could suffer harm, what is that harm, and can they protect themselves or correct errors?**”

Assessment must examine **both attacks and technically valid uses of data that create adverse impacts**.

## 3. Distinguishing Event, Vulnerability, Harm, and Risk

Related terms are often lumped together, leading project teams to produce a list of vulnerabilities without understanding human consequences.

| Concept | Meaning in analysis | LearnHub example |
|---|---|---|
| **Processing activity** | Action of collecting, recording, using, inferring, sharing, or deleting data. | Generating a dropout-risk prediction score from learning progress. |
| **Risk source / risk factor** | Actor, condition, or characteristic that increases danger. | Overly broad enterprise manager permissions; biased model; no data correction channel. |
| **Concerning event** | What could happen in the processing flow. | An inaccurate prediction score is displayed as a definitive conclusion. |
| **Harm pathway** | Steps connecting the event to the impact. | Wrong score → manager believes it as fact → included in employee performance review. |
| **Harm** | Adverse consequence to an individual or group. | Reduced training opportunities, pressure, or unfair evaluation. |
| **Risk** | Likelihood and severity of consequences of an uncertain scenario. | Risk that learners face adverse evaluation due to false inference and out-of-context sharing. |
| **Control measure** | Way to prevent the event, reduce likelihood, or limit consequences. | Exclude prediction scores from HR reports; validate data; allow correction requests. |
| **Residual risk** | Risk remaining after accounting for actually operating controls. | Study reminder errors may still occur, but scores cannot be used for disciplinary decisions. |

**An event is not necessarily harm.** For instance, “there is an export containing emails” describes an activity/event; one must inspect **whose hands the export reaches**, what they can do with it, degree of identity linkage, and consequences to individuals. However, one should not wait until victims prove actual damage before examining risk: **potential** harm still requires prevention.

## 4. Categories of Harm to Identify

Privacy harm should not be limited to “losing money” or “sensitive data exposed”. Harm can involve **autonomy, informational self-determination, and life opportunities**.

| Harm category | Examples of consequences | Data situations that can lead to it |
|---|---|---|
| **Financial and property harm** | Financial loss from fraud, identity recovery costs, transaction damage. | Payment or identity details exploited for impersonation. |
| **Physical or personal safety** | Threats, stalking, harassment, or real-world danger. | Location, schedule, or contact info of someone needing protection is exposed. |
| **Psychological and emotional** | Prolonged anxiety, fear of surveillance, embarrassment, loss of safety. | Sensitive info publicized; overly granular monitoring mechanisms. |
| **Reputation and standing** | Mislabeling or negative misunderstanding. | “Dropout risk” score treated as proof of incompetence. |
| **Social relationships and private life** | Family conflict, harassment, exposure of relationships or personal circumstances. | Private support ticket contents sent to unauthorized persons. |
| **Economic, educational, and career opportunities** | Loss of hiring/training opportunities or adverse evaluation. | Inferred profiles and learning results used for decisions beyond original purpose. |
| **Fairness and non-discrimination** | A group suffers disproportionate adverse outcomes. | Model misjudges groups with irregular study schedules or weak devices. |
| **Autonomy, choice, and control** | Unable to refuse tracking, unaware of data use, hard to withdraw consent. | Dark patterns or reusing data without proper conditions. |
| **Loss of ability to rectify or exercise rights** | Wrong profile keeps spreading; correction/deletion requests missed. | Data fixed in primary system yet persists in BI and vendors. |
| **Exploitation through targeting** | Behavioral manipulation or privacy-intrusive marketing. | Detailed behavioral profiles used to target a vulnerable person. |
| **Chilling effect (self-censorship)** | Hesitating to seek help, study sensitive topics, or report misconduct. | Learners believe every question and action is reported to managers. |
| **Collective/cumulative impact** | Forming a surveillance environment or prejudice against a group. | Multiple systems share behavioral scores causing a group to be repeatedly classified negatively. |

Categories can **overlap**: exposing personal information can simultaneously cause harassment, anxiety, lost opportunities, and relationship strain. In an assessment, describe the primary pathways and avoid double-counting all categories into an unfounded single “damage” figure.

## 5. Both Tangible and Intangible Harms Matter

A biased assessment approach asks only “Is there a quantifiable monetary loss?”. Yet many privacy harms are not easily measured in money or have not yet produced an event sufficient for a formal claim.

**Tangible harms** can include identity restoration expenses, financial loss, job loss, denial of service, or having to change phone numbers due to harassment.

**Intangible harms** can include loss of control over information, fear of surveillance, feeling stigmatized, eroded trust, and self-restricting help-seeking or expression. These may not generate an expense receipt, yet still carry great weight for affected people.

### Do Not Speculate on Others' Suffering

Assessors should not write “users will definitely suffer depression” without evidence. Better phrasing:

> “Sharing tickets containing private health information with unauthorized persons may cause stress, embarrassment, harassment, or other impacts; severity depends on content and recipient context.”

Where actual feedback data exists, appropriately processed evidence may be used. Do not require individuals to recount sensitive experiences unnecessarily just to prove a risk is real.

## 6. Direct, Indirect, and Cascading Harms

A processing action can cause consequences immediately or through another person's decisions.

- **Direct:** a user's home address is disclosed to someone harassing them.
- **Indirect:** an AI dropout prediction report is used by a manager as a productivity signal.
- **Cascading:** wrong inferred score → placed in report → copied to HR system → learner loses opportunities → cannot fix because source of conclusion is unknown.
- **Cumulative:** each small data collection alone may show no clear consequence, yet linking multiple sources builds a detailed behavioral profile beyond an individual's expectations.

### Diagram of the Pathway from Data to Harm

~~~mermaid
flowchart LR
    A["Processing activity: dropout risk prediction"] --> B["Input data has errors or context bias"]
    B --> C["Unreliable inferred score"]
    C --> D["Shared with managers beyond support purpose"]
    D --> E["Output interpreted as work competence"]
    E --> F["Harm: adverse review, lost opportunity, anxiety"]
    C --> G["Control: quality testing and documenting limits"]
    D --> H["Control: restrict recipients and purpose"]
    E --> I["Control: prohibit use in HR decisions"]
    F --> J["Redress: correction channel and proper review"]
~~~

**Key point:** encrypting input data alone does not automatically block this pathway, because mis-sharing and misinterpretation can be performed by someone **holding valid technical permissions**. Thus, **purpose, recipients, result presentation, and feedback capability** must be controlled, not only transport security.

## 7. Harms Can Arise Without a Data Breach

Privacy risk assessment does not mean assessing only the risk of stolen data.

| Activity/event | Not necessarily unauthorized intrusion | Possible harm |
|---|---|---|
| **Overcollection** | Valid form requests unnecessary information. | Users pressured to disclose, losing autonomy or increasing long-term risk surface. |
| **Use beyond purpose** | Authorized staff view logs and use them to grade productivity. | Unexpected surveillance and adverse evaluation. |
| **Out-of-context reuse** | Support data used for sales recommendations. | Users lose trust, fear seeking support, and may face sensitive targeting. |
| **Decisions from flawed inference** | Model runs properly yet output is unreliable. | Lost opportunities or unfair treatment. |
| **Excessive retention** | Repository remains inside a secured system. | Harder to control the past; higher risk of future linkage or exploitation. |
| **Lack of transparency** | Long terms failing to state recipients or AI outputs. | Individuals cannot make meaningful choices or exercise rights. |
| **Unprocessed correction/deletion requests** | Broken workflow or no Owner. | Wrong/outdated info continues spreading, prolonging consequences. |
| **Contracted sharing that is overly broad** | Vendor receives full learner profile instead of target email. | Expands access holders, increases reuse capability and linkage risk. |

**Security and Privacy complement each other.** Security focuses on unauthorized access control, integrity, and system safety; Privacy assessment must also check **whether a system-permitted activity is purpose-fit, necessary, transparent, and respectful of individual rights**.

## 8. Same Data, Different Harms by Context

“Column name” alone cannot be the sole basis for scoring harm severity. Take the same email address:

- In a personal learning app, an email may be a login channel.
- In a list of learners enrolled in a program protecting sensitive information, the appearance of an email can reveal an individual's participation.
- Combined with login times, location, and study schedules, a party may infer habits or routines.
- For someone facing harassment, exposure of a work email or contact info can heighten risk of unwanted approach.

### Critical Contextual Variables

1. **Who is the data subject?** Roles, ability to self-protect, dependency relationships, and personal situations can vary.
2. **Who will see the data?** Account owner, Support, manager, vendor, public, or attacker?
3. **Who can the data be linked to?** Standalone info or combinable with multiple sources to identify?
4. **What is the information used for?** Learning support or disciplinary review, marketing, or hiring?
5. **How long does it persist?** A time-bounded record differs from a multi-year accumulated behavioral profile.
6. **Can it be corrected or retracted?** Can outputs be fixed before affecting the user, or have they spread to third parties?
7. **Does the affected person know?** Being unaware that processing occurs makes it harder for them to react and stay in control.

**Rule:** data sensitivity is a signal, not a sufficient measure of harm. **Usage, recipients, and consequences** must be described.

## 9. Harm to Vulnerable Groups and Imbalanced Relationships

Two individuals experiencing the same event do not necessarily suffer the same consequences. Assessment must consider access to resources, power within relationships, autonomy, and conditions making it hard for individuals to refuse, rectify, or complain.

| Context | Why closer review is needed | Illustrative scenario |
|---|---|---|
| **Children/minors when in scope** | Comprehension and decision-making capacity, long-term effects, representative conditions. | Learning profiles built in excessive detail and kept long-term, causing lasting evaluative labels. |
| **Employees** | Power relationship with employer, pressure when refusing. | Login logs used beyond security purposes to rank productivity. |
| **B2B learners** | Purchasing entity differs from the person affected by data. | Personal course results exported to managers outside program scope. |
| **People with limited tech access** | Difficulty finding notices, requesting rights, or self-correcting data. | Deletion request channel works only on an unusable app/device. |
| **People facing harassment or threats** | One contact/location detail can cause major safety consequences. | Study venue or online schedule exposed. |
| **People dependent on essential services** | Hard to decline unnecessary processing if service access is lost. | Requiring consent to extra tracking to use basic service features inappropriately. |
| **People with especially sensitive info** | Inference or disclosure can create major social and psychological consequences. | A ticket with private health info shared to a broad reporting system. |

Do not automatically label **all members of a group as equally vulnerable**. Examine the **connection between the processing activity and risk**, use appropriate data/evidence, and avoid forcing users to disclose sensitive traits just to participate in an assessment.

## 10. Collective Harm and the Chilling Effect

Risk does not reside only in one person whose record is accessed. A data processing environment can alter an entire group's behavior:

- Learners hesitate to ask “silly” questions thinking every support message goes to their manager.
- Employees avoid taking a course on a sensitive issue because participation data may appear in HR files.
- Users do not enroll in a needed support program for fear of being labeled.
- A group repeatedly receives “high risk” alerts from a model with biased inputs, leading to systematic unfair treatment.

This can be a **chilling effect**—users **self-restricting their behavior** due to feeling surveilled or fearing information will be used against them. This harm is hard to observe from logs, but can be explored via behavioral research, user feedback, and contextual assessment.

**Do not infer from a single metric.** If support tickets drop, one cannot claim that proves users fear being watched; the product might simply have fewer bugs. Evidence and competing hypotheses must be reviewed before concluding.

## 11. Harm from Inference and Inaccurate Information

Inaccurate data in a system can propagate across multiple processing steps:

1. A submission event is missing due to a sync bug.
2. Progress displays as “incomplete”.
3. The model assigns high dropout risk.
4. Results are sent to a manager as an evaluation of the learner.
5. The learner does not know the score's source and has no way to request correction.

The harm is not merely “the `completion_status` field is wrong”. Consequences may include **lost opportunities, reputational damage, excessive monitoring, or having to expend great effort proving data is right**. Controls must include **data quality, limiting the meaning of predicted scores, recipients, correction rights, and appropriate review mechanisms**, not merely raising average model accuracy.

### Difference Between Outcome, Prediction, and Cause

Do not write “AI knows the learner lacks motivation” if the system merely predicts from login counts. **Correlation** or feature importance in a model **does not prove causality**. Overly confident explanations can mislead recipients and create unintended harm.

## 12. Harm from Data Linkage, Re-identification, and New Purposes

A data table without names can still allow linkage to individuals when containing stable IDs, detailed timestamps, study schedules, or fields combinable with other sources.

| Activity | Risk to examine | Target measures |
|---|---|---|
| Merging B2C and B2B data by email. | Moving personal learning history into corporate reports. | Separate purposes, tenants, programs; check record-level permissions. |
| Publishing dashboards for overly small groups. | Viewers infer an individual's data from aggregates. | Group thresholds, proper aggregation, test combinable queries. |
| Using stable pseudonymous IDs across multiple systems. | Long-term behavioral linkage or re-identification via mapping tables. | Control mapping, limit purpose and linkability. |
| Using security logs for productivity analytics. | Workers face unexpected surveillance and lost opportunities. | Separate purposes, assess basis, reduce frequency/detail, restrict recipients. |
| Sharing data with a vendor having independent purposes. | Creating marketing or training profiles outside initial scope. | Verify roles, contracts, purpose, transmitted fields, and processing conditions. |

**Pseudonymization does not mean anonymization.** Reducing identifiers can lower risk, yet protection depends on design, linkability, auxiliary data, and actual recipients.

## 13. Writing a Sufficiently Specific Harm Scenario

A sentence like “Data leak risk: high” is usually **insufficient to decide on controls**. Describe scenarios using these components:

1. **Activity:** what is the organization doing with what data, for what purpose?
2. **Subjects and context:** whose data is it, in what relationship, is there a power asymmetry?
3. **Event:** what could happen?
4. **Pathway:** through which steps and decisions does the event cause harm?
5. **Consequence:** what kind of harm could individuals suffer?
6. **Conditions:** what circumstances increase/decrease likelihood or consequence?
7. **Existing measures:** which controls are actually running?
8. **Uncertainty:** what does the assessment team know, not know, and need to verify further?

### Short Description Formula

> If **[activity or event]** occurs for **[subjects/context]**, then via **[data use or disclosure pathway]** it may lead to **[specific harm]**; risk increases when **[condition]** and can be reduced by **[controls]**.

**Clear example:**

> If the dropout prediction score of a learner assigned by Enterprise A is shown to managers as a definitive conclusion about work competence, inaccurate results could affect training opportunities and personal reputation; risk increases when limitations and feedback mechanisms are absent. Controls include limiting purpose/recipients, prohibiting use in HR decisions, testing for bias, and providing a correction channel.

Do not write “will definitely be fired” without evidence of how managers make decisions.

## 14. From One Danger to Multiple Harms

One event can have multiple pathways. Example: **exposure of study schedules and login history**:

| Pathway | Possible harm | Condition altering risk |
|---|---|---|
| Outsider infers when individual is present or absent. | Risk of stalking, harassment, or personal safety. | Data has detailed time/location; recipient knows identity. |
| Manager infers out-of-hours routines. | Surveillance beyond expectations, labor-relation pressure. | Intended use, power level, and HR evaluation rules. |
| Data used for behavioral ad targeting. | Loss of autonomy, intrusive or manipulative marketing. | Profile detail level, vendor, targeting frequency. |
| Data kept for years and combined with other sources. | Heightened ability for deep profiling or re-identification. | Retention, persistent identifiers, access rights, and linkability. |

**Avoid multiplying four harms and adding them straight into one total score.** It is better to state **distinct scenarios**, severity levels, and tailored measures, then prioritize based on concern level and residual risk.

## 15. Assessing Likelihood: Based on Realistic Pathways

Likelihood is not necessarily an exact statistical probability. For privacy risk, observational data is often missing, especially for rare yet severe harms. Analyze the **conditions required for harm to occur**, not arbitrary guesses.

| Condition | Question |
|---|---|
| **Exposure** | How many systems/staff/partners can access the data? |
| **Linkability** | Can the data be tied to an individual or small group? |
| **Propagation** | Can the data or inferred score be copied/forwarded? |
| **Error or misuse** | Are there tests, permission limits, or approvals before new uses? |
| **Exploitability** | Do recipients have motive, capability, or practical conditions to misuse it? |
| **Current controls** | Are they operating, tested, monitored, and equipped with error handling? |
| **Frequency and scale** | Does the activity occur daily for everyone or only in a bounded case? |

### Illustrative Qualitative Estimation Scale

| Level | Operational meaning | Example conditions |
|---|---|---|
| **L1 — Unlikely** | Requires multiple rare conditions; independent controls proven effective. | Data accessible only by narrow role, no external export, reliable permission tests. |
| **L2 — Possible but constrained** | Plausible pathway exists; some barriers are operating. | Export permission exists but requires manual approval and reconciliation logging. |
| **L3 — Considerable likelihood** | Multiple favorable conditions; controls missing or unproven. | Reports shared broadly without scope tests or alerts. |
| **L4 — Frequent or already observed** | Repeated pathway or event is occurring within assessed scope. | API currently returns out-of-scope data in tests with no blocking control. |

Levels L1–L4 are **not percentage frequencies** and cannot serve directly as legal standards. If data is insufficient, record **“undetermined”** and a verification plan; do not lower the level to L1 merely because no complaints have been filed.

## 16. Assessing Harm Severity

Severity must examine **consequences to individuals**, not just record counts or product popularity.

### Attributes to Discuss

1. **Intensity of consequence:** minor inconvenience, significant loss, or major safety/career risk?
2. **Duration:** fixable in hours or creates long-term profiles/prejudice?
3. **Reversibility:** can data be retracted, errors fixed, or lost opportunities restored?
4. **Affected person's ability to self-control:** are they aware and given substantive feedback channels?
5. **Recipients and usage environment:** does data reach someone who decides educational, employment, or safety conditions?
6. **Scale and concentration:** does one person face very large consequences or a large group face cumulative harm?
7. **Data and context characteristics:** do sensitive data or unusual events produce special consequences?

### Illustrative Severity Scale

| Level | Description | Hypothetical example |
|---|---|---|
| **S1 — Limited** | Minor inconvenience or irritation, easily noticed and fixed, few lasting consequences. | Wrong study reminder corrected promptly before sharing or decisions. |
| **S2 — Significant** | Clear impact on privacy, emotions, time, or activities; requires effort to resolve. | Contact info used for unexpected marketing, hard to stop, requiring repeated support requests. |
| **S3 — Severe** | Major impact on opportunities, reputation, finances, psychology, or control; hard to recover. | Inferred false profile spreads to HR, affecting training opportunities and hard to correct. |
| **S4 — Very severe** | Can threaten safety, cause major or prolonged damage, hard/impossible to reverse. | Location of someone under threat is disclosed to the harming party. |

These are **reference examples**, not incident classification rules. The same data category can produce different severities; when information is insufficient, describe the range of scenarios and uncertainty.

## 17. Qualitative Matrix: Do Not Turn Numbers into Absolute Truth

A matrix helps **structure discussion**, not act as a machine computing a person's “level of privacy”. L1–L4 and S1–S4 can be used for reference, while keeping **evidence, conditions, and specific harms**.

| Likelihood / Consequence | **S1 — Limited** | **S2 — Significant** | **S3 — Severe** | **S4 — Very severe** |
|---|---|---|---|---|
| **L1 — Unlikely** | Monitor | Monitor | Review further | Prioritize reviewing consequence |
| **L2 — Constrained** | Monitor | Improve | Prioritize mitigation | High priority |
| **L3 — Considerable** | Improve | Prioritize mitigation | High priority | Very high priority |
| **L4 — Present/favorable** | Prioritize mitigation | High priority | Very high priority | Very high priority |

**Labels are internal examples**, not establishing legally acceptable levels. A situation with **low likelihood yet very severe consequences**, or threatening particularly vulnerable people, may demand higher priority measures than implied by a matrix cell.

### Example of Responsible Assessment Documentation

> Scenario: B2B report accidentally exposes personal course history outside the program. Preliminary likelihood: L3 because no record-level tests exist for the export flow. Consequence: S3 if data is used for employee evaluation, as it can affect opportunities and is hard to dispute. Evidence: export spec and test results missing. Required controls: backend filtering by program, API/export testing, recipient restrictions, access monitoring. Reassess once evidence is obtained.

Do not record “risk = 9.72 points” when inputs are merely qualitative estimates.

## 18. Uncertainty and Assumptions: Must Appear in the Report

Teams do not always know the full harm. They may not yet know how recipients will use data or whether a model is biased against a specific group.

| Uncertain issue | How to present and handle |
|---|---|
| Have not fully inventoried where data is copied. | Document missing scope; conduct data lineage and vendor review; do not claim all copies were deleted. |
| Unknown whether model is biased against a group. | Evaluate quality across legally testable groups, inspect representative data, avoid excessive collection of sensitive traits. |
| Unknown whether managers use predicted scores for HR reviews. | Verify result usage workflows, contracts, display policies, and usage controls. |
| Unknown psychological impact on affected people. | Describe as potential harm; conduct proper user research without forcing private stories. |
| Lack of past incident data. | Do not automatically infer zero risk; inspect technical/business pathways and likelihood. |

**Governance tip:** tag each assessment with a status such as `EVIDENCE_CONFIRMED`, `REASONED_ESTIMATE`, or `REVIEW_REQUIRED`. A release decision needs to know which parts remain uncertain and who is responsible for finding out.

## 19. Analyzing Privacy Harm via the “Condition → Consequence” Chain

For each scenario, find **intervention nodes** in the chain before harm occurs.

~~~mermaid
flowchart TD
    A["Processing activity with personal data"] --> B{"Collected and used strictly for necessary purpose?"}
    B -->|"No"| C["Reduce collection or redesign purpose"]
    B -->|"Yes"| D["Generate source and derived data"]
    D --> E{"Are recipients and interpretation restricted?"}
    E -->|"No"| F["Risk of out-of-context misuse / flawed inference"]
    E -->|"Yes"| G["System enforces flow and permission limits"]
    F --> H["Pathway to consequences for individuals"]
    H --> I["Harm: lost opportunity, privacy, safety, autonomy..."]
    G --> J["Monitoring, rights, and periodic testing"]
    C --> J
    I --> K["Remediate, prevent recurrence, and reassess"]
~~~

**A good control can block multiple pathways.** For instance, limiting B2B reports to only “completed/incomplete” per program can reduce both detailed score exposure and unnecessary inference. Still, check whether that status alone could cause harm in employment relationships and meets legal sharing conditions.

## 20. Selecting Mitigation Measures Matching the Harm

Do not start with familiar solutions like “add more encryption” before knowing where the harm comes from.

| Harm to reduce | Design intervention | Operational and verification intervention |
|---|---|---|
| **Impersonation, fraud** | Minimize identifying data, proper authentication, secret protection, narrow access. | Access monitoring, incident handling, verifying export recipients. |
| **Surveillance beyond purpose** | Separate security data from HR, purpose-bound access, limit log granularity. | Audit data usage, review permissions and new purposes. |
| **Lost opportunity from flawed inference** | Limit output scope, ban use for improper decisions, enable data correction. | Error/bias testing, document limitations, review and feedback where needed. |
| **Sensitive info exposed to unauthorized people** | Tenant isolation, record-level control, purpose-specific DTOs, avoid sensitive content in emails. | Cross-tenant tests, export checks, restricted access logs. |
| **Loss of control over choices** | Neutral UI, per-purpose choice, non-preselected consent states. | Inspect SDKs/queues, sync consent withdrawal to vendors. |
| **Prolonged harm from residual data** | Retention rules, copy limits, proper deletion/anonymization design. | Reconcile DB, BI, cache, partners, and backups per procedure. |
| **Inability to rectify or exercise rights** | Accessible request channels, data inventory, and update paths. | Owners, deadlines under applicable law, status checks, and completion evidence. |
| **Misunderstanding processing consequences** | Accurately explain purpose, data, recipients, AI limits. | Usability tests, teach-back, verify copy matches system behavior. |

**“Do not deploy” is also an option.** If a purpose lacks proper legal basis, risk cannot be reduced to an acceptable level under applicable conditions, or processing demands are overly intrusive relative to functional value, the organization must consider **eliminating the activity or substantially changing the design**.

## 21. Protecting Data Across the Entire Lifecycle to Reduce Harm

Harm assessment must connect to **where risk arises in the data lifecycle**:

| Stage | Harm question | Example controls |
|---|---|---|
| **Purpose definition** | Does the activity create unexpected surveillance or inference? | Lock specific purpose, assess legal basis and proportionality. |
| **Collection** | Are users forced to disclose unnecessary information? | Minimal collection, just-in-time notice, meaningful choices. |
| **Use/transformation** | Does data generate false labels or overly deep profiles? | Data quality, output explainability, feature limits, right to rectify. |
| **Access/sharing** | Could recipients exploit or misinterpret it? | Duty-based access, tenant/purpose scoping, contracts, and vendor checks. |
| **Retention** | Does data persisting too long create cumulative impacts? | Retention schedule per purpose and data source. |
| **Deletion/termination** | In which copies do wrong or sensitive records remain? | Deletion/restriction workflow, reconciliation, and backup restore handling. |
| **Exercising rights** | Can individuals know, rectify, object, or request appropriate handling? | Intake, proportionate verification, deadline tracking, and honest responses. |

### Why Can Deleting Data Be a Harm-Reduction Measure?

A log set kept longer than its purpose can increase **behavioral linkability** and create more opportunities for out-of-scope reuse. Timely deletion/restriction can reduce both future unauthorized access likelihood and impact severity if a system is exposed. However, **valid retention obligations** and cases needing evidence preservation must be reviewed; do not promise immediate total deletion when inaccurate.

## 22. PIA/DPIA: Recording Harm as Part of Design Decisions

**Privacy Impact Assessment (PIA)** helps examine how processing activities may affect individual privacy and what controls are needed. **DPIA** has specific duties, scope, and conditions in certain legal regimes (e.g., GDPR for high-risk processing under applicable conditions). Do not use the term DPIA as an automatic label for every meeting or every AI feature.

An assessment file should include:

1. **Activity, purpose, legal basis, and applicable context**.
2. **Affected groups, data types, sources, and recipients**.
3. **Necessity and less intrusive alternatives** considered.
4. **Specific harm scenarios**, including pathways and affected groups.
5. **Likelihood, severity, uncertainty assessment**, and evidence/assumptions.
6. **Existing and additional controls**, with owners and implementation status.
7. **Residual risk**, treatment decision, and pre-release conditions.
8. **Monitoring and review mechanisms** when data, models, purposes, or recipients change.

**Do not write “has a DPIA so it is safe”.** Assessment documentation is only meaningful when controls are implemented and verified; if the activity changes, the assessment must be updated.

## 23. Harm Scenario Record Template

The YAML template below is **illustrative documentation** for governance; all real decisions require review per organization, law, and specific evidence.

~~~yaml
privacy_risk_id: PRH-LEARN-001
service_name: SECURITY_DATA_PROTECTION_PRIVACY
module_topic: harm_to_individuals
assessment_status: DRAFT_REQUIRES_REVIEW
processing_activity:
  name: learner_dropout_prediction
  purpose: propose_learning_support_before_deadline
  legal_basis_review: PENDING_CONTEXTUAL_REVIEW
data_categories:
  - assigned_course_progress
  - learning_activity_timestamps
  - derived_dropout_risk_score
data_subject_groups:
  - employees_enrolled_by_enterprise
affected_context:
  power_relationship: employee_employer
  recipient_boundary: assigned_program_only
risk_scenario:
  event: uncertain_score_sent_to_manager
  pathway:
    - model_score_misinterpreted_as_work_performance
    - manager_uses_score_in_training_decision
  potential_harms:
    - unfair_loss_of_opportunity
    - reputational_harm
    - anxiety_and_chilling_effect
likelihood:
  qualitative: L3
  reason: role_and_use_controls_not_yet_verified
severity:
  qualitative: S3
  reason: meaningful_impact_on_training_opportunities
confidence: REASONED_ESTIMATE
existing_controls: []
proposed_controls:
  - block_hr_use_outside_approved_purpose
  - restrict_recipient_and_tenant_scope
  - verify_model_quality_and_limitations
  - enable_correction_and_review_workflow
residual_risk: NOT_YET_ASSESSED
decision_owner: product_privacy_review
release_gate: DO_NOT_RELEASE_UNTIL_REVIEWED
review_triggers:
  - new_data_category
  - new_model_version
  - new_recipient
  - material_purpose_change
~~~

Values `L3` and `S3` are merely **instructional scenario estimates**, not assessment outcomes for a real system. `PENDING_CONTEXTUAL_REVIEW` and `DRAFT_REQUIRES_REVIEW` indicate incomplete work; do not replace them with “passed” simply because a document exists.

## 24. Recording Evidence Without Creating New Privacy Risks

Harm assessment may need examples, incident data, subject feedback, and test results. However, **assessment itself is a data processing activity**, so collection must be minimized and evidence protected.

### Potentially Suitable Evidence Sources

- **Flow diagrams and data contracts:** actual fields, recipients, copies, and permissions.
- **Test results:** tenant permissions, APIs returning extra fields, sync bugs, or deletion mechanisms.
- **User feedback:** descriptions of experiences, misunderstandings, or difficulty exercising rights, de-identified where appropriate.
- **Operational history:** counts of similar errors, reconciliation status, executed measures.
- **Product documentation:** purposes, decision-making logic, model limitations, and recipient profiles.
- **Expert evaluation:** grounded harm analysis with internally transparent assumptions.

### Things Not to Do

- Put real personal records into assessment demos when synthetic data can be used.
- Copy support messages containing sensitive info into multiple unpermissioned files or chat groups.
- Ask individuals to recount private harm as evidence unnecessarily.
- Write real names and direct identities into every risk scenario.
- Keep research records/ID photos indefinitely “for audit”.
- Report that risk was verified with data when it was actually based on a hypothesis.

**Research ethics and minimization apply even when the research goal is protecting users.**

## 25. Case Study: B2B Progress Reports and Risk of Lost Opportunity

**Hypothetical context:** Enterprise A purchases a Privacy training program for employees. LearnHub collects learner ID, assigned courses, progress, assessment scores, and login data. Product wants to build an “at-risk learners” report, while enterprise HR wants the scores to “evaluate learning attitude”.

### 25.1. Defining Purpose and Affected People

The initial purpose may be **supporting training program completion**. Using predicted scores to **evaluate labor productivity** is a different activity with new consequences. Affected individuals are learners in an employment relationship, who may lack free choice to refuse all enterprise activities.

### 25.2. Mapping Data and Recipients

| Data | Used for what purpose? | Risk question |
|---|---|---|
| Learner ID and assigned program | Link progress to the right program. | Could self-purchased courses outside B2B be mixed in? |
| Course completion status | Track learning progress. | Do recipients understand this is only training status? |
| Itemized quiz scores | May be needed for specific defined assessments. | Is sharing with HR really needed just to send study reminders? |
| Login history | May serve security or separate analytics purposes. | Is it being used for out-of-context labor evaluation? |
| Inferred dropout-risk score | New analytics purpose if deployed. | Is it biased, treated as fact, or causing disadvantage? |
| Support tickets | Resolve learners' private inquiries. | May contain unrelated and highly private information. |

### 25.3. Stating Harm Scenarios

**Scenario A — Crossing reporting boundaries.** Self-purchased personal course data is exported to the enterprise because the system merges by email. Managers may infer private interests or evaluate learners outside the program.

**Scenario B — Flawed inference and use beyond purpose.** A sync bug inflates the predicted risk score. HR misinterprets it as work attitude and penalizes training assignments.

**Scenario C — Chilling effect.** Learners learn support tickets can enter manager files, so they dare not ask needed help questions or report wrong data.

**Scenario D — Data persistence.** After the program ends, report copies and inferred scores remain across multiple systems, increasing future reuse possibilities.

### 25.4. Less Intrusive Design Alternative

Instead of sending risk scores to HR, send **study reminders directly to learners** based on course deadlines and completion status; if the enterprise requires reports, provide only the **fields and scope assessed as truly necessary** for the program. Do not automatically include ticket data, self-purchased course history, or AI scores in enterprise reports.

### 25.5. Controls and Evidence

| Measure | Targeted harm | Tests/evidence |
|---|---|---|
| Block cross-tenant access, filter by program on backend. | Exposure and loss of privacy outside B2B. | API/export tests with accounts holding both B2B and B2C courses. |
| Prohibit using inferred scores for HR decisions outside assessed scope. | Lost opportunities, adverse labeling. | Product rules, contracts, API restrictions, and usage reviews. |
| Validate input data, uncertainty, and model bias. | Decisions based on unreliable outputs. | Evaluation reports, data tests, and interpretation boundaries. |
| Let learners access/rectify progress under applicable conditions. | Prolonged harm from inaccurate data. | DSAR scenarios, update propagation, and reconciliation results. |
| Apply distinct retention to progress, logs, predictions, and exports. | Persistent profiles and improper reuse. | Deletion jobs, data lineage, and vendor confirmations. |
| Transparency on data and recipients in B2B programs. | Loss of autonomy, misunderstanding enterprise monitoring capability. | Contextual notices and learner comprehension testing of scope. |

### 25.6. Residual Risk Assessment

After deploying controls, **do not automatically flip all scenarios to “low”**. Re-read test results, inspect remaining export flows, error potential of scores, reliance on HR decisions, and redress mechanisms. If serious harm pathways remain that the organization cannot adequately control, **redesign, limit functionality, or withhold release**.

## 26. Case Study: Location, Contact Data, and Personal Safety

**Hypothetical context:** a learning app stores IP address, approximate location, and study schedule for “personalization”. There is a proposal to let learners share schedules with the community; sharing is enabled by default, and a profile also holds contact info.

### Scenario Analysis

- **Event:** a person's study schedule and contact info are accessed by unwanted individuals.
- **Pathway:** linking timestamps with other public info to infer daily routines or approach the individual.
- **Possible harms:** harassment, stalking, safety concerns; for some people in specific situations, consequences can be very severe.
- **Risk-increasing context:** public sharing by default, overly small groups, detailed venues, combinability with other data, missing sharing-revocation mechanisms.
- **Controls:** do not collect or store location when unnecessary for purpose; default to restricted sharing, control viewer scope, separate identity, delete/limit by purpose, test access, and let users change choices.

Do not claim everyone whose study schedule is exposed will face danger; **severity depends on context**. Assessments must enable severe scenarios to be identified and controlled without collecting sensitive profiles from every learner as proof.

## 27. Case Study: Missed Deletion Requests and Prolonged Harm

**Hypothetical context:** a learner requests account deletion. The primary system deletes the profile, yet the BI warehouse still holds prediction scores, a support tool keeps ticket contents, and an email vendor retains the list.

| Failure point | Possible harm | Controls to examine |
|---|---|---|
| Deleting only on UI or main DB. | Users lose control as data continues being used; stale info may reappear. | Inventory, lineage, and workflow per purpose/copy. |
| Not recording status per recipient. | Users falsely told “deleted”, hard to know next steps. | Desired/observed state reconciliation, incomplete status, and accurate feedback. |
| Backup restore brings deleted data back. | Harm repeats or persists after users thought data was gone. | Restore procedures and re-applying processing/deletion decisions where appropriate. |
| Using invoice-retention exceptions to keep entire profiles. | Data kept beyond obligation scope, increasing reuse risk. | Classify records needing retention, limit duration and permissions. |
| No channel to inquire or correct errors. | Loss of autonomy, wasted time and effort pursuing resolution. | Easy-to-find intake, Owner, deadlines, feedback, and complaint mechanisms if applicable. |

**Note:** the right to erasure is not absolute in every regime. Assessments must check valid retention obligations and exceptions per data category; continued retention must have an **appropriate purpose, scope, conditions, and timeframe**, not serve as a default excuse to keep all data.

## 28. From Harm Assessment to Product Decisions

Risk conclusions should be **decisions with conditions and evidence**, not merely a red/amber/green color.

### Possible Options

1. **Prevent by removing the activity:** do not collect data or generate inferred scores if the purpose is unnecessary/inappropriate.
2. **Redesign:** replace a detailed tracking profile with minimal completion status.
3. **Limit scope:** process only assigned B2B programs, do not link self-purchased courses.
4. **Add controls:** record-level permissions, model testing, explanations, retention limits, and rights channels.
5. **Change recipients/usage:** return results directly to the individual instead of exporting them to someone who can evaluate them.
6. **Await further evidence or assessment:** do not deploy when risks may be severe yet required conditions are missing.
7. **Accept residual risk where appropriate:** only after responsible assessment and within applicable legal, standard, and policy limits.

### Do Not Trade Away User Rights with an Internal Signature

A manager can decide product priorities within their remit, yet **cannot turn an activity lacking legal basis into a lawful one** simply by clicking “accept risk”. If mandatory legal safeguards are unmet or harms remain unaddressed, escalate to Privacy/Legal focal points and design decision-makers.

## 29. Post-Deployment Harm Monitoring

Risk can change as a feature scales, data is reused, models change, or vendors change. PbD requires **monitoring and reassessment**, not treating a PIA as a permanent pass.

| Signal to monitor | What might it indicate? | What not to infer |
|---|---|---|
| Complaints about wrong reports or B2B sharing. | Issues with purpose, data quality, permissions, or explanations. | Zero complaints means zero harm. |
| Fields outside allowlist in APIs/exports. | Data transmitting outside intended scope. | Counting fields alone measures individual harm. |
| Unsynchronized corrections in BI/vendors. | Harm from inaccurate profiles may persist. | One successful job run means everywhere updated. |
| Model outputs skewed across validly testable groups. | Potential unfair classification or unreliability. | One good aggregate metric means every individual is treated fairly. |
| Users do not understand who sees data. | Insufficient transparency or misleading presentation. | Higher “I have read” click rates mean comprehension. |
| Vendor adds purposes or subcontractors. | New sharing pathways and data linkage possibilities. | Old contracts automatically cover all future uses. |
| Spike in consent withdrawal/deletion requests. | May reflect rising control demand or UX risks. | Every request proves harm already occurred. |

When **ongoing** harm is detected, coordinate response under appropriate procedures, protect individuals, and fulfill incident/rights obligations under applicable law; do not merely update a risk score cell.

## 30. Common Mistakes in Harm Assessment

1. **Scoring only fines and company reputation** instead of consequences to data subjects.
2. **Looking only at data breaches**, ignoring excessive tracking, misuse of purpose, flawed AI outputs, and unexercisable rights.
3. **Assuming non-sensitive data means low harm**, ignoring context, linkability, and recipients.
4. **Assuming encrypted data has no privacy risk**, even when use still exceeds purpose.
5. **Counting record volume instead of harm severity**, overlooking very severe consequences for a few people.
6. **Using a scoring matrix like exact probability**, without stating evidence or assumptions.
7. **Lowering risk due to no complaints yet**, even when request channels are hidden or users are unaware of processing.
8. **Looking only at average users**, ignoring employment relationships, children, or vulnerable groups where relevant.
9. **Lumping psychological, social, and opportunity harms into “minor discomfort”** without checking persistence or recoverability.
10. **Writing harms as guaranteed to happen** without pathways and evidence.
11. **Using legal risk as a complete proxy** for risk to individuals.
12. **Checking only average AI accuracy**, ignoring per-group impacts or how recipients use outputs.
13. **Lacking correction pathways**, allowing false data to persist longer or spread across systems.
14. **Believing consent solves everything**, ignoring necessity, purpose limitation, sharing, retention, and rights.
15. **Treating PIA/DPIA documents as technical controls**, without verifying deployed safeguards.
16. **Forgetting derived data and vendors**, leaving inferred profiles or copies uncovered.
17. **Deleting data in primary environments while leaving backups/BI untouched**, creating mismatch between notices and reality.
18. **Accepting risk without an Owner**, leaving no one to re-check when context changes.

## 31. Practice Exercises with Solutions

### Question 1 — Where Is the Harm to Individuals?

**Scenario:** a risk report states “If progress data is mis-shared, the company may be fined and lose reputation”.

**Hint:** This is mainly **organizational risk**. Add the harm pathway to individuals: who sees the data, whether it exposes private courses, causes false evaluation, lost opportunities, or anxiety; describe appropriate severity and conditions.

### Question 2 — Encrypted Data

**Scenario:** the Data team wants to use encrypted security logs to evaluate employee productivity and claims there is no privacy risk.

**Hint:** Encryption reduces unauthorized access risk but **does not fix out-of-purpose use, surveillance, or labor consequences**. Must assess the new purpose, necessary data, legal basis, recipients, transparency, and harm.

### Question 3 — Rare Yet Severe Risk

**Scenario:** study schedule and location of a person at risk of harassment could be exposed in a rare flow.

**Hint:** Do not automatically deprioritize because probability is low. Examine severity, reversibility, and personal safety conditions; limit collection, sharing, and test access, considering removing location data if unnecessary.

### Question 4 — Misused AI Score

**Scenario:** a dropout prediction model achieves high overall accuracy, yet HR receives the score and uses it to select candidates for advanced courses.

**Hint:** Risk lies in **usage and opportunity consequences**, not just accuracy. Must review purpose, legal basis, reliability, contextual bias, recipients, correction rights, and limits on using scores in HR decisions.

### Question 5 — No Complaints

**Scenario:** the privacy page is hard to find; users do not know the company can view progress, yet nobody submits complaints.

**Hint:** Cannot conclude risk is zero. Lack of transparency can keep users unaware to request or object. Check notice UX, purpose/recipients, and interview users using data-protective methods.

### Question 6 — Are L and S Legal Measurements?

**Scenario:** a report states “L2 × S3 = 6, therefore no DPIA needed”.

**Hint:** Methodologically wrong. L/S are illustrative qualitative scales, not determinative of legal duties. Must examine DPIA/PIA conditions, activity context, and risk to individual rights/freedoms under applicable law, not just score multiplication.

### Question 7 — Data Deleted, Inferred Score Remains

**Scenario:** a learner fixes wrong progress in the app; the data warehouse still keeps the old dropout risk score and keeps sending it to managers.

**Hint:** Must inventory derived data and pipelines, design updates/re-evaluation of outputs, restrict stale score use, track fix status, and provide appropriate notice. Harm could be **lost opportunities or reputation** from prolonged false info.

### Question 8 — Harm Research Creating a New Data Store

**Scenario:** an assessment team asks learners to upload full tickets and personal IDs into a shared spreadsheet to “measure harm levels”.

**Hint:** This approach can create new risks. Use synthetic/de-identified data where possible, collect only what is needed for hypotheses, enforce permissions, retention, evidence sources, and proper processing conditions. No need to force individuals to expose excessive sensitive data.

## 32. Harm to Individuals Assessment Checklist

- [ ] Identified **purpose, activity, and data categories** being processed, not just system names?
- [ ] Distinguished **risk to individuals** from organizational costs, fines, and reputation?
- [ ] Each scenario specifies **event, pathway, affected groups, and concrete harms**?
- [ ] Examined **financial, safety, reputational, psychological, opportunity, fairness, autonomy, and redress** consequences where relevant?
- [ ] Examined **technically valid data uses that exceed purpose or misalign with context**, not only breaches?
- [ ] Examined **children, employees, B2B, dependent, or vulnerable groups** in relevant activities?
- [ ] Assessed **recipients, linkage/re-identification capability, duration, and cross-system propagation**?
- [ ] Distinguished **direct, indirect, prolonged, and collective impacts** if present?
- [ ] **Likelihood/severity** assessment has rationale, conditions, and evidence; does not treat scores as exact probabilities?
- [ ] Stated **assumptions, uncertainties, and items needing verification** instead of lowering risk due to missing data?
- [ ] Checked **legal basis, minimization, purpose limitation, transparency, sharing, and retention** per applicable regulations?
- [ ] Controls **block the exact harm pathway**, not merely adding encryption or formal notices?
- [ ] Solutions exist for **correction, rights execution, and reconciliation across source/derived/vendor/backup data** where appropriate?
- [ ] For AI, reviewed **flawed inference, bias, recipients, impacts, and explainability limits**?
- [ ] Examined **PIA/DPIA need** based on real conditions rather than score multiplication?
- [ ] Recorded **Owner, release conditions, control testing, and residual risk**?
- [ ] Defined **review triggers** when adding fields, purposes, recipients, vendors, or model versions?
- [ ] Assessment results stored and shared **with minimal data, permissions, and appropriate retention**?

## 33. Key Takeaways and Application

**Harm to individuals** is the answer to the question: **“What could a person whose data is processed lose in terms of safety, opportunity, reputation, privacy, fairness, emotional well-being, or self-determination due to this processing activity?”**. An organization may experience no attack and receive no complaints yet still create privacy risk through **overcollection, out-of-purpose reuse, out-of-context sharing, unreliable inference, or failing to allow correction of inaccurate data**.

When assessing, follow the chain **Activity → Event → Pathway → Harm to specific people in context → Likelihood/Severity/Uncertainty → Controls → Residual Risk → Monitoring**. What matters most is not a pretty score, but design decisions that **genuinely reduce danger and consequences**, respect subject rights across the entire data lifecycle, and can be verified with operational evidence.
