# Evidence-based conclusion

An evidence-based conclusion is a conclusion formed by comparing reliable information, records, and test results against defined criteria. In assurance activities, assessors must clearly explain the subject matter examined, scope, criteria, collected evidence, limitations, and the basis for reaching the conclusion.

In the **SECURITY_GOVERNANCE_RISK** module, assurance gives leadership and stakeholders a reliable basis of confidence that risk governance, controls, and information security obligations are operating as intended. A quality conclusion must be traceable to evidence, accurately reflect the depth of testing, and not exceed what evidence supports claiming.

A conclusion does not become trustworthy merely because a report has many pages, many screenshots, or many tested samples. Quality depends on defining the right question, choosing suitable criteria, using relevant and sufficiently reliable evidence, evaluating deviations properly, and phrasing conclusions to faithfully convey the level of assurance achieved.

## 1. Assurance and evidence-based conclusions

Assurance is a methodical evaluation activity designed to increase intended users' confidence in an examined subject matter against suitable criteria. The subject matter may be a governance process, control, system, report, data, vendor operation, or compliance level with a requirement.

An assurance engagement typically defines:

- **Subject matter:** content or activity evaluated, e.g., the access review process.
- **Criteria:** benchmarks used for evaluation, e.g., policy requiring quarterly access reviews.
- **Responsible party:** person or unit accountable for the subject matter.
- **Practitioner / assessor:** individual or team collecting and evaluating evidence.
- **Intended users:** leadership, board of directors, customers, regulators, or stakeholders.
- **Evidence:** information used to support the conclusion.
- **Conclusion:** judgment formed after evaluating evidence against criteria.

An evidence-based conclusion is the key output of an assurance activity. It must answer whether the subject matter meets criteria within the defined scope and period, what level of deviation was detected, and what limitations affect results.

## 2. Distinguishing assurance, audit, assessment, and agreed-upon procedures

Evaluation activities may share techniques while differing in objectives, scope, and output types.

| Activity | Focus | Typical output |
|---|---|---|
| Assurance engagement | Increase intended users' confidence in a subject matter against criteria | Assurance conclusion or opinion with a defined assurance level |
| Internal audit | Independent evaluation of governance, risk, and controls | Findings, evaluations, and recommendations |
| Compliance assessment | Assess fulfillment of legal, contractual, or policy requirements | Compliance status, deviations, and actions |
| Control assessment | Assess control design, implementation, and operation | Conclusion on control effectiveness |
| Self-assessment | Unit self-assesses its own operations | Self-evaluation, attestation, and improvement plan |
| Agreed-upon procedures | Execute agreed procedures and report factual findings | Procedure results, not automatically an assurance conclusion |
| Technical test | Technical testing per specific objective and method | Test results, findings, and limitations |

Do not label every inspection report an assurance report. If work merely performs requested procedures and lists factual results, readers must evaluate the meaning of results themselves; performers do not necessarily issue an assurance conclusion.

The label of the activity matters less than clearly defining objectives, criteria, responsibilities, methods, and permitted conclusion types.

## 3. Defining the assurance question

A useful conclusion starts with a clear question. Overly broad questions like "is the system secure?" fail to define criteria, scope, or needed evidence types.

Questions should clarify:

- Which subject matter needs evaluation?
- Which requirement or objective needs confirmation?
- Which organizational, system, location, and process scope is included?
- Which timeframe is reviewed?
- Who will use the conclusion and to make what decision?
- What assurance level fits the purpose?
- Which limitations or conditions must be disclosed?

For example, instead of asking "is access management effective?", one can specify: "In Q4, was the CRM system's access review process executed per policy, covering in-scope accounts and resolving unneeded permissions within defined timeframes?"

Specific questions help design suitable procedures and avoid gathering irrelevant information.

## 4. Defining evaluation criteria

Criteria are the baseline for comparing actual state against desired requirements. Criteria must be relevant, clear, consistently understood, and applicable to the in-scope subject matter.

Sources of criteria may include:

- Laws, regulations, and guidance from competent authorities.
- Contractual obligations, SLAs, and customer commitments.
- Internal policies, standards, and procedures.
- Frameworks or standards selected by the organization.
- Approved control objectives and risk appetite.
- Service design, business requirements, and technical criteria.
- Agreements on service levels, timelines, and responsibilities.

Criteria should carry an ID or reference, version, effective date, applicability scope, and approver. If criteria change during the period, identify the change date and evaluate each segment against corresponding requirements.

Example:

| Criterion | Testable interpretation |
|---|---|
| Quarterly access review | Review records exist for each quarter in scope |
| Approval prior to access grant | Approval timestamp precedes provisioning timestamp |
| Access revocation after termination | Account is disabled within the defined timeframe |
| Protected logs | Access and modification/deletion rights on logs are restricted and logged |
| Tested backups | Actual restore results exist per approved schedule |

Avoid vague criteria such as "adequate security" without definitions, metrics, or conditions for evaluation.

## 5. Suitable and fair criteria

A criterion may exist in policy yet be unsuitable for the assurance question. Examine whether criteria are relevant to the subject matter, complete, reliable, and unbiased.

For example, the number of training sessions held is insufficient to conclude employees understand and follow procedures correctly. If the objective is assessing awareness, criteria must consider attendance, test scores, reporting behavior, and evidence of application.

Before using criteria, assessors must determine:

- Are criteria directly relevant to the objective?
- Do they cover important aspects?
- Are they defined clearly enough for two assessors to reach similar conclusions?
- Can they be measured or verified?
- Were they approved and effective during the period?
- Do they conflict with higher requirements or mandatory obligations?

If criteria are unsuitable or unavailable, discuss with the responsible party and intended users. Do not invent criteria after viewing results merely to justify a conclusion.

## 6. Assurance planning

Planning must connect questions, criteria, risks, procedures, evidence, and resources.

A plan typically includes:

- Assurance objective and questions.
- Subject matter, scope, and period.
- Criteria and reference sources.
- Risk assessment of the reviewed activity.
- Relevant processes, systems, locations, and third parties.
- Key controls and evaluation approach.
- Data sources and evidence collection methods.
- Sampling or full-population testing approach.
- Materiality and deviation thresholds.
- Staffing, skills, and independence requirements.
- Execution, communication, and reporting schedule.
- Anticipated limitations and scope-change conditions.

Plans may be adjusted as new information emerges. Material changes must record rationale, impact on procedures, and approver.

## 7. Understanding assurance risk and materiality

Assurance risk is the risk of issuing a conclusion inconsistent with actual state. Risk increases when scope is incomplete, criteria are unclear, evidence is weak, sampling is unsuitable, or assessors lack competence.

Materiality helps determine which deviations could influence intended users' decisions. Materiality can be evaluated quantitatively or qualitatively.

Qualitative factors may include:

- Breach of legal or contractual obligations.
- Impact on sensitive data or privacy.
- Risk to human safety.
- Privileged access or critical systems.
- Fraud or intentional control override.
- Recurring or systemic deviations.
- Events affecting multiple units or customers.

A numerically small deviation can still be material if it involves administrative accounts or highly sensitive data. Conversely, some administrative deviations not significantly affecting control objectives may be rated lower, depending on criteria and context.

Do not apply a single numerical threshold to every control type.

## 8. Sufficient and appropriate evidence

Evidence is the foundation supporting conclusions. Two critical attributes are:

- **Sufficiency:** is the quantity and scope of evidence enough to support the conclusion?
- **Appropriateness:** is the evidence relevant and reliable?

Extensive but irrelevant evidence does not produce a sound conclusion. One screenshot can show configuration at a point in time, yet does not prove that configuration was maintained throughout the period.

Evidence sources are typically evaluated by:

- Originating source and source control rights.
- Directness or indirectness.
- Independence and verifiability.
- Scope and completeness.
- Timing and timeliness.
- Integrity and traceability.
- Collection method and performer.

Evidence generated by an independent party may be more reliable than unverified explanations, though there is no absolute rule. Vendor reports must be examined for scope, period, exceptions, and controls customers must still execute themselves.

## 9. Categorizing evidence sources

Evidence sources can be combined to increase confidence.

| Source | Example | Points to evaluate |
|---|---|---|
| System records | IAM logs, configurations, change history | Integrity, scope, and timestamp |
| Process records | Tickets, workflows, approvals | Identity, sequence, and completion status |
| Documents | Policies, procedures, minutes | Version, approval, and effective date |
| Direct observation | Observing operations or on-site inspection | Timing, scope, and representativeness |
| Interviews | Discussions with operators or owners | Must corroborate with other evidence |
| Reperformance | Assessor independently re-executes a control step | Independence and reproducibility |
| Data analytics | Reconciliations, exception filtering, statistics | Data quality, logic, and completeness |
| Third parties | Assurance reports, certifications, SLA reports | Scope, reporting period, and exceptions |

Explanations from reviewed parties help understand processes but usually require supporting evidence. When evidence sources conflict, investigate the cause rather than picking the source favorable to a conclusion.

## 10. Verifying evidence origin and integrity

To rely on evidence, assessors must know where evidence came from and how it was processed.

Information to record:

- Evidence ID and description.
- Originating system or creator.
- Creation, collection, and verification timestamps.
- Timezone and timestamp semantics.
- Collection method, tool, and scope.
- Collector and recipient.
- Hash or verification mechanism where appropriate.
- Storage location and access permissions.
- Transformation, filtering, or extraction steps.
- Known limitations or exceptions.

If data was filtered before delivery, know the filter criteria and potential for omitted records. If reports were exported from systems, verify queries, scope, and cut-off timestamps.

Evidence must be protected from unauthorized alteration and retained long enough per retention policies, legal obligations, and assurance purposes.

## 11. Triangulating evidence

Triangulation is using different sources or methods to test the same assertion.

For example, to verify terminated employee accounts were revoked:

1. HR termination list identifies in-scope personnel.
2. IAM logs show when accounts were disabled.
3. Application logs confirm access rights are no longer active.
4. Tickets show requests, performers, and approvals.
5. Interviews confirm exception-handling workflows.

If sources align, confidence rises. If HR lists show a different termination date than tickets or IAM logs, clarify data origins and timestamps.

Triangulation is not simply counting documents. Multiple reports might draw data from the same flawed source. Examine whether sources are genuinely independent or merely repeat the same information.

## 12. Sampling and evaluating scope

When populations are large, assessors may sample rather than test every case. Conclusions from samples must accurately reflect method boundaries.

Before sampling, determine:

- What is the population and period?
- What is the sampling unit: transaction, account, execution, or system?
- Is the population complete and accurate?
- Are there high-risk groups requiring separate testing?
- Is the sample selected randomly, systematically, or by risk?
- On what factors is sample size based?
- How will sample deviations be evaluated and extrapolated?

A risk-selected sample can be useful to uncover severe issues but does not necessarily represent the entire population. If concluding on the whole population, use an appropriate sampling method and describe limitations.

Do not say "no deviations exist" when only a small sample was inspected. One can conclude "no deviations were detected in the tested sample" and specify method, size, scope, and inference limits.

## 13. Full-population testing vs. sample testing

| Method | When appropriate | Limitations |
|---|---|---|
| Full-population testing | Small population, automatable data, or very high risk | Resource intensive; data quality remains a prerequisite |
| Random sampling | Need to infer about the population | Requires sample design and error evaluation |
| Risk-based sampling | Prioritize high-risk transactions or subjects | Not representative of the full population |
| Systematic sampling | Can select at fixed intervals from a suitable list | May be biased if the list has periodicity |
| Judgmental / targeted sampling | Inspect special cases or exceptions | Cannot arbitrarily extrapolate deviation rates |

With automated data, full populations can be tested via queries if input data is complete, query logic is verified, and results are reproducible. Automation does not eliminate the need to verify data quality.

## 14. Evaluating deviations and exceptions

A deviation occurs when evidence indicates a criterion was not met. An exception may be a deviation, a process-permitted case, or a situation requiring further investigation.

Each deviation should be recorded with:

- Affected criterion.
- Subject and scope.
- Supporting evidence.
- Timestamp and duration.
- Impact severity.
- Identified or hypothesized cause.
- Recurrence and likelihood of similar deviations.
- Responsible party's response.
- Remediation action and target date.

Do not conclude a deviation based solely on intuition. Specify the applicable criterion and evidence showing the criterion was unmet. If cause or impact is unclear, state what remains unverified.

An approved exception may still differ from standard criteria. Distinguish an exception accepted under proper authority from a control fully meeting standard requirements.

## 15. Evaluating isolated vs. aggregated deviations

An isolated deviation may be immaterial, yet multiple small deviations sharing a cause can indicate a systemic issue.

Consider:

- Count and rate of deviations.
- Value or impact magnitude.
- Do deviations share the same root cause?
- Are deviations concentrated in one unit, system, or vendor?
- Do they recur across multiple periods?
- Do they involve intentional acts or bypassed approvals?
- Do they affect multiple criteria or obligations?

For instance, 2% of accounts not being reviewed might appear small, yet if all privileged accounts fall into the omitted group, the deviation can be highly material.

When aggregating, avoid double-counting a single event across multiple findings. At the same time, do not merge independent deviations if separating them helps clarify accountability and remediation.

## 16. Evaluating controls by design, implementation, and operation

Control conclusions must specify which aspects were assessed.

- **Design effectiveness:** is the control designed to address the right risk and achieve objectives?
- **Implementation:** has the control been put into practice across the needed scope?
- **Operating effectiveness:** did the control operate consistently, at the required frequency, and produce results during the period?

For example, a policy requiring quarterly access reviews may have suitable design. A workflow system configured to send requests is implementation evidence. Review records, owner confirmations, revocation tickets, and sample checks are operating evidence.

Do not conclude a control operates effectively solely because a policy or tool exists. Verify scope, frequency, performers, exceptions, and outcomes.

## 17. Evaluating conclusion confidence

Confidence depends on evidence quality, procedure design, testing scope, and remaining limitations.

Factors reducing confidence:

- Incomplete scope.
- Unverified data population.
- Modifiable evidence sources.
- Ambiguous criteria or criteria changed mid-period.
- Heavy reliance on uncorroborated explanations.
- Samples unrepresentative for inference purposes.
- Assessors lacking competence or independence.
- Inability to access critical vendors or systems.
- Unresolved conflicting evidence.

Factors supporting confidence:

- Clear, approved criteria.
- Evidence with verified origin and integrity.
- Corroboration across multiple independent sources.
- Procedures aligned with risk and objectives.
- Defined scope, samples, and limitations.
- Investigated and aggregated deviations.
- Independent quality review where appropriate.

Do not phrase confidence higher than what evidence and procedures support.

## 18. Reasonable assurance and limited assurance

Some assurance frameworks distinguish reasonable assurance from limited assurance. Exact phrasing depends on applicable standards and engagement type.

**Reasonable assurance** is a high, though not absolute, level of assurance. Performers typically design broader and deeper procedures to reduce the risk of an inappropriate conclusion to an acceptably low level.

**Limited assurance** provides a lower level of assurance. Procedures are typically less extensive, and conclusions are usually phrased as nothing material having come to the practitioner's attention from the procedures performed.

| Aspect | Reasonable assurance | Limited assurance |
|---|---|---|
| Assurance level | High, not absolute | Lower |
| Procedure scope | Usually broader and deeper | Usually narrower |
| Evidence | Sufficient and appropriate for high assurance | Sufficient for a limited conclusion |
| Assurance risk | Reduced to acceptably low level | Higher than reasonable assurance |
| Phrasing | Positive conclusion per applicable framework | Negative conclusion per applicable framework |

Not all internal assessments automatically fall into one of these two levels. Engagement type and applicable standards must be identified before using formal terminology.

## 19. Common forms of conclusions

Conclusions must reflect results against criteria and work limitations. Depending on methodology and standards, the following forms may be used:

- **Unmodified / Unqualified:** collected evidence supports that the subject matter meets material criteria within scope.
- **Qualified:** material deviations exist, but are not pervasive enough to invalidate the entire conclusion.
- **Adverse:** material and pervasive deviations render the subject matter non-compliant with criteria.
- **Disclaimer of conclusion:** sufficient appropriate evidence could not be obtained to form a conclusion; limitations have material and pervasive impact.

Terminology and usage conditions depend on report type and standards. In internal governance reporting, organizations may use statuses like "met," "partially met," "not met," or "insufficient evidence," provided they are predefined.

Distinguish "no deviations detected" from "no deviations exist." Testing cannot prove the absolute absence of all issues.

## 20. When to limit scope or disclaim a conclusion

Situations may arise where needed evidence cannot be collected:

- Denied access to systems or data.
- Vendor failing to provide in-scope reports or records.
- Logs deleted or unrecorded.
- Incomplete population preventing reliable sampling.
- Unverifiable timestamps or evidence origin.
- Unresolved material conflicts between sources.
- Scope changed after work began.
- Performers unable to maintain required independence or objectivity.

Assessors must determine the impact of limitations on objectives and conclusions. Alternative evidence may be collected, scope narrowed, procedures added, or a conclusion disclaimed per policy.

Do not fill gaps with favorable assumptions or treat absence of evidence as evidence that controls operated.

## 21. Phrasing clear and balanced conclusions

A good conclusion should be concise while providing enough information for readers to understand its basis and boundaries.

A structure such as the following can be used:

1. Evaluated subject matter and scope.
2. Applied criteria and timeframe.
3. Main work or methods performed.
4. Results and material deviations.
5. Conclusion relative to criteria.
6. Limitations and conditions to note.
7. Next actions or decisions if in scope.

Example:

> Based on Q4 access review records, IAM logs, and sample testing of 25 in-scope accounts, we observed that the review process was executed for the selected systems. However, 2 privileged accounts lacked evidence of owner confirmation during the period. Consequently, the control partially meets access review criteria; root cause must be verified and reviews completed for the missing accounts. This conclusion is limited to the stated systems and period.

Phrasing must avoid claiming more than evidence supports. If only a sample was checked, do not declare the entire organization compliant. If operating effectiveness was not tested, do not conclude the control operates effectively.

## 22. Distinguishing findings, causes, effects, and recommendations

Assurance reports should separate components so readers understand what was verified versus what is analysis or proposal.

| Component | Question | Example |
|---|---|---|
| Criteria | What must be met? | Privileged access must be reviewed quarterly |
| Condition | What actually happened? | Two accounts lack review confirmation |
| Evidence | What basis supports the observation? | IAM list, workflow logs, and confirmation records |
| Cause | Why did the deviation occur? | System owner did not receive notifications |
| Effect / risk | What could the consequence be? | Excessive rights may continue to exist |
| Recommendation | What needs to be done? | Set up reminders and an escalation mechanism |
| Management response | What will the responsible unit do? | Complete supplemental review and update procedure |

Causes and effects must be distinguished from verified facts. If a cause is only a hypothesis, state clearly that further investigation is needed. Recommendations should tie to causes and risk levels, avoiding generic solutions.

## 23. Reviewing the responsible party's response

The responsible party may provide responses, explanations, or supplementary evidence. Assessors must evaluate responses fairly while preserving independent judgment.

Clarify:

- Does the response address the actual deviation?
- Does new evidence have appropriate origin and scope?
- Is the action completed or still merely planned?
- Are an owner and target date assigned?
- Does the action address the root cause?
- Does residual risk remain above threshold?
- Does severity or conclusion require adjustment?

Do not close findings merely because management agrees with recommendations or commits to remediating. "Planned" status differs from "implemented and verified effective."

If responses disagree, the report must clearly record the responsible party's view and the assessor's basis per governance processes.

## 24. Evidence supporting conclusions about controls

A control conclusion typically requires combining multiple evidence types.

Example with access management controls:

| Assertion to support | Suitable evidence |
|---|---|
| Account population is complete | IAM list reconciled against HR and system inventory |
| Review was performed | Workflow showing reviewer identity and timestamp |
| Reviewers hold authority | Role matrix and owner confirmation |
| Decisions were executed | Tickets and access grant/revocation logs |
| Excessive permissions were resolved | Post-change inspection results |
| Control operated during the period | Records across periods, sample tests, and exception data |
| Evidence was preserved | Metadata, hashes, access permissions, and retention history |

Each assertion must link to an Evidence ID or record reference. Readers must be able to trace backward from conclusions to procedures and supporting evidence.

## 25. Conflicting evidence and incomplete information

When evidence is inconsistent, identify the cause rather than choosing the favorable source.

For example, the workflow records access revoked at 10:00, while application logs show the account still accessing at 10:20. Synchronization may lag, logs may reflect a previously authenticated session, or revocation failed to complete.

Handling steps:

1. Preserve original sources and timestamps.
2. Verify timezones, clock skew, and semantics of each timestamp.
3. Inspect account identifiers, sessions, and system scope.
4. Collect supporting logs or evidence.
5. Discuss with technical and business owners.
6. Document findings and unverified parts.
7. Assess impact on conclusions.

If material conflicts cannot be resolved, reflect limitations or adjust conclusions. Unfavorable data must not be ignored without basis.

## 26. Assurance reports and working papers

Reports must provide enough information for users to understand work performed and how conclusions are supported.

A report may include:

- Title, recipients, and issuance date.
- Assurance objective and questions.
- Subject matter, scope, and period.
- Criteria and version.
- Responsibilities of the reviewed party and performers.
- Assurance level or engagement type.
- Summary of methodology and procedures.
- Results, deviations, and materiality.
- Conclusion.
- Limitations, assumptions, and exceptions.
- Responsible party's response.
- Actions, owners, and target dates.
- Restrictions on use or distribution if any.

Working papers should store plans, test programs, samples, source data, evidence, analyses, communications, quality reviews, and conclusion rationale. A competent reviewer should be able to understand what was done, why, what results were obtained, and how conclusions were formed.

## 27. Roles, competence, and independence

Conclusion quality depends on performers' competence and objectivity.

Common roles:

| Role | Responsibility |
|---|---|
| Engagement owner | Defines objectives, scope, and resources |
| Assessor / practitioner | Designs procedures, collects and evaluates evidence |
| Subject matter expert | Supports technical or specialized assessment |
| Responsible party | Accountable for the evaluated subject matter |
| Evidence custodian | Manages and provides evidence |
| Reviewer / quality reviewer | Reviews working papers and conclusion basis |
| Intended user | Uses conclusions to make decisions |
| Internal audit | Provides independent assessment per assigned mandate |

Assessors need appropriate knowledge of risk governance, information security, testing methods, data, and relevant frameworks. If expertise beyond current capacity is needed, engage specialists or limit scope.

Independence and objectivity must be protected. Control operators should not provide independent assurance on those same controls without measures addressing conflicts of interest. For self-assessments, clearly label them as self-assessments rather than portraying them as independent conclusions.

## 28. Tracking post-conclusion actions

Assurance does not necessarily end when the report is issued. Deviations and risks must be tracked under governance mechanisms.

Each action should specify:

- Related Finding ID and Risk ID.
- Action description and expected outcome.
- Owner and approver.
- Priority and target date.
- Implementation milestones.
- Completion evidence.
- Effectiveness verification method.
- Status and delay reasons.
- Closure date and verifier.

Distinguish completed actions from verified-effective actions. For instance, deploying MFA is an implementation output; inspecting account coverage, testing logins, and verifying exceptions support concluding the control meets objectives.

If actions are delayed or ineffective, reassess residual risk and escalate under proper authority.

## 29. Practical example: conclusion on access reviews

An organization requires system owners to review CRM access rights quarterly and resolve unneeded permissions within five business days.

**Assurance question:** Did the CRM access review process in the quarter meet requirements for frequency, scope, approval, and resolution of excessive permissions?

**Criteria:**

- All in-scope accounts are included in the list.
- Authorized owners attest to permissions.
- Reviews finish within the period.
- Excessive permissions are resolved within five business days.
- Evidence is traceable.

**Procedures:**

1. Reconcile CRM account list with IAM and HR.
2. Verify population and exclude service accounts per approved rules.
3. Inspect workflow and reviewer timestamps.
4. Sample accounts with permission changes.
5. Reconcile tickets with execution logs.
6. Test whether revoked accounts can still log in.
7. Discuss cases missing evidence.

**Illustrative results:** population has 420 accounts; 418 accounts have review evidence; 2 privileged accounts lack owner confirmation. In a sample of 30 permission changes, 1 case finished past deadline. Numbers only illustrate the methodology, not an actual organization's results.

**Illustrative conclusion:** the process operated during the period with deviations in completeness and resolution timeliness. If criteria require every account to be reviewed, assess the materiality of the two omitted accounts and scope of impact before deciding the conclusion form.

## 30. Practical example: assurance for a service provider

An organization engages a SaaS vendor to process customer data. Leadership needs to know whether vendor controls support data protection and availability requirements.

**Question:** Were controls within the vendor's scope of responsibility designed and operating per contractual criteria during the reporting period?

**Potential evidence:**

- Vendor's independent assurance report.
- System scope and reporting period.
- Control descriptions and test results.
- Exceptions and remediation responses.
- List of complementary user entity controls.
- SLAs and incident reports.
- Results of customer-side access and configuration checks.

**Evaluation:** check whether the report covers the exact services used, whether the reporting period fits, whether material subcontractors or exceptions exist, and whether customer-side responsibilities are fulfilled.

**Conclusion:** a vendor report can support assessing part of the service environment, but does not by itself prove the customer organization met all obligations. Vendor evidence must be combined with controls under the organization's own responsibility.

## 31. Process for forming an evidence-based conclusion

A practical process can be executed in steps:

1. Identify intended users and decisions to support.
2. Define subject matter, questions, scope, and period.
3. Select suitable criteria and identify versions.
4. Assess assurance risk and materiality.
5. Plan procedures and sampling methodology.
6. Collect evidence and verify origin.
7. Corroborate multiple sources and evaluate sufficiency and appropriateness.
8. Record deviations, exceptions, and limitations.
9. Aggregate results by criteria and materiality.
10. Evaluate responses and supplementary evidence.
11. Form a conclusion suited to the assurance level.
12. Conduct quality review, issue report, and track actions.

~~~mermaid
flowchart TD
    A[Define objectives and users] --> B[Subject matter, scope, and period]
    B --> C[Select criteria]
    C --> D[Assess risk and materiality]
    D --> E[Plan and design procedures]
    E --> F[Collect evidence]
    F --> G[Evaluate source, sufficiency, and appropriateness]
    G --> H[Analyze deviations and limitations]
    H --> I[Review responses and supplemental evidence]
    I --> J[Form conclusion]
    J --> K[Quality review and reporting]
    K --> L[Track actions]
~~~

Each step must leave sufficient audit trail for reviewers to understand how conclusions were formed. If scope changes or evidence is missing, update risk assessments and adjust conclusions accordingly.

## 32. Common mistakes

- Concluding before defining criteria.
- Using vague criteria or criteria from the wrong period.
- Gathering extensive documents unrelated to the question.
- Treating operator explanations as sole evidence.
- Failing to verify population before sampling.
- Extrapolating sample results beyond the methodology.
- Confusing event time with collection time or ignoring timezones.
- Treating a single configuration snapshot as full-period operating evidence.
- Failing to investigate conflicting evidence.
- Overlooking qualitatively material deviations.
- Evaluating individual deviations in isolation without examining trends and common causes.
- Treating remediation plans as evidence of completed remediation.
- Phrasing conclusions more broadly than executed scope.
- Calling a limited test procedure assurance without defining assurance level.
- Failing to disclose limitations or conflicts of interest.
- Failing to maintain links from conclusions to procedures and evidence.

## 33. Pre-issuance self-review checklist

| Question | Required evidence or action |
|---|---|
| Is the assurance question clear? | Objective, subject matter, and decision to support |
| Are criteria suitable and approved? | Source, version, and applicability scope |
| Are scope and period defined? | Systems, units, locations, and evaluation period |
| Are intended users and responsible parties clear? | List of roles and responsibilities |
| Are assurance level and engagement type accurately described? | Engagement type and performed procedures |
| Are population and data complete? | Source reconciliation and exclusion criteria |
| Is sampling suitable for inference purposes? | Method, size, and limitations |
| Is evidence sufficient and appropriate? | Source, integrity, relevance, and timing |
| Have conflicting sources been resolved? | Analysis, reconciliation, and verification results |
| Are deviations evaluated by materiality? | Impact, recurrence, and scope |
| Do limitations affect the conclusion? | Impact assessment and disclosure of limitations |
| Is the conclusion traceable? | Links to criteria, procedures, evidence, and findings |
| Does phrasing exceed evidence? | Review of scope and assurance level |
| Has the report undergone quality review? | Reviewer, date, and comments |
| Do post-conclusion actions have owners? | Finding, Risk ID, target date, and verification method |

## 34. Learning outcomes self-check

After completing this lesson, learners should be able to:

1. Explain assurance and the role of evidence-based conclusions.
2. Distinguish assurance from audit, assessment, self-assessment, and agreed-upon procedures.
3. Define subject matter, questions, criteria, scope, and intended users.
4. Evaluate suitability of criteria and materiality.
5. Distinguish sufficiency from appropriateness of evidence.
6. Evaluate origin, reliability, integrity, and timeliness of evidence.
7. Design procedures and sampling aligned with inference goals.
8. Analyze isolated deviations, aggregated deviations, and conflicting evidence.
9. Distinguish reasonable assurance, limited assurance, and conclusion forms under applicable frameworks.
10. Write balanced, traceable conclusions that accurately reflect limitations.
11. Track post-assurance actions and verify remediation effectiveness.

Evidence-based conclusions turn inspection results into actionable information for decision-making. When questions and criteria are defined upfront, evidence is evaluated for origin and reliability, deviations are examined by materiality, and conclusions accurately reflect scope, organizations can clearly account for how judgments were reached and users can understand the true reliability of those judgments.
