# Coordination flows across lines

## Why do the lines need to coordinate?

In the `SECURITY_GOVERNANCE_RISK` module, information security risk governance requires participation across multiple levels and functions. The Three Lines Model clarifies how the governing body, executive management, operational units, specialist risk functions, and internal audit jointly contribute to governance.

Each line has a distinct focus and responsibility, yet risk does not follow organizational boundaries. An application change can affect data, vendors, compliance, continuity, and customer experience. If the lines fail to share information, operational lines may miss alerts; the second line may monitor on incomplete data; and the third line may uncover the same issue across multiple audits without a unified remediation mechanism.

Effective coordination ensures risk information reaches the right people at the right time; support and challenge happen promptly; decisions are made under proper authority; and findings are tracked to closure. Coordination neither compromises internal audit independence nor removes risk management accountability from executive management.

## 1. Recap of the three lines' roles

The IIA Three Lines Model describes how organizational roles contribute to governance and risk management. The model is neither a rigid hierarchy nor three mandatory departments. Actual arrangements depend on organizational size, industry, structure, and complexity.

| Component | Focus | Example in information security |
|---|---|---|
| **Governing body** | Oversight, direction, setting expectations, and holding executive management accountable | Board of directors or equivalent body oversees cyber risk and approves risk appetite within authority |
| **Executive management and first line** | Manage operations, own risks, and operate controls in daily work | Service owners, development, IT operations, and business units identify risks, deploy controls, and handle incidents |
| **Second line** | Expertise, support, monitoring, and challenge on risk, information security, compliance, or specialized topics | Risk management, information security, privacy, and compliance departments issue methodologies, monitor exposure, and demand accountability |
| **Third line** | Independent assurance on governance, risk management, and controls | Internal audit independently evaluates the design and operating effectiveness of information security risk governance and controls |

Executive management is accountable for managing risk and organizing operations. The first line executes that responsibility across specific processes, services, and systems. The second line provides appropriate expertise, monitoring, and challenge. The third line delivers independent assurance to the governing body and executive management under the audit charter.

A single function may carry multiple duties depending on context. For example, the information security department may directly operate certain technical controls while performing second-line oversight duties. When this occurs, the organization must clearly define each duty, management accountability, and objectivity safeguards. Lines should not be assigned based solely on department names.

## 2. Principles for coordination across lines

The lines should coordinate based on several principles:

- **Shared alignment to objectives:** activities must support business objectives and organizationally defined risk levels.
- **Clear accountability:** every risk, control, and action has an owner; support or monitoring must not blur first-line management accountability.
- **Timely and relevant information:** data is shared according to criticality, urgency, and access permissions.
- **Constructive challenge:** the second and third lines can ask questions, request evidence, and express differing views without obstructing first-line management accountability.
- **Appropriate independence:** internal audit does not design, approve, or operate controls that it must later audit.
- **Closed-loop feedback:** findings, decisions, and actions must be tracked, verified, and fed back into risk assessments.
- **Risk-proportionate coordination:** material or urgent issues require rapid communication; routine matters can follow agreed reporting cycles.

The objective is a continuous stream of information and accountability in which each line contributes according to its role and can leverage other lines' information while preserving clear authority boundaries.

## 3. Coordination flows starting from objectives and risk appetite

Coordination must begin before an incident occurs. The governing body and executive management define objectives, expectations, and risk appetite; the lines translate that direction into operations and monitoring mechanisms.

The **governing body** examines strategic objectives, obligations, and the level of risk the organization is willing to accept. It requires executive management to explain how risks are governed and ensures appropriate reporting mechanisms exist.

**Executive management and the first line** translate direction into plans, budgets, service criteria, control requirements, and specific responsibilities. Service owners identify assets, data, dependencies, and potential incident impacts.

The **second line** supplies assessment methodologies, appetite and tolerance guidance, information security standards, compliance requirements, and threat intelligence. The second line may challenge assumptions or require reassessment if unit criteria fail to align with overall risk.

The **third line** uses its understanding of objectives and governance structure to build a risk-based assurance plan. Internal audit may evaluate whether risk appetite is translated effectively into policies, authority limits, and monitoring; it does not define risk appetite or manage risk on executive management's behalf.

Outcomes must be documented in policies, risk registers, plans, and reporting criteria. When risk appetite changes, the lines must update related methodologies, controls, and assurance plans.

## 4. Coordination flows when identifying and assessing risk

The first line typically spots changes and risks first because they understand live processes, systems, and data. The second line ensures consistent assessment practices and provides an organization-wide view. The third line independently evaluates whether identification and assessment processes are suitably designed and operating.

A coordination workflow may proceed as follows:

1. The service owner or operations team identifies assets, changes, threats, vulnerabilities, or events capable of causing impact.
2. The risk owner describes the scenario, evaluates likelihood and impact, reviews existing controls, and determines residual risk.
3. The second line supplies criteria, reference data, and guidance, and challenges completeness of scenarios, assumptions, or ratings.
4. If risk exceeds thresholds, the first line proposes treatment and escalates to the authorized party; the second line provides its perspective and appetite alignment assessment.
5. Decisions, evidence, and accountable parties are logged in the risk register.
6. The third line may independently evaluate the process, data quality, criteria application, and risk tracking under the audit plan.

The second line should not become the owner of all risks merely because it administers assessment tools or methodologies. Service owners or operational managers must remain accountable for risks in their operations. Similarly, internal audit does not perform assessments on behalf of risk owners; audit evaluates process adequacy and effectiveness.

## 5. Coordination flows when designing and operating controls

When a risk requires treatment, the first line identifies and implements measures within operations. The second line sets requirements, advises, and monitors compliance levels. The third line independently tests whether controls are adequate and operating as intended.

Example for privileged access controls:

- The first line identifies in-scope accounts, configures permissions, requires approvals, operates provisioning and revocation workflows, handles exceptions, and retains evidence.
- The second line issues access standards, tracks MFA coverage, reviews exceptions, benchmarks across units, and demands remediation when gaps appear.
- The third line independently checks account list completeness, tests approval samples, inspects logs, and evaluates finding resolution.

If the second line directly operates a control, the organization must clearly define who oversees that activity and who provides independent assurance. The same individual should not design, operate, and self-certify effectiveness without appropriate verification mechanisms.

## 6. Coordination flows when detecting deviations and handling risks

When controls fail, the lines must share information rapidly to limit impact and assign proper resolution owners.

The **first line** logs the finding, protects systems or data as needed, assesses scope, analyzes root causes, applies interim measures, and proposes remediation. The risk owner evaluates residual risk and decides on treatment within authority.

The **second line** evaluates severity, policy or regulatory requirements, impact on risk appetite, and the likelihood of similar issues in other units. This line may require escalation, regulatory reporting, or heightened monitoring.

The **third line** considers impact on the audit plan and communicates findings through appropriate channels. When internal audit identifies an issue, it reports per the charter and tracks management responses per procedure. Internal audit does not assume responsibility for executing remediation plans.

**Executive management and the governing body** receive updates when issues breach thresholds or carry material impact. Governance levels demand accountability and oversee decisions without directing daily technical operations.

A finding should be tracked from initial logging until remediation evidence is obtained and risk is re-evaluated. A unit reporting "resolved" is insufficient to close an issue unless completion criteria and impact scope are verified.

## 7. Coordination flows during information security incidents

Incident response requires dedicated command and operational workflows. The Three Lines Model clarifies reporting and oversight, yet must not turn risk committees or internal audit into direct technical incident commanders.

During an incident:

1. **Responders and the first line** detect, triage, isolate, investigate, recover, and preserve evidence per the response plan. The incident commander coordinates technical and business actions.
2. **The second line** supports assessing severity, notification obligations, privacy, legal risk, leadership updates, and policy requirements.
3. **Executive management** makes business decisions within authority, such as recovery priorities, accepting downtime, deploying emergency resources, or communicating with customers.
4. **The governing body** is notified per thresholds, oversees impact, and holds executive management accountable for handling.
5. **The third line** maintains independence; it may observe or perform post-incident evaluation per charter and plan. Audit should not take command of response operations if doing so impairs subsequent independent auditing.

Following recovery, the first line conducts root-cause analysis and implements actions; the second line reviews lessons learned, residual risk levels, and compliance; the third line may independently evaluate response processes and governance. Findings must feed back into the risk register and improvement plans.

## 8. Information exchange across lines

Coordination requires clear channels, content, cadence, and sharing thresholds. Not all data needs to go to every party. Information should be shared based on purpose, need-to-know, and access rights.

| Information | First line provides | Second line contributes | Third line uses |
|---|---|---|---|
| Asset inventories and changes | Asset, service, dependency, and actual change data | Classification criteria, scope requirements, and enterprise risk view | Evaluate reliability of asset management processes and control scope |
| Risk register | Scenarios, impacts, controls, and treatment plans | Methodologies, challenge, trends, and appetite comparisons | Inspect assessment processes, record quality, and oversight |
| Control status | Operational results, exceptions, and evidence | Standards, monitoring, trend analysis, and guidance | Independently test control design and operating effectiveness |
| Incidents | Facts, scope, impact, actions, and lessons | Support triage, compliance, reporting, and risk assessment | Perform independent post-incident evaluation per plan |
| Vendors | Services used, access rights, incidents, and monitoring results | Due diligence frameworks, contract requirements, and concentration risk | Independently evaluate vendor governance and oversight |
| Remediation actions | Plans, owners, deadlines, and completion evidence | Track, challenge, and escalate when overdue | Independently verify or test per audit methodology |

Information supplied to internal audit must be sufficient for planning and fieldwork without creating pressure to alter conclusions. Internal audit holds access rights under its charter while bearing responsibility for protecting confidentiality and independence.

## 9. Routine coordination mechanisms

Meetings and reports help lines exchange information, while avoiding unnecessary approval layers. Coordination mechanisms may include:

- **Operational syncs between first and second lines:** review risks, exceptions, metrics, changes, and actions needing support.
- **Cross-functional risk forums:** address issues spanning multiple units, dependencies, or breaching thresholds.
- **Executive management reporting:** present material risks, trends, required decisions, and resource needs.
- **Dialogue among CISO, CRO, and executives:** align on risk appetite, residual risk levels, and program priorities.
- **Internal audit independent reporting channel:** engage with the audit committee or governing body per charter.
- **Emergency escalation mechanism:** immediate notification upon severe incidents, violations, or threshold breaches.

Internal audit may attend as an observer or discuss assurance scope where appropriate, yet must safeguard its ability to render independent evaluations. Inviting audit to design solutions or approve controls it will later audit must be carefully weighed to avoid creating management accountability.

## 10. Responsibility matrix in a coordination workflow

A RACI matrix clarifies who executes (Responsible), who holds final accountability (Accountable), who is consulted (Consulted), and who must be informed (Informed). The example below illustrates coordination when a vendor access risk is identified.

| Activity | Service owner / Line 1 | Security / risk function / Line 2 | Executive management | Internal audit / Line 3 | Governing body |
|---|---|---|---|---|---|
| Identify access risk | A/R | C | I | I | I |
| Assess and propose treatment | A/R | C, challenge | I | I | I |
| Define minimum standards | C | A/R | I | I | I |
| Implement controls | A/R | C, monitor | I | I | I |
| Monitor compliance and trends | R | A/R per mandate | I | I | I |
| Accept risk within unit authority | A/R | C | I or approve per threshold | I | I |
| Accept risk beyond unit authority | R, propose | C, challenge | A/R per delegation | I | I or oversee |
| Independent evaluation | Provide information | Provide information | I | A/R | Receive report |
| Track remediation | A/R | Monitor and challenge | Oversee material issues | Independent test when needed | Oversee per threshold |

RACI must be adapted to actual structure and authority. An A/R notation in the table does not automatically grant one line every decision right. Specifically, internal audit must not be assigned Responsible or Accountable roles for management activities or control operations that it must subsequently evaluate independently.

## 11. Practical scenario: leaked cloud provider access key

A development team discovers that a cloud service account access key was accidentally committed to a source code repository. The key holds permissions to read data and provision resources in a shared environment. Operations revoked the key, rotated to a new key, and checked logs, yet could not confirm whether the old key had been used without authorization.

The **first line** handles initial response: revoking the key, mapping permission scope, inspecting logs, assessing potentially accessed data, preserving evidence, and restoring secure configuration. The service owner logs the risk and coordinates with the provider.

The **second line** assists in determining severity, notification, privacy, and compliance obligations; checks whether secrets management policy was followed; inspects other repositories and service accounts facing similar risk; and challenges conclusions if logs are insufficient to confirm access scope.

**Executive management** receives updates per thresholds and decides on mobilizing resources, prioritizing checks on other environments, accepting necessary downtime, or approving notifications within authority.

The **governing body** is notified if the incident reaches material thresholds, oversees executive management's handling, and demands accountability regarding impact, residual risk, and recurrence prevention plans.

The **third line** may add the topic to the audit plan or perform an independent post-incident assessment: were key management, access controls, repository monitoring, response, and remediation tracking effective? Internal audit does not deploy secret scanning tools itself or take operational responsibility for key revocation workflows.

Post-incident, the lines coordinate action tracking: purging secrets from repository history via secure procedures, rotating related credentials, enforcing least privilege, adding automated scanning, improving alerts, and auditing service account scopes. The first line supplies implementation evidence; the second line monitors compliance and residual risk; the third line verifies independently per plan. The risk owner decides on accepting remaining residual risk within authority.

This scenario shows that a single event requires multiple perspectives without multiple teams commanding the same operational task. Operational, oversight, and assurance responsibilities must coordinate clearly to prevent omissions or compromised independence.

## 12. Protecting third-line independence

The third line requires access to information and personnel to evaluate independently. However, coordination must not turn internal audit into a risk owner, control designer, or operational approver.

To protect independence:

- Internal audit maintains a charter, access rights, and reporting lines aligned with standards and governance structures.
- The head of internal audit can communicate directly with the governing body or audit committee on material issues.
- Internal audit determines scope, methodology, conclusions, and priorities based on independent professional judgment.
- Executive management is accountable for selecting and executing corrective actions; audit evaluates responses and verifies per procedure.
- Where audit previously advised on a specific design or activity, self-review threats must be evaluated and managed during subsequent assurance engagements.
- Disagreements over severity or risk acceptance must be documented and escalated per charter.

Internal audit may share insights on risks and leading practices and join discussions in an appropriate advisory capacity, yet should not make management decisions or perform duties belonging to the first or second lines.

## 13. Tracking actions and verifying remediation

A coordination workflow is only complete when the issue is resolved and risk is reassessed. Closing a finding must rely on criteria and evidence rather than mere claims of completion.

A corrective action record should contain:

- Finding ID and linked risk.
- Issue description, failed criteria, and original evidence.
- Root-cause analysis and impact scope.
- Risk owner, control owner, and action executor.
- Interim measures and long-term remediation plan.
- Deadline, resources, dependencies, and completion criteria.
- Implementation evidence and re-test results.
- Residual risk evaluation and acceptance decision, if any.
- Status, extension rationale, and approval tier for delayed actions.

The first line updates progress and provides evidence. The second line tracks trends, challenges extensions, and escalates threshold-breaching items. The third line may independently verify remediation based on risk level and audit methodology. If a finding remains unresolved, or actions only treat symptoms, the issue must stay open and be reported appropriately.

## 14. Common coordination pitfalls

| Pitfall | Consequence | Improvement approach |
|---|---|---|
| First line views risk as information security's sole job | Service owners fail to manage operational risk | Tie risk to operational objectives, authority, and accountability |
| Second line performs first-line work | Risk ownership is misplaced and operating units grow passive | Focus on methodology, advisory, monitoring, and challenge; explicitly document exceptions when line 2 executes operationally |
| Second line only checks paperwork | Misses real risks and actual control quality | Reconcile evidence, operational data, and real changes |
| Internal audit designs or operates controls | Creates self-review threats and impairs independence | Keep management accountability with executive management and operating lines |
| Lines use differing scales and definitions | Reports cannot be compared; risks assessed inconsistently | Standardize data dictionaries, criteria, and reporting formats |
| Data shared too late | Unable to treat or escalate in time | Define thresholds, deadlines, and reporting channels |
| Findings lack an owner | Actions stall or repeat | Assign risk owner, control owner, executor, and deadline |
| Reports only list finding counts | Fails to show impact, root causes, and priorities | Combine severity, trends, root causes, and residual risk |
| No feedback returned to the originating line | Units miss decisions and fail to update registers | Maintain feedback loops and remediation status tracking |
| Failing to protect assurance independence | Conclusions may be swayed by management accountability | Manage conflicts and maintain independent reporting lines |

## 15. Assessing coordination quality across lines

Organizations can periodically assess whether coordination workflows operate as intended. Signs to examine include:

- Are risks identified where they originate with clear risk owners?
- Does the second line receive information early enough to advise and challenge?
- Are assessment criteria and data definitions consistent across units?
- Are appetite-breaching risks escalated within deadlines?
- Do decisions record rationale, authority, conditions, and accountable parties?
- Do lines share outcomes of incidents, testing, audits, and changes?
- Are corrective actions tracked and verified through to results?
- Does internal audit maintain access, reporting lines, and independence?
- Are there repeat findings caused by lines failing to coordinate or address root causes?

Illustrative indicators may include time from detection to escalation, percentage of threshold-breaching risks decided on time, overdue rate of critical actions, repeat finding rate, and percentage of reports with clear sources and owners. Indicators must be interpreted in context; for instance, rising finding counts may reflect improved detection capability.

## 16. Overall coordination flow diagram

```mermaid
flowchart TD
    G[Governing body: direction and oversight] --> M[Executive management: objectives, appetite, and resources]
    M --> F1[Line 1: own risk and operate controls]
    F2[Line 2: expertise, monitoring, and challenge] <--> F1
    F1 --> D[Risk, control, incident, and action information]
    F2 --> D
    D --> M
    M --> G
    F3[Line 3: independent assurance] -->|Conclusions and recommendations| G
    F3 -->|Appropriate reporting| M
    F1 -->|Remediation plans and evidence| F3
    F2 -->|Monitoring and specialist perspective| F3
    F3 -.->|Independent evaluation, no control operation| F1
```

The diagram shows high-level information flows and responsibilities. In practice, lines may communicate directly when needed; charters, policies, and procedures must clearly define access rights, reporting thresholds, and escalation mechanisms.

## Self-check

When designing or reviewing coordination flows across lines, ask yourself:

- Does the first line genuinely own risks and controls in operations?
- Does the second line provide expertise, monitoring, and data-driven challenge?
- Does the third line maintain independent evaluation and avoid management responsibilities?
- Do the governing body and executive management receive information at the right thresholds and times?
- Do the lines share common definitions, criteria, and risk registers?
- Does the escalation process specify recipients, timelines, and required decisions?
- Do findings have owners, actions, evidence, and risk reassessment?
- Does shared information comply with access rights and security controls?
- Are lessons from incidents and audits fed back into policies, controls, and risk assessments?

If any cannot be answered, identify gaps in accountability, data, or communication mechanisms and assign owners to address them. A three lines model is only useful when the lines understand each other's roles and connect their work throughout the risk lifecycle.

## Conclusion

Coordination flows across lines connect the governing body's direction and oversight with executive management's accountability, the first line's risk ownership, the second line's expertise and challenge, and the third line's independent assurance. The lines must exchange information promptly, standardize criteria, escalate under proper authority, and track actions until evidence of results is obtained.

Good coordination helps the organization identify risks early, choose suitable treatments, keep residual risk transparent, and improve governance after incidents or audits. Clear responsibility boundaries combined with continuous feedback loops enable the Three Lines Model to operate as a unified governance system while protecting the independence of assurance activities.
