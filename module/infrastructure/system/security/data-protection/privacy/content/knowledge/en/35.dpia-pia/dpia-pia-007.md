# Approval and Recording Residual Risk in DPIA/PIA

> **Chapter:** DPIA and PIA  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy throughout the entire personal data lifecycle, from purpose specification, minimization, transparency, and data subject rights to Privacy by Design, managing sharing, retention, deletion, and privacy impact assessments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what **residual risk** is and distinguish it from initial risk, control gaps, and legal compliance levels.
2. Document a privacy risk as a **scenario, affected subjects, consequences, evidence, deployed safeguards, and residual risk level**.
3. Establish **decision criteria and approval chains** commensurate with risk level, governance roles, and legal obligations.
4. Distinguish **conditional acceptance, requiring further mitigation, changing scope, pausing, or not deploying** and know when to escalate to legal/privacy teams.
5. Organize an auditable **risk register, approval records, owners, deadlines, verification evidence, and re-assessment schedules**.
6. Connect DPIA/PIA outcomes to Privacy by Design, data subject rights, sharing management, retention, deletion, and post-launch risk monitoring.

## 2. Why Does a DPIA/PIA Need a Formal Approval Decision?

DPIA (**Data Protection Impact Assessment**) and PIA (**Privacy Impact Assessment**) are methodologies helping organizations determine how data processing affects individuals, evaluate risks, and choose treatment measures. Terminology, scope, and mandatory conditions may vary by law, industry, and organizational policy.

A DPIA/PIA report that merely lists risks is insufficient to guide product teams. After assessment, the organization must answer:

- Which **processing activity is the project requesting to deploy**, for which groups, where, and when?
- Which risks have actually been reduced by implemented or verified safeguards?
- Which risks **still remain**, whom do they affect, and how severe are they?
- Who holds decision authority, based on what data and rules?
- If risk is conditionally accepted, what are the **pre-launch conditions**, accountable owners, and deadlines?
- When design, laws, vendors, or user volumes change, **who will reopen the assessment**?

The approval result must be a **reasoned, scoped decision**, not a rubber-stamp signature. It neither waives legal obligations nor replaces designing real controls.

### 2.1. Who Is Being Protected?

DPIA/PIA focuses on impacts to **individuals' rights and freedoms**, such as loss of data control, discrimination, unwanted tracking, fraud, financial loss, exposure of private info, or safety hazards.

Business damages such as fines, brand harm, and operational disruption may belong in enterprise governance, yet **must never substitute for** impact severity on data subjects when assessing privacy risks.

## 3. Initial Risk, Controls, and Residual Risk

**Initial (inherent) risk** is the risk level of a processing scenario **before accounting for the controls being evaluated in the assessment**. **Residual risk** is the risk level **after accounting for effective controls operating under clearly stated conditions and scope**.

Fictional example: a delivery app logs customer GPS every few seconds and sends history to an analytics partner. Initial risk is that residence, routines, and personal behavior can be inferred. The design team switches to capturing one location when the user taps "Find pickup point," converting it to a zone code on-device, omitting raw coordinates from partners, and deleting temp data after the task. Risk drops substantially, yet residual risk may remain of linking zone codes to accounts or misconfigured logging.

| Concept | Example | Role in Approval |
|---|---|---|
| **Threat source / scenario** | Partner uses location history to profile customers | Describes event capable of causing impact |
| **Initial risk** | Exposure of routes and sensitive venues at large scale | Helps gauge degree of mitigation needed |
| **Planned measures** | Switch to zone data, block GPS sharing, cap retention | Action plan not yet self-proving effectiveness |
| **Implemented and verified measures** | API sends no coordinates; tests, configs, and log checks pass | Basis for assessing post-control risk |
| **Residual risk** | Individual activity zones inferable in small cohorts | Subject of accept / reduce further / halt decision |
| **Uncertainty** | Logs from third-party SDK not yet inspected | Reduces confidence; may block approval |

### 3.1. Distinguishing "Implemented" from "Planned for Implementation"

A newly planned measure not yet completed should not automatically count as an effective control in **current** residual risk.

Two states may be recorded:

- **Current residual risk:** After controls already operating and evidenced.
- **Target residual risk:** Expected after remaining items are completed and verified.

If approval takes effect only upon reaching target risk, state clearly the **pre-launch blocking condition** until measures pass. Never use target risk to describe the current system.

### 3.2. Residual Risk Is Not "Zero Risk"

Encryption, authorization, and pseudonymization reduce some scenarios, yet risks often persist from misuse by authorized users, overly broad access, data linkability, misconfigurations, or shifting contexts. DPIA/PIA must describe **what can still happen**, even when controls are well implemented.

## 4. Describing Risks as Verifiable Scenarios

A phrase like "Risk of PII leak" is too broad for approval. Write using the structure:

> **In the context of [processing activity], [event/cause] may lead to [impact on subject group] via [data path], due to [weakness or characteristic].**

Example:

> When the system sends full location history to the analytics SDK, the recipient can link stops to accounts and infer customers' residences; customers may be tracked beyond the purpose of finding pickup points.

Each risk should include:

1. **Unique ID and short name:** e.g., `PRIV-LOC-04`.
2. **Purpose and data flow:** where data is collected, how processed, to whom transferred.
3. **Subject groups:** customers, children, employees, recipients, third parties.
4. **Involved data:** coordinates, identifiers, event history, document text, or inferred data.
5. **Harm scenario:** event, linkability, accessors, consequences.
6. **Initial risk level:** assessment method and rationale.
7. **Controls and evidence:** who implemented, how tested, testing limits.
8. **Residual risk level and confidence:** including unverified aspects.
9. **Decision and conditions:** accept within scope or require further treatment.
10. **Owner, deadline, approver, re-assessment date:** for post-decision tracking.

### 4.1. Records Must Be Concrete Enough to Act Upon

Writing "least-privilege authorization" does not prove permissions are actually minimal. A better record states:

> Reporting API enforces per-tenant and per-record permissions; 12 cross-tenant access tests were denied. Third-party support account permissions remain pending verification for CSV exports.

This phrasing shows **what is verified** and **what remains unverified**.

## 5. Assessing Likelihood, Impact Severity, and Confidence

Organizations may use qualitative matrices or rating scales, but must **define criteria upfront** and apply them consistently. There is no universal formula certifying a processing activity as safe or lawful.

### 5.1. Assessing Impact on Individuals

| Illustrative Level | Interpretation by Effect on People | Example |
|---|---|---|
| **Low** | Minor inconvenience, easily fixed, short-lived | Brief wrong display of a non-sensitive preference |
| **Medium** | Significant loss of control or impact requiring effort to remediate | Contact details mistakenly shared with a restricted-access team |
| **High** | May cause severe, lasting, or hard-to-reverse harm | Exposure of identifiable health records, tracking children's location, credential leaks leading to account takeover |

These are **illustrative practical gauges**, not legal standards. Weigh vulnerable subject groups, processing scale, identifiability, data categories, retention duration, recipients, and specific context.

### 5.2. Assessing Likelihood

Do not rely merely on "no incidents so far" or "contract signed." Examine:

- Exposure of the data surface and headcount with access.
- Default permissions, granularity, bulk extraction capability, and query limits.
- Extent to which data can be linked with other sources.
- Integration complexity, config drift, and vendor controls.
- Empirical evidence: access tests, config reviews, traffic inspections, audits.
- Gaps: uninspected SDKs, unknown background flows, or missing logs.

**Confidence** should be recorded separately from risk level. An "unknown due to missing evidence" scenario must not automatically default to "low likelihood."

### 5.3. Reference Qualitative Matrix

| Likelihood \ Impact | Low | Medium | High |
|---|---|---|---|
| **Low** | Low | Low–medium | Medium–high |
| **Medium** | Low–medium | Medium | High |
| **High** | Medium | High | High |

A matrix only supports **prioritization under an agreed method**; organizations must define level meanings and decision paths. Arithmetic like `3 × 4 = 12` lacks exact meaning when scales are subjective labels. Avoid using colors or sum scores as the sole excuse to pass scenarios causing exceptionally severe consequences.

### 5.4. When Evidence Is Missing, Record Uncertainty

Example:

~~~text
Risk: Third-party SDK may capture device IDs when users opt out.
Likelihood: Not yet certain.
Expected impact: High if building behavioral profiles linked to children.
Evidence: Browser test results exist; backend flow not yet verified.
Decision at this time: Do not approve SDK deployment.
Next steps: Check server-side forwarding, contracts, and SDK configs.
~~~

Recording **"insufficient evidence"** is a valuable governance conclusion. Never convert unknowns into "low" to hit acceptance thresholds.

## 6. Privacy Risk Differs from Legal Pass/Fail

At least two parallel questions exist:

1. **Have legal duties and principles been satisfied?** E.g., valid processing basis, clear notice, specific purpose, minimization, retention limit, subject rights, cross-border sharing rules if applicable.
2. **Even when obligations are addressed, what risks of harm to individuals remain?** E.g., re-identification, surveillance, unfair decisions, internal off-purpose access.

One must never "accept" a processing activity **lacking a mandatory legal basis** simply because management accepts the risk. Likewise, having a legal processing basis does not automatically prove all residual risks are acceptable.

**Decision rule:** Mandatory legal obligations, notice/consultation conditions, contract rules, or active prohibitions must be handled separately. Internal risk approval is not a license to bypass them.

## 7. What Evidence Is Needed Before Submitting for Approval?

The dossier should link **sufficient evidence from design through execution**.

| Proposed Control | Acceptable Evidence for Review | Caveats to Watch |
|---|---|---|
| **Data minimization** | Data flows, before/after schemas, synthetic request samples, API tests | Logs and SDKs might still emit excess data |
| **Authorization** | Permission matrix, unauthorized-access tests, role review results, prod configs | Service accounts or partner permissions may differ from test envs |
| **Encryption** | Transit/at-rest design, key management, config and decrypt-right checks | Holders of valid keys/permissions can still access |
| **Pseudonymization** | ID generation method, mapping/key governance, re-linkage rights, expiry | Data is often still linkable to individuals |
| **UI masking** | API payloads exclude raw data when unauthorized, DOM/copy/export tests | CSS hiding alone does not protect network responses |
| **Recipient limits** | Data/SDK map, sharing configs, contracts, and traffic test results | Vendors may have default features or server-side flows |
| **Retention and deletion** | Configured TTLs, deletion jobs, copy tests, backup and partner workflows | "Policy exists" does not prove deletion actually runs |
| **Data subject rights** | Request workflow, lookup/delete/edit tests, response times per applicable duties | Cases involving pseudonymous data, multi-system sync, or authority disputes |
| **Monitoring and response** | Alerts, minimal audit events, incident drills, log access control | Logs themselves can create new privacy risks |

### 7.1. Evidence Quality Criteria

Good evidence specifies: **source, environment, system version, timestamp, tester, scope, result, and limits**. Never treat staging UI screenshots as proof of production configs. Nor use one browser's test results to conclude all platforms behave identically.

### 7.2. Evidence Must Be Protected

DPIA/PIA files can hold infrastructure diagrams, vendor lists, synthetic sensitive data, and abuse scenarios. Restrict viewer access, avoid inserting real personal data unnecessarily, use reference IDs for risky artifacts, and manage appropriate retention periods.

## 8. Approval Decisions: States to Distinguish

A governance system may use the following states; exact names depend on policy:

| Status | Meaning and Conditions | Next Action |
|---|---|---|
| **Insufficient information** | Major gaps remain regarding data flows, subject groups, or controls | Supplement assessment; do not treat as approved |
| **Further mitigation required** | Residual risk exceeds permitted threshold or can reasonably be reduced further | Revise design, implement/test measures |
| **Conditional approval** | Specific, verifiable conditions with accountable owners | Complete conditions **before defined milestone**, especially before running corresponding processing |
| **Accepted within scope** | Residual risk meets criteria and mandatory obligations addressed | Deploy strictly within scope, monitor, and re-assess |
| **Paused / not approved** | Unacceptable risk, insufficient basis, or legal blockers | Do not deploy the processing activity under review |
| **Consultation or escalation required** | High residual risk, special legal requirements, or authority above tier | Escalate to privacy/legal/competent authority when law requires |

Conditional approvals must clearly split **pre-release mandatory conditions** from **post-release monitoring tasks**. Never use a vague line like "fix later" to legitimize launching sensitive data operations without needed controls.

### 8.1. Risk Acceptance Does Not Transfer Accountability

A contract requiring vendor indemnification or insurance reduces **enterprise financial loss**. It does not erase the risk of an individual being tracked, having health records exposed, or losing data rights. Risks to data subjects must still be treated and documented.

### 8.2. Avoid "Blanket Acceptance"

An insufficiently specific decision:

> Accept project privacy risks.

A clearer decision:

> Accept residual risk `PRIV-AN-03` at medium level for group usage stats in v2.1, limited to adult accounts in market X; exporting individual-level data to partners is not approved. Automatically reopen assessment if adding partners or extending retention.

The example illustrates phrasing only; authority and tolerance thresholds must follow organizational policy.

## 9. Who Advises, Who Is Accountable, and Who Holds Approval Authority?

DPIA/PIA must separate the **proposer of processing**, **advisor/challenger**, **control implementer**, and **decision-accepting authority**.

| Role | Typical Responsibilities | Boundary to Maintain |
|---|---|---|
| **Product owner / processing activity owner** | Describe purpose, benefits, data flows, options, and priorities | Do not self-certify unverified controls |
| **Engineers / control owners** | Design, implement, supply evidence, operate measures | Do not treat "dev complete" as achieving target risk |
| **Security and data governance teams** | Assess access, encryption, logs, backups, vendors, and testing | Security evidence does not cover all privacy impacts |
| **Privacy/DPO or equivalent** | Advise on rights, principles, subject hazards, DPIA/PIA completeness, and escalations | Exact role depends on law and org; advisor is not automatically final risk owner |
| **Legal/compliance** | Assess mandatory duties, notices, consultation, contracts, data transfers | Do not assess solely via risk scores |
| **Approving authority** | Decide within assigned accountability and thresholds | Cannot approve beyond authority or waive legal duties |
| **Independent audit/review** | Inspect evidence, consistency, and process efficacy | Does not replace operational accountability |

Under GDPR, the **data controller** is responsible for conducting a DPIA when conditions apply; Article 35(2) requires seeking the DPO's advice where designated. The DPO acts in an advisory and monitoring capacity under the regulation, not by default as the sole risk-acceptance decision maker on the controller's behalf. Specific internal approval structures must reflect legal duties and org policy.

### 9.1. Recording Dissenting Opinions

If privacy/DPO flags an unaddressed risk yet decision makers still propose deploying, **do not delete or edit away that opinion**. The record should capture the objection, evidence, decision rationale, and policy escalation steps. Dissenting views are critical inputs during future re-assessments.

## 10. High Residual Risk: Not Solved by Simply Signing an Exception

A special case occurs when, even after envisaged safeguards, processing still poses a **high risk to individuals' rights and freedoms**.

Within **GDPR**, Article 36 sets out **prior consultation with the supervisory authority** when an Article 35 DPIA indicates processing would result in a high risk in the absence of measures taken by the controller to mitigate the risk; applicability must be determined by legal/DPO based on the case, effective laws, and guidance. Do not treat this as a routine "rubber-stamp every high-score DPIA" under arbitrary internal matrices.

Practical points:

1. Clarify whether high risk is **pre-control risk**, **post-evidenced-control risk**, or **projected post-plan risk**.
2. Seek further mitigation, redesign, reduce subjects, or narrow data types.
3. If high risk remains triggering mandatory consultation, **do not deploy the corresponding processing** before completing statutory procedures.
4. Record the escalation decision, rationale, submitted docs, consultation status, and related requirements/conditions.
5. Do not use executive sign-off, partner contracts, or claims that "users consented" as blanket excuses to skip mandatory safeguards.

In other jurisdictions, impact assessment duties, filings, and notifications/consultations can differ markedly. **Do not copy GDPR thresholds or procedures as global defaults.**

## 11. Auditable Risk Register Template

A risk register needs no decorative fields; it needs enough fields to trace assessment provenance, decision makers, and treatment status.

| ID | Risk Scenario | Subject / Impact | Initial Risk | Verified Safeguards | Residual Risk | Decision / Owner |
|---|---|---|---|---|---|---|
| PRIV-01 | Analytics SDK receives exact location off-purpose | Users, inferring sensitive locations | High | SDK received no coordinates in tests; field stripped from API | Medium, ongoing vendor config monitoring needed | Accept within scope; Product Owner |
| PRIV-02 | Support staff bulk-export profile lists | Customers, contact data leak | High | Tenant isolation, export cap, and audits tested | Medium | Conditional acceptance pending service-account permission check; Data Owner |
| PRIV-03 | Copy data retention undefined | Users, data kept beyond purpose | High | Paper policy only, deletion job unverified | High / insufficient evidence | Not approved; Engineering Owner |

**Note:** Names, levels, and decisions in the table are entirely fictional. Risk `PRIV-03` must not be rated down simply because the project promises to write a deletion job later.

### 11.1. Detailed Record for One Risk Row

~~~yaml
# Illustrative example, not a mandatory legal form.
assessment:
  id: DPIA-DEMO-2026-007
  version: 2
  processing_activity: "App usage behavior analytics"
  scope: "App v2.1, adults, pilot market X"
  date_utc: "2026-11-30T04:00:00Z"

risk:
  id: PRIV-02
  scenario: "Support staff can download out-of-scope customer data"
  affected_people: "App users in relevant tenants"
  potential_harm: "Exposure of transaction history and contact info"
  inherent:
    likelihood: high
    impact: high
    confidence: medium
  controls:
    - id: CTRL-RBAC-01
      description: "Per-tenant and per-object authorization"
      status: verified
      evidence_ref: "restricted://evidence/rbac-test-v2"
    - id: CTRL-EXPORT-02
      description: "Review export service accounts"
      status: pending
      owner_role: "Platform engineering"
      due_date: "2026-12-10"
  residual_current:
    likelihood: medium
    impact: high
    rating: high
    confidence: medium
  residual_target:
    rating: medium
    conditional_on: ["CTRL-EXPORT-02 implemented and tested"]
  decision:
    status: "not_approved_for_launch"
    rationale: "Export control not yet evidenced"
    approving_role: "Controller-appointed risk authority"
    decided_at_utc: "2026-11-30T05:00:00Z"
    conditions_before_launch: ["Complete CTRL-EXPORT-02 and update DPIA"]
  next_review:
    trigger: "Export verification or support system changes"
    owner_role: "Privacy program manager"
~~~

**Key takeaway of the example:** `residual_current` remains **high**; `residual_target` is **projected**. `status: not_approved_for_launch` prevents misunderstanding a record with an approver as already cleared for launch.

### 11.2. Version and Decision History Management

Do not overwrite old conclusions when new measures arrive. One must see how version 1 looked, which controls finished in version 2, and who altered decisions. Without history, organizations struggle to explain why a once-appropriate decision stopped fitting after switching vendors or expanding data.

## 12. Approval Record: What Must a Decision Document?

A clear **decision record** should include:

- **Decision info:** DPIA/PIA ID, version, timestamp, approver name and role.
- **Permitted scope:** systems, release, subject groups, countries, purposes, data types, recipients, and duration.
- **Risk summary:** risk IDs, consequences, and residual levels; exceptionally severe cases described separately.
- **Evidence:** architecture docs, tests, vendor assessments, permission reviews, and data flows.
- **Conditions and limits:** pre-launch tasks, user caps, feature flags, shutoff or rollback conditions.
- **Advisory views:** DPO/privacy, security, legal opinions; unresolved disagreements.
- **Special duties:** conclusions on consultation/registration/notification or other requirements under applicable law.
- **Risk owner:** person accountable for post-approval tracking.
- **Re-assessment timing or events:** periodic review dates and change triggers.
- **Final status:** approved, conditionally approved, paused, rejected, or escalated.

Never store a signature disconnected from a **specific assessment version and scope**. If partners or datasets change later, the old signature does not automatically carry over.

### 12.1. Time-Bounded Approvals and Expiry Conditions

Decisions may specify expiry upon: time elapsed, scale expansion, purpose change, recipient change, new sensitive data, architecture shift, incidents, control failure, or legal basis changes. Avoid granting open-ended exemptions without re-assessment.

### 12.2. Separating Implementer, Verifier, and Approver

For example, developers build deletion features, QA tests them, and privacy reviews impacts; an ultimate authority approves within assigned scope. Separation helps prevent **self-grading one's own controls** in significant-risk situations.

## 13. Approval Flow from Assessment to Operations

~~~mermaid
flowchart TD
    A["Define processing activity, purpose, and DPIA/PIA scope"] --> B["Identify risks to individuals"]
    B --> C["Design and implement controls"]
    C --> D["Collect evidence, assess current residual risk"]
    D --> E{"Dossier complete and reliable?"}
    E -->|No| F["Supplement evidence or controls"]
    F --> D
    E -->|Yes| G{"Mandatory obligations satisfied?"}
    G -->|No| H["Pause, revise plan, and escalate to legal/privacy"]
    H --> C
    G -->|Yes| I{"Residual risk within acceptable level?"}
    I -->|No| J["Mitigate further, redesign, or evaluate consultation duty"]
    J --> C
    I -->|Yes, conditionally| K["Record clear conditions and pre-launch verification gate"]
    I -->|Yes, sufficiently justified| L["Approve by scope, duration, accountability"]
    K --> M{"Mandatory completion conditions met?"}
    M -->|No| K
    M -->|Yes| L
    L --> N["Monitor, audit, retain/delete, data rights"]
    N --> O{"Changes or new risks?"}
    O -->|Yes| B
    O -->|No| N
~~~

**Note:** Diagram illustrates governance flow; if law requires prior consultation, the dossier must go through that exact process **before the relevant processing activity is deployed**. Never use an internal acceptance branch to bypass legal requirements.

## 14. Role of Residual Risk in Product Decisions

### 14.1. Minimize Before Adding Complex Controls

If only weekly usage counts are needed, avoid storing full user-level behavioral histories layered with complex protections. Dropping fields, lowering precision, or using aggregated stats can **eliminate risk sources** more effectively than accepting an overly granular data warehouse.

### 14.2. Conditional Acceptance Is Not a Blanket Excuse to Defer Everything

Potentially reasonable example: piloting with a small user group using synthetic or aggregated data while finishing analytics tool testing before enabling user-level collection. Conditions must bound **the exact unverified portion**.

Inappropriate example: letting an SDK capture exact location from all customers immediately simply because developers promise to lower granularity in a future update.

### 14.3. Purpose Changes Require Re-Assessment

A DPIA/PIA approved for "dispatching rides" does not automatically approve using location history to evaluate student behavior or build ad profiles. New uses can alter affected groups, impacts, and notice duties. Return to assessment scoping.

## 15. Practice Scenario: Student Bus Tracking App

**Hypothetical context:** A school provides an app for parents to track shuttle buses. Initial proposal captures GPS from students' phones all day, stores 12 months, and lets school staff view detailed history.

### 15.1. Identifying Initial Risks

- **R1 — Route tracking:** Continuous coordinates can reveal homes, schools, and where children spend time; impact can be severe.
- **R2 — Unauthorized access:** Ex-guardians or unrelated staff might still view locations.
- **R3 — Excessive retention:** Long-term history amplifies harm upon unauthorized access.
- **R4 — Data inaccuracy:** Phone GPS does not prove the child boarded the bus, risking false alerts or flawed judgments.

### 15.2. Privacy by Design Measures

The project team revises design:

1. Use **vehicle location during active trips** and confirmed pickup/drop-off status instead of continuous child phone GPS.
2. Parents view only trips involving children with valid relationships; permissions verified server-side.
3. Display "arrived at stop / arrived at school" status if sufficient for purpose; limit real-time coordinates.
4. End location visibility when the trip finishes.
5. Limit detailed location retention shorter per approved purpose, with deletion jobs and copy checks.
6. Separate operational logs from location data and govern map vendors.
7. Provide verification, false-alert correction, and guardianship-change handling workflows.

### 15.3. Example Assessment and Decision

| Risk | Initial | Evidenced Controls | Residual | Sample Decision |
|---|---|---|---|---|
| R1 — Tracking children | High | No child GPS captured; trip auto-expires; API returns status only as needed | Medium | Consider accepting within trip scope |
| R2 — Wrong-permission viewing | High | Per-trip auth and guardianship tests passed | Medium | Monitor relationships periodically and audit |
| R3 — Over-long retention | High | TTL designed yet deletion job unverified | High / insufficient evidence | **Not approved** to store real data under plan |
| R4 — False alerts | Medium–high | Independent confirmation event separate from GPS, fix flow | Low–medium | Accept per approved test criteria |

**Outcome:** If R3 is a mandatory pre-operational condition, approvers cannot deem the whole product ready simply because the other three scenarios are handled. A trial using synthetic data or a non-history design may be scoped while awaiting verification; the decision must state that exact boundary.

### 15.4. Sample Conditional Approval Statement

> Permit testing the trip-status feature using synthetic data, restricted to the QA team. Do not authorize operating with real children's data until retention controls are completed and verified, guardian permissions reviewed, and the DPIA updated. Decision to be re-reviewed once evidence is attached.

This phrasing clearly separates **what is permitted now** from **what remains blocked**.

## 16. Tracking Risk Post-Launch: Operations Are Part of Approval

Some controls degrade over time. For instance, support accounts gain broader rights, vendor SDKs ship new features, deletion jobs stall, or new datasets raise re-identification risk.

To keep decisions valid, monitor:

| Signal | What to Monitor | When to Review |
|---|---|---|
| **Data field changes** | Adding IDs, location, children's data, granular events | Before fields enter live collection |
| **Purpose changes** | Analytics data repurposed to marketing or scoring | Before new usage |
| **Recipient changes** | New vendors, cross-border sharing, new APIs | Before integration or sharing |
| **Access permissions** | New roles, bulk rights, service accounts | When configs change or drift detected |
| **Retention/deletion** | Jobs fail, copies unpurged, durations extended | Immediately upon notable deviation |
| **Incidents and user reports** | Complaints, anomalous access, misrouted alerts | Upon signs of unassessed harm |
| **Tech and auxiliary data** | New AI models, new join sources, new IDs | When re-identification or inference risk rises |
| **Regulations or policies** | New obligations, legal scope shifts | Per compliance update workflow |

### 16.1. Defining Metrics to Verify Controls Stay Active

Track unauthorized PII fields appearing in logs, denied unauthorized API calls, overdue deletion jobs, lingering permissions of departed staff, unreviewed vendor config changes, or overdue data-rights requests.

**Avoid turning privacy monitoring into collecting unnecessary new personal data.** Use minimal metrics and logs, restrict viewer permissions, and limit retention.

### 16.2. Scheduled and Event-Driven Reviews

Some organizations set periodic review schedules; outside schedules, meaningful changes must **trigger** immediate re-assessment. No single fixed interval fits all activities. Risk level, tech shifts, subject groups, and legal conditions dictate frequency.

## 17. Connection to Transparency, Subject Rights, and Data Retention

Risk approval cannot be isolated from duties toward individuals:

- **Transparent notice:** DPIA/PIA may conclude lower purpose-misunderstanding risk after notices are clarified and UI tested. Verify actual copy and presentation.
- **Rights of access, rectification, erasure, objection, and other applicable rights:** Verify operational flows, including data at vendors, copies, tokens, and derived data.
- **Data minimization:** Never use an "accepted" risk level to retain data unneeded for the purpose.
- **Sharing:** Approval decisions must describe recipients, their purposes, and access; expanding recipients can invalidate the decision.
- **Retention and deletion:** Evidence configured and enforced durations; handle backup copies, logs, and exports per applicable rules.
- **Incident response:** Upon breaches, re-evaluate assumptions on likelihood, impact, and control efficacy; never use prior DPIA approval to evade investigations or notification duties.

A system may score low risk at assessment time, yet adding a processing purpose or losing a key control requires **revisiting the old decision**.

## 18. Common Mistakes

- **"Management signature means legal compliance."** False: internal approval does not erase statutory obligations.
- **"Control is in backlog so risk already dropped."** False: separate current from target levels; assess by evidence.
- **"One total risk score suffices for the whole DPIA."** False: can mask a very severe scenario, especially with children's or sensitive data.
- **"Low business risk means low privacy risk."** False: must examine impacts on individuals.
- **"DPO approves on behalf of all other roles."** Not true by default: controller accountability and advisory roles follow law and org structure.
- **"Once a DPA is signed, the partner poses zero risk."** False: must verify actual data, permissions, and technical behavior.
- **"Encrypted or pseudonymized data has no privacy left to protect."** False: decryption, linkability, and authorized access still require assessment.
- **"Consent permits any form of tracking."** False: purpose, scope, validity, and other obligations still apply.
- **"Test-environment evidence suffices for all operating conditions."** False: must record limits and check live deployment configs.
- **"No need to log objections if ultimately approved."** False: lacking opinion history erodes accountability.
- **"One DPIA lasts forever."** False: changes in data, purpose, tech, or recipients alter risk.
- **"High residual risk just needs signing an exception."** False: must evaluate further mitigation and escalation/consultation duties if applicable.

## 19. Practical Exercises

### Exercise A — Current or Target Risk?

A project logs customer addresses in access logs. Developers promise to mask addresses in the next update; QA has not verified yet. The DPIA report marks "residual risk: low" because "masking is planned."

**Task:** Point out the methodological flaw and rewrite the conclusion.

**Hint:** Masked logs are currently unverified; residual risk must reflect active configuration. Write "target low after control is implemented and verified," plus pre-release conditions and owner.

### Exercise B — Sufficient Evidence to Accept?

Support says "nobody downloads others' data anymore" yet has not tested the export API, while UI views are properly authorized.

**Task:** List needed supplemental evidence and proper approval status.

**Hint:** Test export API per tenant/record, review service accounts, audits, and extraction caps. Rate uncertainty as unclear; do not approve export flow while key controls remain unverified.

### Exercise C — Who Holds Approval Authority?

Product owner, security, and DPO disagree on necessity of location history. Product owner wants to use a single signature to close the DPIA.

**Task:** Design the challenge workflow, decision authority, and legal notes.

**Hint:** Record each view and evidence; identify controller/authorized person; consult DPO and legal; assess mandatory duties, residual risk, and mitigation; record scoped decision.

### Exercise D — When to Reopen?

A DPIA approved aggregated analytics. Six months later, the project adds an ad SDK and shares persistent cross-service IDs with a new partner.

**Task:** Why may the old decision no longer apply? What needs updating?

**Hint:** Purpose, recipients, linkability, and retention may have changed. Rebuild data flows, assess individual tracking risks, notice/data-rights duties, control effectiveness, and re-approve under new scope.

## 20. Pre-Sign-Off Checklist

- [ ] Purpose, processing basis, data scope, subject groups, and recipients identified.
- [ ] Risk scenarios for individuals fully mapped, including children or sensitive data where relevant.
- [ ] Initial and residual risk assessed consistently with rationale.
- [ ] **Implemented/verified controls** separated from merely planned controls.
- [ ] Evidence specifies version, environment, timestamp, tester, and limits.
- [ ] Gaps and uncertainty recorded clearly; missing evidence never treated as low risk.
- [ ] Accountable owners assigned for each risk, action, deadline, and re-assessment.
- [ ] Mandatory legal duties and consultation/escalation triggers reviewed within applicable scope.
- [ ] Input gathered from Privacy/DPO, legal, security, and needed groups; dissent preserved.
- [ ] Decision records **accepted risk level, scope, conditions, duration, and authority**.
- [ ] Pre-operational mandatory conditions tied to concrete verification gates.
- [ ] Internal approval never used to legitimize non-compliant or off-purpose processing.
- [ ] Transparent notices, subject rights, sharing, retention, and deletion reviewed in practice.
- [ ] Plans exist to monitor control efficacy, handle incidents, and reopen assessments upon changes.
- [ ] DPIA/PIA dossiers and evidence protected, version-controlled, and access-restricted.
- [ ] Final approval matches proper role, timestamped, and not treated as indefinite.

## 21. Key Takeaways

**Residual risk is risk that can still affect individuals after safeguards have actually been deployed and evaluated.** A DPIA/PIA is useful only when the final decision connects harm scenarios, control evidence, legal boundaries, authority, and monitoring plans.

A good decision clearly states **what is permitted, what is not yet permitted, why, who is accountable, and when to re-assess**. If critical controls lack evidence or residual risk exceeds allowed levels, revise design, narrow scope, pause, or escalate per rules. This is part of practicing Privacy by Design, managing sharing, retention, deletion, and protecting data subject rights in the `SECURITY_DATA_PROTECTION_PRIVACY` module.

### Guiding References

- **Regulation (EU) 2016/679 (GDPR)** — Article 5 (principles), Articles 24–25 (controller responsibility and data protection by design), Article 35 (DPIA), Article 36 (prior consultation), Article 39 (DPO tasks): https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **European Data Protection Board / WP29 — Guidelines on Data Protection Impact Assessment (WP248 rev.01):** identifying high-risk processing and organizing DPIAs within GDPR scope: https://ec.europa.eu/newsroom/article29/items/611236
- **ICO — Data protection impact assessments:** guidance on conducting, documenting, and reviewing DPIAs under relevant law: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/guide-to-accountability-and-governance/data-protection-impact-assessments/
- **NIST Privacy Framework:** methodology for identifying, assessing, and governing privacy risks: https://www.nist.gov/privacy-framework
- **ISO/IEC 29134 — Guidelines for privacy impact assessment:** PIA methodology guidance; verify version and access terms from the standards organization.

This lesson covers methodology and accountability, not legal advice. All specific consultation, approval, notification, or timeline duties must be verified against effective laws in the deployment country, industry, and timeframe.
