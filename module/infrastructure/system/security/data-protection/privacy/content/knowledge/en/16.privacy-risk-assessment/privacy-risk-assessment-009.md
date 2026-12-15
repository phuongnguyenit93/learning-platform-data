# Risk Matrix and Acceptance Levels

> **Chapter:** Privacy Risk Assessment  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose definition and data minimization to transparency, data subject rights, Privacy by Design, sharing governance, retention, deletion, and impact assessment.  
> **Focus:** How to build a **privacy risk matrix**, evaluate likelihood and impact on individuals, determine pre/post-control risk, treatment thresholds, and acceptance authority. Scores support decision-making; they do not replace legal requirements or deep impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Identify **privacy risks to data subjects** and distinguish them from organizational security, financial, reputational, or schedule risks.
2. Write risk scenarios containing **source/cause, processing event, affected groups, consequences, and evidence**.
3. Build **likelihood** and **severity/impact** scales sufficiently consistent for an organization.
4. Use a 5×5 matrix as a **screening tool**, understanding `likelihood × impact` calculation and cases requiring prioritization despite moderate products.
5. Distinguish **inherent risk**, **control effectiveness**, and **residual risk**; never lower scores simply because a control is written in a plan.
6. Define **acceptance thresholds, decision authority, release-blocking conditions, and reassessment timing**.
7. Choose risk treatments via **avoidance, mitigation, restricting/allocating contractual responsibility within proper bounds, or justified acceptance**, never using internal decisions to waive legal duties.
8. Build a risk register for a software feature, linking findings to **PIA/DPIA, data maps, threat modeling, data-rights testing, and post-deployment monitoring**.

## 1. Opening Scenario: “Medium Risk, Ready to Ship?”

A learning platform proposes collecting **precise GPS coordinates** every time learners open the app to determine time zones and personalize reminder times. The Product team notes:

- Capturing location is a convenient feature.
- Backend uses HTTPS and encrypts the database.
- Data exposure probability is low because system security is strong.
- Risk is rated “Medium” and release approval is requested.

Yet that rating misses fundamental questions:

- **Is precise GPS genuinely needed just to know time zones?** Learners can select their time zone or the app can read OS settings.
- Could precise location **infer home address, workplace, daily routines, or sensitive information**?
- Who is affected, including **children** or vulnerable groups?
- Is data sent to SDKs, analytics, logs, vendors, or retained in backups?
- Does risk arise only when hackers attack, or is **collection working exactly as designed** already a problem?
- Are proper legal basis/processing conditions and notices in place? If not, the organization cannot use an “acceptable risk score” to skip them.

An alternative design could use **user-selected time zones or OS time zones** without collecting GPS. This shows how sound privacy assessment can drive **design changes or dropping data**, rather than merely adding encryption.

> **Key takeaway:** A risk matrix is a vehicle for **prioritization, comparison, accountability, and tracking**. Accepting certain residual risks internally **does not legitimize** processing lacking legal basis, exceeding purpose, or violating data subject rights.

## 2. How Does Privacy Risk Differ from Security Risk and Business Risk?

### 2.1. Perspective of the Affected Person

Security risk typically starts with system confidentiality, integrity, and availability. Business risk may evaluate revenue, cost, legal, operational, or reputational loss. Privacy risk must also ask:

**“What consequences could this data processing cause for the rights, freedoms, and interests of the people whose data it is?”**

| Situation | Security/operational risk | Privacy risk to individuals |
| --- | --- | --- |
| Learning history leak | Loss of confidentiality, system incident | Others infer competence, health, preferences; stigma or lost opportunity. |
| Collecting GPS when only time zone needed | Possibly zero security flaw | Overcollection, routine tracking, sensitive place inference. |
| Ignoring consent withdrawal | Job/cached state bug | Data keeps getting used for a purpose the individual withdrew from within applicable scope. |
| Learning profiles public by default | May work strictly per spec | Learners do not anticipate disclosure of grades, certificates, or identity. |
| Data export returning wrong account | Authorization check bug | Exposes one person's data to another; impacts privacy. |
| Report format with overly small groups | Not an infrastructure attack | Learners can be re-identified from metric combinations. |

A strongly secured system can still create privacy risk through **inappropriate processing purposes, overcollection, lack of transparency, or unfair automated decisions**.

### 2.2. Do Not Score from the Angle of Corporate Fines

Separate risk registers can track fines, legal fees, or corporate reputation. Yet a **privacy risk matrix** must prioritize impacts on data subjects: loss of informational control, discrimination, financial loss, physical/psychological harm, lost opportunities, surveillance, or inability to exercise rights.

If a risk severely harms a small group while causing minimal loss to the company, never rate it “low” simply because **financial exposure** is low.

### 2.3. Breaching Duties Is Not a Matter of Risk Appetite

A matrix can score a situation, yet **mandatory conditions** must be checked separately: legal basis, purpose limitation, notice, individual rights, sharing/transfer rules, retention, and other obligations under applicable law. If unmet, fix compliance rather than signing “accept risk” and proceeding.

## 3. What Components Does a Complete Risk Description Need?

A good risk statement is not merely “Risk of data leak”.

Useful template:

> **Because of** [source/cause or condition] **during** [processing activity], [event] **may occur**, **leading to** [specific consequence] **for** [data subject group], **within** [scope, data, recipients].

### 3.1. Weak vs. Improved Examples

**Weak:** “Risk-01: Data privacy, high”.

**Clearer:** “Because `Analytics Service` emits progress events with `learner_id` to all consumers without purpose restrictions, a marketing consumer can join study data into ad profiles; learners may face unexpected tracking, loss of data control, and impacts from improper behavioral classification”.

**Weak:** “Risk-02: Could be hacked”.

**Clearer:** “If the quiz store does not enforce per-user authorization, outsiders can query other accounts' scores via guessable IDs; learners risk exposure of grades, evaluations, and study history”.

### 3.2. Minimum Information Checklist

| Component | Question |
| --- | --- |
| **Risk ID** | Does the risk have a stable ID to track across reviews? |
| **Processing activity** | Which specific purpose/processing activity creates the risk? |
| **Data subjects** | Who is affected: learners, children, instructors, employees, partners? |
| **Data categories** | Which direct, indirect, sensitive, inferred, or derived data? |
| **Threat/event** | What could happen, including when systems run as intended? |
| **Consequences** | Which individual rights/interests are affected and to what degree? |
| **Existing controls** | Which measures are **operating and verified**? |
| **Likelihood and severity** | What is the basis for rating likelihood and impact? |
| **Residual risk** | Post-control, what risk level remains? |
| **Owner and decision** | Who is accountable for treatment, who holds authority to conclude? |
| **Evidence and review trigger** | Test results, re-check milestones, what change triggers review? |

No need to place real personal data inside the risk register. Use data categories, flow diagrams, synthetic examples, and references to permissioned evidence.

## 4. Define Assessment Boundaries Before Scoring

A risk cannot be scored accurately without knowing **processing boundaries**.

### 4.1. Scope to Lock Down

1. **Purpose:** why does the organization want to process?
2. **Data:** which fields are needed, at what granularity, any inferred data?
3. **Subjects:** whose data is processed and which groups need extra protection?
4. **Operations:** collect, read, transform, analyze, share, store, delete, or decide?
5. **Systems:** client, gateway, service, broker, warehouse, cache, backup, vendor.
6. **Timeframe:** collection frequency, latency, retention, derived-data lifecycle.
7. **Legal conditions:** basis, choice, rights, and exceptions by jurisdiction.
8. **Outputs/consequences:** who views or uses outputs; how impactful are decisions?

### 4.2. Data Map Is the Starting Point

~~~mermaid
flowchart LR
    U["Learner"] --> APP["Web / Mobile"]
    APP --> API["Learning API"]
    API --> DB[("Learning Database")]
    API --> OUT["Event Outbox"]
    OUT --> BUS["Message Broker"]
    BUS --> ANA["Analytics Consumer"]
    BUS --> REC["Recommendation Consumer"]
    BUS --> NOTI["Notification Consumer"]
    ANA --> WH[("Warehouse")]
    REC --> CACHE[("Personalized Cache")]
    NOTI --> V["Email Provider"]
    APP -.-> SDK["Optional SDK"]
    DB --> BACKUP[("Backup")]
    WH -.-> RISK["Privacy Risk Assessment"]
    V -.-> RISK
    SDK -.-> RISK
~~~

The diagram shows **surfaces to question for risk**, without claiming every edge is permitted. Reconcile design against live payloads, consumers, vendors, and storage locations.

### 4.3. Assess “Normal” Operations Too

Security threat modeling asks what attackers can exploit. Privacy assessment must also ask:

- Does a personalization pipeline running **strictly as designed** build excessive profiles?
- Does a vendor processing data per contract yet with **undisclosed purposes** create impact?
- Does an unhacked dashboard letting staff view too much cause loss of control?
- Can a statistically accurate AI output produce **sensitive inferences** or unfairness to a group?

## 5. Categorizing Causes and Consequences to Avoid Blind Spots

### 5.1. Risk Situation Categories

| Category | Example |
| --- | --- |
| **Overcollection** | Collecting precise GPS when only time zone or region is needed. |
| **Unclear/expanded purpose** | Using security login logs for behavioral advertising. |
| **Lack of transparency** | Users unaware data transfers to an external platform. |
| **Ineffective choice** | Toggle OFF yet SDK keeps sending events. |
| **Data exposure/missing authz** | IDOR/API lets users access other learners' grades. |
| **Linkage and re-identification** | Joining time brackets, rare courses, and regions to identify individuals. |
| **Inaccurate data or flawed inference** | System rates learners “high risk” from incomplete data. |
| **Excessive retention** | Detailed logs, exports, or support info lack deletion mechanisms. |
| **Unfulfilled rights** | Deletion stops at main DB while warehouse/vendor keep processing. |
| **Data transfers/third parties** | New recipients hold unassessed purposes, permissions, and storage locations. |
| **Uncontrolled automated decisions** | Labeling affecting learning opportunities without proper review mechanisms. |
| **Recovery risks** | Backups restore deleted data or stale consent states. |

### 5.2. Categories of Consequences to Individuals

Multiple consequence dimensions can be recorded in parallel, not just one composite score:

- Loss of confidentiality, control, or exposure of private information.
- Tracking, surveillance, or classification beyond expectations.
- Harm to reputation, social relationships, or emotions.
- Financial loss, fraud, identity theft.
- Discrimination, exclusion from educational, career, or service opportunities.
- Impacts on personal safety, freedom of movement, or health.
- Inability to exercise rights, fix wrong data, or delete eligible data.
- Loss of autonomy facing automated decisions or unverifiable inferences.
- Prolonged impact because data was shared, copied, or hard to recall.

A risk can have low probability yet **severe or irreversible** consequences. That is why simple multiplication must not obscure special high-consequence cases.

## 6. Scoring Likelihood on a 1–5 Scale

**Likelihood** assesses how plausible the **described risk scenario** is within a defined scope and timeframe. Do not treat it merely as “probability of hacker intrusion”.

Example scale:

| Score | Level | Qualitative interpretation | Evidence cues |
| --- | --- | --- | --- |
| **1** | Very unlikely | Necessary event conditions are rare with strong evidence cutting likelihood | Low-data design, closed paths, verified controls, no easy exposure vector |
| **2** | Unlikely | Pathway exists yet clearly restricted and monitored | Purpose-scoped authz, frequency/sink limits, test results |
| **3** | Possible | Event plausible in normal operations or minor errors | History of similar bugs, many manual steps or consumers |
| **4** | Likely | Multiple favorable conditions, prior deviations, or large-scale repetition | Incident logs, recurring test findings, unblocked points |
| **5** | Almost certain | Event sits inside current design or repeats continually | Feature actively collects/shares out-of-scope data, direct test proof |

**Important:** Level 5 applies when **risk-causing processing executes by design**, requiring no hacker. For example, an SDK firing every session despite user opt-out is steady repeatable behavior, not a random attack.

### 6.1. Pick Timeframe and Comparison Baseline

“Likelihood” must state scope: a single request, one user over a month, all users over a year, or one release cycle? Otherwise Team A scores 2 for “one session” while Team B scores 4 for “one year”, making ratings incomparable.

For new systems lacking live data, note **uncertainty and assumptions**, never defaulting to 1 because “never had an incident”.

### 6.2. Factors That Can Increase Likelihood

- Many recipients, consumers, or data copy locations.
- Data dumped into logs, URLs, CSVs, or unpermissioned systems.
- Frequent or large-scale events/batches.
- Users unable to change choices, restrict, or block sharing.
- Vendors failing to support halting processing or reconciling rights.
- Default configurations triggering out-of-purpose processing.
- Missing tests, monitoring, and ownership at system boundaries.

## 7. Scoring Severity/Impact on a 1–5 Scale

**Impact** evaluates **severity of consequences to people** if the scenario happens. Never rely solely on record counts or corporate damage.

| Score | Level | Description of consequences to individuals |
| --- | --- | --- |
| **1** | Negligible | Very limited, brief, easily remediated effect, minimal intrusion on rights/interests |
| **2** | Minor | Limited inconvenience or loss of control, fairly easy to fix, little lasting consequence |
| **3** | Significant | Disclosure/exploitation or error with real effects on individuals; needs intervention and may persist |
| **4** | Severe | Can cause substantial damage to rights, finances, reputation, opportunities, or hard-to-undo tracking |
| **5** | Very severe | Can cause severe, hard-to-reverse consequences affecting safety, freedom, fair treatment, or vulnerable groups |

This scale is an **instructional template**. Organizations must calibrate it using real cases, legal contexts, and accountable judgment. Do not automatically pin children or sensitive data to one fixed score, yet **examine specific consequence likelihood and severity**.

### 7.1. Multi-Dimensional Evaluation—Do Not “Average Out” Severe Harm

A case may look like:

| Impact dimension | Preliminary level |
| --- | --- |
| Financial harm | 2 |
| Sensitive exposure or health inference | 5 |
| Reputational harm | 4 |
| Remediation difficulty | Very hard |
| Subject scale | Small group yet easily identifiable |

Do not average `(2+5+4)/3` into 3.67 and ignore level 5. Use the **highest justified consequence level**, or a published organizational combination rule, while recording all consequence dimensions clearly.

### 7.2. Scale and Subject Characteristics

Headcount can raise severity and priority, yet is not the sole factor. One record of **one child** holding extremely sensitive info or someone facing violence risk may demand more urgent action than a mild annoyance affecting thousands.

Factors to weigh: age, power relationships, choice availability, service dependency, vulnerability, data sensitivity, re-linkability, sharing breadth, and reversibility.

## 8. The 5×5 Risk Matrix: Computing and Reading It

A common model uses:

~~~text
Risk score = Likelihood (1..5) × Severity (1..5)
~~~

Illustrative screening convention:

- **1–4:** Low (L).
- **5–9:** Medium (M).
- **10–16:** High (H).
- **17–25:** Very High/Critical (C).
- **Override rule:** if `Severity = 5`, flag at least **High**, even if product equals 5; mandatory conditions may trigger other escalations.

This is **not a statutory scale**, nor a percentage probability estimate. Thresholds only have meaning when organizations agree on definitions, calibration, and approvers.

### 8.1. Illustrative Matrix Table

Rows are **Impact**, columns are **Likelihood**. Each cell shows `score / level`, where **L** = low, **M** = medium, **H** = high, **C** = critical.

| Impact ↓ / Likelihood → | **1** Very unlikely | **2** Unlikely | **3** Possible | **4** Likely | **5** Almost certain |
| --- | --- | --- | --- | --- | --- |
| **5 — Very severe** | 5/H* | 10/H | 15/H | 20/C | 25/C |
| **4 — Severe** | 4/L | 8/M | 12/H | 16/H | 20/C |
| **3 — Significant** | 3/L | 6/M | 9/M | 12/H | 15/H |
| **2 — Minor** | 2/L | 4/L | 6/M | 8/M | 10/H |
| **1 — Negligible** | 1/L | 2/L | 3/L | 4/L | 5/M |

\* Cell `5/H` applies the uplift rule for extremely severe impact. Organizations may pick stricter rules, yet **must never ignore uncertainty or mandatory rules** just because a cell holds a low score.

### 8.2. Examples Reading the Matrix

- **Likelihood 4, Impact 4:** `4 × 4 = 16` → **High**.
- **Likelihood 2, Impact 3:** `2 × 3 = 6` → **Medium**.
- **Likelihood 5, Impact 4:** `5 × 4 = 20` → **Very High**.
- **Likelihood 1, Impact 5:** `1 × 5 = 5` yet **uplifted to High** per critical-consequence rule.

Scoring is not the goal. What counts is **governance decisions and design changes** driven by results.

## 9. Risk Acceptance Levels: From “Colors” to Action

**Risk appetite** is the level of risk an organization is willing to bear within its goals, duties, and individual rights protections. **Risk tolerance** can express acceptable variation per activity. **Risk acceptance** is an **accountable decision regarding a specific residual risk** post-assessment.

Do not equate:

- “Assessed low risk” with “processing is certainly lawful”.
- “Product Owner agrees” with “all legal obligations met”.
- “Have insurance/vendor” with “impact on individuals vanished”.
- “Signed acceptance” with “no further treatment needed”.

### 9.1. Illustrative Decision Rules

| Residual level | Typical treatment direction | Suggested decision authority |
| --- | --- | --- |
| **Low** | Can operate if all legal duties and baseline controls are met; periodic tracking | Activity owner per approved workflow |
| **Medium** | Set actions, deadlines, and owners; conditional acceptance where suitable | Product/Data Owner with Privacy/Security review per delegation |
| **High** | Prioritize redesign/risk reduction; deep review, DPIA where needed; no self-shipping | Authorized leadership with Privacy/Legal; explicit release blockers |
| **Very High/Critical** | Halt/withhold current approach; evaluate avoidance or redesign; escalation | Senior governance and mandatory expert workflow; never auto-approved for acceptance |

This table is **one sample policy**, not mandatory across all organizations. A single risk score never grants permission to skip obligations. Some cases must halt even at Medium if **legal basis is missing or mandatory rules are violated**.

### 9.2. “Blocking Conditions” Outside the Matrix

Maintain a separate list of **hard stops or escalations**:

1. Activity lacks legal basis/processing conditions under applicable law.
2. Data collected exceeds purpose needs without justifiable explanation.
3. Unable to deliver mandatory notices or honor core rights where applicable.
4. High unassessed risk to sensitive data, children, or vulnerable groups.
5. Data transfers/sharing fail conditions or vendors lack suitable controls.
6. Mandatory DPIA incomplete or **high residual risk requiring statutory action**.
7. Impactful automated decisions lacking required assessment or safeguards.
8. No accountable owner for a severe consequence.

**Compliance gates must be checked independently.** Never average them into risk scores.

## 10. Inherent Risk, Controls, and Residual Risk

### 10.1. Inherent Risk

**Inherent risk** is the scenario rating **before accounting for mitigation controls designed for that scenario**, under a clearly documented baseline assumption.

Do not interpret inherent risk as “zero protections anywhere in the real world”. The aim is a consistent baseline for comparison, not inventing a nonexistent environment.

Example: pipeline sends individual progress data to multiple recipients. Before restricting consumers, permissions, fields, or retention, the scenario of cross-context linkage for unexpected profiling might score `L=4, I=4, score=16 (High)`.

### 10.2. Control Design and Control Effectiveness

**Control design:** which safeguards are proposed? E.g., purpose separation, data reduction, consent checks, RBAC, TTL.

**Control effectiveness:** are safeguards **implemented, operating, tested, and owned**? One line “Encrypt at rest” in docs does not prove the examined risk dropped. Storage encryption also fails to stop an authorized service from misusing data out of purpose.

### 10.3. Residual Risk

**Residual risk** is the level after accounting for **actual effectiveness of applied controls**. Never compute it by subtracting fixed score offsets.

Example:

| Step | Likelihood | Impact | Level |
| --- | --- | --- | --- |
| Pre-control | 4 | 4 | 16 — High |
| Proposed field reduction, consumer limits, and TTL | Not re-scored without evidence | Not re-scored | Planned state |
| After deploying and testing data + permission + retention limits | 2 | 3 | 6 — Medium |
| After verifying aggregate approach leaves zero individual profiles at sink | Must assess new risks | Must assess new risks | Never assume “absolute anonymity” |

Mitigation can shift **likelihood**, **impact**, or both. Explain the mechanism. For instance, access limits may cut wrong-access likelihood; dropping precise GPS may cut **severity upon leak**. Adding only an alert dashboard likely improves detection/response rather than reducing impact of intended processing.

## 11. Three Conditions to Credit a Control as “Effective”

A control should not lower risk scores simply for sitting in the backlog.

| Condition | Evidence example | Verification question |
| --- | --- | --- |
| **Properly designed** | Threat/privacy review, data contract, policy | Does the safeguard truly block the exact described scenario? |
| **Deployed** | Code review, runtime config, migration, permissions | Applied across all key paths, including batch jobs and vendors? |
| **Verified** | Tests, audit events, network captures, reconciliation | Evidence gathered in matching environment and scope? |

Attach `control_owner`, `implementation_status`, `test_reference`, `last_verified_at`, `expiry_or_review_trigger` to risk registers. If a control is disabled or fails, **risk scores must be re-examined**, not kept artificially lowered.

### 11.1. Danger of “Paper Score Reduction”

A team might say: “Will build a deletion workflow”, “Dashboard coming soon”, “Sent request to vendor”. Helpful steps, yet **unproven** that data was deleted, flows stopped, or rights protected.

Pre-release residual risk must reflect **what is assured at decision time**, while noting future projections once pending tasks complete.

## 12. Choosing Risk Treatment Strategies

Not every risk should be treated by adding another encryption layer.

| Strategy | Meaning in privacy | Example |
| --- | --- | --- |
| **Avoid** | Drop activity or alter design so risk scenario does not arise | Skip GPS when only time zone is needed. |
| **Mitigate** | Limit likelihood and/or consequences to individuals | Minimize fields, authorize, limit duration, separate purposes, verify permissions. |
| **Limit sharing or allocate duties** | Use processor contracts/workflows to boost control and execution | Processor clauses, vendor limits, reviews, and deletion reconciliation. |
| **Accept conditionally** | Authorized party records residual risk within tolerance, with evidence and tracking | Accept minor assessed technical latency after full controls and meeting duties. |
| **Halt or withhold deployment** | Legal conditions unmet or risk unmitigable adequately | Do not open sensitive sharing pipeline lacking needed conditions and controls. |

General risk management uses **transfer/share risk** via contracts or insurance. However, **consequences to individuals cannot be transferred out of reality**, and contracts do not offload all controller obligations. Thus in privacy, clearer phrasing is **governing accountability and mitigating recipient risk**, never assuming insurance handles data-subject impacts.

### 12.1. Priority Order Under Privacy by Design

Typically evaluate in order:

1. Do not process personal data if purpose does not need it.
2. Reduce fields, granularity, frequency, scale, or retention.
3. Process at source, create proper aggregates, or cut external sharing.
4. Separate systems and enforce purpose/permission limits.
5. Security, monitoring, pre-processing checks, and rights fulfillment.
6. Assess residual risk and decide per authority.

Not a rigid order for every case; prevents **overcollecting first and trying to patch with encryption later**.

## 13. Controls Tied to Data Lifecycle Stages

| Stage | Typical risk | Controls to assess |
| --- | --- | --- |
| **Purpose definition** | Vague purpose, uncontrolled expansion | Purpose register, basis review, reuse limits |
| **Collection** | Overcollection, lack of transparency | Field allowlist, contextual notice, lower granularity, proper choice |
| **Transfer and sharing** | Payload leaks, new recipients | Data contracts, encryption in transit, recipient allowlist, vendor checks |
| **Storage** | Wrong access, old data linked | RBAC/ABAC, partitioning, retention, encryption, and limited logs |
| **Analytics and inference** | Unexpected profiling, sensitive inference | Purpose checks, feature limits, bias/impact reviews, model explainability |
| **Display** | Unintended publication, stale search/caches | Privacy-protective defaults, server-side authz, cache invalidation |
| **Rights execution** | Ignored requests or wrong handling | Rights workflows, proportionate verification, per-service tasks, evidence |
| **Deletion/retention** | Data lingers in logs, warehouse, backups | TTL, cleanup schedules, vendor confirmations, restore controls |
| **Incidents and changes** | Risk expands after new features | Incident review, change gates, reassess on new data/vendors |

Each control must state **which risk scenario it mitigates and by what mechanism**. Never copy a generic “security checklist” and automatically drop every privacy score.

## 14. Calculation Example 1: Precise Location for Study-Hour Suggestions

### 14.1. Initial Design

The app plans to fetch high-accuracy GPS on every launch to estimate time zone, store coordinate history in the DB, and send `location` in analytics events.

**True purpose:** display class schedules in local time.

**Risk scenario:** collecting precise location builds traces enabling home or daily-routine inference; when shared, accessed, or analyzed beyond expectations, learners face tracking or loss of info control.

Preliminary rating:

- `Likelihood = 4`: collection runs frequently, data stored and sent to multiple sinks.
- `Impact = 4`: precise venues can reveal routines and sensitive places.
- **Inherent score = 4 × 4 = 16 (High)**.

### 14.2. Comparing Options

| Option | Data needed | Privacy effect | Functional effectiveness |
| --- | --- | --- | --- |
| Collect precise GPS and keep history | Coordinates across timestamps | High due to location history | Overly detailed just for local time |
| Read device time zone only on app launch | Time zone string, no coordinates | Markedly lower | Sufficient for most schedule display |
| Let user select time zone | User-entered time zone value | Very limited | Sufficient if UI handles travel cases |
| Store country or broad region | Coarser than GPS, still potentially personal data | Depends on purpose, still needs assessment | Can be inaccurate for multi-timezone countries |

Switching to **user-selected time zone** without collecting precise location history **avoids part of the initial risk scenario by design**. Calling that “residual GPS risk = 1” is unnecessary; better to **close the unimplemented GPS flow risk** and assess residual risk of the actual time-zone flow.

### 14.3. Lesson

**Eliminating unneeded data** sometimes achieves far more than bolting security onto an oversized pipeline. Assessment records must state the flow was dropped, related payloads/SDKs/logs no longer collect location, and verification completed.

## 15. Calculation Example 2: Sharing Learning Events with Analytics

### 15.1. Scenario

`Learning Service` emits `lesson.completed` containing `learner_id`, `course_id`, exact timestamp, and device metadata. Topic has multiple consumers, including reporting and an external analytics vendor.

**Risk statement:** because events hold stable identifiers and granular metadata sent to multiple recipients, a consumer/vendor can combine them to build behavioral learning profiles outside assessed purposes; individuals risk tracking, trait inference, and loss of control.

### 15.2. Inherent Assessment

| Component | Rating | Rationale |
| --- | --- | --- |
| Likelihood | **4** | Multiple consumers, broad payloads, frequent flow, and external vendor. |
| Impact | **4** | Long-term linked profiles affect expectations, autonomy, and private info. |
| Score | **16 — High** | Needs redesign and processing-condition evaluation. |

### 15.3. Planned Controls

- Split `course_progress` from `optional_analytics` by purpose.
- Stop broadcasting unneeded granular records to all consumers.
- Build internal reporting flows with suitable stats/reduced detail.
- Enforce processing conditions before sending to vendors.
- Apply field-allowlist data contracts and recipient allowlists.
- Set explicit retention and access rights for broker, warehouse, logs, DLQ.
- Verify processor on purposes, subprocessors, storage locations, and rights support.
- Record network/integration tests and halt mechanisms after choice changes.

### 15.4. Conditional Residual Assessment

Suppose controls are **deployed and verified**:

- `Likelihood = 2`: external paths restricted and controlled.
- `Impact = 3`: sink data granularity cut; some residual linkage/consequence risks remain to monitor.
- **Residual score = 2 × 3 = 6 (Medium)**.

This is **illustrative arithmetic**, not a legal ruling or release approval. Test evidence, accountability, and checks on whether any rights remain severely affected are needed. If the vendor fails to confirm controls or the SDK still sends raw data, **never use residual score=6**.

### 15.5. What If Controls Are Incomplete?

If the record merely states “will reduce data in Q1”, current evaluation must reflect existing processing paths or unready-to-ship status. Risk acceptance must never read as if controls already work.

## 16. Example 3: Rare Probability Yet Very Severe Consequence

A support tool exports learner academic records and sensitive user data. An agent could accidentally email the wrong file to the wrong person; this happens rarely thanks to auth checks and recipient prompts.

Suppose preliminary assessment:

- `Likelihood = 1` — very unlikely under current evidence.
- `Impact = 5` — sensitive data can cause heavy, hard-to-recall harm.
- Product equals `1 × 5 = 5`; pure table says Medium, yet the **uplift rule marks High**.

**Appropriate action** is not defaulting to “accepted because rare”, but checking:

- Can email attachments be replaced with person-scoped secure download portals?
- Are two-step checks or approvals required for sensitive exports?
- Are fields minimized and links auto-expiring?
- Can mis-sends be detected, revoked, and handled via incident response?
- Is a DPIA/expert assessment needed given activity and applicable law?

This illustrates the limit of multiplication: **very severe consequence must not be canceled out by an under-evidenced low likelihood score**.

## 17. Risk Register: Structure to Store

A solid risk register must be readable by Product, Privacy, Engineering, Legal, and approvers.

### 17.1. Key Fields

| Group | Content |
| --- | --- |
| **Identity** | Risk ID, title, processing activity ID, assessment version |
| **Context** | Purpose, subjects, data groups, boundaries, recipients |
| **Scenario** | Source/cause, event, and concrete individual consequences |
| **Inherent assessment** | Likelihood, impact, rationale, uncertainty, data basis/evidence |
| **Controls** | Control ID, mechanism, owner, state, tests, and evidence |
| **Residual assessment** | Post-control likelihood/impact, rationale, and limits |
| **Compliance** | Legal basis/conditions, hard stops, PIA/DPIA where needed |
| **Decision** | Avoid, mitigate, accept, or hold; authority |
| **Progress** | Action items, deadlines, dependencies, and status |
| **Reassessment** | Triggers, review date, reviewers, incidents, or changes |

### 17.2. Illustrative YAML Template

~~~yaml
risk_id: PRIV-RISK-EXAMPLE-017
assessment_version: "1.0"
title: "Linking study history for out-of-scope purposes"
processing_activity_id: optional_learning_analytics
purpose_id: learning_usage_reporting

data_subjects:
  - learners
data_categories:
  - learning_event
  - pseudonymous_user_reference
  - fine_grained_timestamp

data_flow:
  source: learning_service
  destinations:
    - analytics_warehouse
    - approved_vendor_pending_review

scenario:
  cause: "Events carry stable IDs and multiple consumers"
  event: "Data joined out of purpose or permissions opened too broadly"
  consequence: "Behavioral tracking and privacy-impacting inference"

inherent:
  likelihood: 4
  impact: 4
  score: 16
  level: HIGH
  evidence_ref: "REVIEW_SOURCE_REQUIRED"
  uncertainty: "Vendor configuration pending verification"

controls:
  - id: CTRL-PURPOSE-GATE
    mechanism: "Check purpose at processing point"
    status: IMPLEMENTATION_PENDING
    owner: data_platform_team
    evidence_ref: null
  - id: CTRL-SCHEMA-REDUCTION
    mechanism: "Reduce fields and granularity in analytics flow"
    status: TEST_PENDING
    owner: analytics_team
    evidence_ref: null

residual:
  status: NOT_YET_CONFIRMED
  likelihood: null
  impact: null
  level: null

legal_and_privacy_gate:
  applicable_law_review: REQUIRED
  lawful_processing_conditions: VERIFY
  dpia_screening: REQUIRED

decision:
  state: DO_NOT_LAUNCH_UNTIL_REVIEW
  risk_owner: product_data_owner
  required_approvers:
    - privacy
    - accountable_business_owner
  accepted_at: null

review:
  trigger:
    - "new_consumer_or_vendor"
    - "data_category_change"
    - "consent_policy_change"
    - "control_failure"
  due_date: SET_BY_OWNER
~~~

This template **deliberately leaves residual unscored** because controls are unproven. Never enter “desired” residual numbers into release records as evidence.

### 17.3. When to Split into Multiple Risks?

If the same pipeline has two scenarios with **different consequences or controls**, split them. Example:

- Risk A: SDK sends data against user choices.
- Risk B: warehouse retains data too long.
- Risk C: an admin views others' data outside duties.
- Risk D: small-group reports enable re-identification.

Do not create one generic “Privacy Risk” row with an averaged score, as that obscures exact controls and owners.

## 18. Assessment and Decision Workflow

~~~mermaid
flowchart TD
    A["Propose feature or processing change"] --> B["Define purpose,<br/>basis, data, and data map"]
    B --> C{"Mandatory legal<br/>conditions met?"}
    C -->|"No / unclear"| X["Halt or clarify first;<br/>never use risk acceptance to bypass"]
    C -->|"Grounded to assess"| D["Write risk scenarios<br/>with individual consequences"]
    D --> E["Score likelihood / impact<br/>and uncertainty"]
    E --> F["Define Privacy by Design<br/>mitigations"]
    F --> G{"Controls implemented<br/>and verified?"}
    G -->|"No"| H["Keep risk unmitigated;<br/>track action items"]
    H --> F
    G -->|"Yes"| I["Score residual risk<br/>and screen DPIA/PIA"]
    I --> J{"High risk, hard stop,<br/>or special conditions remain?"}
    J -->|"Yes"| K["Escalate / redesign /<br/>mandatory statutory steps"]
    J -->|"No"| L["Decide per authority,<br/>set owner and review date"]
    L --> M["Deploy, monitor,<br/>reassess upon change"]
~~~

The crux is that **gates cannot substitute for one another**: check processing conditions, then risk levels and safeguards, then release authority. Where law mandates supervisory authority consultation prior to processing due to unmitigated high risk, **internal approval cannot replace that process**.

## 19. DPIA/PIA and Risk Matrix: Related Yet Distinct

**Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** is a more structured evaluation examining necessity, proportionality, processing activities, data-subject consequences, controls, and residual risks.

A **risk matrix** is a tool **inside** that assessment helping present scenarios and prioritize actions. A 5×5 table never replaces a DPIA dossier when applicable law mandates one.

### 19.1. GDPR Example

Under **GDPR Article 35**, a DPIA is required when a processing type is likely to create a **high risk to individuals' rights and freedoms** per statutory criteria; processing traits, purposes, scale, and context must be examined. Under **Article 36**, cases with remaining high risk unmitigated adequately may require **prior consultation** with the supervisory authority.

Do not auto-apply GDPR clauses to every service in Vietnam. Organizations must identify **applicable law and detailed regulations at deployment time**, alongside impact assessment obligations in Vietnam or relevant jurisdictions.

### 19.2. DPIA Usually Goes Deeper Than Scores

| Question | 5×5 Matrix | Deep Impact Assessment |
| --- | --- | --- |
| Which scenario gets treatment priority? | Supports screening | Examines broader effects and inter-risk links |
| Is data needed for the purpose? | Cannot auto-conclude | Analyzes necessity and least-intrusive options |
| Is processing proportionate? | Cannot compute from scores | Weighs impact/rights, alternatives, safeguards |
| How are users affected? | Summarized on severity scale | Analyzes groups, short/long-term harms, reversibility |
| Are controls sufficient? | Supports residual re-scoring | Assesses coverage, effectiveness, and residual risk |
| Are consultation or notification duties triggered? | Cannot answer | Determined by law, activity type, assessment findings |
| Can it ship? | Supports decisions | Must satisfy law, governance, and mandatory conditions |

## 20. Authority to Accept Risk: Who Does What?

### 20.1. Illustrative Roles

| Role | Responsibility |
| --- | --- |
| **Product/Data Owner** | Describe purpose, product value, affected people, and alternatives |
| **Engineering/Architecture** | Supply data maps, design controls, test evidence, and rights execution |
| **Security** | Assess leak, over-privilege, spoofing, incident scenarios, and security safeguards |
| **Privacy/DPO if present** | Assess individual impacts, minimization, transparency, rights, and governance |
| **Legal/Compliance** | Define legal obligations and conditions, statutory DPIA/consultation cases |
| **Risk Owner** | Accountable for monitoring residual risk and executing treatment plans |
| **Authorized Approver** | Decide per policy, record conditions, scope, and accountability; never override hard stops |

One person may wear multiple hats in small firms, yet **avoid letting one person self-assess, self-verify, and self-accept severe risks** without appropriate independent review.

### 20.2. What Does a Governance-Valid Acceptance Decision Require?

- Exact Risk ID and scenario.
- Status of legal conditions.
- Inherent score, residual score, and control evidence.
- Rationale for why remainder sits within tolerance, or justification for escalation when exceptions are allowed.
- Authorized acceptor, timestamp, and applicability scope.
- Validity duration, triggers, and reassessment date.
- Monitoring duties and halt mechanisms if risk rises.
- Open tasks with owners and deadlines; never hide uncompleted mandatory controls.

A line `accepted_by=PM` fails if policy requires Privacy/Legal or a hard stop was detected.

## 21. Conditional Risk Acceptance and Temporary Exceptions

In reality, a feature may carry non-zero residual risk. That does not mean every project awaits zero risk to operate, yet acceptance must be **bounded and evidence-backed**.

### 21.1. Example Acceptance Conditions

An aggregate statistics flow stops sending individual learning history to vendors, passed tiny-group tests, has data maps and retention. Residual risk is Medium, with no hard stops or incomplete assessments.

Decision might state:

- Scope covers only `monthly_course_completion_summary`, excluding event-level personal data.
- Allowed to run after suppression/granularity reduction and authorization tests pass.
- Reassess if adding segmentation dimensions, new exports, new consumers, or longer retention.
- Owner checks every defined period and reports incidents/exceptions.
- Prohibits using this approval to license individual marketing.

### 21.2. Exceptions Must Be Time-Bounded

A temporary exception needs `exception_id`, scope, rationale, owner, expiry date, interim safeguards, stop triggers, and approver. **Never auto-renew indefinitely** merely by pushing deadlines.

Where mandatory duties cannot be met, never manufacture a “business exception” to keep processing unlawfully.

## 22. Uncertainty and Bias in Scoring

Matrices are **qualitative ordinal scales**, not scientifically precise probability meters. Common biases:

- **Optimism bias:** scoring likelihood low believing “our team does good work”.
- **Absence-of-evidence bias:** seeing no incidents so assuming zero risk.
- **Availability bias:** one recent incident skews every similar scenario overly high lacking context.
- **False precision:** treating score 12 as exactly twice score 6.
- **Averaging bias:** averaging away severe consequences to small groups.
- **Organizational-interest bias:** optimizing business impact over data-subject consequences.
- **Control optimism:** cutting scores via undeployed measures.
- **Scope blindness:** overlooking SDKs, vendors, warehouses, exports, and inferred data.

### 22.1. Ways to Reduce Bias

1. Use scale definitions with **calibrated anchor examples**.
2. Score specific scenarios, not generic technology names.
3. Include diverse lenses: Product, Privacy, Engineering, Security, Legal, and people understanding users.
4. Record assumptions, evidence, and **confidence** per score.
5. Check worst justified consequence, not just headcounts and fines.
6. Enforce escalation rules independent of multiplication.
7. Calibrate assessments from incidents, complaints, tests, feedback, and design shifts.
8. For uncertain risks carrying potential severe harm, consider **deep pre-release assessment**.

### 22.2. Recording Confidence

~~~yaml
assessment_confidence:
  likelihood: low
  reason: "Live consumer and vendor list not yet inspected"
  impact: medium
  reason_impact: "Data categories known; child group not yet assessed"
  action: "Gather evidence then re-score before release decision"
~~~

Never turn `confidence=low` into an excuse to lower risk. It signals a need for more evidence or less intrusive options.

## 23. Post-Deployment Monitoring and Reassessment Triggers

Privacy risk changes as data, products, people, and recipients evolve. A design-time assessment can go stale.

### 23.1. Key Triggers

- Adding processing purposes or reusing data for other goals.
- Adding sensitive fields, precise location, or detailed behavioral history.
- Switching from aggregate stats to per-user tracking.
- Expanding audience to children or vulnerable groups.
- Adding vendors, consumers, SDKs, storage locations, or processing regions.
- Increasing retention or opening new data exports.
- Adding AI/profiling/impactful decisions.
- Growing user count or event frequency.
- Control disabled, test failed, or incident occurred.
- Complaints, data rights requests, or unexpected consequences detected.
- Changes in laws, processing policies, or applicable guidance.

### 23.2. Metrics to Measure

| Metric | Meaning |
| --- | --- |
| High/Very High risks lacking treatment decisions | Backlog needing escalation |
| Unverified controls credited with lower residual risk | Error needing immediate correction |
| Recipients or consumers missing data maps/purposes | Risk of out-of-scope processing |
| Personal data appearing unexpectedly in logs | Lacking minimization and protection |
| Jobs executing post-withdrawal | Choice-effectiveness issue |
| Slow deletion requests or unconfirmed vendors | Risk of unfulfilled rights |
| Records past retention limit | Risk growing over time |
| Schema changes lacking privacy review | Uncontrolled data expansion |
| Risks reassessed post-incident/feature | Governance adaptability |

Never build dashboards tracking every individual's behavior just to track risk metrics. Use aggregate stats and permission-restricted evidence.

## 24. Tying the Matrix to Engineering Pipelines and Release Gates

A risk register adds value only when decisions translate into concrete tasks and checks.

### 24.1. From Risk ID to Acceptance Criteria

Example `PRIV-RISK-017` on sharing progress events:

| Action | Owner | Verification criteria |
| --- | --- | --- |
| Strip excess fields in events | Backend | Contract test confirms no raw IP/location/unneeded PII |
| Restrict consumers | Platform | Only approved consumers read topic, permissions tested |
| Block analytics purpose when unconditioned | Analytics | Integration test emits zero events to vendor post DENY/WITHDRAW |
| TTL for DLQ and warehouse | Data Platform | Config and data-purge testing |
| Vendor check | Privacy/Procurement | Data scope, purpose, processing locations, and rights mechanisms confirmed |
| Delete eligible derived data | Data Owner | Rights workflow executes and reconciles each sink |
| Residual review | Privacy/Risk Owner | Control evidence complete, re-scored with rationale |

### 24.2. Example Rule in Release Checklist

~~~text
if any legally_required_condition == NOT_MET:
    block_release()
else if residual_risk == CRITICAL:
    block_release_and_escalate()
else if residual_risk == HIGH:
    require_specialized_review_and_required_assessments()
    release_only_if_all_applicable_conditions_are_met()
else:
    require_named_owner_and_review_schedule()
    release_according_to_approved_governance_policy()
~~~

This is **governance pseudocode**, not an automated legal engine. `HIGH` does not mean bypassing duties if enough signatures exist; mandatory steps must finish pre-release as applicable.

## 25. Integrated Scenario: Multi-Audience Learning Platform

**Hypothetical context:** `LearningHub` serves self-registered learners, young users, and training organizations. Product proposes three changes:

- **A — Path recommendations:** use detailed study history and preferences to personalize.
- **B — Enterprise reporting:** export course completion rates by employee groups.
- **C — Ad partner sharing:** send learning activity events with stable IDs to an external marketing platform.

### 25.1. Step 1: Write Risk Scenarios

**A:** if the recommender rests on unrepresentative data or infers beyond purpose, learners may be misclassified or miss fitting learning opportunities; risk rises if outputs decide significant benefits.

**B:** if employee groups are tiny or fine filters are allowed, managers can infer an individual's results despite the report being called “aggregate”.

**C:** if individual events transfer and link with third-party data, learners face unexpected tracking/profiling; impact rises if course data reveals sensitive topics.

### 25.2. Step 2: Illustrative Inherent Assessment

| Scenario | Likelihood | Impact | Score / Level | Assumptions to verify |
| --- | --- | --- | --- | --- |
| A — Personalization causing flawed inference | 3 | 3 | 9 — Medium | Model only suggests, does not decide key rights |
| B — Re-identification from small groups | 4 | 4 | 16 — High | Granular filters and very small groups exist |
| C — Ad profile linkage | 4 | 5 | 20 — Very High | Stable IDs, broad sharing, sensitive activity data |

These are **hypothetical scores to practice applying scales**, not a real service audit. If users include children or AI outputs heavily impact rights, revisit Scenario A and potentially adjust impact scales.

### 25.3. Step 3: Pick Controls by Scenario

| Scenario | Mitigation or avoidance design | Evidence needed |
| --- | --- | --- |
| A | Use only needed topics, clarify suggestions decide no rights; allow choice edits and data correction | Purpose description, output tests, rights, model and data contract |
| B | Suppress tiny groups, limit filters, test cross-dashboard linkage; let managers view only proper reports | Differencing/small-group tests, export control, permissions |
| C | Consider **not sharing individual events**, using aggregates if sufficient; assess basis, vendor, and separate purpose | Data map, privacy/legal review, outbound tests, proper DPA/sharing terms |

### 25.4. Step 4: Conditional Decisions

- **A:** can proceed with assessment if purpose, basis, and impact are defined; never assume “recommendations” are harmless.
- **B:** hold fine-grained filter features if tiny groups risk re-identification; prioritize aggregate/export-restricted tests.
- **C:** if proper purpose and processing conditions cannot be proven or consequences stay very high, **do not deploy under current approach**; risk appetite never overrides legal duties.

### 25.5. Step 5: Post-Change Assessment

Once controls execute:

| Scenario | Hypothetical residual | Accompanying conditions |
| --- | --- | --- |
| A | 2 × 2 = 4 — Low | Tested minimal data, choice changes, and output usage limits |
| B | 2 × 3 = 6 — Medium | Tested small groups, filter limits, exports, and re-identification |
| C | If full individual flow dropped, **close risk of undeployed flow** | Separately assess risk of replacement report, if any |

Never pick these residual numbers without evidence. Instructional point: **avoiding a risky activity can beat trying to score-reduce that same activity**.

## 26. Self-Practice Exercise: Scoring and Choosing Treatments

### Prompt

An online learning app has four findings:

1. `R-01`: Backend logs full request bodies on profile updates, potentially holding emails, private info, and tokens.
2. `R-02`: Dashboard reports learner completion rates by month and class, allowing filters down to 1–2 person groups.
3. `R-03`: User withdraws optional analytics consent, yet queued consumers fail to re-check state on execution.
4. `R-04`: Transactional email events go to a contracted vendor lacking evidence of copy deletion upon valid requests.

Execute:

- Write **one risk statement** per finding using cause → event → consequence → affected people.
- Score `Likelihood` and `Impact` from 1 to 5, explaining rationale and uncertainty.
- Compute scores, assign tiers, check for **hard stops/escalations**.
- Pick one or more treatments: avoid, mitigate, change vendor, narrow data, or withhold launch.
- Specify **test evidence** needed before re-scoring residual risk.
- Name the risk owner and who must review/approve per organizational policy.
- Define reassessment triggers post-product changes.

### Analysis Hints

**R-01 — Payload logging:** can happen continually if middleware logs all requests. Consequences depend on real data types; tokens/PII elevate severity. Prioritize **not logging excess content**, drop/redact fields, cut access and retention; test live logs before dropping scores.

**R-02 — Overly small groups:** if dashboard permits 1–2 person groups, personal info can be inferred even without names. Check appropriate minimum group thresholds, differencing queries across filters, export limits, and permissions; never call stats anonymous lightly.

**R-03 — Post-withdrawal queue:** if consumers still process every time, likelihood can be high without infrastructure attacks. Add **execution-time policy checks**, revisions, idempotency, and late-event tests; check pending tasks and recipients.

**R-04 — Vendor evidence:** missing deletion confirmation risks **incomplete rights fulfillment**. Review recipient role, rules/contracts, callbacks/tickets, reconciliation, and vendor retention. Never mark requests done simply for firing an API.

**Lesson:** scores are only one part. Situations may demand **halting processing or fixing legal conditions** even when multiplied scores are low. Each decision must bind to specific risks and real control evidence.

## 27. Privacy Risk Assessment and Acceptance Checklist

### Description and Scope

- [ ] Purpose, legal basis/processing conditions, and legal scope identified.
- [ ] Data map spans client, API, service, event broker, warehouse, logs, backups, and vendors.
- [ ] Identified data subject groups, including children or vulnerable groups if present.
- [ ] Risks written as scenarios with concrete cause, event, and consequences.
- [ ] Examined dangers occurring **even when systems operate strictly as designed**.

### Scoring and Uncertainty

- [ ] Likelihood/impact scales have consistent definitions and assessment periods.
- [ ] Impact reflects effects on individual rights/interests, not just corporate losses.
- [ ] Considered severe impacts on small groups, sensitive data, and hard-to-fix harm.
- [ ] Matrix, thresholds, and escalation rules exist outside multiplication.
- [ ] Each score has rationale, evidence, and confidence; insufficient info never auto-scores low.

### Controls and Residual

- [ ] Considered dropping unneeded purposes or data before adding controls.
- [ ] Each control ties to one concrete scenario and states how it cuts likelihood/impact.
- [ ] Only **deployed and verified** measures lower residual scores.
- [ ] Tested permissions, defaults, sharing, retention, individual rights, and async paths.
- [ ] Inherent, planned, and residual risks stored separately.
- [ ] Insurance/contracts not assumed to eliminate individual impacts.

### Acceptance and Compliance

- [ ] Checked hard stops/legal conditions independently of risk scores.
- [ ] Reviewed PIA/DPIA and statutory procedures under applicable law.
- [ ] Risk owner, reviewer, authorized approver, and scoped decision exist.
- [ ] Acceptance decision holds rationale, duration, monitoring metrics, and reassessment triggers.
- [ ] Release blocked while mandatory controls remain incomplete or risks unaddressed per duties.

### Operational Monitoring

- [ ] Metrics and workflows detect excess data, wrong purpose, unconfirmed vendors, and unfulfilled rights.
- [ ] Mechanisms reopen assessments after schema, purpose, SDK, vendor, scale, or retention changes.
- [ ] Escalation paths defined for high risks, incidents, or unforeseen consequences.
- [ ] Audit/risk evidence permission-scoped, minimized, and retention-bounded.
- [ ] Examples, matrices, and treatments calibrated via real-world testing.

## Guiding References

- **GDPR — Regulation (EU) 2016/679:** [Official Text](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), especially Articles 5 (processing principles), 24–25 (accountability and data protection by design/default), 32 (security of processing), 35 (DPIA), and 36 (prior consultation).
- **EDPB / Article 29 Working Party:** Guidelines on **Data Protection Impact Assessment (DPIA) and determining high risk** (WP248 rev.01, endorsed by EDPB). Check official docs at [EDPB](https://www.edpb.europa.eu/) on deployment.
- **ISO 31000:** *Risk management — Guidelines*, reference for governance principles, scope, analysis, evaluation, treatment, and monitoring. **Does not mandate** a fixed 5×5 numeric matrix for privacy.
- **ISO/IEC 29134:** *Guidelines for privacy impact assessment*, reference for planning, conducting, and reporting privacy impact assessments. Verify current standard editions in practice.
- **Vietnam:** Law on Personal Data Protection No. **91/2025/QH15** and implementing decrees, sector laws in force at processing time. Assessment, governance, and protection conditions must reflect real context rather than copying GDPR templates or illustrative scores verbatim.

Sources serve educational orientation, **not grounds to conclude a specific processing activity complies with law**. Organizations must verify applicable law, individual rights/interests, processing conditions, workflows, and relevant authority.

## Key Takeaways

**A privacy risk matrix turns vague hazards into assessable, prioritizable, testable scenarios.** Describe consequences **to the people whose data it is**, score likelihood and impact with rationale, document inherent risk, **lower scores only when controls work**, and evaluate residual risk against thresholds and authority. **Organizational tolerance does not replace legal duties, erase individual impacts, or excuse skipping DPIA or mandatory rules.** Privacy by Design prioritizes avoiding needless collection/sharing, minimizing data, controlling purposes and rights, tracking evidence, and reassessing when systems change.
