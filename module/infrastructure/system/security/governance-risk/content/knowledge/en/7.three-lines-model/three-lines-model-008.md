# Evaluating model effectiveness

The Three Lines Model helps an organization allocate risk governance responsibilities while coordinating business operations, risk support and oversight functions, and independent internal audit. However, simply having three functional groups or three labels on an org chart does not prove the model is operating effectively. Organizations must evaluate whether responsibilities are clear, information is exchanged promptly, controls operate, and issues lead to appropriate action.

In the **SECURITY_GOVERNANCE_RISK** module, evaluating Three Lines Model effectiveness helps leadership know whether information security risk governance and oversight mechanisms support organizational objectives. Evaluations must examine both the model's design and how roles perform work in reality, grounded in verifiable evidence.

## 1. Purpose of evaluation

The Three Lines Model is an approach to organizing and coordinating roles in risk governance. It emphasizes governing body accountability, management's role in achieving objectives and managing risk, the support and oversight roles of specialist functions, and the independent assurance work of internal audit.

Evaluating effectiveness aims to answer core questions:

- Are roles and responsibilities defined appropriately for the organization's objectives, size, and complexity?
- Does the first line genuinely own and manage risk in day-to-day operations?
- Does the second line appropriately guide, support, monitor, and challenge management?
- Does the third line possess sufficient independence and competence to deliver objective assurance?
- Does the governing body receive reliable information and exercise necessary oversight?
- Do the lines share information, resolve findings, and track corrective actions effectively?
- Do assurance activities adequately cover the right material risks?

Evaluation results uncover gaps in accountability, capability, information, resources, and oversight mechanisms. From there, the organization can adjust assignments, reporting workflows, audit plans, or risk treatment priorities.

## 2. Recap of model structure and principles

The Three Lines Model is not a rigid org chart. It describes the roles contributing to risk governance and how those roles collaborate. Specific structures may vary by size, industry, and operating model.

The **governing body** (e.g., board of directors or an equivalent oversight body) holds top-level oversight and accountability. It sets direction, oversees risk management, and ensures appropriate arrangements exist to receive information, challenge, and monitor outcomes.

**Management and first-line roles** directly deliver products and services and operate processes. They are accountable for managing operational risks, designing and executing controls, resolving issues, and reporting when necessary.

**Second-line roles** provide expertise, support, monitoring, and challenge on risk management activities. Common functions include risk management, compliance, information security, privacy, or quality management. The second line may establish methodologies, advise, aggregate information, and track requirement fulfillment. Specific mandates must be defined according to organizational structure.

**Internal audit, the third line**, provides independent and objective assurance and advice on governance, risk management, and controls. Internal audit evaluates whether management and oversight roles are suitably designed, implemented, and operated; it does not assume operational accountability or risk ownership on management's behalf.

The governing body, management, and internal audit must maintain appropriate communication relationships. Internal audit typically reports functionally to the governing body or audit committee per the organization's governance model while maintaining dialogue with executive leadership.

At a high level:

~~~mermaid
flowchart TB
    G[Governing Body<br/>Oversight and direction]
    M[Management<br/>Accountable for achieving objectives]
    L1[First Line<br/>Operations and risk management]
    L2[Second Line<br/>Expertise, support, and monitoring]
    L3[Third Line<br/>Independent assurance: internal audit]
    G --> M
    M --> L1
    M --> L2
    L1 <--> L2
    L3 -. Independent assessment .-> G
    L3 -. Assurance on governance, risk, and controls .-> M
~~~

The diagram merely illustrates responsibility relationships. In practice, lines must coordinate and share information; the second line may participate in designing or operating certain controls belonging to its own function. What must be safeguarded is that first-line risk management accountability is not ambiguously transferred away, and internal audit does not take on management accountability that it must later audit.

## 3. Distinguishing design effectiveness and operating effectiveness

A model may look well designed on paper yet fail to operate as intended. Evaluations must therefore separate two dimensions.

**Design effectiveness** examines whether structures, policies, roles, and processes are sufficient to achieve objectives. For example, do policies clearly specify who owns risk, who oversees, and who audits independently? Do reporting mechanisms deliver material information to the right level?

**Operating effectiveness** examines whether those mechanisms are executed consistently in practice. For instance, do risk owners genuinely update registers and treat risks? Does the second line conduct monitoring and track findings? Does internal audit plan based on risk and report independently?

| Dimension | Core question | Typical evidence |
|---|---|---|
| Design | Are roles, authority, processes, and resources suitable? | Charters, policies, responsibility matrices, procedures, and plans |
| Operation | Do roles execute duties on time and with quality? | Work records, reports, minutes, test samples, and resolution outcomes |
| Outcome | Does the model help the organization better understand and handle risk? | Risk trends, remediation times, repeat incidents, and management decisions |

Evaluations relying solely on documentation typically reflect design rather than operation. Conversely, a few isolated interviews are insufficient to conclude the entire model is effective. Documentation, interviews, observation, sample testing, and outcome analysis must be combined.

## 4. Defining evaluation scope and criteria

Before starting, clearly define the organization, units, systems, processes, and time period under evaluation. An evaluation may cover the entire organization's model or focus on a targeted scope, such as information security risk governance for the customer service platform.

Scope should specify:

- Units, systems, and processes included in the evaluation.
- Roles and functions belonging to each line.
- Relevant governing body and executive management tiers.
- Risk types examined, such as information security, privacy, operational, and vendor risks.
- Sampling period and evidence sources.
- Limitations or exclusions along with rationales.

Evaluation criteria must be agreed upon before collecting evidence. Criteria may draw from Three Lines Model principles, governance charters, internal policies, risk appetite, legal requirements, and contractual obligations. One should not invent an ad-hoc scoring scale and use results to claim compliance with a standard the organization has not adopted.

A practical criteria set may include:

1. **Clear accountability:** roles, authority, and accountability are specifically assigned.
2. **Risk ownership:** operational management identifies and manages operational risk.
3. **Quality oversight:** the second line possesses appropriate expertise, data, and challenge authority.
4. **Independence and objectivity:** the third line holds necessary standing, access, and resources.
5. **Coordination and exchange:** lines share information without losing distinct accountabilities.
6. **Risk coverage:** control and assurance activities focus on material risks.
7. **Tracking and improvement:** findings, recommendations, and corrective actions are tracked to completion.

## 5. Evaluating responsibilities and authority of each line

This step verifies whether the lines are genuinely performing their assigned roles.

| Line or role | Evaluation question | Signs of effectiveness |
|---|---|---|
| Governing body | Does it approve direction and oversee material risks? | Receives quality reports, challenges issues, and tracks decisions |
| First line | Does it identify, own, and treat risks in operations? | Risk registers have owners; controls are executed; issues are reported |
| Second line | Does it provide guidance, monitoring, and challenge independent of monitored operations? | Has methodologies, monitoring plans, trend analysis, and finding tracking |
| Third line | Does it objectively evaluate governance, risk, and controls? | Risk-based plans, full access scope, independent reporting, and recommendation tracking |

Both authority and execution capability must be checked. A second-line function tasked with monitoring yet denied data access, authority to require accountability, or sufficient staffing may fail to fulfill its role. Likewise, internal audit listed on an org chart without direct reporting rights to the governing body or facing scope limits may lack required independence.

Assignments must also be verified against reality. One person may wear multiple hats in a small organization, provided conflicts of interest, compensating controls, and activities that cannot be self-evaluated are clearly defined.

## 6. Evaluating quality of coordination and information exchange

The Three Lines Model fails if each line operates as an isolated silo. Lines must exchange information on risks, controls, incidents, findings, and significant changes.

Evaluation topics may include:

- Are there regular coordination mechanisms among management, risk functions, and internal audit?
- Who notifies when a risk breaches appetite or a serious incident occurs?
- Do lines use consistent risk taxonomies and definitions?
- Is information shared at the right time with the right recipients?
- Is there a resolution process when lines disagree on risk ratings or severity?
- Are duplicate findings consolidated to avoid repeated requests?
- Is information from audits, compliance, and operational monitoring aggregated for an enterprise risk view?

For example, the second line discovers several systems have not reviewed privileged accounts. Information must flow to system owners to identify and remediate accounts, while trends are reported to appropriate management levels. Internal audit can use that information to scope an independent evaluation. The third line must maintain independent judgment and testing rather than relying solely on second-line conclusions.

Good coordination does not mean lines must agree on every matter. An effective mechanism allows differing opinions to be voiced, rationales recorded, and issues escalated to authorized levels.

## 7. Evaluating competence, resources, and independent positioning

Model effectiveness depends on the ability to execute work. Organizations must examine:

- Do personnel possess appropriate knowledge of governance, risk, and information security?
- Are sufficient time and resources allocated for assigned duties?
- Are roles trained when policies, technologies, and risks evolve?
- Does the second line have sufficient expertise to challenge management decisions?
- Does internal audit have required skills, budget, and access rights?
- Are mechanisms in place to manage conflicts of interest and protect objectivity?
- When internal expertise is lacking, does the organization engage external specialists appropriately and control work quality?

For internal audit, reporting lines, access to records and personnel, right to engage with the governing body, and whether leadership can unduly influence audit scope or conclusions must be examined. If internal audit previously helped design a process, self-review threats must be assessed and safeguards applied during subsequent assurance work.

The second line must also retain appropriate challenge capability. If the information security function designs standards, operates certain controls, and independently declares all controls effective, the organization must separate which activities are management, which are monitoring, and which require independent evaluation.

## 8. Evaluating risk coverage and assurance activities

A model may have sound processes yet miss major risks. Evaluations must check whether the lines' activities cover appropriate risk domains.

In information security, commonly reviewed domains include:

- Asset inventory management and data classification.
- Identity, access, and privileged account management.
- Vulnerability, configuration, and system change management.
- Data protection, privacy, and information retention.
- Vendors, cloud services, and supply chains.
- Incident response, monitoring, and investigation.
- Backups, recovery, and service continuity.
- Compliance, policies, and awareness training.

An **assurance map** can be created to record which unit operates controls, which monitors, and which delivers independent evaluation. This map helps uncover gaps or duplications.

| Risk domain | First line | Second line | Third line |
|---|---|---|---|
| Access rights | Provision, review, and revoke access | Set standards, monitor exceptions and trends | Independently test control design and operation |
| Vulnerability management | Scan, prioritize, and remediate | Monitor exposure levels and remediation progress | Evaluate process, remediation samples, and lingering risks |
| Vendors | Own relationship and service controls | Set criteria, monitor third-party risks | Independently evaluate vendor management program |
| Incident response | Detect, report, and handle | Track trends, advise, and monitor capability | Evaluate post-incident and governance effectiveness |
| Backup, recovery | Operate and test recovery | Set requirements, track results and exceptions | Independently verify evidence and adherence |

The table is illustrative only. Organizations must adapt it to actual task assignments. Internal audit does not need to test every control in every cycle; audit plans should reflect risk, criticality, and resources. External assessments may supplement information, yet do not automatically replace internal functions' assurance responsibilities.

## 9. Methods for collecting and verifying evidence

Effectiveness evaluations require multiple evidence sources to avoid one-sided conclusions. Common methods include:

**Document review:** examine charters, policies, org charts, role descriptions, risk management procedures, monitoring plans, audit plans, reports, and meeting minutes.

**Interviews:** speak with governing body representatives, executives, risk owners, operations teams, information security, compliance, and internal audit. Questions should focus on how interviewees actually perform work and how decisions are made.

**Walkthroughs (following an actual case):** select a risk or event and trace the process from identification, assignment, monitoring, and reporting through decision and remediation. This method reveals whether processes connect in practice or exist in isolation.

**Sample testing:** select a sample of risk registers, changes, incidents, access rights, or audit recommendations to check evidence, approvals, deadlines, and outcomes.

**Data analysis:** examine finding trends, resolution times, overdue risks, repeat incidents, exceptions, and assurance coverage levels.

Evidence should be evaluated against these criteria:

- **Relevant:** does it directly support the criterion being evaluated?
- **Sufficient:** does it cover the period, units, and activities under review?
- **Reliable:** does it have a clear origin, creator, timestamp, and appropriate integrity protections?
- **Traceable:** can it be reconciled with source records and related decisions?
- **Consistent:** does it conflict with other information sources?

For example, a policy mandating quarterly access reviews is evidence of design. Review minutes, account lists, owner confirmations, and revocation records are evidence of operation. Sample test results help verify that reviews were genuinely performed and findings addressed.

## 10. Maturity rating scales

Organizations may use an internal maturity scale to describe the model's level of development. Scales require clear definitions and consistent application; they are management tools, not compliance certifications.

| Level | Description | Indicators |
|---|---|---|
| 1. Initial | Activities depend on individuals; roles unclear | Inconsistent accountability, fragmented records, ad-hoc handling |
| 2. Developing | Basic roles and processes exist | Some units execute unevenly; oversight remains limited |
| 3. Established | Roles, processes, and reporting are standardized | Assigned owners, plans, evidence, and tracking mechanisms exist |
| 4. Managed | Effectiveness is measured and adjusted | Metrics, trend analysis, quality checks, and regular coordination exist |
| 5. Continuously improving | Model adapts to change and learns from results | Data informs decisions, findings are systematically resolved, roles are proactively reviewed |

Scores should not be averaged to mask a critical gap. For instance, an organization may score high on procedures while still having serious issues with internal audit independence. Reports must highlight strengths, material weaknesses, and rationale for each rating.

## 11. Effectiveness tracking indicators

Metrics help track trends over time, yet do not replace qualitative assessment. Choose a focused set of indicators that drive clear action.

| Group | Reference indicator | Meaning to examine |
|---|---|---|
| Accountability | Percentage of material risks with confirmed owners | Measures clarity of accountability |
| First line | Percentage of risk treatment actions completed on time | Reflects risk management and execution capability |
| Second line | Percentage of planned monitoring activities completed | Reflects execution of oversight role |
| Coordination | Time to escalate threshold-breaching issues to authorized tiers | Shows communication and escalation speed |
| Internal audit | Percentage of risk-based audit plan executed | Reflects assurance plan delivery |
| Remediation | Overdue recommendation rate and repeat finding count | Shows quality of issue resolution |
| Coverage | Percentage of critical risk domains with adequate assurance activity | Identifies assurance gaps |
| Information quality | Percentage of risk registers with updated data and complete evidence | Assesses usability of information for decisions |

Each indicator needs a definition, formula, data source, owner, frequency, and alert threshold. For example, a high audit recommendation completion rate does not necessarily prove issues were resolved effectively if units merely close recommendations on paper without verifying results.

Model effectiveness should not be judged solely by the number of audits, reports, or meetings. Those figures show activity volume rather than risk management quality or impact on objectives.

## 12. Process for conducting an evaluation

An evaluation can be carried out through the following steps:

1. **Define objectives and scope:** clarify evaluation rationale, units, risks, time period, and stakeholders.
2. **Establish criteria:** align on principles, policies, requirements, and rating scales to be used.
3. **Map roles:** identify the governing body, management, first line, second line, and third line in scope.
4. **Collect documentation:** request necessary records and check initial completeness.
5. **Interview and conduct walkthroughs:** verify how work actually happens and how information is handed off.
6. **Test samples and data:** verify execution, approvals, reporting, and remediation.
7. **Evaluate findings:** compare evidence against criteria, determine root causes and impacts.
8. **Discuss for verification:** review facts and rationale with relevant units to ensure accurate conclusions.
9. **Report:** present conclusions, risks, strengths, gaps, and priority actions.
10. **Track improvements:** assign owners, deadlines, and verify resolution of material issues.

The evaluation process must be conducted with appropriate objectivity. If an evaluator previously held operational accountability for a reviewed activity, the organization must disclose the conflict of interest and apply independent evaluators or appropriate safeguards.

## 13. Practical example: Evaluating the three lines model in access management

An enterprise operates multiple systems containing customer data. During a review cycle, the second line discovers several privileged accounts that were not re-certified per policy. Some accounts belong to employees who transferred departments, and others are held by support vendors.

Model effectiveness can be evaluated as follows:

**First line:** system owners and operations teams must determine which accounts remain necessary, who approves access, and when revocation must occur. They are accountable for handling accounts in systems within their management scope.

**Second line:** the information security function defines review criteria, analyzes exposure levels, tracks remediation progress, and reports threshold-breaching cases. The second line must inspect response quality rather than merely sending notices and considering the task done.

**Third line:** internal audit samples accounts and independently tests approvals, reviews, revocations, logs, and exception handling. Audit evaluates both design and operation of the process, then reports conclusions through independent mechanisms.

**Governing body and leadership:** examine severity, impact scope, remediation timelines, and required resources. If risk exceeds appetite or unit decision authority, the issue must be escalated to the proper authority.

During evaluation, evidence such as account lists, access requests, approvals, review results, logs, revocation tickets, and monitoring reports must be examined. If the second line discovered the issue yet the first line failed to resolve it, that signals a need to examine accountability, authority, and escalation mechanisms. If internal audit relied solely on second-line reports without appropriate independent testing, assurance quality must also be examined.

The evaluation outcome should go beyond concluding "three lines exist." It must identify why accounts went unreviewed, which responsibilities were unclear, which mechanisms failed, and who needs to act to reduce risk.

## 14. Report structure and improvement plan

Reports should help leadership understand how the model is functioning and what decisions are needed. A practical report may include:

- **Objectives and scope:** evaluation rationale, period, units, and risk domains.
- **Criteria and methodology:** principles used, evidence sources, test samples, and limitations.
- **Overall conclusion:** level of design and operating effectiveness, with rationale.
- **Strengths:** mechanisms working well that should be maintained.
- **Material findings:** unmet criteria, evidence, root causes, and impacts.
- **Assurance gaps:** domains lacking oversight or independent evaluation.
- **Recommendations:** concrete actions, priorities, owners, and deadlines.
- **Follow-up:** how actions will be verified as addressing root causes and reducing risk.

Improvement plans must distinguish immediate corrective actions from long-term structural changes. For example, immediately revoking unneeded privileged accounts is an interim fix; fixing personnel transfer workflows and integrating HR data with identity management addresses the systemic root cause.

An action should only be closed when evidence confirms the desired outcome has been achieved. Completing a task or updating status in a management tool is insufficient if real risk persists.

## 15. Common evaluation pitfalls

- Treating the three lines as three rigid departments and evaluating based on an org chart.
- Checking only whether policies, titles, or charters exist without inspecting actual operations.
- Letting the first line transfer all risk management accountability to the information security department.
- Letting the second line both monitor and self-declare independence regarding the effectiveness of activities it operates itself.
- Restricting internal audit access or influencing its conclusions.
- Measuring only counts of reports, meetings, or audits.
- Overlooking overlaps and gaps across assurance activities.
- Failing to verify whether findings were resolved down to root causes and actually reduced risk.
- Applying one rigid structure across every unit without considering scale and context.
- Publishing maturity ratings without stating criteria, evidence, and evaluation limitations.

## 16. Learning outcome self-check

After completing this lesson, learners should be able to:

1. Explain the purpose and principles of the Three Lines Model in risk governance.
2. Distinguish responsibilities of the governing body, first line, second line, and third line.
3. Define evaluation scope and criteria suited to organizational context.
4. Distinguish design effectiveness from operating effectiveness.
5. Collect and verify evidence through documentation, interviews, walkthroughs, sample testing, and data analysis.
6. Evaluate accountability, competence, independence, coordination, and risk coverage.
7. Build tracking indicators and clearly defined maturity scales.
8. Write finding reports and improvement plans with owners, deadlines, and closure evidence.

Evaluating Three Lines Model effectiveness is an activity that must be repeated when the organization changes structure, technology, risk levels, or service delivery methods. When conclusions rest on evidence and improvement actions are tracked to results, the model better supports accountability, management decisions, and independent assurance.
