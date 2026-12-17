# Determining Residual Risk

Residual risk is the portion of risk that still exists after an organization has applied controls or treatment measures. Determining residual risk helps the organization understand its actual remaining exposure, compare it against risk appetite and tolerance thresholds, and decide whether further treatment is required or whether it can be accepted under proper authority.

In the **SECURITY_GOVERNANCE_RISK** module, risk assessment does not end when a treatment plan is approved or a security tool is deployed. The organization must verify whether controls are properly designed, deployed across the full scope, and operating effectively; then reassess the risk scenario using consistent criteria. Results must be backed by rationale, an owner, a decision, and evidence to support monitoring and audit.

## 1. What is residual risk?

Residual risk is the level of risk still present after accounting for applied controls or after executing a treatment plan. Controls can reduce the likelihood of an event occurring, reduce impact when the event occurs, or both. However, a measure rarely eliminates every possibility and consequence completely.

For example, an organization deploys multi-factor authentication (MFA) for administrative accounts to reduce takeover risk. MFA increases difficulty for attackers, yet risks remain from compromised devices, stolen login sessions, configuration exceptions, or unprotected recovery accounts. The risk remaining after accounting for MFA and related controls is residual risk.

Residual risk must be assessed against a concrete scenario. One should not write generically "residual risk is medium" without specifying:

- Which assets, services, or objectives could be affected.
- Which events could occur and which conditions facilitate them.
- Which controls are being credited.
- To what extent controls have been verified.
- Against which criteria residual likelihood and impact are evaluated.
- Who is responsible for monitoring and who holds acceptance authority.

A decision to accept residual risk does not make the risk disappear. It confirms the organization understands the remaining risk level, has weighed options, and permits continuation within approved scope, duration, and conditions.

## 2. Distinguishing inherent risk, current risk, and residual risk

These three concepts frequently appear in risk assessments, though usage may vary across methodologies. Organizations must define them consistently within assessment criteria.

- **Inherent risk:** the risk level of the scenario before accounting for controls, per the chosen assessment methodology.
- **Current risk:** the risk level at the time of assessment when considering controls currently genuinely operating.
- **Residual risk:** the risk level still remaining after applying implemented and verified treatment measures.

In some processes, the term residual risk is used for risk after accounting for all existing controls. In the risk treatment process, it may denote what remains after implementing a treatment plan. Therefore, records must specify the state being evaluated: pre-control, post-existing controls, or post-specific treatment actions.

| State | Question | Example |
|---|---|---|
| Inherent risk | Before accounting for controls, what level of risk could the scenario pose? | Admin accounts could be compromised and sensitive data accessed |
| Current risk | How do operating controls change the scenario? | MFA, privilege limits, and login monitoring are operating |
| Post-treatment residual risk | After completing treatment actions, what risk still remains? | Some risks from session hijacking or recovery accounts persist |

These three labels should not be used interchangeably. If a report presents only a single score without stating the state, readers may misunderstand how much risk has been reduced.

## 3. Residual risk is not simple subtraction

Residual risk cannot always be calculated by taking an inherent risk score and subtracting control points. Likelihood and impact do not always decrease linearly; controls may depend on one another, contain gaps, or fail to operate as designed.

For example, an organization may deploy encryption at rest. This measure helps reduce the impact of stolen storage media, yet does not necessarily reduce the risk of an authorized user misusing data. The residual risk level depends on the specific scenario and protection objective.

An appropriate approach is:

1. Re-describe the scenario after accounting for verified controls.
2. Assess residual likelihood.
3. Assess residual impact.
4. Apply the organization's approved criteria and matrix.
5. Record rationale, assumptions, and result limitations.

If the organization uses a numerical model, calculation rules, scale meanings, and applicability conditions must be defined. One should not invent arbitrary formulas or use score multiplication to obscure severe impacts, mandatory obligations, or dependency risks.

## 4. How controls affect residual risk

Controls can act on risk in multiple ways:

- **Preventive:** reduce the likelihood of an event occurring, e.g., MFA, least privilege, secure configuration, and training.
- **Detective:** shorten detection time or increase awareness, e.g., log monitoring and anomalous behavior alerts.
- **Response:** limit blast radius or impact duration, e.g., account locking, device isolation, and response procedures.
- **Recovery:** reduce prolonged consequences, e.g., backups, contingencies, and recovery plans.
- **Transfer or sharing:** allocate part of loss or liability under contracts or insurance, while the organization retains its obligations.

A scenario may require multiple control layers. For instance, MFA helps prevent account takeover; monitoring helps detect anomalous logins; account locking procedures contain incidents; backups and recovery procedures support data restoration. Assessing residual risk must examine these layers holistically along with the dependencies between them.

One should not assume that having many controls guarantees low residual risk. Controls may share reliance on one identity source, one vendor, or one operational procedure; if the shared component suffers an incident, multiple defensive layers can degrade simultaneously.

## 5. Verifying controls before crediting effectiveness

Only relevant controls backed by sufficient grounds should be credited when assessing residual risk. Three dimensions must be distinguished:

1. **Design:** is the control designed to address the cause or reduce the impact of the scenario?
2. **Implementation:** has the control been applied to the right systems, data, users, and scope?
3. **Operating effectiveness:** has the control operated properly, frequently enough, and consistently over the assessment period?

For instance, a policy requiring admin accounts to enable MFA is evidence of a design requirement. A configuration screenshot of one account is evidence of state at a point in time. A list of all admin accounts, configuration reports, authentication logs, and sample check results support assessing implementation and operation.

| Control Status | How to Handle During Assessment |
|---|---|
| Not yet designed | Credit zero risk reduction effectiveness |
| Designed but not yet implemented | Record as planned or proposed control; do not count as operating |
| Implemented but lacks operating evidence | Explicitly note verification limit; do not assume full effectiveness |
| Operating with appropriate evidence | May credit effectiveness across the verified scope and period |
| Operating with exceptions or findings | Assess impact of exceptions and remaining effective portion |
| No longer suitable or outdated | Do not rely on that control until re-confirmed |

If only part of the scope is verified, results should not be generalized to the entire system. Explicitly record uninspected account groups, environments, or periods.

## 6. Defining assessment scope and timing

Residual risk is meaningful when tied to a clear scope and point in time. The same scenario can carry different risk levels between test and production environments, between public and sensitive data, or before and after a major change.

Records must define:

- Systems, assets, processes, or services being assessed.
- Boundaries and dependent components.
- Involved units, users, and vendors.
- Specific risk scenario.
- Credited controls and applicable scope.
- Assessment point in time or timeframe.
- Assumptions, data limitations, and unverified portions.

Distinguish assessment date from acceptance duration. For example, assessing residual risk on June 30 does not mean an acceptance decision automatically holds indefinitely. Decisions require a review date and events triggering earlier reassessment.

## 7. Assessing residual likelihood

Residual likelihood is the likelihood that the scenario still occurs after accounting for verified controls. Assessment must rest on data and context, not merely the feeling that the organization has deployed many tools.

Factors to examine:

- Exposure to threat sources or event-triggering conditions.
- Exploitability of remaining weaknesses.
- Actual coverage of preventive controls.
- Possibility of bypassing or disabling controls.
- Operational frequency and quality.
- Monitoring, incident, and prior finding results.
- Reliance on people, vendors, and other systems.
- Exceptions, legacy accounts, configuration drift, or uncovered environments.

For example, MFA is enabled for most accounts, yet service accounts or emergency accounts lack MFA. If those accounts hold high privileges without compensating controls, the likelihood of the takeover scenario may remain significant.

A qualitative scale may use levels such as rare, unlikely, possible, frequent, and almost certain. Each level needs descriptions of frequency, conditions, and reference data. Organizations must clearly specify how to handle cases where data is insufficient to estimate.

## 8. Assessing residual impact

Residual impact is the plausible consequence if the scenario still occurs after accounting for control measures. A control may reduce likelihood without significantly reducing severity when the event succeeds.

For example, disk encryption can reduce data exposure risk when a device is lost. However, if a valid user account is compromised and data is accessed through the application, disk encryption may not reduce the impact of that scenario.

When assessing impact, examine:

- Scope of affected data, systems, users, or services.
- Asset sensitivity and value.
- Outage duration and recovery capability.
- Impact on confidentiality, integrity, and availability.
- Financial loss, remediation costs, and compensation.
- Legal, contractual obligations, and notification requirements.
- Effects on customers, employees, partners, and individuals.
- Reputation, trust, and ability to continue operations.

Recovery measures can reduce outage duration or data loss levels, yet require test evidence. A recovery plan that has never been drilled is insufficient to assume impact has been reduced as designed.

## 9. Using consistent criteria and assessment matrices

Organizations must predefine how likelihood and impact combine to rate residual risk levels. Scales require descriptions, examples, and action thresholds.

Illustrative qualitative matrix example:

| Residual Likelihood \ Residual Impact | Low | Moderate | High | Severe |
|---|---|---|---|---|
| Rare | Low | Low | Medium | High |
| Unlikely | Low | Medium | High | High |
| Possible | Medium | Medium | High | Very High |
| Frequent | Medium | High | Very High | Very High |
| Almost certain | High | Very High | Very High | Very High |

This is an illustrative example only, not a mandatory matrix for every organization. Organizations must calibrate to their risk appetite, tolerance thresholds, industry, and plausible consequences. For risks involving legal obligations or human safety, dedicated escalation rules are needed rather than letting composite scores lower priority.

Scores between two risks should not be compared if scales, definitions, or assumptions differ. When methodology changes, record the criteria version to explain changes in rating levels.

## 10. Distinguishing projected residual risk from actual residual risk

In treatment plans, organizations often estimate the remaining risk level after completing actions. This is **projected (target) residual risk**. It is a planning target or assumption, not yet a verified outcome.

**Actual residual risk** is the risk level assessed after measures have been implemented and backed by sufficient evidence of coverage and operating effectiveness.

| State | Assessment Basis | Usage |
|---|---|---|
| Projected residual risk | Control design, plans, and effectiveness assumptions | Estimating outcomes, budgeting, and planning |
| Actual residual risk | Implemented controls, operational results, and evidence | Acceptance decisions, supplemental treatment, and reporting |

For example, a project expects MFA to drop account takeover likelihood from "frequent" to "unlikely." Only after confirming all in-scope accounts are configured, exceptions are resolved, and authentication activity is tested does the organization have grounds to rate the actual level.

If controls are not completed on schedule, update status and do not report projected residual risk as though already achieved.

## 11. Handling uncertainty, missing data, and assumptions

Residual risk assessments always carry uncertainty. Incident data may be scarce, logs may be missing, vendors may withhold full evidence, or controls may be tested only via sampling.

Record:

- Which data is available and its source.
- Which data is missing or unreliable.
- Assumptions used for the assessment.
- Uninspected scope.
- Degree of uncertainty's effect on likelihood and impact.
- Supplemental measures to reduce uncertainty, such as expanding testing, increasing monitoring, or requesting independent evidence.

Do not automatically assign a low level when data is missing. If likelihood or impact cannot be determined, use an "insufficient information" status and require supplemental assessment. In the interim, owners must weigh precautionary measures commensurate with potential severity.

Assumptions require a confirmer and re-verification deadline. If assumptions change, residual risk results must also be revisited.

## 12. Examining dependencies and concentration risk

A control may depend on other assets or services. For example, MFA relies on the identity service, monitoring relies on the log collection platform, and backups depend on administrative accounts and storage providers.

When assessing residual risk, check:

- Do controls share a single system or vendor?
- Could a single common fault disable multiple controls simultaneously?
- Are administrative privileges and emergency accounts protected independently?
- Can the vendor provide sufficient evidence and support when an incident occurs?
- Is there a fallback when key services or personnel are unavailable?
- Can individual risks combine into a larger impact?

For instance, an organization may hold two backup copies, yet both sit under the same administrative account and same environment. Compromise of that account can affect both production data and backups. Thus, copy count alone does not prove low risk; independence, recoverability, and access permissions must be assessed.

## 13. Comparing residual risk against appetite and tolerance

After assessment, compare residual risk against the appetite and tolerance thresholds established by the organization.

- **Risk appetite:** types and levels of risk the organization is willing to accept while pursuing objectives.
- **Risk tolerance:** specific limits for risks or operations, typically expressed via thresholds, metrics, or conditions.
- **Risk capacity:** maximum risk the organization can bear before its ability to sustain operations or meet objectives is severely threatened.

Residual risk may be classified as:

- Within appetite and tolerance: continue monitoring under established mechanisms.
- Near threshold: increase monitoring, define contingency actions, and set reassessment timing.
- Exceeding threshold: requires further treatment, operational change, or escalation to authorized decision-makers.
- Exceeding risk capacity or carrying unacceptable consequences: may require halting or altering the activity.

Being within appetite does not mean the risk needs no monitoring. Conversely, a low-scoring risk may still require treatment if tied to mandatory obligations, individual rights, or zero-exception requirements.

## 14. Decisions to accept residual risk

Accepting residual risk is a deliberate decision by an authorized individual after reviewing risk level, treatment options, and consequences. The decision must not default to operators or control implementers.

An acceptance record should contain:

1. Risk scenario ID and description.
2. Affected assets, processes, and scope.
3. Inherent risk, existing controls, and actual residual risk.
4. Evidence of control design, implementation, and effectiveness.
5. Acceptance rationale and options considered.
6. Impact if the risk occurs.
7. Risk owner and approver per authority.
8. Acceptance duration, review date, and expiration conditions.
9. Maintained controls and warning indicators.
10. Reassessment triggers.

Silence, non-response, or continued operation must not be treated as evidence of risk acceptance. An explicit, recorded, and traceable decision is required.

Approvers must understand the remaining risk rather than merely signing off on a score. Approval submissions should explain the scenario, controls, limits, alternatives, and plausible consequences.

## 15. When is accepting residual risk not permitted?

Not every risk can be accepted through an internal decision. Certain legal obligations, licensing conditions, contractual commitments, or human protection requirements cannot be waived simply because leadership agrees to bear the risk.

Distinguish:

- **Accepting residual risk:** accepting remaining uncertainty or loss potential while still meeting applicable obligations.
- **Accepting non-compliance with obligations:** not a right an internal governance decision can create on its own.
- **Valid exceptions:** exist only when the source of the obligation permits them and the authorized regulator or party grants approval under proper mechanisms and conditions.

If current controls do not yet meet mandatory obligations, the organization must find ways to comply, alter processes or services, seek valid guidance or approval where such a mechanism exists, or stop the relevant activity. Risk owners and approvers cannot turn a mandatory obligation into an optional one by marking it "accepted."

## 16. Planning supplemental treatment when residual risk exceeds thresholds

If actual residual risk exceeds appetite or thresholds, the organization must select follow-up actions. Options may include:

- Adding preventive, detective, response, or recovery controls.
- Expanding coverage of existing controls to cover omitted accounts, systems, or data.
- Changing architecture, processes, or configurations.
- Reducing access privileges, reducing data, or limiting functionality.
- Changing vendors or adding contractual terms and monitoring mechanisms.
- Halting or postponing operations until risk is suitably reduced.
- Allocating resources and escalating the issue to governance levels.

Plans must specify actions, accountable individuals, deadlines, resources, dependencies, completion criteria, and evidence to collect. Projected residual risk after actions should be estimated, yet evidence must be reassessed after deployment.

If actions are delayed, update the risk and report per thresholds. Risk levels in the register should not be recorded lower than reality simply because a treatment plan was approved.

## 17. Monitoring residual risk over time

Residual risk can shift as environments, assets, threats, controls, or operations change. Acceptance decisions must be reviewed periodically and upon significant events.

Reassessment triggers:

- Occurrence of an incident, near miss, or detected control failure.
- Changes to systems, data, architecture, or access permissions.
- Vendor or subcontractor changes to services, locations, or controls.
- Emergence of new vulnerabilities or attack techniques.
- Test results showing controls failed.
- Metrics crossing thresholds or worsening risk trends.
- Changes to legal, contractual obligations, or risk appetite.
- Changes in accountable personnel, resources, or operating conditions.
- Arrival of the review date or acceptance expiration.

Monitoring is not merely updating a date in the register. Examine whether new data alters likelihood, impact, or control effectiveness, then decide whether treatment or re-approval is needed.

## 18. Metrics supporting residual risk monitoring

Metrics should reflect both control status and remaining exposure. Usable metrics:

| Metric Group | Example | Meaning |
|---|---|---|
| Control effectiveness | % of critical controls passing testing | Evaluates how well controls genuinely operate |
| Exceptions | Count of active, overdue, or unapproved exceptions | Identifies unresolved gaps |
| Remediation | Count of overdue treatment actions by risk level | Tracks prolonged exposure |
| Incidents | Count of incidents or near misses tied to scenario | Supplies data to update likelihood |
| Coverage | % of assets or accounts within control scope | Spots omitted portions |
| Review | % of acceptance decisions reviewed on time | Tracks validity of decisions |
| Trend | Change in residual risk across periods | Recognizes rising or falling risk |
| Evidence | % of controls with sufficient, traceable evidence | Evaluates verifiability |

Each metric needs a definition, data source, owner, frequency, threshold, and breach action. Do not use a single metric alone to conclude residual risk is low. For example, a high control pass rate does not reflect uncontrolled risks or omitted scope.

## 19. Evidence required when determining residual risk

An assessment can be audited when records store complete rationale and decisions. Evidence typically includes:

- Scenario description and assessment criteria.
- Inherent risk assessment and pre-treatment state.
- List of relevant controls and control owners.
- Design documentation, configurations, and deployment coverage.
- Operating test results, logs, samples, and monitoring reports.
- Exceptions, findings, and corrective actions.
- Basis for evaluating residual likelihood and impact.
- Comparison against appetite and tolerance thresholds.
- Acceptance decision or supplemental treatment plan.
- Approval evidence, duration, and review schedule.
- Post-decision metrics and monitoring results.

Evidence requires source, timestamp, scope, provider or approver, and traceability. A control plan or owner assertion alone is insufficient to prove controls operate. If evidence is incomplete, state limitations and their effect on conclusions clearly.

## 20. Practical example: Residual risk of an account takeover scenario

An enterprise uses a CRM system containing customer data. The risk scenario is an attacker obtaining employee login credentials via phishing emails and accessing data without authorization.

**Pre-treatment:** the organization determines accounts have data access, MFA is not fully applied, some employees hold broader privileges than needed, and login alerts are not continuously monitored. Inherent risk is assessed against internal criteria based on likelihood and impact.

**Implemented controls:**

- Enabled MFA for user accounts and privileged accounts in scope.
- Narrowed permissions by role and job need.
- Reviewed inactive accounts and excessive permissions.
- Configured anomalous login alerts.
- Established account-locking and incident response procedures.

**Verification:** the assessment team inspects account lists, MFA configuration reports, actual permissions, login logs, review outcomes, and handling tickets. They discover service accounts without MFA and record them separately; operations explains alternative authentication and provides evidence of compensating controls.

**Residual risk assessment:** likelihood may drop thanks to MFA and access controls; impact may remain high if a broad-privilege account is compromised or data is bulk-exported. Results must account for service accounts, session hijacking potential, and monitoring effectiveness.

**Decision:** if residual risk falls within thresholds, the Risk owner submits to authorized leadership for time-bound acceptance, conditioned on resolving service accounts and monitoring alerts. If thresholds are exceeded, the organization must add controls or restrict functionality before proceeding.

The example shows that enabling MFA does not automatically make residual risk low. Conclusions depend on scope, exceptions, and operating evidence.

## 21. Practical example: Residual risk of an outsourced backup service

A critical business system uses a backup service operated by an external vendor. The risk scenario is backup data failing to restore when the primary system suffers an outage or malware encryption.

Controls include backup encryption, segregation of administrative privileges, isolated backup storage, and periodic recovery testing. When determining residual risk, examine:

- Actual scope of data and systems backed up.
- Independence of copies and administrative permissions.
- Job success/failure logs and error handling.
- Ability of the vendor to access or delete copies.
- Recovery test results and actual durations.
- Agreed RTO/RPO and achieved results.
- Communication, support, and handling procedures when the vendor suffers an outage.

If testing restores only a small data subset, do not extrapolate that the entire system can recover on target. Residual risk must reflect untested scope, vendor reliance, and recovery capability under real incident conditions.

## 22. Process for determining residual risk

A practical process can be deployed through these steps:

1. Confirm scenario, scope, assets, and affected objectives.
2. Record inherent risk and applicable assessment criteria.
3. List relevant controls, owners, and coverage scope.
4. Check design, implementation, and operating effectiveness of each control.
5. Identify exceptions, weaknesses, and dependencies that may reduce effectiveness.
6. Re-evaluate residual likelihood.
7. Re-evaluate residual impact.
8. Apply the approved matrix or assessment methodology.
9. Record assumptions, uncertainty, and evidence limitations.
10. Compare residual risk against appetite, thresholds, and mandatory obligations.
11. Decide on supplemental treatment, authorized acceptance, or operational changes.
12. Save evidence, assign a monitor, and set a reassessment date.

~~~mermaid
flowchart TD
    A[Confirm scenario and scope] --> B[Record inherent risk]
    B --> C[List relevant controls]
    C --> D[Inspect design, implementation, and operation]
    D --> E{Sufficient evidence and effective controls?}
    E -->|Not yet| F[Record gaps and uncertainty]
    E -->|Sufficient| G[Assess residual likelihood and impact]
    F --> G
    G --> H[Determine residual risk]
    H --> I[Compare appetite and thresholds]
    I --> J{Within limits?}
    J -->|Yes| K[Submit for acceptance and set review schedule]
    J -->|No| L[Supplemental treatment or change operations]
    L --> D
    K --> M[Monitor metrics and trigger events]
    M --> N[Reassess upon change]
    N --> C
~~~

The process requires clear checkpoints. If a control has not yet been verified, reflect that in the assessment rather than assuming effectiveness. If residual risk exceeds thresholds, follow-up actions must be assigned and tracked to completion.

## 23. Common mistakes

- Treating residual risk as a remaining score after subtracting a control percentage.
- Confusing projected residual risk with actual residual risk.
- Counting controls still only in plans as if already operating.
- Using policies or configurations as sole evidence of control effectiveness.
- Failing to check scope, exceptions, and omitted accounts.
- Lowering impact simply because preventive measures exist, even though they do not reduce consequences once the event occurs.
- Failing to examine shared dependencies and concentration risk.
- Assigning a low rating when data or evidence is missing.
- Accepting risk beyond authority or without an expiration date.
- Using internal decisions to bypass mandatory legal or contractual obligations.
- Failing to update assessments when incidents or major changes occur.
- Closing treatment plans without verifying actual outcomes.

## 24. Self-review checklist when determining residual risk

| Question | Required Evidence or Action |
|---|---|
| Are the scenario and scope clear? | Description of events, assets, processes, and boundaries |
| Against which criteria is inherent risk determined? | Methodology, scales, and rationale |
| Are relevant controls completely listed? | Control inventory, owners, and scope |
| Does control design address the right scenario? | Design description and control requirements |
| Is the control implemented across full scope? | Configurations, target lists, and check results |
| Has operating effectiveness been verified? | Logs, reports, samples, and execution evidence |
| Have exceptions and dependencies been accounted for? | Exception lists, vendors, and shared components |
| Are residual likelihood and impact grounded? | Updated analysis and supporting data |
| Have uncertainty and limitations been recorded? | Assumptions, missing data, and verification plans |
| Does residual risk fall within appetite and thresholds? | Comparison against criteria and applicable obligations |
| Does the acceptor hold proper authority? | Authority matrix and approval decision |
| Are duration and review conditions clear? | Expiration date, metrics, and trigger events |
| Is evidence traceable? | Records, reference IDs, sources, and confirmers |

## 25. Learning outcome self-check

After completing this lesson, learners should be able to:

1. Explain residual risk and distinguish it from inherent risk, current risk, and projected residual risk.
2. Describe how preventive, detective, response, and recovery controls influence risk.
3. Distinguish design, implementation, and operating effectiveness of controls.
4. Re-evaluate likelihood and impact after accounting for verified controls.
5. Use consistent criteria and matrices without relying on arbitrary point subtraction.
6. Record uncertainty, missing data, exceptions, and dependencies.
7. Compare residual risk against appetite, tolerance thresholds, and mandatory obligations.
8. Identify authorized acceptors and decision conditions.
9. Plan supplemental treatment and monitor residual risk over time.
10. Maintain evidence to justify assessments and governance decisions.

Determining residual risk helps an organization understand what risk remains after protective measures, know which controls are genuinely effective, and make grounded decisions to continue, treat further, or change operations. When assessments rest on scenarios, evidence, and consistent criteria, risk owners can clearly account for remaining risk levels, acceptance conditions, and when reassessment is required.
