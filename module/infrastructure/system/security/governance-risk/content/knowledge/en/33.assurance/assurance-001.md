# Security assurance

Security assurance is the activity of establishing a verifiable basis of confidence that information security risk governance, controls, and capabilities are appropriately designed, operate as intended, and support the organization's objectives. Assurance helps leadership, service owners, customers, partners, and oversight bodies understand the level of confidence in the control environment based on evidence.

Assurance does not mean claiming that a system is absolutely secure. Every conclusion has a scope, point in time or period, criteria, methodology, and limitations. An assessment can provide reasonable assurance that controls operate within the defined scope, but it cannot prove that every attack will be prevented or that no incident will ever occur. The organization must clearly state what was examined, what evidence supports the conclusion, and what issues still remain.

In information security risk governance, security assurance bridges policy, risk appetite, control design, operations, monitoring, and leadership decisions. This activity helps verify that requirements do not merely exist on paper, but have been implemented in practice, have assigned accountability, and have appropriate supporting evidence.

## What objectives does assurance serve?

A good assurance program helps an organization answer essential questions:

- Have material risks been identified and assigned owners?
- Are the designed controls addressing the right scenarios and requirements?
- Do controls adequately cover all in-scope assets, systems, data, and third parties?
- Are control activities performed at the required frequency and following the defined process?
- Is the evidence reliable, complete, and traceable?
- Are exceptions, findings, and residual risks managed under proper authority?
- Do remediation actions address root causes and have their effectiveness verified?
- Does leadership receive timely information to make decisions and allocate resources?

Assurance supports multiple objectives:

- **Internal governance:** provides information for leadership to oversee risk levels and control effectiveness.
- **Operational improvement:** identifies gaps, ineffective controls, unclear responsibilities, and automation opportunities.
- **Compliance and contractual obligations:** demonstrates that applicable requirements are implemented within a defined scope and period.
- **Customer and partner trust:** provides appropriate reports or evidence on how the organization protects information.
- **Vendor management:** evaluates the level of assurance obtained from third parties and the responsibilities the organization must still perform itself.
- **Risk decision-making:** supports choices to treat, accept, escalate, or adjust investment levels.

Assurance does not replace the responsibility of risk owners and control operators. Management remains responsible for designing, executing, and maintaining measures; assurance provides an evidence-based assessment of the degree of fulfillment.

## Distinguishing assurance, audit, assessment, and monitoring

These activities are related but not identical:

| Activity | Primary objective | Example |
|---|---|---|
| Assurance | Establish a well-founded level of confidence in governance, risk, and controls | An independent examination program combining self-assessments, testing, and evidence review |
| Audit | Independent evaluation against defined audit criteria and scope | Internal audit evaluating access management and reporting findings |
| Assessment | Determine status, fulfillment level, or gaps at a point in time | Assessing cloud configuration against a baseline |
| Monitoring | Continuous or periodic tracking to detect changes and deviations | Tracking alerts, patch status, and privileged accounts |
| Testing | Verify a specific attribute or behavior | Backup restore testing, authorization testing, or incident response exercises |
| Self-assessment | A unit reviews controls it owns or operates itself | Application owners attesting to quarterly access reviews |

An assurance program can use results from audits, assessments, monitoring, and testing as inputs. However, the quality, scope, and independence of each source must be evaluated before relying on those results. A self-assessment report from an operational unit does not carry the same level of independence as a conclusion from an independent assessor.

## Subjects that require assurance

Assurance can examine multiple layers of the information security governance system:

- **Governance:** objectives, policies, risk appetite, approval mechanisms, reporting, and accountability.
- **Risk management:** risk identification, analysis, evaluation, treatment, acceptance, and tracking.
- **Control environment:** control catalog, owners, scope, design criteria, and operating evidence.
- **People and process:** segregation of duties, training, change processes, incident management, and responsibility handovers.
- **Technology:** identity, configuration, networking, encryption, logging, backups, vulnerabilities, endpoint protection, and cloud platforms.
- **Third parties:** due diligence, contracts, access rights, monitoring, assurance reports, and service exit plans.
- **Resilience:** business continuity, response, recovery, and post-incident learning capabilities.

Not every assurance program needs to examine all layers in a single engagement. Scope should be based on objectives, risk levels, obligations, and existing assessments. Dependencies must be identified to avoid drawing conclusions about a system while overlooking identity platforms, vendors, or shared services.

## Types of assurance conclusions

Conclusions must be tied to specific questions and criteria. Three main layers can be considered:

1. **Design assurance:** is the control designed to address the right risk, with clear scope and responsibilities, feasibility of execution, and measurable criteria?
2. **Operating effectiveness assurance:** is the control performed properly, completely, consistently, and throughout the examination period?
3. **Outcome assurance:** do control activities produce expected outcomes such as reduced exposure, improved detection capability, or service continuity?

A well-designed control that is not executed will not provide operating assurance. A control may be executed regularly yet fail to address the actual cause of risk. Therefore, conclusions should distinguish between design, operation, and outcome rather than lumping everything under a single "pass" label.

## Risk-based assurance planning

An assurance plan specifies which activities need to be performed, why, when, by whom, and using what methods. The plan should prioritize areas with high risk, rapid change, critical obligations, or currently insufficient evidence reliability.

When planning, consider:

- criticality of services and assets;
- inherent and residual risk levels;
- risk appetite, thresholds, and legal/contractual obligations;
- changes in technology, architecture, vendors, and operating models;
- incidents, audit findings, exceptions, and overdue actions;
- results of monitoring, self-assessments, and prior reviews;
- level of independence and competence of assurance performers;
- resources, timelines, and required level of assurance.

Not all controls should be tested at the same frequency. Critical controls or those with a history of failure may need more frequent testing. Stable, automated controls with reliable evidence may be continuously monitored combined with periodic checks. When major incidents or significant changes occur, the plan should be adjusted off-cycle.

An assurance plan may include a list of topics, objectives, scope, criteria, methods, units under review, owners, schedule, outputs, and tracking mechanisms. The plan should be approved under governance and updated when risks change.

## Defining objectives, scope, and criteria

Before starting, the assurance objective should be clearly written. For example: "Assess whether the provisioning and revocation process for privileged access to critical applications is designed and operating in accordance with policy during the period from January to June." Specific objectives help determine appropriate evidence and methods.

The scope should state:

- organizational units, legal entities, services, and processes under review;
- related systems, environments, data, and vendors;
- time period and cut-off date;
- control types and in-scope executions;
- excluded items along with justification;
- dependencies or limitations that could affect the conclusion.

Criteria may come from internal policies, standards, procedures, contracts, legal obligations, technical baselines, or approved control objectives. Criteria must be clear enough to determine what constitutes met, partially met, or not met. If criteria change mid-period, it is necessary to record which version applies to each time interval.

Conclusions should not be extrapolated beyond scope. If one application is examined, one cannot automatically conclude that the entire organization meets the requirement. If only a single point in time is checked, one cannot claim controls operated consistently throughout the year.

## Methods for collecting and evaluating evidence

Assurance relies on evidence. Evidence can be documentation, system records, configurations, direct observation, interviews, test results, or third-party confirmations. The evidence source must match the question being examined.

Commonly used methods:

- **Document review:** reviewing policies, standards, procedures, contracts, minutes, and approval records.
- **Interview:** speaking with owners, operators, and users to understand how controls operate.
- **Observation:** directly observing an activity or process.
- **Inspection:** examining configurations, records, tickets, logs, or asset states.
- **Sampling:** selecting elements from a confirmed population for detailed examination.
- **Reperformance:** re-executing a control step or calculation to verify results.
- **Technical testing:** testing configurations, authorization, segmentation, recoverability, or technical behavior.
- **Data analysis:** analyzing full or partial datasets to identify anomalies, exceptions, and trends.

No single method fits all controls. Interviews can explain a process but are insufficient to prove every execution. A configuration snapshot can prove state at the time of capture but does not prove the configuration remained unchanged throughout the period. Owner-provided records must be checked for source, coverage, and integrity.

### Evidence quality

Evidence should be evaluated against these attributes:

- **Relevance:** directly supports the assurance objective and criteria.
- **Sufficiency:** covers the required scope, time period, and cases.
- **Reliability:** has a clear origin, integrity, and appropriate collection method.
- **Timeliness:** reflects the right period and state under assessment.
- **Traceability:** tied to assets, controls, performers, timestamps, and sources.

For example, access logs from the source system may be more reliable than an uncontrolled manual summary spreadsheet. However, logs are only useful when it is proven that the log source covers the right systems, time period, and event types, and has not suffered uncontrolled loss or alteration.

## Population verification and sampling

When examining a control executed multiple times, the assessor must determine the population before selecting a sample. The population may be all access requests in the period, all accounts requiring review, all backup runs, or all in-scope changes.

Before sampling, it is necessary to:

1. define the population unit and time period;
2. identify the authoritative data source and filters;
3. verify completeness, accuracy, and duplicates;
4. define inclusion and exclusion criteria;
5. stratify groups that differ in risk or control type;
6. select a sampling method and sample size suited to the objective;
7. document the selection method, tested items, and rationale for expanding the sample if deviations occur.

Convenience sampling or samples self-selected by the reviewed unit can introduce bias. If population completeness cannot be proven, the conclusion must state the limitation. An exception in a sample may indicate an isolated error or a systemic issue; the cause must be investigated and a determination made on whether further testing is required.

For automated controls, logic, configuration, version, change permissions, and system uptime must be examined. If a control runs continuously, transaction sampling alone may not suffice to assess design; configuration checks must be combined with operating evidence of the control system.

## Level of independence and objectivity

The level of assurance depends in part on the position and independence of the performer. Control owners have deep understanding of operations but may have an interest in evaluating their own results. Another team within the organization can provide a more objective perspective; internal audit or an independent external assessor can provide a higher level of independence depending on scope and governance mechanisms.

Principles to maintain:

- assessors possess competence appropriate to the topic and methodology;
- assessors do not self-approve activities for which they are directly responsible if doing so impairs objectivity;
- conflicts of interest are identified and managed;
- conclusions are based on criteria and evidence, not pressure from the reviewed unit;
- management has an opportunity to respond to facts, but may not alter or remove findings without basis;
- the scope of self-assessment, peer review, and independent assessment is clearly recorded in the report.

The Three Lines model can help delineate roles. The first line owns and operates risks/controls; the second line provides expertise, oversight, and challenge; the third line provides independent assurance to the governing body. Specific organizational structures may vary, but an independent assurance function should not become the direct owner of controls it needs to evaluate.

## Conclusions and assurance levels

Conclusions must answer the stated objective and reflect the degree of criteria fulfillment. Outcomes such as the following may be used:

- **Met / Effective:** sufficient evidence shows requirements are met within the defined scope and period.
- **Partially met:** some requirements are met, but gaps or exceptions remain.
- **Not met / Ineffective:** evidence shows material requirements are not met.
- **Inconclusive / Unable to conclude:** evidence is missing, unreliable, or scope is insufficient to reach a conclusion.

Organizations may use a different rating scale, provided it is predefined and applied consistently. "Inconclusive" should not be turned into "met" simply because no evidence of deviation was found. Lack of evidence is an assurance limitation that must be explicitly stated and may itself be a governance issue.

Overall conclusions should distinguish:

- adequacy of control design;
- operating effectiveness during the period;
- outcomes achieved relative to objectives;
- coverage and limitations;
- residual risks and unresolved issues.

Absolute conclusions such as "the system is completely secure" should not be made. One can conclude that specific controls were examined and met criteria within the defined scope, while stating exceptions and residual risks.

## Assurance reporting

Reports must be clear enough for decision-makers to understand results and determine actions. Content typically includes:

- objectives, scope, period, and criteria;
- methodology, evidence sources, and sampling approach;
- units and systems reviewed;
- results by criterion or control group;
- findings, evidence, and root causes;
- impact on risk and operations;
- strengths and good practices;
- limitations, assumptions, and inconclusive areas;
- recommendations, action owners, and target dates;
- response from the reviewed unit;
- overall conclusion and report approver.

Findings should describe the actual condition, unmet criteria, cause, consequence or risk, and required action. Avoid generic descriptions such as "need to strengthen security" without stating which control is missing, what scope is affected, and the expected outcome.

Finding severity may be rated by impact, scope, exploitability, duration of existence, obligations, and prevalence. Finding severity must be distinguished from overall risk level; a finding may indicate a larger risk or a localized case needing further assessment.

## Remediation tracking and closure verification

Assurance only creates value when findings are addressed or decided under proper authority. Each remediation action should have:

- an owner and accountable person for execution;
- root cause to be addressed;
- measure, scope, and expected outcome;
- target date, interim milestones, and dependencies;
- completion evidence;
- effectiveness verification method;
- escalation mechanism if overdue or risk exceeds limits.

Closing a ticket or updating status to "complete" does not by itself prove a finding has been resolved. The verifier must check whether the measure addresses the cause, covers the right scope, and operates stably. If only partially implemented, residual risk must be updated and unfinished work clearly recorded.

If a unit proposes accepting risk instead of remediating, the decision must be evaluated and approved by an authorized person under the governance framework. Assurance performers can report on the adequacy of the decision and evidence, but do not implicitly accept risk on behalf of owners or leadership.

## Continuous assurance and use of technology

Organizations can combine periodic examinations with continuous monitoring to detect deviations early. Data sources may include IAM, CMDB, cloud security posture, vulnerability management, SIEM, ticketing systems, backup platforms, and configuration management tools.

Examples of continuous assurance indicators:

- percentage of privileged accounts with MFA and an assigned owner;
- number of critical assets unpatched past due date;
- backup success rate and restore test results;
- percentage of critical alerts handled within SLA;
- number of overdue control exceptions;
- percentage of in-scope assets with standard configuration;
- percentage of remediation actions verified.

Automation can increase coverage and frequency, but data quality, detection logic, access rights, configuration changes, and system downtime must be controlled. A dashboard is only trustworthy when data sources, calculation rules, and limitations are disclosed. Green indicators should not be treated as sufficient evidence if input data is missing or unverified.

## Assurance for vendors and third parties

When using external services, an organization can rely on audit reports, certifications, test results, or vendor attestations. However, it must check:

- scope of services, legal entities, locations, and systems covered;
- reporting period and issuance date;
- criteria, methodology, and independence level of the assessor;
- exceptions, findings, and assessor's opinion;
- controls that the customer must implement itself (complementary user entity controls);
- subservice organizations and out-of-scope components;
- changes occurring after the report date;
- supplementary evidence needed for the organization's services or data.

A vendor's certification or report does not automatically prove the entire service used by the organization is protected. The vendor's share of responsibility and the customer's share must be identified, followed by checking controls at the interface between both parties. If a report covers only one service or period, conclusions should not be extrapolated to other services or times.

## Governance and role assignment

An assurance program needs clear coordination and reporting mechanisms:

- **Governing body / leadership:** approves direction, receives reports on material risks, and oversees finding resolution.
- **Risk owner:** confirms context, evaluates impact, decides treatment options within authority, and tracks residual risk.
- **Control owner:** designs, operates, maintains evidence, and executes remediation actions.
- **Information security / risk management function:** develops methodology, advises, monitors, aggregates, and challenges.
- **Assurance or internal audit:** plans independent examinations, collects evidence, evaluates, and reports objectively.
- **Legal and compliance:** advises on obligations, criteria, and applicable reporting requirements.
- **Vendors:** provide evidence and fulfill contractual responsibilities.

Roles may be organized differently depending on organizational size. What matters is that control designers/operators, monitors, and independent assurance providers are not confused; approval and risk acceptance authority must be clearly defined.

## Example: assurance for the privileged access management process

An organization wants to confirm that privileged access to critical systems is provisioned, used, and revoked in accordance with policy. The assurance plan defines scope as critical applications, administrative accounts, high-privilege service accounts, and remote support vendors over six months.

The assessment team collects policies, standards, account lists from IAM and application systems, access provisioning tickets, administrative session logs, access review records, and revocation evidence. Before sampling, the team reconciles account lists against the CMDB and system sources to check completeness. Privileged accounts and vendor accounts are stratified separately.

Results show that the policy and approval workflow are appropriately designed, but a group of service accounts is missing from the IAM report and lacks periodic review evidence. Administrative session logs are also not retained long enough per internal criteria. The report clearly states scope, evidence, causes, risks, and impact; the system owner is assigned to update the inventory, restrict permissions, add monitoring, and retest.

After actions are completed, the verifier checks that the accounts have been added to the inventory, permissions adjusted, logs collected, and the review process covers the new account group. The finding is closed only when appropriate evidence is present. Leadership receives a report on results, remaining limitations, and required decisions.

## Common mistakes

- **Equating assurance with holding a certification:** ignoring scope, period, exceptions, and remaining responsibilities.
- **Reviewing documentation only:** failing to verify whether controls are executed in practice.
- **Not planning by risk:** allocating equal resources to critical and low-importance areas.
- **Not verifying the population:** sampling from incomplete lists or lists without clear origin.
- **Relying solely on interviews:** conclusions unsupported by operating evidence.
- **Lack of independence:** control operators issuing final conclusions on their own effectiveness without proper challenge.
- **Extrapolating beyond scope:** generalizing results from one system or point in time to the entire organization.
- **Omitting limitations:** causing readers to interpret conclusions as absolute guarantees.
- **Closing findings before verification:** confusing task completion status with control effectiveness.
- **Relying on vendor reports without checking scope:** overlooking controls the customer must perform itself.

## Self-check for a security assurance program

Before issuing conclusions, confirm that objectives, scope, period, and criteria are clear; the plan is prioritized by risk; subjects and populations are completely defined; methods match the questions; evidence has verified origin, coverage, and reliability; assessors have appropriate competence and independence; conclusions distinguish design, operation, and outcome; exceptions, disagreements, and limitations are presented; findings have owners, target dates, and verification methods; reports do not exceed scope; and residual risks are escalated to the right decision level. If one cannot point to what evidence supports a conclusion, that level of assurance does not yet have sufficient basis for governance decisions.
