# Audit Observation

An audit observation is an item recorded by an auditor when comparing actual conditions against audit criteria and identifying conformity, deviations, risks, or improvement opportunities that warrant discussion. A quality observation must rest on verifiable evidence, accurately describe scope, explain the significance of the issue, and be communicated clearly so responsible parties understand, respond, and decide on actions.

In external audits, audit observations may appear in financial statement audits, internal control audits, information security assessments, certifications, compliance audits, or specialized assurance engagements. Observation scope and classification depend on each engagement's objectives, criteria, standards, and terms. A finding in a financial audit report does not automatically equate to a finding in an ISO/IEC 27001 assessment or a service organization controls report.

In the **SECURITY_GOVERNANCE_RISK** module, audit observations help organizations understand weaknesses in information security governance, risk management, and controls through an independent lens. Observations may relate to risk governance, appetite, authorization, access controls, supplier management, incident handling, data protection, control evidence, and residual risk acceptance. The auditee owns management and remediation; the external auditor collects evidence, evaluates against agreed scope, and reports objective outcomes.

## 1. What is an audit observation?

An audit observation is an item noted during an audit when evidence indicates actual conditions require clarification or carry significance for audit objectives. Observations may represent:

- a deviation from policies, procedures, contracts, standards, or legal mandates;
- a weakness in control design or operation;
- an unidentified or inadequately treated risk;
- an instance of non-compliance;
- a data quality or evidence reliability issue;
- a dependency or concentration point affecting multiple services;
- a notable good practice or strength;
- an opportunity to enhance efficiency, consistency, or monitoring capability.

Not every observation constitutes a violation or critical finding. Some observations simply require clarification, while others become formal findings once verified and evaluated against audit criteria.

### 1.1. Purpose of audit observations

Audit observations help:

- connect audit criteria with evidence-backed conditions;
- describe deviations clearly and verifiably;
- highlight potential risks or consequences;
- help management pinpoint root causes;
- establish grounds for recommendations or action plans;
- inform governance leadership of material issues and priorities;
- create audit trails to track remediation and re-testing.

A sound observation never seeks personal blame. It clarifies how a control or process operates, why a gap exists relative to criteria, and what could happen if left unaddressed.

### 1.2. Observations can be positive or negative

Observations may highlight well-functioning controls, notable improvements, or scalable practices. In formal reports, however, auditors must ensure positive remarks are equally grounded in evidence within examined scope. Some reports focus exclusively on actionable findings; presentation must align with engagement objectives and agreements.

## 2. Distinguishing audit observation, finding, issue, and recommendation

Terminology varies across organizations and standards. Before starting, the audit team should align on definitions within its methodology or contract.

| Term | Common meaning | Example |
|---|---|---|
| Observation | Item recorded by comparing criteria with actual conditions | Privileged accounts were omitted from the review cycle |
| Finding | Verified deviation or issue evaluated against criteria | 12 privileged accounts lacked review evidence in the period |
| Issue | Broad label for an item requiring action or tracking | Access review workflow omits supplier accounts |
| Recommendation | Proposed direction for handling or improvement | Expand review population and assign owners to external accounts |
| Management action | Solution chosen and executed by management/unit | Sync catalogs, update workflow, and verify revocations |
| Conclusion | Overall assessment grounded in evidence within audit scope | Control did not operate fully during the tested period |

An observation can be clarified, rescoped, or closed if supplemental checks prove no deviation occurred. An observation becomes a formal finding once backed by sufficient basis under applicable criteria and processed via audit protocols.

## 3. Scope of external audits

External audits are performed by an independent external party according to the engagement's objectives, scope, criteria, and terms. Calling something an "external audit" does not mean every external engagement inspects all enterprise information security or every control.

### 3.1. Common engagement types

| Service type | Typical objective | Potentially related observations |
|---|---|---|
| Financial statement audit | Express an opinion on financial statements under applicable frameworks | Controls tied to financial reporting, financial system access, material application changes |
| Internal control audit | Assess control design or effectiveness within agreed scope | Missing segregation of duties, incomplete approvals, non-operating controls |
| InfoSec audit / assessment | Evaluate security controls against criteria and scope | Access management, configuration, monitoring, incident response, data protection |
| Compliance audit | Assess adherence to laws, regulations, contracts, or policies | Unimplemented obligations, missing records, unapproved exceptions |
| Certification assessment | Evaluate a management system against standard and scheme rules | ISMS scope, risk assessment, Statement of Applicability, corrective actions |
| Service organization controls report (SOC/assurance) | Provide information and/or assurance on service organization controls | Control design, operating effectiveness, exceptions, complementary user entity controls |
| Agreed-upon procedures | Perform agreed procedures and report factual results | Discrepancies identified per procedure; readers judge significance themselves |

### 3.2. Do not extrapolate beyond audit objectives

If a financial audit inspects IT controls to design financial audit procedures, that does not mean the auditor is opining independently on overall information security effectiveness. Similarly, a scoped certification or SOC report does not automatically cover every service, site, subcontractor, and operating period.

When reading or relying on observations, verify:

- engagement objective and service type;
- responsible party and intended users;
- applicable criteria or frameworks;
- in-scope systems, locations, services, and processes;
- period tested;
- audit methodology and limitations;
- type of conclusion or assurance level provided.

## 4. Structure of a quality audit observation

A widely used structure is Criteria – Condition – Cause – Effect/Risk – Recommendation/Action. This structures logic cleanly, though field names may vary by methodology and audit type.

| Component | Question to answer | Content |
|---|---|---|
| Criteria | What ought to happen? | Requirements, policies, standards, contracts, or control objectives |
| Condition | What actually occurred? | Events, scope, timeframe, and evidence |
| Cause | Why did the gap arise? | Process, people, technology, governance, or resource drivers |
| Effect/Risk | What happened or could happen? | Consequences, recurrence likelihood, scope, and severity |
| Recommendation/Action | What should be done? | Root-cause treatment, owners, deadlines, and verification methods |

### 4.1. Criteria

Criteria anchor the assessment of actual conditions. Sources include:

- laws, regulations, or regulatory guidance;
- contractual terms and service commitments;
- internal policies, standards, and procedures;
- professional standards or frameworks chosen for the audit;
- approved control objectives;
- certification conditions or customer requirements.

Criteria must apply to the audited subject matter and test period. When citing good practice as criteria, auditors must explain why it applies and whether it was agreed upon.

Avoid writing "per best practice, one must..." without specifying source, applicability, and basis. An improvement suggestion does not automatically prove a breach of mandatory requirements.

### 4.2. Condition

Condition describes what the auditor observed or verified. Be specific:

- system, process, unit, or account cohort;
- period and testing date;
- counts or percentages backed by reliable data;
- control steps omitted or failed;
- supporting records, logs, samples, and sources;
- exceptions or evidence limitations.

For instance, "access management is weak" is vague. Better: "In a sample of 30 privileged accounts drawn from a population of 240 production system accounts between Jan 1 and Jun 30, 6 accounts lacked approval evidence for the latest quarterly review." Descriptions must match actual data and sampling methods.

### 4.3. Cause

Cause explains why the condition occurred. Drivers include:

- unclear responsibility assignments;
- workflows omitting specific asset or account groups;
- systems failing to log or alert on exceptions;
- insufficient staff capability or guidance;
- unsuitable authorization and approval workflows;
- inadequate resources or tooling;
- ineffective monitoring and escalation;
- architecture or supplier changes not integrated into controls.

Never assume "staff carelessness" without evidence. Distinguish immediate causes, root causes, and contributing factors. Where causes remain unverified, state that further analysis is needed rather than guessing.

### 4.4. Effect/Risk

Impacts may be realized events or potential consequences. Distinguish the two:

- **Occurred event:** documented evidence of loss, unauthorized access, disruption, or breach.
- **Potential risk:** no confirmed event yet, but the weakness increases likelihood or impact if triggered.

Observations must never turn possibilities into confirmed incidents. For example, missing access review records do not prove accounts were abused. Rather, note the risk that inappropriate privileges persist longer, increasing unauthorized access exposure.

### 4.5. Recommendation

Recommendations should target causes and control objectives. Effective recommendations:

- clearly convey the target outcome for management;
- match problem severity and scope;
- remain feasible considering operational impact;
- avoid mandating a single product or vendor unnecessarily;
- state criteria for evaluating effectiveness;
- preserve management's accountability for selecting and deploying solutions.

Auditors may suggest remedies, while the auditee determines management plans, owners, and deadlines.

## 5. Evidence supporting observations

Audit observations hold weight only when backed by sufficient, appropriate evidence tailored to the test question. Evidence must be relevant, reliable, complete, accurate, timely, and traceable.

### 5.1. Evidence sources

| Source | Example | Details to verify |
|---|---|---|
| Policies / procedures | Access policy, change workflow, backup standard | Version, effective date, scope, and approvals |
| Workflow systems | Tickets, approvals, processing logs | Actors, timestamps, statuses, and change history |
| Technical logs | Identity logs, SIEM, EDR, admin systems | Origin, scope, time sync, filters, and integrity |
| Configurations | MFA settings, authorization, backups, firewalls | Environment, timestamp, version, and mutability |
| Management reports | Account inventories, incident reports, KPIs | Population, generation logic, totals, and transformations |
| Interviews | Discussions with owners and operators | Respondents, questions, and corroboration with records |
| Observation | Watching processes or operations | Timestamp, scope, and observation limits |
| Testing / reperformance | Restore tests, permission checks, config verification | Method, conditions, environment, and outcomes |
| Third-party reports | SOC reports, certifications, vendor audits | Scope, period, exceptions, auditor, and limits |

### 5.2. Sufficiency and appropriateness

Sufficiency covers quantity, scope, period, and population tested. Appropriateness covers quality, relevance, and reliability. Numerous screenshots cannot compensate for missing provenance or wrong periods. A reliable system report spanning just one month cannot support full-year conclusions.

### 5.3. Populations and sampling

When testing recurring transactions or activities, auditors must establish:

- complete population and generation source;
- period, scope, and inclusion/exclusion rules;
- total unit count;
- sampling methodology;
- sample size and selection rationale;
- handling of duplicates, missing items, or untestable records.

When using risk-based or judgmental sampling, results do not automatically support statistical extrapolation across the population. Reports must state sample limitations explicitly.

### 5.4. Reconciling and handling conflicting evidence

If management reports claim all accounts were reviewed yet logs reveal active permissions post-termination, auditors must verify scope and timestamps across both sources, inspect revocation tickets, service accounts, and approved exceptions. Never cherry-pick evidence fitting an initial hypothesis while ignoring contradictory proof.

### 5.5. Evidence confidentiality

Evidence may contain personal data, credentials, sensitive configurations, and customer data. Collection must follow least-privilege, access restriction, encryption where suitable, and integrity safeguards. Never store plaintext passwords, tokens, or secret keys inside audit workpapers.

## 6. Assessing observation severity

Not all deviations carry equal severity. Severity depends on audit criteria, service type, obligations, and impact on objectives.

Factors to consider:

- impact on confidentiality, integrity, and availability;
- materiality to financial reporting or services;
- likelihood and exploitability;
- number of affected assets, users, or customers;
- blast radius and concentration;
- duration of exposure;
- detection and remediation capabilities;
- legal, regulatory, contractual duties, and notification deadlines;
- recurrence or signs of systemic failure;
- reliability and completeness of evidence.

### 6.1. Illustrative internal rating scale

The scale below is purely illustrative. Each audit must apply definitions agreed upon in its methodology or contract.

| Level | Illustrative interpretation | Typical response |
|---|---|---|
| Critical | Likely severe, widespread impact or material breach; demands immediate action | Immediate notification, containment, and senior escalation |
| High | Significant risk; key control missing or ineffective | Prioritized remediation plan, short deadline, management oversight |
| Medium | Meaningful deviation with narrower scope or impact | Planned remediation, periodic tracking |
| Low | Limited issue or improvement opportunity with minor direct impact | Address via routine improvement cycles or standard processes |
| Advisory/Opportunity | Suggestion to boost efficiency or consistency, not necessarily a deviation | Management evaluates feasibility and benefit |

Never assign severity strictly by instance count. A single control flaw permitting unauthorized financial edits or sensitive data access outweighs dozens of minor low-impact discrepancies. Assess nature, scope, cause, and consequence.

### 6.2. Distinguishing severity from risk rating

Finding severity reflects audit classification anchored in criteria and impact. Risk rating reflects evaluation under the organization's risk governance methodology. The two scales can differ. Never automatically translate a "High finding" into "High residual risk" without corresponding rules and analysis.

### 6.3. Significant deficiency and material weakness

In certain financial audits, standards and regulations define specialized terms such as deficiency in internal control, significant deficiency, or material weakness. Meanings, thresholds, and reporting obligations depend on applicable frameworks, standards, and jurisdictions. Do not apply these terms loosely as generic labels for all InfoSec findings.

## 7. Distinguishing observations, control deviations, and incidents

An audit observation may highlight a control deficiency, yet does not equate to a realized information security incident.

| Concept | Meaning | Example |
|---|---|---|
| Control deficiency | Flaw in control design or operation | Workflow fails to review supplier accounts |
| Non-compliance | Failure to meet an applicable obligation or criterion | Omitting a contractually mandated step |
| Security incident | Event harming or threatening information security | Account compromised and data accessed without authorization |
| Near miss | Event narrowly averted before causing harm | Anomalous login blocked prior to data access |
| Audit observation | Issue noted and assessed within audit scope | Missing access review evidence in period |

A control deficiency can exist without any incident occurring. Conversely, an incident can occur despite reasonably designed controls that cannot stop every scenario. Auditors must use precise language and avoid extrapolating beyond evidence.

## 8. Process for developing and confirming audit observations

A practical workflow spans ten steps:

~~~mermaid
flowchart TD
    A[Define objectives and criteria] --> B[Collect evidence]
    B --> C[Compare criteria with actual condition]
    C --> D[Check scope and verify deviation]
    D --> E[Analyze cause and impact]
    E --> F[Assess severity]
    F --> G[Discuss with auditee]
    G --> H[Finalize observation and response]
    H --> I[Report within scope]
    I --> J[Follow up actions if agreed]
~~~

### Step 1. Define objectives and criteria

Clarify what the audit evaluates, which criteria apply, the period, and in-scope subjects.

### Step 2. Collect evidence

Gather records, logs, configurations, interviews, observations, or test outcomes. Log provenance, dates, scope, methods, and limitations.

### Step 3. Compare against criteria

Determine whether actual conditions meet requirements. Separate verified facts from assumptions and opinions.

### Step 4. Verify deviations

Inspect populations, samples, completeness, and conflicting evidence. If deviations appear only in samples, describe exact scope and extrapolation boundaries.

### Step 5. Analyze cause and impact

Discuss with operators, inspect workflows and systems, and distinguish immediate causes from root causes. Analyze realized impacts or potential risks.

### Step 6. Assess severity

Apply defined rating criteria. Weigh impact, scope, recurrence, obligations, and evidence reliability.

### Step 7. Discuss with the auditee

Present facts and basis, request factual confirmation, and receive responses. The auditee may offer supplemental evidence or context.

### Step 8. Finalize the observation

Revise if new evidence alters facts or scope. Document unresolved disagreements and management responses.

### Step 9. Report

Include observations in reports aligned with objectives, criteria, and terms. State findings, impacts, severity, and management responses clearly.

### Step 10. Follow up actions

Depending on contract and scope, auditors may conduct follow-ups or issue separate reports. Management remains accountable for executing actions and supplying remediation proof.

## 9. Discussing and validating with the auditee

Discussing observations prior to report release minimizes factual errors, clarifies context, and lets the unit supply missing artifacts. However, factual validation does not compel auditors to agree with every management objection.

### 9.1. Topics to discuss

- applicable criteria and scope;
- recorded facts and evidence;
- counts, periods, and sampling methods;
- identified or still-unclear causes;
- impact and severity;
- evidence limitations;
- recommendations or contractual remediation duties;
- management responses, plans, and target dates.

### 9.2. When the auditee disagrees

If the auditee disputes an observation, the auditor must:

1. explicitly record the disputed points;
2. review supplemental evidence;
3. re-verify criteria and interpretations;
4. correct the observation if errors exist;
5. uphold conclusions where evidence and criteria stand;
6. document management's viewpoint in the report per rules;
7. escalate if unresolved material issues persist.

Never drop valid findings solely to achieve consensus. Conversely, never ignore new evidence merely because a draft observation is already written.

### 9.3. Separating facts, causes, and opinions

Reports must help readers distinguish:

- facts verified by the auditor;
- information supplied by management;
- analyzed causes;
- risk or impact assessments;
- auditor recommendations;
- action plans committed by management.

This clarity establishes accountability and stops readers from mistaking opinions or assumptions for proven events.

## 10. Writing clear and actionable observations

Observations should feature concise titles alongside detailed descriptions. Titles must name the issue and scope without accusatory language.

### 10.1. Titles

Strong titles typically:

- state the core issue;
- specify scope or related control;
- avoid conclusions exceeding evidence;
- avoid assigning personal blame needlessly.

Examples:

- Insufficient evidence of complete periodic reviews for supplier privileged accounts.
- Recovery testing process does not cover all critical services.
- Exception approval records lack expiration dates and accountable owners.

### 10.2. Descriptions

Descriptions should walk readers from criteria to condition, then explain cause and impact. Figures need sources, periods, and calculation methods. When testing samples, explicitly state sample scope rather than implying whole-population testing.

### 10.3. Neutral phrasing

Prefer wording such as:

- "Provided evidence did not demonstrate..."
- "Within the tested sample..."
- "Current procedures do not specify..."
- "This may increase the risk of..."
- "No documentation verified that..."

Avoid assertions like "the unit intentionally bypassed," "the system is completely insecure," or "an incident will inevitably occur" without direct proof.

## 11. Recommendations and management action plans

Auditor recommendations and management action plans must stay distinct.

- **Recommendation:** improvement direction proposed by the auditor.
- **Management response:** formal stance of the auditee.
- **Management action plan:** actions management selects and commits to execute.

Action plans should specify:

- concrete tasks and target outcomes;
- accountable owners;
- resources and dependencies;
- target milestones;
- completion evidence;
- effectiveness verification criteria;
- interim risks while remediation is pending.

Never write vague statements like "will enhance awareness" or "will strengthen controls." Specify verifiable actions, such as "add supplier accounts to the quarterly review population, assign internal owners per account group, and reconcile revocation logs after each cycle."

### 11.1. Actions targeting root causes

If the root cause is an incomplete account inventory, telling reviewers to "be more careful" solves nothing. Actions must synchronize data sources, assign owners, automate detection of out-of-band accounts, and monitor completion.

### 11.2. Interim measures

While waiting for long-term solutions, management may need temporary controls—restricting permissions, raising monitoring frequency, enforcing dual approval, or narrowing service scope. Interim controls need owners and expiration dates.

## 12. Audit observations and risk management

Audit observations inform risk management yet do not automatically replace risk assessments or risk acceptance workflows.

### 12.1. Linking to the risk register

An observation can connect to:

- risk IDs and scenarios;
- assets, services, and owners;
- related controls;
- current and residual risk levels;
- treatment plans;
- risk acceptance decisions;
- evidence and corrective actions.

Linkage tracks whether findings alter risk ratings, appetite status, or treatment priorities.

### 12.2. Observations do not dictate risk ratings

A "High" audit finding does not automatically make residual risk "High" on the GRC matrix. Risk owners must reassess using organizational methodology grounded in scenarios, likelihood, impact, controls, and context.

### 12.3. When management accepts risk

If management declines a recommendation and accepts residual risk, follow formal risk acceptance governance with proper authority. External auditors may note the decision and assess its effect on conclusions or service scope; they never approve risk acceptance on management's behalf.

If accepted risk breaches thresholds or materially impacts objectives, communicate it to appropriate governance bodies per applicable standards and engagement terms.

## 13. Observations in InfoSec and GRC audits

Observations may span governance, processes, technical controls, or evidence.

| Domain | Sample observation | Potential risk |
|---|---|---|
| Governance | Risk approval roles undefined | Unauthorized decisions or missed escalations |
| Risk appetite | Alert thresholds disconnected from operational metrics | Risk exceeds appetite unnoticed |
| Risk register | Register omits critical supplier dependencies | Incomplete risk visibility and skewed priorities |
| Risk acceptance | Acceptance decisions lack expiration and review triggers | Risks linger indefinitely |
| Access management | Privileged accounts inadequately reviewed | Excessive access ripe for misuse |
| Change management | Emergency changes lack post-implementation review | Misconfigurations or unauthorized edits persist |
| Vulnerability management | Overdue vulnerabilities lack approved exceptions | Known flaws stay exposed to exploitation |
| Logging and monitoring | Critical log sources excluded | Security events go undetected |
| Incident response | Post-incident lessons untracked to closure | Root causes recur |
| Backup and recovery | Backup logs exist without restore test proof | Unverified ability to recover data and services |
| Third-party risk | Subcontractor records and access permissions incomplete | Supply chain risk poorly controlled |
| Evidence management | Artifacts omit provenance and period | Control conclusions hard to verify |

## 14. Example: observation on privileged account reviews

An enterprise uses an identity system to provision access for employees and suppliers. Internal policy requires system owners to review privileged accounts quarterly, confirm business need, and revoke unneeded access.

### 14.1. Criteria

Access management procedures mandate:

- all in-scope privileged accounts reviewed quarterly;
- system owners attest to permissions;
- unneeded permissions revoked;
- exceptions carry rationale, approver, and expiration date.

### 14.2. Condition and evidence

During the audit, the team obtains a list of 180 privileged accounts from IAM and reconciles it against vendor catalogs. After verifying population completeness, the team samples 30 accounts per the audit program.

Within the sample:

- 6 accounts lacked review sign-off evidence during the period;
- 3 supplier accounts lacked an assigned internal owner;
- 2 revocation tickets lacked completion confirmation logs at test time.

These figures are illustrative. Actual reports must specify population, sampling logic, period, sources, and verification steps.

### 14.3. Cause

Review workflows pulled solely from the internal HR directory, omitting supplier and service accounts. Ownership rules for external accounts were undefined.

### 14.4. Effect/Risk

Unreviewed privileged accounts may retain excessive access. If compromised or misused, unauthorized access blast radius widens while accountability blurs. Current evidence does not prove unauthorized access occurred; the observation reflects a gap in access review controls.

### 14.5. Recommendation and management response

Recommendations:

- expand review populations to cover employee, supplier, and service accounts;
- assign internal owners to every external account;
- reconcile revocation tickets against system logs;
- track exceptions and escalate overdue items.

Management response:

- IAM team updates data feeds within 45 days;
- system owners confirm account lists within 30 days;
- GRC monitors exceptions and reports progress monthly.

### 14.6. Follow-up

Upon completion notice, verify whether updated lists cover full scope, workflows actually include external accounts in the next review cycle, and revocation tickets carry confirmation logs. Only solid evidence confirms the action resolved the scoped issue.

## 15. Example: observation on recovery testing

An organization's policy requires annual recovery testing for critical services. During the period, operations supplied successful backup logs but no recovery test report for a transaction processing system.

The observation must distinguish:

- backup logs prove backup jobs ran as configured;
- logs do not prove data is recoverable;
- missing test reports do not prove data was lost;
- missing testing leaves insufficient proof of meeting recovery time targets.

Criteria require annual recovery testing. Condition is missing period test evidence for the in-scope system. Cause may be unassigned drill ownership or testing schedules disconnected from critical service catalogs. Risk is that during real incidents, actual recovery times and capabilities miss targets.

Recommendations should require defining owners, test schedules, success criteria, and application/data restore evidence. Management confirms plans and deadlines; auditors verify outcomes per agreed follow-up scope.

## 16. Observations from third-party reports and certifications

In GRC, organizations frequently rely on SOC reports, ISO certifications, vendor audits, or independent assessments. These documents may contain observations, exceptions, or control opinions.

When using them, inspect:

- issuer and assessor competence/independence;
- report type and assurance level;
- covered services, sites, and systems;
- reporting period and issue date;
- criteria and control objectives;
- exceptions, findings, and vendor responses;
- complementary controls customers must implement themselves;
- subcontractors and scope carve-outs;
- subsequent events after the reporting period end if noted.

### 16.1. SOC 1, SOC 2, and other audit reports

SOC report types serve distinct criteria. SOC 1 addresses service organization controls relevant to customer internal control over financial reporting. SOC 2 addresses trust services criteria—security, availability, processing integrity, confidentiality, and privacy—within report scope. Read exact report types and criteria rather than treating any SOC report as blanket security coverage.

### 16.2. Type 1 and Type 2

In SOC reporting:

- Type 1 evaluates system description and control design suitability at a point in time;
- Type 2 evaluates design and operating effectiveness over a timeframe.

A Type 1 report does not prove controls operated effectively across a period. For Type 2, examine period, exceptions, handling, and required customer-side controls.

### 16.3. Certifications do not replace vendor oversight

Certifications apply to specific scopes and validity terms. Enterprises must still evaluate consumed services, changes, subcontractors, notification duties, supplemental controls, and their own residual risks.

## 17. External auditor responsibilities and independence

External auditors must preserve independence, objectivity, and professional skepticism under applicable standards, rules, and terms. They evaluate evidence and report results within assigned scope.

| Stakeholder | Responsibilities |
|---|---|
| External auditor | Plan, execute procedures, gather evidence, evaluate, and report observations/conclusions |
| Executive management | Accountable for governance systems, controls, information, and corrective actions |
| Control owner | Supply information, explain conditions, and execute assigned actions |
| CISO / GRC | Coordinate responses, assess risk register impact, and track remediation |
| Legal / Compliance | Clarify legal/contractual duties and impacts |
| Board / Audit committee | Oversee material issues and management responses per governance roles |

Auditors may explain observations and discuss feasible options, yet must not assume management duties like choosing solutions for executives, operating controls, or accepting risk on the organization's behalf.

### 17.1. Conflicts of interest

If an audit firm also provides related advisory or implementation services, evaluate self-review, self-interest, familiarity, or intimidation threats. Safeguards include team separation, independent review, scope limits, or declining engagements where independence cannot be protected.

### 17.2. Information confidentiality

Auditors use and share information strictly within engagement purpose, authority, and confidentiality duties. Organizations deliver data via approved channels, limit access, and log sensitive evidence sharing.

## 18. Reporting audit observations

Clear reporting helps readers grasp content, severity, cause, and actions. Typical elements include:

- audit name, objective, scope, and period;
- applicable criteria or frameworks;
- observation summary;
- condition description and evidence;
- cause and impact/risk;
- severity or priority rating;
- recommendations or contractual requirements;
- management response and action plans;
- accountable owners and deadlines;
- scope or evidence limitations;
- unresolved disagreements, if any.

### 18.1. Report phrasing

Use specific, neutral, verifiable phrasing. Example:

> In a sample of 30 tested privileged accounts, 6 lacked review confirmation evidence during the period. Current workflows omit several supplier accounts from review scopes. This may allow unneeded permissions to persist undetected.

This phrasing states sample scope, condition, workflow gap, and potential risk without alleging unauthorized access absent proof.

### 18.2. Reporting material findings

Material findings must be communicated promptly per standards, rules, and agreements. Urgent issues requiring immediate notice must not wait for final reports. Escalation protocols must clarify recipients, content, deadlines, and handling duties.

### 18.3. Scope limitations

When system access fails, data is missing, or populations are incomplete, auditors evaluate impacts on procedures and conclusions. Reports must disclose material limitations without drawing conclusions broader than evidence supports.

## 19. Post-audit remediation follow-up

Follow-up may sit inside the audit contract, form a separate engagement, or remain an internal management duty. Clarify scope upfront.

### 19.1. Tracking statuses

Trackers commonly use:

- Open: observation issued, no approved plan yet;
- Action agreed: management agreed on actions;
- In progress: remediation underway;
- Pending validation: management reports completion, awaiting verification;
- Closed: verified against closure criteria;
- Overdue: past deadline;
- Risk accepted/escalated: routed to acceptance or escalation workflows.

### 19.2. Closure criteria

An action should close only when:

- executed across the defined scope;
- completion evidence shows clear provenance and timing;
- root causes are addressed;
- new controls are deployed and operating where needed;
- residual risk is reassessed;
- remaining exceptions carry proper authority approval;
- responsible parties verify outcomes.

If management sends a "completed" email without evidence, keep status pending validation or open per workflow.

### 19.3. Overdue actions

Evaluate overdue items by severity and residual risk. Inspect delay causes, interim controls, revised dates, and escalations. Repeatedly delayed critical findings signal resource, ownership, or prioritization failures.

### 19.4. Re-testing and repeat findings

If the same issue surfaces across multiple periods or units, examine systemic causes and prior remediation quality. Closing an isolated ticket does not prove root causes were solved enterprise-wide.

## 20. Archiving and managing observation evidence

Records must allow reviewers to reconstruct how an observation was formed. Files typically contain:

- objectives, scope, and criteria;
- audit programs and procedures;
- list of sources and providers;
- populations, samples, and selection methods;
- raw evidence or repository links;
- analyses, reconciliations, and calculations;
- draft observations and versions;
- auditee responses;
- communications and final decisions;
- report approvals and issuance proof;
- action plans and follow-up records.

Evidence requires access controls, integrity protection, retention adherence, and policy-compliant disposal. Apply legal holds during disputes, investigations, or regulatory demands.

## 21. Metrics for observation quality

Organizations or audit teams can track metrics to refine process quality:

| Metric | Meaning |
|---|---|
| Evidence traceability rate | Share of observations fully linked to source evidence |
| Observation validation rate | Share of observations confirmed after fact checking |
| Draft-to-final change rate | Volume of observations altered post-discussion and verification |
| Repeat finding rate | Share of findings recurring across periods |
| Overdue action rate | Share of actions past deadline |
| Verified closure rate | Share of actions closed post-verification |
| Average remediation time | Mean duration to remediate by severity |
| Root-cause recurrence | Rate of issues recurring due to unresolved root causes |
| Scope limitation count | Count of scope constraints affecting conclusions |

Never judge audit quality by finding count alone. Numerous findings do not automatically indicate a stronger audit; few findings do not prove flawless controls.

## 22. Common mistakes

- **Omitting criteria:** observations rest on personal opinion. Always cite applicable requirements or control objectives.
- **Vague condition descriptions:** readers cannot tell what occurred. Specify systems, periods, scope, and evidence.
- **Inferring incidents from missing records:** equating missing review logs with confirmed breaches. Distinguish control gaps from verified incidents.
- **Omitting sampling logic:** extrapolating sample results onto full populations. Document populations, samples, and boundaries.
- **Blaming human error alone:** overlooking systemic flaws. Analyze workflows, data, tools, and accountability.
- **Inconsistent severity ratings:** relying on gut feel or raw counts. Apply defined criteria consistently.
- **Generic recommendations:** hard to implement or verify. Specify target outcomes and measurement criteria.
- **Auditors taking management duties:** choosing or operating solutions and then auditing their own work. Preserve independence.
- **Ignoring auditee feedback:** skipping supplemental evidence or context checks. Always verify facts.
- **Dropping findings merely for consensus:** undermines objectivity. Rely on criteria and evidence.
- **Closing unverified findings:** trusting verbal completion claims. Verify deliverables and effectiveness.
- **Misreading third-party reports:** assuming SOC or certifications cover every system. Check report type, period, and scope.
- **Disconnecting from the risk register:** findings fail to inform ratings and priorities. Link risk IDs, owners, and treatments.
- **Omitting limitations:** letting readers over-generalize conclusions beyond tested procedures. Disclose scope and evidence bounds explicitly.

## 23. Quality review questions for audit observations

Before issuing observations, audit teams should check:

1. Are objectives, scope, period, and criteria clear?
2. Are conditions described with specific, verifiable facts?
3. Is evidence relevant, sufficient, appropriate, and traceable?
4. Are populations, samples, and extrapolation limits documented?
5. Does the observation separate occurred events from potential risks?
6. Are causes well-founded and separated into root causes versus symptoms?
7. Are impacts aligned with scope and evidence?
8. Does severity follow consistent criteria?
9. Do recommendations target root causes and measurable outcomes?
10. Were auditee responses considered fairly?
11. Are auditor and management roles clearly demarcated?
12. Are scope limitations and unresolved disagreements disclosed?
13. Do actions specify owners, deadlines, and verification criteria?
14. Are observations linked to the risk register or proper remediation workflows?

If an observation lacks clear criteria, supporting evidence, or claims impacts beyond verified facts, resolve it before issuance.

## Conclusion

Audit observations are how external auditors record and communicate issues or improvement areas by comparing criteria with evidence-backed conditions. Sound observations state criteria, condition, cause, effect/risk, and recommendations or management actions while reflecting exact audit scope, period, sampling, and limitations. Auditors assess and report objectively; management selects, implements, and monitors corrective measures. Linking observations to risk registers, authority matrices, evidence repositories, and follow-up workflows turns audit results into verifiable improvements in information security risk governance.
