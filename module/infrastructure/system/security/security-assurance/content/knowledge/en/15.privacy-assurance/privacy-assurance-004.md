# Privacy impact assessment: evidence-based privacy impact evaluation

A learning platform plans to add a **content personalization** feature. The development team wants to collect events for lessons viewed, study duration, device, exact location, and search queries, then send a copy of the data to an analytics provider. Security testing shows the API uses HTTPS, the database is encrypted, and endpoints check permissions. Still, key questions remain unanswered:

- Is **exact location** genuinely necessary to recommend lessons, or do language or time zone suffice?
- Have learners been clearly informed about the **new purpose** and the data recipients?
- If someone does not want behavioral analysis, how does the product handle that choice under applicable obligations and policies?
- Could learning data be used to generate **sensitive inferences**, unfair grouping, or adverse consequences for learners?
- Upon account deletion or choice change, is data in queues, warehouses, models, and processors handled properly?
- Who is accountable for reviewing **impact on people**, deciding residual risk, and proving mitigation measures are working?

A **Privacy impact assessment (PIA)** is used to answer those questions **before deploying or materially changing data processing activities**. A PIA is neither merely an "encrypted data" checklist nor a legal document signed to rubber-stamp a pre-decided design.

Within the **Privacy assurance** chapter of module `SECURITY_SECURITY_ASSURANCE`, PIA is a prime example of the **evidence-based assessment** approach: starting from processing context and risks to individuals, defining privacy requirements, selecting controls, verifying effectiveness, recording scoped conclusions, tracking findings, and continuously reassessing as the system changes.

> **Core principle:** A good PIA does not prove "the product completely protects privacy". It proves **which processing activities were identified, which impacts were reviewed, how legal basis and necessity were assessed, which controls reduce risk, what evidence is still missing, who makes decisions, and which conditions require reassessment**.

## 1. What is a privacy impact assessment?

A **PIA** is a structured process to **describe a data processing activity, identify potential impacts on the rights and interests of affected individuals, assess risks, and select preventive/mitigating measures**, then document conclusions, responsibilities, and tracking evidence.

A typical PIA must help an organization:

1. Know **what data is being processed**, about whom, from where, for what purpose, and for how long.
2. Understand **involved parties**, data flows, systems, third-party processors, and trust boundaries.
3. Evaluate **processing basis, necessity, proportionality**, transparency, and related rights/choices under truly applicable obligations.
4. Analyze **impacts on individuals**, including risks that do not originate from cyberattacks.
5. Consider **less intrusive options** before locking in a design.
6. Select **privacy controls**, assign owners, deadlines, and acceptance criteria.
7. Verify **design, implementation, and operating effectiveness** of relevant controls.
8. Make an **authorized decision**, disclose limitations internally, and reassess upon change.

**PIA is a decision-making process**, whereas a **PIA report/record** is its documentation artifact. Having a template report with many checked boxes is insufficient if assumptions, measures, and evidence do not match actual data processing.

### 1.1. PIA and DPIA

In practice, you may encounter both `PIA` and `DPIA` (*Data Protection Impact Assessment*).

| Term | Helpful understanding | Do not infer |
|---|---|---|
| **PIA** | Privacy impact assessment under a governance program, applicable to many processing activities | Not every PIA is a mandatory statutory procedure |
| **DPIA** | Term often used in data protection regimes requiring assessments under specific conditions and procedures | Does not automatically equal any internal PIA form |
| **Privacy risk assessment** | Analysis of risk scenarios to people and impact levels | Does not replace full assessment of purpose, necessity, recipients, and rights |
| **Security assessment** | Assessment of threats, vulnerabilities, and security effectiveness | Does not automatically cover purpose appropriateness, profiling, or individual choices |
| **Compliance review** | Cross-checking activities against applicable obligations | Does not automatically confirm human impacts are understood/mitigated |

**Legal bases, mandatory thresholds, documentation, and consultation procedures vary by regulatory regime, activity type, data subject, and jurisdiction.** A PIA program can support DPIA when properly designed, yet you must not assume "we did an internal PIA" fulfills all DPIA obligations across jurisdictions.

When building real processes, have **Privacy/Legal** determine applicable obligations and verify current versions of legal sources, rather than inferring directly from academic examples.

## 2. How does privacy assurance differ from security assurance?

Privacy and security are closely related yet distinct. A system can be well secured against unauthorized access while still causing adverse impact by **collecting too much data, misusing purpose, or making unfair decisions**.

| Question | Security assurance typically emphasizes | Privacy assurance must additionally assess |
|---|---|---|
| **What is protected?** | Confidentiality, integrity, availability, authenticity, accountability | Rights, expectations, and interests of individuals across the entire processing lifecycle |
| **Where do risks originate?** | Attackers, vulnerabilities, misconfigurations, insider misuse | Also **technically authorized** processing lacking necessity, transparency, or being overly intrusive |
| **Typical controls** | Authorization, encryption, logging, segmentation | Minimization, purpose limitation, choice handling, transparency, retention, rights workflows; plus security controls |
| **Passing criteria** | Properly blocks unauthorized actions, detects/remediates incidents | Proves processing fits purpose, is necessary, transparent, and manages impact and rights as required |
| **Evidence** | Threat models, negative tests, IAM/configs, logs | PIA, data maps, purpose decisions, notices/choices, risk rationale, rights tests, vendor reviews, and security evidence |

For example: **encrypting exact location** reduces unauthorized reading risk, yet **does not prove collecting exact location is necessary** to recommend lessons. Conversely, removing exact location from the design reduces both privacy risk and the value of potentially exposed data.

**Privacy-by-design does not mean skipping security.** A design collecting minimal data yet readable by anyone still fails. PIA should connect to security threat modeling while additionally asking **"Why must we process this data, is processing proportionate, and how could individuals be affected?"**.

## 3. When should a PIA be conducted or updated?

Organizations should have a **screening process** to know which activities need an in-depth PIA and which only need a documented screening decision. Statutory mandatory thresholds must be verified against relevant regulatory regimes; do not treat the list below as a universal legal declaration.

### 3.1. Signals that should trigger screening

- Collecting **new data types**: location, biometrics, health data, communications content, or children's data.
- **Large-scale**, continuous processing, or behavioral tracking across services/contexts.
- **Profiling, scoring, recommendations, automated decisions** that may create significant impact.
- Combining multiple datasets increasing **re-identification or sensitive inference** risk.
- Using old data for a **new purpose** or transferring to new recipients.
- Opening **third-party sharing, cross-border transfers**, or integrating analytics providers.
- Changing retention, deletion capability, user rights, notice methods, or choice policies.
- Applying device recognition, fingerprinting, behavioral telemetry, geolocation, or employee monitoring.
- Processing data concerning vulnerable groups, access to services, education, or finance.
- Incidents, audit findings, or legal/contract changes invalidating prior assessment assumptions.

A minor UI tweak may not require a full PIA, yet **a single new field in logs** may need review if it introduces sensitive info or a new recipient.

### 3.2. When should a PIA begin?

**Before hard-to-reverse design choices and before relevant processing begins.** Waiting until release day means teams may have already built data warehouses, sent data to vendors, or trained models without assessing deletion/correction capability.

Tie PIA to:

| Stage | Questions and decisions |
|---|---|
| **Discovery / product proposal** | Purpose, impact, and is there an option needing no personal data? |
| **Architecture / design** | Data flows, trust boundaries, minimization, transparency, rights, and retention? |
| **Vendor procurement** | What data does the third party need, what roles/responsibilities, and what processing conditions? |
| **Development / PR** | Do data schemas and controls stay within the approved PIA scope? |
| **Pre-release** | Have critical findings and evidence been addressed/assessed before deployment? |
| **Production** | Do actual processed data, permissions/choices, retention, logs, and incidents match assumptions? |
| **Major change** | Must the PIA be renewed or a delta addendum opened? |

**A PIA is not a permanent license.** If six months later a team adds exact location or changes how data is used, the old conclusion must be reviewed.

## 4. What sections make up a complete PIA?

| Component | Mandatory review questions | Output/evidence |
|---|---|---|
| **Processing ID, owner, scope** | Who is accountable; which systems/tenants/environments? | Registry and scope statement |
| **Purpose / benefit** | Specific purpose, what benefits, who benefits? | Product rationale and approved purpose |
| **Subjects / data classes** | Whose data, what types, how sensitive? | Inventory/schema and classification |
| **Processing operations** | How collected, stored, combined, inferred, shared, deleted? | Data-flow diagram and lifecycle |
| **Necessity/proportionality** | Is each field and operation needed; any less intrusive solution? | Alternative analysis and minimization decision |
| **Applicable obligations** | Which legal/policy/notice conditions and rights apply? | Privacy/Legal review and source references |
| **Third parties / transfers** | Who receives, where, what role, any subprocessors? | Vendor/processor assessment, contracts, transfer map |
| **Risk scenarios** | What consequences could individuals face, via what mechanism? | Risk register with impact pathways |
| **Risk treatment** | Which controls reduce likelihood/consequences? | Mitigation plan, owner, acceptance criteria |
| **Assessment/evidence** | On which scope, release, and period were controls verified? | Tests, configs, runbooks, audit samples |
| **Consultation** | Who must be consulted and what was their input? | Stakeholder feedback, feedback handling decisions |
| **Residual risk / decision** | Is remaining risk accepted or must design change? | Decision log, approver, conditions |
| **Monitoring/review** | Which triggers invalidate the PIA? | Review dates, change signals, findings |

The goal is not the most complex form possible. What matters is that **every answer is clear enough to verify and make decisions**, avoiding entries like "Privacy: compliant" without knowing criteria, reviewer, or scope.

## 5. Defining purpose and processing basis

### 5.1. Purpose must be sufficiently specific

For example, using the same `lesson_viewed` event:

| Purpose | Processing potentially needed | Specific PIA question |
|---|---|---|
| **Resume learning progress** | Lesson ID, progress, and update timestamp | Is storing the full clickstream necessary? |
| **Feature effectiveness analytics** | Aggregate metrics by lesson/cohort | Can data be aggregated early, dropping learner IDs? |
| **Personalized lesson recommendations** | Topics studied and relevant interactions | Are choices, duration, explanation, and opt-out properly provided? |
| **Abuse/brute-force prevention** | Security signals, necessary limits | Are scope and retention isolated from marketing purposes? |
| **Marketing/advertising** | Event set and links for marketing purposes | Are corresponding basis/choice/notice/third-party controls present? |

Never use a generic label like "improve experience" to justify every data field and every reuse. **Each purpose needs its own scope, necessary data, user rights, and processing duration.**

### 5.2. Processing basis and obligations cannot be assumed

A PIA must identify a **valid processing basis under applicable regulations/policies**, yet not every activity shares the same conditions. Common questions include:

- Under **which specific basis** does the organization authorize the activity?
- Is **consent** required under applicable obligations; if so, how is it collected, proven, changed, and withdrawn?
- If relying on another basis, what are the related conditions, objection rights, or restrictions?
- Were notices of data/purposes/recipients provided at the right time and in appropriate form?
- Is data used for decision-making, profiling, or disclosure to another party beyond the initial purpose?
- Are there individual groups or data types requiring additional safeguards?
- Does the system meet access/correction/deletion/restriction request workflows within obligation scope?

**Do not assume "having consent lets you do anything".** Consent, when appropriate, does not remove transparency, purpose limitation, security, and other applicable obligations. Likewise, do not force consent as the sole basis for all activities such as account security or statutory retention.

### 5.3. Purpose change is a critical trigger

If learning progress data was originally collected to **resume in-progress lessons**, and later used to **score employee focus levels** for employers, the purpose change can significantly increase risk, even though database tables and encryption keys did not change.

The PIA must re-review **recipients, power dynamics between parties, adverse impact potential, purpose, and processing basis**, rather than merely checking whether fields or servers were added.

## 6. Checking necessity and proportionality

This is a key part distinguishing a PIA from a security checklist.

### 6.1. Necessity: is this data truly needed?

For each field/operation, ask:

1. **Which specific purpose** does it serve?
2. If this field is removed, can the goal still be achieved at an acceptable level?
3. Can **aggregate statistics, less granular data, or on-device aggregation** be used?
4. Can **retention time** be shortened or processing done only when users activate the feature?
5. Must **raw events** be shared externally, or can reduced-granularity outputs suffice?
6. If a tool collects extra fields by default, can tracking be disabled or filtered at ingress?

**Never treat "data might be useful in the future" as a sufficiently specific purpose.**

### 6.2. Proportionality: is intrusion proportionate?

Suppose the system wants to recommend lessons:

| Option | Expected benefit | Privacy risk | Illustrative decision direction |
|---|---|---|---|
| Collect exact GPS and all search keywords | Can infer detailed context | Re-identification, schedule and sensitive info inference | Require strict justification; if unnecessary, eliminate |
| Collect lesson topics and limited interaction history | Supports learning-need recommendations | Profiling, purpose creep, over-retention | Restrict fields, retention, and choice per requirements |
| Compute recommendations directly on device | Can reduce centralized data | Device-side and logic risks still need review | Assess feasibility; do not assume always best |
| Use class-level aggregate metrics only | Supports trend analysis | Re-identification possible with small cohorts | Thresholds, aggregation, no drill-down per risk |
| Recommendations not based on individual behavior | Needs no individual activity profile | Less personalized | Alternative option for comparison |

A PIA should **record decisions between options**, not only describe the chosen one. Some risk may be accepted for valid benefits within permitted scope, yet you must explain **why the intrusion level is necessary and controls reduce risk adequately**.

### 6.3. Privacy by design / by default

- **Minimize:** collect only minimum data for approved purposes.
- **Separate:** separate direct identities from events where appropriate, strictly govern join keys.
- **Aggregate:** reduce granularity before sharing if purpose permits.
- **Limit:** restrict viewing permissions, duration, reuse, and forwarding.
- **Inform:** provide understandable notices and usable rights/choice functions.
- **Control:** workflows to change choices and enforce on subsequent processing when required.
- **Demonstrate:** prove actual configs and behaviors, not just documentation.

**Pseudonymization** can reduce certain risks, yet **does not automatically turn data anonymous** while linkability to subjects persists. A stable ID across platforms sometimes **increases** tracking capability, even without containing real names.

## 7. Mapping data flows and identifying responsibilities

For the multi-tenant personalization feature, assume the following components exist:

```mermaid
flowchart LR
    U["Learner / App"] --> API["Learning API"]
    API --> DB[("Progress DB")]
    API --> C["Event Collection Gate"]
    C --> Q[("Event Queue")]
    Q --> W["Analytics Worker"]
    W --> WH[("Data Warehouse")]
    WH --> REC["Recommendation Engine"]
    REC --> API
    W --> VEN["Third-party Analytics"]
    WH --> BAK[("Snapshots / Backups")]
    API -. "Privacy choice / rights" .-> P["Privacy Control Plane"]
    P -. "Purpose & policy" .-> C
    P -. "Retention/deletion" .-> WH
    P -. "Vendor requests" .-> VEN
```

Every arrow must explain: **who sends**, **which attributes**, **for what purpose**, **who controls the processing step**, **where stored**, **who receives**, and **when data is deleted or aggregated**.

### 7.1. Sample data inventory table

| Data item | Source | Intended purpose | Risk / decision |
|---|---|---|---|
| `tenantId` | Trusted authentication context | Data isolation, routing, and policy | Do not take from client to widen permissions |
| `learnerRef` | System-managed ID | Attach progress/reconcile rights within necessary scope | Avoid sharing direct link keys with vendors unless needed |
| `lessonId` | Server-side event | Record progress, recommend content | May be appropriate if scope and retention bounded |
| `eventTime` | Verified/reconciled event timestamp | Event ordering or aggregate reporting | Does precision need to be down to milliseconds? |
| `searchQuery` | Learner input | Potentially relevant to instant search | Do not store verbatim by default; may contain sensitive content |
| `preciseLocation` | Device permissions | Unnecessary for lesson recommendations per assumption | Remove from event schema |
| `deviceFingerprint` | Third-party SDK | Cross-session tracking | Dedicated review of necessity, basis, and transparency |
| `performanceScore` | Derived data from interactions | Learning progress recommendations | Risk of misinference, adverse use |
| `consentOrChoiceState` | Verified privacy settings | Apply choice via appropriate mechanism | Include source, timestamp, version of choice |
| `vendorEventId` | Vendor SDK/API | Reconcile outbound data | Risk of cross-system linkage |

**Inventory must include derived data, mapping tables, logs, caches, and backups**, not just `users` / `events` tables. If the recommendation model trains on multi-tenant data, also assess **cross-tenant information disclosure potential**, lifecycle, and deletion/correction requests.

### 7.2. Trust boundaries in a PIA

| Boundary | Privacy question | Suggested controls and evidence |
|---|---|---|
| Client → API | Does app/SDK collect extra out-of-purpose fields? | SDK/config review, packet/schema tests, app notice |
| API → collection gate | Are purpose/choice decided from trusted sources? | Server-side policy, negative tests, configs |
| Gate → queue | Does queue carry sensitive payloads; how long do retries/DLQs store them? | Message schemas, IAM, retention, and logging review |
| Queue → warehouse | Are tenant isolation, minimization, and query controls present? | SQL policies, access tests, data inventory |
| Warehouse → recommendation engine | Does model create adverse inferences/groups? | Design assessment, evaluation, human oversight per impact |
| Worker → vendor | What data does recipient process, for what purpose, any onward transfer? | Vendor review, contracts, API field tests, retention |
| Warehouse → backups | Upon choice change/account deletion, where does old data persist? | Backup retention/restore reconciliation |
| Logs → Operations | Do logs hold overly detailed queries, tokens, or learner IDs? | Log minimization, retention, access audits |

The fact that a vendor uses HTTPS only protects data in transit; **it does not answer whether data should be shared, who may use it, and for what purpose**.

## 8. Identifying impacts on individuals

In a privacy impact assessment, risks should be described as **cause → data processing → consequence to individual**. Do not simply mark `HIGH` because the system holds PII.

### 8.1. Common impact categories

| Impact | Illustrative scenario |
|---|---|
| **Loss of control over info** | Individuals are unaware behavioral profiling continues after they disable a feature |
| **Unexpected tracking** | Event data is linked across multiple apps and purposes |
| **Re-identification** | Pseudonymous records joined with public info/small groups |
| **Financial harm or fraud** | Unauthorized party receives personal profiles and uses them for scams |
| **Reputational/personal harm** | Sensitive inferences from learning history are disclosed or misunderstood |
| **Discrimination/exclusion** | Prediction scores restrict learners from opportunities with no review mechanism |
| **Loss of autonomy** | System targets behavioral influence in ways users cannot comprehend |
| **Inaccuracy or inability to correct** | Wrong learning profile goes uncorrected, harming service outcomes |
| **Burden exercising rights** | Users struggle to access/correct/delete data due to scattered copies |
| **Safety risk or location exposure** | Exact location reveals schedules, residences, or sensitive settings |

**Organizational risks** like fines, lost revenue, and reputational damage matter for governance, yet **must not replace assessing impacts on individuals**. A leak with minor revenue impact can still be severe for a small group of people.

### 8.2. Impact pathway

Example:

```text
Collected data         : lesson view history + exact timestamps
Processing operation   : combined with stable ID and per-learner reporting
Potential accessors    : program managers / analytics vendor
Risk event             : profile used outside lesson recommendation purpose
Individual consequence : misinference of capability, lost opportunity, or surveillance
Aggravating conditions : missing notice, no correction path, overly broad scope
Mitigations            : aggregation, ban secondary purpose, RBAC, report controls
Required evidence      : schemas, report permissions, data-use policy, negative tests
```

Privacy risks can arise **even when all accessors are staff with technical authorization**, because using data for the wrong purpose still causes consequences.

## 9. Privacy risk assessment methodology

A PIA should define **scales, assumptions, inputs, and decision rules** before scoring. There is no need to force a monetary figure onto every individual consequence.

### 9.1. Factors determining severity

- **Data type and sensitivity:** personal data, behavior, health, biometrics, location, private content.
- **Scope and linkability:** single field or multi-source data combination; is re-identification possible?
- **Duration and reversibility:** one-off consequence or ongoing; is correction/recovery possible?
- **Power asymmetry:** employees, children, service-dependent users, vulnerable groups.
- **Autonomy:** do individuals know, understand, and genuinely control the processing?
- **Breadth of impact:** number of affected people and severity for each group.
- **Degree of detriment:** material harm, reputation, service access, or safety.

Do not downplay a severe impact on a small group merely because few people are affected.

### 9.2. Factors determining likelihood

- Does data actually collect/move along the described flow?
- Who can access or reuse it, and is that access restricted?
- Does the processing path run continuously or only on rare events?
- Does the system check purpose/choice server-side and monitor enforcement?
- Are there vendors, cross-system identifiers, or analytics models increasing linkability?
- What do incident/finding history or bypass tests show?
- Can controls relying on the same data source/workflow fail simultaneously?

Do not assume exact percentage probabilities without measurement basis. A **Low / Medium / High / Unknown** scale with rationale can be more useful than an unexplained `risk=7.42`.

### 9.3. Inherent and residual privacy risk

- **Inherent risk:** scenario evaluation before considering effectiveness of in-scope mitigations.
- **Residual risk:** remaining risk when selected controls are **genuinely effective** per assumptions and evidence.

For example, removing exact GPS sharply reduces location-exposure impact, whereas encrypting GPS only restricts certain leak vectors. However, never write "risk reduced 80%" without an evidence-based methodology.

### 9.4. Sample risk register

Levels in the table are **assumed for learning**, not legal evaluations or results of a real system.

| Risk ID | Individual impact scenario | Pre-mitigation level | Treatment | Residual assessment needed |
|---|---|---|---|---|
| `PRIV-01` | Collects unnecessary exact GPS, enabling schedule inference | High | Remove GPS from schema/SDK | Tests confirming GPS no longer sent, including logs |
| `PRIV-02` | Re-identification from stable ID and clickstream | High | Limit linking, aggregate, and isolate mapping table | Linkability evaluation and access review |
| `PRIV-03` | Events continue sending after opting out per policy | High | Server-side processing gate and choice sync | Negative tests, event pipeline evidence |
| `PRIV-04` | Vendor uses events for out-of-scope purposes | High | Reduce fields, vendor review, and processing limits | Contracts/evidence, API schema audit, monitoring |
| `PRIV-05` | Inaccurate profile makes adverse recommendations hard to fix | Medium/High | Transparency, data correction, limit automated decisions | UX tests, correction workflow, outcome monitoring |
| `PRIV-06` | Tenant A sees Tenant B statistics | High | Tenant isolation, aggregation thresholds | Cross-tenant negative tests and query review |
| `PRIV-07` | Old data persists in backups/warehouse after valid request | High/Unknown | Retention/disposal plan and restore reconciliation | Data lineage, expiry evidence, restore tests |
| `PRIV-08` | Logs/debug contain raw search queries | Medium/High | Redaction, minimization, and retention | Log inspection, sampling, and config review |

**Never lower residual risk to Low merely because a control was designed.** Design must be followed by implementation and operating evidence. If missing, record `RESIDUAL_UNKNOWN`, `TREATMENT_PENDING`, or an equivalent status under the chosen method.

## 10. From PIA risks to requirements and privacy controls

A useful PIA yields **verifiable requirements**, not generic advice to "strengthen privacy".

| Requirement (example) | Specific control | How to verify |
|---|---|---|
| `REQ-PRIV-01`: do not collect exact location for recommendations | Schema allowlist, SDK config, and ingress filtering | Field/schema tests, authorized payload capture |
| `REQ-PRIV-02`: do not use events outside approved purpose | Purpose tagging and policy gate at collector/consumer | Wrong-purpose tests, downstream use review |
| `REQ-PRIV-03`: handle choices per defined obligations/policy | Trusted choice store, suppression, and propagation | Opt-out/withdrawal/changed-choice integration tests |
| `REQ-PRIV-04`: reduce direct linkability | Controlled pseudonymous IDs and join key isolation | Key mapping access tests, linkability review |
| `REQ-PRIV-05`: tenant isolation in warehouse/model | Tenant-aware IAM/query/pipeline validation | Cross-tenant model/query negative tests |
| `REQ-PRIV-06`: retention/disposal per data class | TTLs, backup schedules, deletion ledger, and replay guards | Expiration/deletion/restore tests |
| `REQ-PRIV-07`: provider receives only in-scope data | Minimized export schema, vendor governance | Contract review, outbound API inspection |
| `REQ-PRIV-08`: individuals have request/correction path per scope | Rights workflow and service ownership | E2E request/correction tests, response audit |
| `REQ-PRIV-09`: significant profiling has risk-control paths | Explainability, review/appeal when needed per criteria | UX/decision audit, escalation tests |
| `REQ-PRIV-10`: new data and processing paths trigger review | Data schema/change review gate and PIA version link | PR/CI evidence, release checklist |

**Controls must follow the impact pathway.** If the risk is **out-of-purpose processing**, an encryption control only protects data from certain unauthorized outsiders; it **does not directly address** product teams holding valid access using data outside scope. Better suited controls are **purpose limitation, policy enforcement, access segmentation, monitoring, and governance**.

### 10.1. Categorizing effect

- **Preventive:** do not collect unneeded fields; block out-of-purpose processing; limit sharing; set proper privacy defaults.
- **Detective:** reconcile actual schemas, monitor new data sources, audit vendor paths, detect unenforced choice policies.
- **Corrective:** delete/restrict wrongly collected data, fix models/profiles, respond to individual requests, address vendors and findings.
- **Governance:** PIA review, approvals, vendor due diligence, retention schedules, consultation, and reassessment.

A good PIA usually needs all four groups because a single technical control rarely covers every impact on individuals.

## 11. End-to-end PIA execution lifecycle

```mermaid
flowchart TD
    A["Product/process change or periodic review"] --> B["PIA screening + applicable obligations"]
    B --> C{"In-depth PIA needed?"}
    C -- "No per criteria" --> D["Record rationale, scope, and review trigger"]
    C -- "Yes / unclear" --> E["Define purpose, data classes, subjects, flows"]
    E --> F["Necessity, proportionality, and alternatives"]
    F --> G["Risks to individuals + affected groups"]
    G --> H["Design controls + test/evidence criteria"]
    H --> I["Stakeholder consultation + appropriate independent review"]
    I --> J{"Residual risk and obligations substantiated?"}
    J -- "Not yet" --> K["Rework scope/design, finding, escalation"]
    K --> F
    J -- "Within scope" --> L["Decision + conditions + accountable approver"]
    L --> M["Implement + test + release-linked evidence"]
    M --> N["Monitor drift, rights, deletion, incidents"]
    N --> O["Update PIA when triggers/assumptions change"]
    O --> E
```

### Step 1 — Screening: determine whether an in-depth PIA is needed

Read the product description, data types, affected groups, scale, providers, scoring/profiling, jurisdictions, and changes from prior state. Record **screening decision, rationale, reviewer, and timestamp**.

If it is unclear whether a threshold applies under a data regime, do not write `NOT_REQUIRED`; **escalate to Privacy/Legal**. Even a conclusion of "no in-depth PIA needed" still needs a reassessment trigger when scope changes.

### Step 2 — Describe the processing activity and data

Identify **inputs, transformations, storage, outputs, disclosures, retention, deletion**, accountable people for each step, and environments using real vs. synthetic data.

Do not rely solely on product descriptions: inspect schemas, SDKs, logging, analytics, vendor APIs, queues/DLQs, backups, feature flags, and data catalogs to uncover **actual processing**.

### Step 3 — Assess basis, necessity, and alternatives

For each purpose/field, document less intrusive options, valid conditions, and why options were chosen or rejected. Unneeded data or data causing disproportionate risk can be **removed from scope at design time**, rather than adding extra controls to keep it.

### Step 4 — Consult stakeholders

As appropriate, consult **Product, Data Owner, Engineering, Security, Privacy/Legal, Compliance, Operations, Procurement, and representatives of affected groups** through suitable mechanisms. The goal is spotting impacts designers missed.

Sensitive raw data need not be exposed to all consulted parties. Protect confidentiality, aggregate feedback, and document **unresolved concerns**.

### Step 5 — Risk assessment and mitigation

Each risk has **cause, affected group, impact, likelihood/severity rationale, control, owner, deadline, and validation method**. If a specific group of individuals faces distinct risk, do not just take an average score across all users.

### Step 6 — Review and decision

Authorized decision-makers review **residual risk, evidence, unmet obligations, and release conditions**. Conclusions may be:

- **APPROVED_FOR_SCOPE** with explicitly recorded conditions under internal process.
- **APPROVED_WITH_CONDITIONS** when policy/obligations allow, with owner, deadline, and limits prior to each processing step.
- **REWORK_REQUIRED** when minimization, purpose, or core controls are missing.
- **BLOCKED / NOT_AUTHORIZED** if intended processing is impermissible or risk is unacceptable under applicable regulations.
- **INCONCLUSIVE** when mandatory info/assessment is missing.

Do not use internal risk acceptance to **override mandatory legal obligations**, nor treat a manager's signature as evidence a control is deployed. Situations requiring regulatory consultation or special procedures must be identified by Privacy/Legal under the applicable regime.

### Step 7 — Implementation, testing, and monitoring

A PIA must link to **issues/PRs/configs/tests**, not stop at a decision.

For example, a decision "do not collect GPS" must be backed by **schema allowlists, outbound SDK payload tests, ingestion rejection tests, and log inspections**, then re-verified when SDKs or tracking configs change.

## 12. Case study: PIA for learning path personalization

### 12.1. Context

Suppose platform `learning-platform` wants to recommend lessons using interaction history. Users span multiple tenants, including younger learners in some programs. Architecture includes `learning-api`, `event-collector`, `analytics-worker`, `data-warehouse`, `recommendation-engine`, an analytics vendor, and backups.

The initial proposal wants to collect:

```text
learnerId, tenantId, lessonId, searchQueryRaw,
preciseLatitude, preciseLongitude, deviceFingerprint,
eventTimeMillis, progressScore, productExperimentId
```

Review **every field**. An unreleased schema is not proof all fields are already collected; conversely, default-enabled SDKs can collect fields absent from the proposal document.

### 12.2. Design decisions after PIA

| Component | Initial proposal | Illustrative adjusted option | Rationale |
|---|---|---|---|
| Location | Exact GPS | **Do not collect** | Unnecessary for recommendation purpose per assumption |
| Search text | Raw queries to data warehouse | Process transiently only; avoid exporting raw queries unless needed | May contain sensitive content |
| Identity | Use direct learner ID across all systems | Pseudonymous event ID + restricted mapping table | Reduces direct linkage; must still assess re-identification |
| Event time | Millisecond timestamp | Granularity needed per use case | Reduces schedule inference ability |
| Vendor | All raw events | Aggregate metrics/minimized fields per valid decision | Limits third-party exposure |
| Retention | Store indefinitely for analytics | Schedule per data class and approved purpose | Limits excess data and disposal obligations |
| Choice | UI toggle unlinked to backend | Trusted choice state + suppression at collector and consumer | Prevents out-of-policy collection from old clients |
| Profiling | Recommendation score could be used to evaluate learners | Restrict purpose, review impact, and enable correction/feedback | Prevents use beyond intended purpose |
| Tenant | Single shared dataset without clear tenant controls | Tenant-aware access/queries/tests | Reduces cross-tenant disclosure |
| Backup/restore | Only say "delete from DB" | Restore reconciliation and expiry per policy | Prevents data resurrection |

**These options are illustrative decisions**, not legal conclusions that a specific personalization model is always valid. A real PIA must further evaluate affected groups, usage context, obligations, and actual evidence.

### 12.3. Risk-to-control-to-evidence mapping

| Risk | Control | Test/evaluation | Evidence | Illustrative status |
|---|---|---|---|---|
| `PRIV-01`: unneeded GPS | Drop GPS from SDK, server-side allowlist | Inspect emitted/ingested fields | SDK config, payload test | `VERIFY_PENDING` |
| `PRIV-02`: re-identification | Pseudonymization + access limits | Linkability review, join key access | Key mapping policy, query tests | `PARTIAL` |
| `PRIV-03`: choice ignored | Privacy gate on server and consumer | Disabled/changed-choice negative tests | CI results, event traces | `NOT_TESTED` |
| `PRIV-04`: vendor secondary use | Minimize outbound schema + review | Data contract tests and vendor assessment | Contracts, outbound audit | `INCONCLUSIVE` |
| `PRIV-05`: adverse profiling | Purpose restriction, transparency, feedback workflow | UX/decision impact review | Design rationale, sampled findings | `REVIEW_REQUIRED` |
| `PRIV-06`: cross-tenant | Tenant-aware authorization | Cross-tenant data/aggregation tests | SQL/policy review, integration report | `NOT_TESTED` |
| `PRIV-07`: insufficient deletion | Retention, delete propagation, restore guards | Request/deletion/restore tests | Ledger, expiry/restore evidence | `PARTIAL` |
| `PRIV-08`: logs contain raw queries | Field redaction, log schema control | Inspect logs, trace/redaction tests | Logging config, safe sample | `VERIFY_PENDING` |

There is no basis to mark the PIA `APPROVED` for the whole scope from this table: many controls are still planned and high privacy risks lack evidence. **This is the exact value of a PIA:** surfacing unsubstantiated decisions before release.

## 13. Privacy choice and purpose enforcement in systems

Policies on choice/consent/objection depend on the activity and obligations. However, once an organization determines **a choice must govern a processing activity**, enforcement must reside at **trusted processing points**, not only on the frontend.

### 13.1. Processing cycle of a choice

```mermaid
sequenceDiagram
    participant U as User
    participant UI as App UI
    participant P as Trusted Preference Store
    participant C as Event Collector
    participant Q as Queue / Worker
    participant V as Vendor
    U->>UI: Change choice via provided function
    UI->>P: Update request after authentication
    P->>P: Check permissions, purpose, timestamp/version
    P-->>UI: Decision status
    C->>P: Read policy/choice when processing event
    alt Not permitted for purpose
        C-->>UI: Do not send event to relevant pipeline
    else Eligible per policy
        C->>Q: Minimal event
        Q->>P: Re-check when required/time-skewed
        Q->>V: Send only approved data fields
    end
```

This is a **conceptual diagram**, not prescribing that all cases require consent. In real implementation, account for **cache TTLs, event ordering, when choice takes effect, previously transferred data, and historical data obligations**.

### 13.2. Common failures

- Frontend unchecks box yet SDK still emits events.
- Legacy client without new UI still sends full raw payloads.
- Backend trusts `choice=true` from request instead of an authoritative source.
- Worker processes old messages after the user updates their choice.
- Events serving purpose A are reused for purpose B without a new decision.
- Vendor receives raw data even though contract/internal policy only permits aggregates.
- System fails to version notices/choices, making state at processing time hard to prove.

**Do not use a single `consented` boolean to represent all purposes and processing types.** Depending on obligations, choices or permissions may be needed per purpose, data category, timeframe, region/subject, and change history.

## 14. Java 17 example: PIA-driven analytics event gate

This **illustrates a technical privacy control** derived from a PIA, not a legality evaluation library. The example assumes **personalized analytics requires an allowing choice under product policy**; determining whether that processing basis is valid is not decided by a Java function.

Input `TrustedContext` must be built from **server-verified sources**, never taken verbatim from client payloads. The gate permits only events **designed to be necessary**, matching tenant/purpose, containing no data types excluded by the PIA.

```java
import java.util.Objects;

enum EventCategory {
    PSEUDONYMOUS_LESSON_USAGE,
    PRECISE_LOCATION,
    RAW_SEARCH_TEXT
}

enum ProcessingChoice {
    ALLOWED,
    DENIED,
    UNKNOWN
}

enum CollectionDecision {
    PERMIT,
    DENY,
    REVIEW_REQUIRED
}

record TrustedContext(
        String authenticatedTenant,
        String approvedPurpose,
        boolean purposeReviewed,
        boolean retentionConfigured,
        boolean noticeAligned,
        ProcessingChoice choice) {}

record CandidateEvent(
        String serverValidatedTenant,
        String requestedPurpose,
        EventCategory category,
        boolean necessaryForPurpose) {}

final class PrivacyEventGate {
    private PrivacyEventGate() {}

    static CollectionDecision decide(
            TrustedContext context,
            CandidateEvent event) {

        if (context == null || event == null
                || context.choice() == null
                || event.category() == null
                || context.authenticatedTenant() == null
                || context.authenticatedTenant().isBlank()
                || context.approvedPurpose() == null
                || context.approvedPurpose().isBlank()) {
            return CollectionDecision.REVIEW_REQUIRED;
        }

        // Inputs must be server-processed; never take tenant from client.
        if (!Objects.equals(
                    context.authenticatedTenant(),
                    event.serverValidatedTenant())
                || !Objects.equals(
                    context.approvedPurpose(), event.requestedPurpose())
                || !"lesson-personalization".equals(
                    context.approvedPurpose())) {
            return CollectionDecision.DENY;
        }

        if (!context.purposeReviewed()
                || !context.retentionConfigured()
                || !context.noticeAligned()
                || !event.necessaryForPurpose()) {
            return CollectionDecision.DENY;
        }

        // Fields excluded from PIA scope must not proceed.
        if (event.category() == EventCategory.PRECISE_LOCATION
                || event.category() == EventCategory.RAW_SEARCH_TEXT) {
            return CollectionDecision.DENY;
        }

        if (context.choice() == ProcessingChoice.DENIED) {
            return CollectionDecision.DENY;
        }
        if (context.choice() == ProcessingChoice.UNKNOWN) {
            return CollectionDecision.REVIEW_REQUIRED;
        }

        return event.category()
                == EventCategory.PSEUDONYMOUS_LESSON_USAGE
                ? CollectionDecision.PERMIT
                : CollectionDecision.DENY;
    }
}
```

**Important boundaries of this example:**

- `REVIEW_REQUIRED` must be handled with **fail-safe behavior**; it is **not** a decision to keep emitting events.
- `purposeReviewed` and `noticeAligned` are merely flags from a verified workflow, **not self-proving valid processing**.
- `choice` must come from a trusted source with version and timestamp; never use client-supplied `choice=ALLOWED`.
- `PSEUDONYMOUS_LESSON_USAGE` can still be personal data if linkable to a person.
- This gate **does not perform** cryptographic protection, data subject rights, vendor governance, deletion, linkability assessment, or fairness checks.
- Matching `context.authenticatedTenant` and `event.serverValidatedTenant` **does not prove** identity/job/tenant was verified if their upstream source is untrusted.
- Even when code runs properly, inspect SDK/clients, queues, direct ingestion, backfills, batch imports, and outbound vendor paths to prevent bypasses.

### JUnit 5: testing non-compliant cases

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PrivacyEventGateTest {
    private static TrustedContext allowedContext() {
        return new TrustedContext(
                "tenant-A", "lesson-personalization",
                true, true, true, ProcessingChoice.ALLOWED);
    }

    private static CandidateEvent minimalEvent() {
        return new CandidateEvent(
                "tenant-A", "lesson-personalization",
                EventCategory.PSEUDONYMOUS_LESSON_USAGE, true);
    }

    @Test
    void allowsOnlyApprovedMinimalPurposeEvent() {
        assertEquals(CollectionDecision.PERMIT,
                PrivacyEventGate.decide(
                        allowedContext(), minimalEvent()));
    }

    @Test
    void deniesPreciseLocationEvenWhenChoiceAllows() {
        var location = new CandidateEvent(
                "tenant-A", "lesson-personalization",
                EventCategory.PRECISE_LOCATION, true);
        assertEquals(CollectionDecision.DENY,
                PrivacyEventGate.decide(allowedContext(), location));
    }

    @Test
    void deniesCrossTenantInput() {
        var otherTenant = new CandidateEvent(
                "tenant-B", "lesson-personalization",
                EventCategory.PSEUDONYMOUS_LESSON_USAGE, true);
        assertEquals(CollectionDecision.DENY,
                PrivacyEventGate.decide(allowedContext(), otherTenant));
    }

    @Test
    void deniesSecondaryPurpose() {
        var marketing = new CandidateEvent(
                "tenant-A", "ad-targeting",
                EventCategory.PSEUDONYMOUS_LESSON_USAGE, true);
        assertEquals(CollectionDecision.DENY,
                PrivacyEventGate.decide(allowedContext(), marketing));
    }

    @Test
    void refusesDeniedOrUnknownChoice() {
        var denied = new TrustedContext(
                "tenant-A", "lesson-personalization",
                true, true, true, ProcessingChoice.DENIED);
        var unknown = new TrustedContext(
                "tenant-A", "lesson-personalization",
                true, true, true, ProcessingChoice.UNKNOWN);

        assertEquals(CollectionDecision.DENY,
                PrivacyEventGate.decide(denied, minimalEvent()));
        assertEquals(CollectionDecision.REVIEW_REQUIRED,
                PrivacyEventGate.decide(unknown, minimalEvent()));
    }

    @Test
    void deniesWhenRetentionOrNecessityIsMissing() {
        var missingRetention = new TrustedContext(
                "tenant-A", "lesson-personalization",
                true, false, true, ProcessingChoice.ALLOWED);
        var unnecessary = new CandidateEvent(
                "tenant-A", "lesson-personalization",
                EventCategory.PSEUDONYMOUS_LESSON_USAGE, false);

        assertEquals(CollectionDecision.DENY,
                PrivacyEventGate.decide(
                        missingRetention, minimalEvent()));
        assertEquals(CollectionDecision.DENY,
                PrivacyEventGate.decide(
                        allowedContext(), unnecessary));
    }

    @Test
    void requiresContextAndKnownChoice() {
        assertEquals(CollectionDecision.REVIEW_REQUIRED,
                PrivacyEventGate.decide(null, minimalEvent()));
        assertEquals(CollectionDecision.REVIEW_REQUIRED,
                PrivacyEventGate.decide(allowedContext(), null));
    }
}
```

Unit tests only prove **the logic written in the demo**. Ensuring real processing matches the PIA requires **integration/end-to-end tests** covering choice sources, SDK payloads, queues/backfills, vendor data contracts, retention, notices, databases, and bypass paths. Never mark `PIA PASSED` simply because seven unit tests are green.

## 15. Test plan for privacy controls

A PIA delivers value when each key mitigation has **empirical criteria or an assessment method**.

| Test ID | Risk/requirement | Scenario | Expected outcome |
|---|---|---|---|
| `TEST-PIA-01` | Minimization | Client has GPS, yet SDK/collector configured for lesson recommendations | Exact location not sent/ingested |
| `TEST-PIA-02` | Data overcollection | Old client sends field outside allowlist | Server rejects/strips unauthorized field, not stored in logs |
| `TEST-PIA-03` | Purpose limitation | Event sent with unapproved new purpose | Not reused/forwarded against policy |
| `TEST-PIA-04` | Choice handling | User changes state confirmed per policy | Relevant processing steps respect new state |
| `TEST-PIA-05` | Choice provenance | Payload self-reports `allowed=true` while trusted source denies | No processing privilege escalation |
| `TEST-PIA-06` | Event replay | Old event processed by consumer after scope/choice changes | Handled per effective-time rule, not blindly using old rule |
| `TEST-PIA-07` | Tenant isolation | Tenant A user/worker queries Tenant B charts | Denied; no data or distinguishing aggregate leaked |
| `TEST-PIA-08` | Third-party sharing | SDK/vendor outbound request generated | Only approved fields and purpose; no raw queries |
| `TEST-PIA-09` | Retention | Event expires with no valid hold | Handled per policy and active copies verified |
| `TEST-PIA-10` | Deletion propagation | Valid deletion request applied to warehouse/index | In-scope portion deleted/handled; per-target status tracked |
| `TEST-PIA-11` | Restore/backups | Restore backup containing disposed records | Does not re-serve deleted data out of policy |
| `TEST-PIA-12` | Access/correction | User submits request about their data | Authenticated, located, and handled per obligations |
| `TEST-PIA-13` | Profiling harm | Incomplete/wrong data leads to adverse recommendation | Restriction, review/feedback, or correction mechanism works as designed |
| `TEST-PIA-14` | Transparency | UI/notice does not match active SDK purposes | Release guard catches mismatch, not silently ignored |
| `TEST-PIA-15` | Data leakage | Logs, metrics, traces hold unnecessary search queries or stable IDs | Redaction/minimization and retention applied |
| `TEST-PIA-16` | Vendor change | Vendor enables new tracking field or subprocessor | Change review and PIA trigger before expanding scope |
| `TEST-PIA-17` | Group inference | Statistics for a tiny cohort | Aggregation/query limits applied per risk assessment |
| `TEST-PIA-18` | Authorization of deletion | Caller requests deleting another person/tenant's data | Denied before causing side effects |
| `TEST-PIA-19` | Purpose policy failure | Preference store/policy service fails | Safe behavior per design, no fail-open for sensitive processing |
| `TEST-PIA-20` | Evidence provenance | Test ran on old version before deploying new schema | Evidence flagged for reassessment, not auto-marked VERIFIED |

**A test plan does not replace analyzing impact on people.** Risks like discrimination, chilling effects, or misinference may require **contextual research, model output checks, consultation, process reviews, and monitoring**, which cannot be solved solely by a unit test.

## 16. Protecting data subject rights in practice

Depending on obligations and context, individuals may have **rights or request mechanisms** regarding information, access, correction, deletion, processing restriction, objection, portability, or automated decisions. Not every right applies identically to every data type, country, and processing basis.

A PIA must identify **which rights apply** and **how the system must enforce them**.

### 16.1. Example data request workflow

```mermaid
flowchart TD
    A["User submits privacy request"] --> B["Verify auth / authority & request type"]
    B --> C["Identify scope, systems, data classes"]
    C --> D["Check basis, exceptions, legal holds, and applicable deadlines"]
    D --> E{"Processable per criteria?"}
    E -- "Needs info" --> F["Controlled info request / escalation"]
    E -- "Yes" --> G["Route to data/application owners"]
    G --> H["Execute access/correction/deletion/restriction"]
    H --> I["Verify each target, logs, backup/partner status"]
    I --> J["Scoped response and evidence"]
    F --> D
```

Points to verify:

- **Do not leak data** to impersonators submitting access requests.
- Can **locate data** even across devices, tenants, or changed IDs.
- Define **request scope**, avoiding accidental deletion of others' data or data required to be retained validly.
- Track **partners/processors** and responsibility splits.
- Prevent data restored from backups from returning to service out of scope.
- User communication and explanations must reflect **accurate processing status**, never promising "all copies deleted immediately" when exceptions exist.

### 16.2. Usability of choices

If policy or obligations require a choice, the PIA must examine whether users can **understand and exercise** that choice. A hard-to-find settings page, misleading wording, or withdrawal available on only one platform can undermine control effectiveness.

UX/flow testing provides supporting evidence for privacy assurance alongside backend tests.

## 17. Third parties, processors, and data transfers

Data flows to SaaS, analytics providers, cloud processors, or research partners can change privacy impact even when data is encrypted in transit.

### 17.1. Questions to review

- Who is the recipient, and what are their roles and responsibilities **under actual relationship and applicable regulations**?
- Which fields and data classes do they receive, and **for what purpose**?
- Do they use data for advertising, improving their own models, or sharing onward with subprocessors?
- Are there storage or access flows from **another jurisdiction** requiring extra conditions?
- What are retention periods, deletion mechanisms, and individual request handling?
- Are there audit rights, security controls, incident notifications, and a shared responsibility model?
- Upon contract termination, is there evidence of data return/disposal per agreement?
- If the vendor updates SDKs/subprocessors/API schemas, does the PIA trigger a reassessment?

### 17.2. Sample vendor flow table

| Vendor/flow | Data sent | Approved purpose | Control | Evidence |
|---|---|---|---|---|
| `analytics-provider-A` | Aggregate metrics, no raw queries | Lesson effectiveness stats | Schema allowlist, agreement, access restrictions | Contract/version, outbound capture, provider review |
| `cloud-storage-B` | Export/backup files by tenant | Storage/DR | IAM, encryption, retention, deletion | Config, access tests, lifecycle/restore tests |
| `notification-provider-C` | Recipient address and minimal message content | Send notifications per feature | Field minimization and delivery policy | API contract, send logs, deletion policy |

This is only a structural example, not verifying any specific provider operates properly. **A signed contract is evidence of commitment**, not proof every log, subprocessor, or deletion request was actually handled appropriately.

## 18. PIA for AI, profiling, and automated decisions

Machine learning applications can create **privacy impacts** not directly visible from a data schema.

For example, a recommendation model scores "learner lacks motivation" based on login frequency. If the output is forwarded to managers and used to decide program eligibility, **purpose and consequences have changed**.

### Additional PIA questions

1. **Model inputs:** is there private or inferred data unknown to the subject?
2. **Training data lineage:** where did data come from, reused under which basis/purpose?
3. **Inference:** does the model infer sensitive attributes from seemingly non-sensitive data?
4. **Output use:** do outputs lead to decisions affecting individuals; who is authorized to use them?
5. **Bias/error:** which groups face disproportionate risk when data is missing or wrong?
6. **Explainability/contestation:** are mechanisms for explanation, correction, review, or feedback available per applicable criteria?
7. **Model memorization/re-identification:** can the model leak training dataset information?
8. **Deletion/update:** how do source-data change requests affect derived data, features, and model artifacts?
9. **Vendor/model provider:** are inputs/outputs used for secondary purposes or retained out of scope?
10. **Monitoring:** when model/version/purpose changes, who reassesses impact pathways?

**Never assert that anonymizing `userId` eliminates privacy risk in a model.** Risks involve content/inference, linkability, output recipients, and decision context.

Depending on use case, a PIA may need to integrate **fairness/algorithmic impact assessments**, threat modeling, data governance, and human oversight; do not force one privacy form to replace all relevant assessment methods.

## 19. Claim – Argument – Evidence for a PIA

A good PIA lays the foundation for an **assurance case**, in which assertions are backed by arguments and evidence.

| Component | Illustration for personalization feature |
|---|---|
| **Claim** | Within the evaluated scope/release, the event collection flow for lesson recommendations processes only reviewed fields, applies appropriate choices, and restricts access by tenant |
| **Argument** | Purpose/necessity were reviewed; schema allowlists control ingress; server gates use trusted choices; worker/vendor paths have controls; retention and rights workflows are deployed |
| **Governance evidence** | PIA version, risk register, Privacy/Legal review, alternatives decision, reviewer/approval record |
| **Implementation evidence** | SDK/schema diffs, collector policies, warehouse IAM, vendor contracts, retention configs |
| **Testing evidence** | Negative payload/choice/cross-tenant tests, deletion/restore tests, release-linked CI |
| **Operational evidence** | Actual event schemas, IAM/access records, change alerts, requests, retention jobs, incidents |
| **Assumptions** | Complete inventory, accurate choice store/IdP, vendor fulfills committed responsibilities |
| **Limitations** | One legacy mobile SDK untested, one vendor subprocessor unverified, model artifacts need further review |
| **Conclusion** | Pass/fail/insufficient evidence within scope; do not generalize to all purposes or products |

**Claim – Argument – Evidence (CAE)** helps assessors answer "What exactly does this evidence prove?". For example, the `PrivacyEventGate` unit test supports field-blocking logic, yet **does not prove** production SDKs stopped collecting GPS, vendors do not receive raw queries, or profiling is legitimate.

### 19.1. Design, implementation, and operating effectiveness

| Level | Question | Evidence examples |
|---|---|---|
| **Design effectiveness** | If executed properly, do controls mitigate identified impact pathways? | PIA rationale, data flows, necessity/alternative analysis, architecture |
| **Implementation effectiveness** | Are controls present on the exact collection, storage, sharing, deletion, and UI paths? | Code/configs, API/schema tests, UX review, deployments |
| **Operating effectiveness** | During the period, did purpose/choice/retention/vendor flows operate properly and consistently? | Event samples, access logs, rights cases, lifecycle jobs, audit records |
| **Remediation effectiveness** | After a finding, were root cause and legacy bypass paths fixed? | Root-cause review, regression tests, production verification |

**Signed PIA ≠ operating privacy assurance.** Conversely, green security tests do not prove processing purpose and user rights were evaluated.

## 20. Illustrative PIA record in YAML

The following example is a **learning data sample**, not a legal report or real evidence. `PENDING` fields and placeholders must remain until verified from authoritative sources.

```yaml
pia_id: "PIA-LEARNING-004"
module: "SECURITY_SECURITY_ASSURANCE"
title: "Personalized learning recommendations"
status: "IN_PROGRESS"
assessment:
  version: "1.0-draft"
  scope: "recommendation event flow"
  environment: "production"
  proposed_release: "<build-or-release-id>"
  screening:
    required_by_internal_policy: true
    legal_threshold_review: "PENDING"
    rationale: "Profiling, cross-system data flows, third-party analytics"
  purpose:
    id: "lesson-personalization"
    description: "Recommend next lessons based on limited learning history"
    approved: "PENDING"
    necessity_review_ref: "<alternatives-and-minimization-record>"
  processing_basis:
    source_of_authority: "<privacy-legal-review-reference>"
    outcome: "PENDING"
    relevant_rights_and_choices: "<applicable-requirements>"
data_subjects:
  - "Learners"
  - "Potentially vulnerable learners in some programs"
data_inventory:
  included:
    - "pseudonymous learner reference"
    - "lesson interaction category"
  rejected_pending_reassessment:
    - "precise GPS location"
    - "raw search query in analytics"
  derived:
    - "recommendation feature vector"
    - "lesson recommendation output"
flows:
  internal: ["learning-api", "event-collector", "event-queue",
             "warehouse", "recommendation-engine", "backups"]
  external: ["<approved-analytics-provider-or-none>"]
  cross_border_review: "PENDING"
retention:
  data_class_schedule_ref: "<approved-schedule>"
  deletion_propagation_test: "<test-or-pending>"
  restore_reconciliation: "<test-or-pending>"
risks:
  - id: "PRIV-01"
    impact: "Unnecessary precise location collection"
    inherent: "HIGH"
    mitigation: "Remove from SDK and ingestion schema"
    verification: "PENDING"
  - id: "PRIV-03"
    impact: "Processing continues after applicable choice change"
    inherent: "HIGH"
    mitigation: "Trusted choice gate and propagation"
    verification: "PENDING"
  - id: "PRIV-04"
    impact: "Unexpected third-party secondary use"
    inherent: "HIGH"
    mitigation: "Minimized export and vendor governance"
    verification: "PENDING"
consultation:
  product: "<product-owner>"
  engineering: "<engineering-owner>"
  security: "<appsec-reviewer>"
  privacy_legal: "<authorized-reviewer>"
  affected_people_feedback: "<when-applicable-or-not-performed-reason>"
control_evidence:
  - control_id: "CTRL-PIA-MINIMIZE"
    tests: ["TEST-PIA-01", "TEST-PIA-02"]
    evidence_refs: ["<sdk-and-schema-test-report>"]
    assessment_result: "NOT_TESTED"
  - control_id: "CTRL-PIA-CHOICE"
    tests: ["TEST-PIA-04", "TEST-PIA-05"]
    evidence_refs: ["<release-linked-integration-report>"]
    assessment_result: "NOT_TESTED"
open_findings:
  - "<finding-or-none>"
residual_risk:
  state: "NOT_ASSESSED"
  owner: "<authorized-risk-owner>"
decision:
  status: "PENDING"
  approver: "<authorized-privacy-decision-maker>"
  conditions: ["Review high-impact profiling and vendor flow"]
reassessment_triggers:
  - "New event field, SDK or processing purpose"
  - "New vendor or cross-border path"
  - "Model, retention, user choice or data rights change"
  - "Incident, complaint, audit finding or material risk change"
```

**The value of the record lies in traceability:** risk IDs link requirements, controls, tests, implementations, and evidence. A `NOT_TESTED` status must not be replaced by `PASS` merely because the owner wrote a solution in the architecture.

Never store unnecessary raw personal data, tokens, secrets, or sensitive event copies inside a PIA report. Use **controlled references** to primary evidence with appropriate retention policies and access permissions.

## 21. Findings, remediation, and residual privacy risk decisions

A PIA can uncover gaps before release or during operations. Statuses must be clearly documented to avoid equating **fixed on paper** with **proven effective**.

### 21.1. Sample finding: purpose gate not enforced on queue consumer

| Component | Hypothetical situation |
|---|---|
| **Finding ID** | `FND-PIA-004` |
| **Criteria** | `REQ-PRIV-03`: all in-scope personalization paths must handle choices per approved policy |
| **Condition** | Collector checks choice, yet `analytics-worker` continues processing old events after choice changes, lacking effective-time rules |
| **Evidence** | Code review, replay tests, and preference store records in an authorized environment |
| **Impact** | Users may continue being analyzed beyond applicable choice scope |
| **Root cause to verify** | Policy placed only at ingress, missing backfill/replay behavior |
| **Owner** | Analytics team with Privacy/Platform |
| **Immediate treatment** | Temporarily restrict relevant processing path if warranted by risk assessment |
| **Remediation** | Design choice version/effective-time, consumer policy, ledger, and replay tests |
| **Verification** | Integration tests before/after state change, deployment evidence, ensuring no out-of-scope output |
| **Residual risk** | Previously shared events, vendors/backups may need separate review |

**Never conclude "fixed" when a ticket moves to `DONE`.** Confirm source code, configs, and pipelines changed in the relevant environment/release and tests prove out-of-scope behavior is gone.

### 21.2. When immediate mitigation is not possible

Some solutions may require **deferring deployment, reducing scope, using workarounds, or dropping features** if residual impact is unacceptable. Where an organization has a risk acceptance process, decisions must distinguish:

- Which risks are accepted by an authorized person and under what conditions?
- Which obligations **cannot be waived** by internal approval?
- Are additional consultations or special approval steps needed under the applicable regime?
- Timeframes, compensating measures, and reassessment triggers?
- Is the product permitted to deploy **in full or only within a restricted scope**?

A risk acceptance decision **does not make an unlawful processing activity lawful**, nor turn missing evidence into `PASS`.

## 22. Evidence quality and auditing a PIA

Auditors need to examine both the **PIA process** and the **controls required by the PIA**.

### 22.1. Checking population completeness

If a program had 24 new processing activities during the period, do not just read the 8 created PIA reports. First reconcile **product change records, data catalogs, new vendors, SDK schema changes, new analytics pipelines, and incidents** to find activities that should have been screened yet are missing.

Existing reports **do not automatically represent all in-scope processing activities**.

### 22.2. Evaluating quality of evidence

| Attribute | Audit question | Usable evidence |
|---|---|---|
| **Relevance** | Do tests check the exact purpose/impact path? | Requirement-to-test map, negative tests |
| **Completeness** | Are SDKs, APIs, queues, warehouses, vendors, and backups covered? | Inventory, DFD, integration coverage |
| **Provenance** | Who/which tool generated evidence, on which release? | PR/release ID, CI report, reviewer record |
| **Integrity** | Could evidence be altered or samples omitted undetected? | Access controls, immutable audit, source reconciliation |
| **Freshness** | Does it still apply after SDK/vendor/schema/policy changes? | Change logs, evidence validity policy |
| **Independence** | Was independent review properly organized where needed? | Assessor role, approval separation |
| **Privacy of evidence** | Did evidence collection cause extra PII exposure? | Redaction, synthetic test data, retention |
| **Limitations** | Does the report clearly state untested areas and residual risk? | Open gaps, assumptions, signed conclusion |

### 22.3. Sampling and conclusions

Suppose an auditor selects 10 PIAs out of 18 completed PIAs and finds 2 lacking vendor data-flow evidence. What is certain from the selected set is **2/10 inspected PIAs lacked that evidence**. Do not extrapolate an error rate across all 18 without an appropriate statistical sampling methodology.

More importantly, if there are changes **never screened**, sampling solely from existing PIA reports will miss them. Run a **population completeness test** before claiming the program works well.

### 22.4. Distinguishing documentary evidence from behavioral evidence

- A **privacy notice** shows notification text was drafted; it does not prove the SDK only collects that content.
- A **vendor agreement** shows commitments/terms; it does not prove every data export request matches the schema.
- A **unit test** shows a logic function works; it does not prove production workers invoke it on all processing paths.
- A **deletion ticket** shows work was requested; it does not prove data in indices, backups, or providers was handled.
- A **PIA approval** shows a documented governance decision; it does not prove all controls operated effectively during the period.

## 23. Metrics for a PIA program

Metrics should improve **discovery of processing activities, assessment quality, mitigation completion, and operational effectiveness**, never turned into a "% privacy safe" score.

| Metric | Calculation/meaning | Caveat |
|---|---|---|
| **Screening coverage** | Screened processing changes / in-scope processing changes | Requires accurate source inventory |
| **Required PIA completion** | Mandatory/internally required PIAs completed per criteria / required PIAs | Completing documents differs from verified controls |
| **Critical mitigation verification** | Key measures tested with evidence / key measures needing verification | Test relevance and freshness must be reviewed |
| **Open high-impact risks** | High-impact risk scenarios still lacking treatment/decision | Do not equate one high risk with many low ones |
| **Evidence freshness** | Evidence matching version/period per policy / required evidence | Does not speak for control effectiveness |
| **Change-to-reassessment latency** | Time from processing change to appropriate PIA evaluation | Only measures coordination speed |
| **Rights workflow verification** | In-scope requests with outcomes/verification per criteria | Must examine exceptions, obligations, and scope |
| **Vendor flow coverage** | Outbound flows with owner/purpose/evidence / all in-scope outbound flows | Third-party inventory may be incomplete |
| **Data minimization findings** | Number of fields/paths processed beyond purpose or lacking rationale | Must categorize impact level |
| **Repeat privacy incidents/findings** | Errors recurring after remediation | Used for root-cause analysis, not just counting incidents |

As a **hypothetical** example, a quarter logs **24 processing changes** needing screening, screens **18**, so coverage = **18/24 = 75%**. Among those, **8 activities required in-depth PIAs**, and **6 PIAs completed per verification criteria**, so completion = **6/8 = 75%**. Both ratios are 75% yet have **different denominators, meanings, and assurance levels**.

Never report "privacy is 75% safe". Moreover, if the 6 unscreened changes involve biometrics or vulnerable groups, the program may have material gaps even if aggregate metrics look acceptable.

## 24. Governance and PIA responsibilities

| Role | Practical responsibilities |
|---|---|
| **Product/process owner** | State purpose/benefit, define processing scope, and decide business alternatives |
| **Data owner** | Define data classes, sources, recipients, retention, and intended uses |
| **Engineering/architect** | Map data flows, design controls, version schemas, implement, and collect evidence |
| **Privacy/DPO or equivalent role where applicable** | Advise on obligations, PIA methodology, privacy risks, conditions, and escalation |
| **Legal/Compliance** | Review processing basis, regional/contractual obligations, consultation duties, or restrictions |
| **AppSec/Security** | Threat modeling, security controls, negative tests, incidents, and technical assurance |
| **Vendor/Procurement owner** | Due diligence, data contracts, subprocessor/transfer changes, and verification |
| **Operations/Data platform** | Warehouse/backup/log/retention/rights workflows, monitoring, lifecycle evidence |
| **Risk owner / accountable decision-maker** | Decide within authority, approve treatment/residual risk, deployment conditions |
| **Auditor/independent assessor** | Evaluate quality of scope, methods, evidence, and effectiveness per mandate |

**The party proposing data processing must not unilaterally define all criteria, approve all residual risks, and declare the audit passed** when policy requires independent review.

### 24.1. PIA is a cross-functional activity

Privacy cannot be handed entirely to "legal writing documents", nor left to a single backend developer checking encryption. It requires input from **those who understand purpose, individual impacts, technical flows, access permissions, vendors, and verification**.

### 24.2. Versioning and decision management

A PIA record should include `pia_id`, `revision`, `scope`, `release`, `processing purpose`, `data classes`, `risk_ids`, `control_ids`, `finding_ids`, `decision`, `approver`, `reviewed_at`, and **update triggers**.

Do not overwrite history: you must know **at release-X**, under which scope/version the PIA was decided and how it differs from release-Y.

## 25. Continuous privacy assurance in SDLC and operations

A PIA holds lasting value only when assumptions and controls are embedded into **software changes, data governance, and operations**.

### 25.1. Integrating PIA with DevSecOps

| Stage | PIA-related activity | Evidence |
|---|---|---|
| **Product discovery** | Purpose, affected groups, screening, alternative evaluation | Proposal, screening decision, assumptions |
| **Design/threat modeling** | Data-flow inventory, privacy impact scenarios, controls | DFD, draft PIA, data minimization decisions |
| **PR/code review** | Changes to schemas, SDKs, telemetry, purpose tags, choice gates | PRs, linked PIA/risk IDs, diff reviews |
| **CI/test** | Schema allowlists, authorization, privacy gates, retention/rights tests | Unit/integration test reports per commit |
| **Vendor changes** | Audit processors, fields, transfers, and contracts | Vendor assessments, schema/endpoint inspections |
| **Release** | Verify mitigations, open findings, scoped decision | Release gate, PIA approval/conditions |
| **Production** | Monitor schema drift, rights requests, vendor flows, retention, errors | Minimized logs, IAM records, job evidence |
| **Incident / complaint** | Reassess impact, notify/escalate when needed, fix root cause | Finding/IR reports and verified retests |
| **Major change** | Re-screen/re-open PIA when purpose/data/model/scope changes | New PIA revision, delta, and decision |

### 25.2. Reassessment triggers

- SDK or backend begins collecting a **new field**.
- Adding a processing **purpose** or data recipient.
- Changing design of **profiling, AI models, scoring, or automated actions**.
- Changing notices, choices, user rights, or retention/deletion workflows.
- Adding tenants, vulnerable groups, environments, or processing countries.
- Vendor introduces new subprocessors or changes processing terms.
- Incidents, complaints, audit findings, vulnerabilities, or evidence showing controls failed.
- Policies/obligation sources change or risk assumptions no longer hold.

A change may only need a **delta review**, yet must preserve linkage to the original PIA and update affected risks/controls/evidence.

### 25.3. Feedback loop

```mermaid
flowchart LR
    A["Change / new purpose / incident"] --> B["PIA screening or delta review"]
    B --> C["Data flows + risks to people"]
    C --> D["Mitigation + owners + decision"]
    D --> E["Implementation + tests"]
    E --> F["Evidence & privacy monitoring"]
    F --> G{"Assumptions and controls still valid?"}
    G -- "Yes within scope" --> H["Maintain conclusion"]
    G -- "No / insufficient" --> I["Finding, restrict, remediate, retest"]
    I --> B
    H --> A
```

## 26. Common misconceptions

| Misconception | Why it is wrong | Correct mindset |
|---|---|---|
| "Having HTTPS and encryption means privacy compliant." | Transport/storage security proves neither purpose, necessity, nor rights | Combine security and privacy assessments |
| "Without name/email, it is not personal data." | IDs, behaviors, or combined data can still identify | Assess linkability and re-identification |
| "PIA is only needed after the project finishes." | Fixing design after data is collected/shared is very hard | Start at discovery and review by delta |
| "One signed PIA form covers every release." | Scope and data flows can change | Versioning and continuous reassessment |
| "Having consent allows any processing." | Obligations and purpose scope still exist | Check processing basis and specific conditions |
| "Every activity requires consent." | Bases/conditions vary by regulatory regime and use case | Legal/Privacy review for each purpose |
| "Having a pseudonymous ID means completely anonymous." | Data joinability/link keys may still exist | Assess re-identifiability and access |
| "No hacker means no privacy risk." | Technically authorized processing can still be excessive or mispurposed | Assess impact on individuals |
| "An opt-out checkbox is enough." | Backend/workers/vendors may not enforce it | Test propagation, provenance, and failure modes |
| "Deleting from DB means deleted everywhere." | Indices, queues, logs, backups, vendors retain copies | Data lineage and disposal verification |
| "Vendor has a contract so all processing is right." | Contracts do not prove actual data flows | Outbound schema evidence and provider review |
| "PIA PASS because all unit tests are green." | Tests cover only written logic and chosen environments | CAE tied to purpose, controls, runtime evidence |
| "Risk acceptance makes unlawful processing lawful." | Internal decisions do not waive mandatory obligations | Escalation/decision under proper authority |
| "Reporting 100% screening means 100% safe." | Screening only triages workflows, proving no controls | Separate metrics and residual risk |
| "Data trained into a model no longer holds personal info." | Inference, memorization, and derived data risks may exist | Dedicated AI/privacy impact review |
| "PIA is solely Legal's job." | Needs inputs from product, engineering, security, and data | Evidence-backed cross-functional assessment |

## 27. Self-assessment case study exercise

A company runs a multi-tenant education app. Product wants to predict learners at risk of dropping out using login history, quiz scores, search contents, and **exact GPS**. Data will be sent to a vendor to train the model. Later, the feature plans to give a list of "high-risk learners" to instructors.

Current status:

- Engineering has a schema and TLS, yet has not proven GPS is necessary.
- Notice only says "analytics to improve experience"; omits detailed use cases and recipients.
- Frontend choice is not checked in `analytics-worker`.
- Model inference could be used to assign support or exclude learners from certain perks.
- Data in the warehouse persists longer than documented retention.
- Vendor will use some fields to "improve their service" without a bounded scope.
- CI only has unit tests for API authentication; no choice, purpose, or deletion tests.
- Reviewer proposes marking `PIA: APPROVED` because "data is encrypted".

**Carry out the following:**

1. Identify **processing purpose(s)**, affected groups, and data types needing review.
2. Draw the data flow from client to API, queue, warehouse, vendor, model output, and instructors.
3. Perform a **necessity/proportionality review** for GPS, raw search queries, grades, and vendor sharing.
4. List at least **six impact pathways** for learners: re-identification, misinference, discrimination, loss of control, out-of-purpose sharing, over-retention...
5. Write a **risk register** with inherent impact, mitigations, owners, and residual risks needing verification.
6. Propose controls for **purpose/choice enforcement, minimization, tenant isolation, vendor governance, retention, rights, and profiling oversight**.
7. Design **negative tests** for GPS payloads, `DENIED` choice, wrong tenant, event replay, and late deletion.
8. Create a scoped **Claim – Argument – Evidence assurance case**; specify missing evidence.
9. Issue an appropriate PIA conclusion right now: `APPROVED_FOR_SCOPE`, `REWORK_REQUIRED`, `BLOCKED`, or `INCONCLUSIVE`? Explain how to identify authorized approvers and obligations to check.
10. Define triggers to **reopen the PIA** if the vendor changes purpose or the model starts affecting decisions on learner benefits.

**Comparison hints:** TLS and authentication do not address whether GPS is necessary. Rather than collecting all fields and trying to protect them, compare options removing GPS, reducing data granularity, restricting vendor processing, and setting profiling controls. When processing bases/conditions remain undefined and many controls are unproven, do not grant unconditional `APPROVED`. Clearly document **affected people, potential detriment, and evidence scope**.

## 28. Privacy impact assessment execution checklist

- [ ] Identify **PIA ID, processing owner, scope, environment, release, and review trigger**.
- [ ] Perform **screening**; basis for needing/not needing in-depth PIA recorded and checked against applicable obligations.
- [ ] Processing purposes specific, with clear benefits and boundaries; avoid blanket labels like "improve experience".
- [ ] Identify **data subjects**, vulnerable groups, and purposes relating to each group.
- [ ] Inventory **data fields, derived data, identifiers, sources, recipients, environments**, and retention.
- [ ] Data-flow diagram includes SDKs, APIs, queues, batches, analytics, vendors, logs, backups, and dependent stores.
- [ ] Processing basis/conditions, notices, choices, and appropriate rights reviewed by Privacy/Legal.
- [ ] Necessity/proportionality and **less intrusive alternatives** compared with rationale.
- [ ] Do not assume pseudonymization, encryption, or consent solves all risks.
- [ ] Assess **impacts on individuals**, not just organizational costs/fines/reputational risk.
- [ ] Risk register describes causes, affected groups, impact pathways, severity/likelihood rationale, and residual risk.
- [ ] Mitigation controls link `risk_id → requirement_id → control_id → test_id → evidence_ref`.
- [ ] Owners/acceptance criteria exist for **minimization, purpose enforcement, choice, retention, deletion, tenant access, and vendor flows**.
- [ ] Where profiling/AI causes significant impact, also evaluate inference, fairness, error, outcome use, and review/feedback.
- [ ] Third parties, subprocessors, transfers, and contracts reviewed against actual scope/versions.
- [ ] Positive/negative tests exist for choice, purpose, GPS/raw data, tenants, replay, rights, deletion/restore, and fail-safes.
- [ ] Evidence tied to code/configs, pipelines, environments, timestamps, and releases; protected against PII leakage.
- [ ] Distinguish **design, implementation, operating, and remediation effectiveness**.
- [ ] Appropriate stakeholders consulted; significant feedback addressed or rationale documented.
- [ ] Findings/limitations never hidden; have owners, priorities, deadlines, remediation, and retests.
- [ ] Decision includes **authorized approver, status, conditions, and rationale**; risk acceptance does not override mandatory obligations.
- [ ] Reassessment triggers exist when purpose, fields, vendors, AI models, affected groups, regions, permissions, or retention change.
- [ ] Reporting separates **screening coverage, PIA completion, verified controls**; never converts into "% safe".
- [ ] Assurance claims conclude **only what has been proven within the exact scope and assessment period**.

**Takeaway:** **Privacy impact assessment** is a methodology to **understand and reduce the impact of data processing activities on people before and throughout the system lifecycle**. In `SECURITY_SECURITY_ASSURANCE`, PIA connects **processing purpose → data flows → necessity/proportionality → risks to individuals → privacy controls → assessment/evidence → decision → remediation → reassessment**. A PIA document only provides assurance value when its decisions are implemented, tested, and monitored within scope; therefore **"wrote a PIA" does not equal "proven privacy assurance"**.
