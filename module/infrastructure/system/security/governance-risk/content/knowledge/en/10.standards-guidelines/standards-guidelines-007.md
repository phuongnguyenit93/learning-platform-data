# Common Terminology Definitions

Information security governance, risk, and compliance (GRC) rely on many closely related terms carrying distinct meanings and accountabilities. When business units interpret a term differently, assessment records lose consistency, risk acceptance decisions bypass proper authority, controls lack clear owners, or evidence fails audit scrutiny.

This document standardizes the interpretation of common terms across the SECURITY_GOVERNANCE_RISK program. Definitions are framed within information security risk governance to support reading policies, standards, guidelines, risk registers, treatment plans, and audit reports. Where an applicable external standard or regulation provides a formal differing definition, prioritize that authoritative source and document consistent internal usage.

## 1. How to use this glossary

Each term is presented with its common English term, Vietnamese equivalent, and practical GRC meaning. Original English terms are retained where widely used in forms, tooling, or specialist literature. Translations may vary across organizations; what matters is agreeing on shared definitions, scope, and usage.

When authoring or reviewing a governance document, verify:

- Is the term used accurately within its context?
- Are roles, accountabilities, decision authorities, and executors clearly separated?
- Do risk ratings, thresholds, scopes, and statuses have clear criteria or descriptions?
- Are acronyms spelled out on first occurrence?
- If a term carries an organization-specific meaning, is it documented in the glossary or control record?

## 2. Governance and management system terms

| Term | Vietnamese term | Definition in GRC context |
|---|---|---|
| Governance | Quản trị | The system of directing, overseeing, and decision-making enabling an organization to achieve objectives, manage risk, and account for outcomes. Governance determines who holds decision authority, what information informs decisions, and how execution is monitored. |
| GRC (Governance, Risk and Compliance) | Quản trị, rủi ro và tuân thủ | A coordinated approach aligning governance, risk management, and compliance so requirements, decisions, and evidence connect across the enterprise. Depending on the organization, GRC may denote an operating model, functional team, or software platform. |
| Governing body | Cơ quan quản trị | The highest oversight authority per corporate structure and law, such as a Board of Directors or Board of Members. |
| Senior management | Ban lãnh đạo điều hành | Executive leaders responsible for running operations, translating direction into plans, and allocating resources within delegated authority. |
| Accountability | Trách nhiệm giải trình | The obligation to answer for decisions, outcomes, or task execution. Accountability must pair with authority and reporting lines. |
| Authority | Thẩm quyền | Formal right to approve, mandate, allocate resources, or make decisions within an assigned scope. |
| Delegation | Ủy quyền | Transferring specific decision or execution rights to another individual or role under defined scope, conditions, and timeframes. The delegator retains oversight responsibility per policy. |
| Scope | Phạm vi | The boundary defining which units, assets, data, services, processes, locations, or activities fall under a program, policy, or assessment. |
| Governance framework | Khung quản trị | A structure comprising principles, roles, decision mechanisms, policies, processes, and monitoring used to run governance. |
| Management system | Hệ thống quản lý | Interacting elements establishing policies, objectives, processes, and resources, then operating, evaluating, and improving them to achieve intended outcomes. |
| Policy | Chính sách | A statement of direction and mandatory requirements approved by proper authority defining what the organization must protect and adhere to. |
| Standard | Tiêu chuẩn | A set of concrete, consistent, verifiable requirements used to operationalize policies or meet control objectives. |
| Procedure | Quy trình | Sequence of steps, roles, inputs, outputs, and approval gates to execute an activity. |
| Guideline | Hướng dẫn | Advisory practices or recommendations helping performers apply requirements in context. Guidelines typically allow choice among suitable methods unless policy mandates a single path. |
| Framework | Khung tham chiếu | A conceptual structure or component set helping organize work, assess posture, and select practices. Frameworks are not inherently mandatory requirement sets. |
| Baseline | Mức chuẩn tối thiểu | Minimum requirements or configurations set by the organization as a starting point for deployment or assessment. |
| Exception | Ngoại lệ | Time-bound permission to omit a requirement under specific conditions after risk assessment and authorized approval. Exceptions require expiration dates and review triggers. |
| Deviation | Sai lệch | Actual state differing from an established requirement or standard. Deviations may be permitted under a valid exception or represent nonconformity needing remediation. |
| Continuous improvement | Cải tiến liên tục | Recurring activity enhancing suitability, adequacy, and effectiveness of the governance system based on data, reviews, and operational lessons. |

### 2.1. Distinguishing policy, standard, procedure, and guideline

These four document types complement each other while answering different questions:

| Document type | Primary question | Example in data management |
|---|---|---|
| Policy | What does the organization require and why? | Confidential data must be protected and shared only for approved purposes. |
| Standard | What concrete level must be met? | Confidential data must be encrypted in transit over public networks using approved configurations. |
| Procedure | Who does what, and in what order? | Sender submits sharing request, owner approves, system logs transfer, and evidence is retained. |
| Guideline | How can this be executed well? | Guidance on picking sharing channels, verifying recipients, and minimizing fields before sending. |

A policy should avoid rapidly aging technical parameters. Standards can update as technology evolves, while procedures and guidelines drive consistent execution across units.

## 3. Asset, information, and ownership terms

| Term | Vietnamese term | Definition in GRC context |
|---|---|---|
| Asset | Tài sản | Anything of value to the organization requiring protection or management, including information, software, hardware, services, people, processes, and reputation. |
| Information asset | Tài sản thông tin | Data or information collections of value to the organization, regardless of digital, paper, or other storage formats. |
| Data owner | Chủ sở hữu dữ liệu | Role accountable for defining purpose, classification, quality, access rights, and retention rules for assigned data. |
| Asset owner | Chủ sở hữu tài sản | Individual or role accountable for asset value, intended use, classification, protection requirements, and associated risks. |
| System owner | Chủ sở hữu hệ thống | Person accountable for the objectives, lifecycle, and management requirements of an information system. Often distinct from technical administrators. |
| Service owner | Chủ sở hữu dịch vụ | Person accountable for outcomes, quality, risks, and requirements of a service delivered to customers or internal teams. |
| Process owner | Chủ sở hữu quy trình | Person accountable for the design, effectiveness, and controls of a business process. |
| Risk owner | Chủ sở hữu rủi ro | Person ultimately accountable for managing a specific risk, including assessment, treatment, monitoring, and deciding or escalating risk acceptance within authority. |
| Control owner | Chủ sở hữu kiểm soát | Person accountable for ensuring a control is designed, maintained, and operated as required. |
| Custodian | Người quản lý hoặc lưu giữ tài sản | Role performing technical or administrative upkeep of assets per owner directives, such as storage administrators or records managers. |
| Data processor | Bên xử lý dữ liệu | Organization or person processing data on instructions or agreements from the party determining processing purposes, per applicable law. |
| Third party | Bên thứ ba | Vendors, partners, outsourcers, or external entities interacting with the organization that may affect assets, data, services, or risk. |
| Stakeholder | Bên liên quan | Individual or organization able to affect, be affected by, or perceive themselves affected by a decision or activity. |
| Data lifecycle | Vòng đời dữ liệu | Stages from creation or collection through classification, storage, usage, sharing, retention, archiving, and disposal. |
| Data classification | Phân loại dữ liệu | Assigning sensitivity or criticality tiers to data to determine corresponding handling and protection requirements. |
| Data minimization | Tối thiểu hóa dữ liệu | Collecting, using, or sharing only the minimum data required for an explicit purpose. |
| Retention period | Thời hạn lưu giữ | Duration data or records must be kept per business need, obligations, or approved schedules. |
| Data flow | Luồng dữ liệu | Path taken by data across users, processes, systems, locations, and third parties during processing. |

A single asset often involves multiple roles. Owners set requirements and hold accountability; custodians manage assets operationally; users access within granted rights. Never conflate technical administrators with business owners.

## 4. Risk terms

| Term | Vietnamese term | Definition in GRC context |
|---|---|---|
| Risk | Rủi ro | Effect of uncertainty on objectives. In information security, often expressed via the likelihood of an event and its consequences on assets or operations. |
| Risk source | Nguồn rủi ro | Element capable, alone or combined, of generating risk—such as people, processes, technology, environment, or third parties. |
| Threat | Mối đe dọa | Cause or actor capable of triggering an unwanted event, such as attackers, malware, human error, or natural disasters. |
| Vulnerability | Điểm yếu | Flaw or condition exploitable to increase an event's likelihood or impact. |
| Threat event | Sự kiện đe dọa | Event exploiting a vulnerability or harming an asset, such as account takeover or misdirected data. |
| Risk scenario | Kịch bản rủi ro | Structured description of cause, potential event, affected asset or goal, and consequence. |
| Likelihood | Khả năng xảy ra | Chance of an event occurring within the assessed context and timeframe. |
| Impact | Tác động | Consequences if an event occurs, spanning financial, operational, customer, legal, reputational, or human safety dimensions. |
| Risk criteria | Tiêu chí rủi ro | Terms of reference or metrics evaluating risk significance, including scales, thresholds, and comparison rules. |
| Risk analysis | Phân tích rủi ro | Process to comprehend risk nature—examining sources, scenarios, controls, likelihood, and impact to establish risk level. |
| Risk evaluation | Đánh giá rủi ro theo tiêu chí | Comparing risk analysis results against risk criteria to decide treatment priority or acceptance. |
| Risk assessment | Đánh giá rủi ro | Overall process encompassing risk identification, risk analysis, and risk evaluation. |
| Inherent risk | Rủi ro vốn có | Risk level prior to factoring in the effect of controls, calculated per agreed organizational methodology. |
| Residual risk | Rủi ro còn lại | Risk level remaining after accounting for existing controls or implemented treatments. |
| Risk appetite | Khẩu vị rủi ro | Amount and type of risk an organization is willing to pursue or retain in pursuit of objectives. |
| Risk tolerance | Mức dung sai rủi ro | Specific variance or deviation permitted around established objectives or risk appetite. |
| Risk capacity | Năng lực chịu đựng rủi ro | Maximum risk an organization can absorb without threatening survival or critical goals. |
| Risk exposure | Mức phơi nhiễm rủi ro | Degree to which an organization or asset faces potential impact from a risk source, scenario, or condition. |
| Risk profile | Hồ sơ rủi ro tổng thể | Consolidated view of key risks, severity, trends, and distribution across units, services, or goals. |
| Risk register | Sổ đăng ký rủi ro | Central record logging risks, owners, ratings, controls, treatment plans, residual risk, and status. |
| Risk aggregation | Tổng hợp rủi ro | Combining or viewing multiple risks together to grasp overall exposure, dependencies, and compounding effects. |
| Risk treatment | Xử lý rủi ro | Selecting and executing options to modify risk, typically avoiding, mitigating, transferring/sharing, or accepting. |
| Risk acceptance | Chấp nhận rủi ro | Deliberate decision to retain a specific risk level, approved by authorized authority on informed terms and conditions. |
| Risk transfer | Chuyển giao rủi ro | Shifting portions of liability or financial loss to another party via contract, insurance, or agreement. Transfer does not automatically erase organizational obligations. |
| Risk avoidance | Tránh rủi ro | Deciding not to start or terminating an activity generating risk. |
| Risk mitigation | Giảm thiểu rủi ro | Implementing safeguards lowering likelihood or impact of a risk. |
| Risk escalation | Chuyển cấp rủi ro | Routing a risk or decision to higher authority when exceeding thresholds, scope, or current treatment capacity. |
| Risk owner | Chủ sở hữu rủi ro | Person ultimately accountable for a specific risk; distinct from control operators or methodology advisors. |

### 4.1. Clarifying commonly confused concepts

- **Threat vs. vulnerability:** a threat is the actor or cause capable of triggering harm; a vulnerability is the weakness exploitable by that threat. A threat may exist while actual risk shifts depending on vulnerabilities and controls.
- **Likelihood vs. impact:** likelihood measures how probable an event is; impact measures consequences if it happens. Neither substitutes for the other.
- **Inherent risk vs. residual risk:** inherent risk is assessed before controls; residual risk accounts for actual operating controls.
- **Risk appetite, tolerance, and capacity:** appetite sets broad risk willingness; tolerance specifies allowable variance; capacity marks the maximum survival boundary.
- **Risk assessment vs. risk treatment:** assessment builds understanding and rates risk; treatment chooses and executes actions changing risk.
- **Risk owner vs. control owner:** risk owners own overall risk decisions; control owners own specific control performance.

## 5. Control terms

| Term | Vietnamese term | Definition in GRC context |
|---|---|---|
| Control | Kiểm soát | Measure maintaining or modifying risk to meet objectives. Controls span policies, processes, human actions, technical settings, or combinations. |
| Control objective | Mục tiêu kiểm soát | Target outcome achieved by one or more controls, e.g., restricting confidential data solely to authorized users. |
| Control activity | Hoạt động kiểm soát | Specific task performed to prevent, detect, or correct deviations. |
| Preventive control | Kiểm soát phòng ngừa | Measure stopping unwanted events or reducing likelihood beforehand, e.g., multi-factor authentication. |
| Detective control | Kiểm soát phát hiện | Measure identifying events or deviations while occurring or afterward, e.g., anomalous login alerts. |
| Corrective control | Kiểm soát khắc phục | Measure limiting damage, restoring state, or addressing root causes post-event. |
| Compensating control | Kiểm soát bù trừ | Alternative or supplemental measure applied when intended controls cannot deploy, reducing risk to acceptable levels. |
| Directive control | Kiểm soát định hướng | Mandates or guidance shaping behavior, e.g., policies, rules, and mandatory training. |
| Key control | Kiểm soát trọng yếu | Control critical to mitigating significant risk or achieving an essential control objective. |
| Control design | Thiết kế kiểm soát | How a control is structured to achieve its goal, covering performer, frequency, scope, method, and evidence. |
| Design effectiveness | Hiệu lực thiết kế | Degree to which a control's design, when executed properly, mitigates risk or achieves its target objective. |
| Operating effectiveness | Hiệu lực vận hành | Degree to which a control actually runs consistently, across scope, on schedule, and with expected results in practice. |
| Control environment | Môi trường kiểm soát | Culture, structure, roles, policies, and foundational conditions shaping how controls are built and run. |
| Segregation of duties (SoD) | Phân tách nhiệm vụ | Dividing critical steps or privileges across multiple people to reduce error, fraud, or abuse of power. |
| Control owner | Chủ sở hữu kiểm soát | Person accountable for maintaining control design and operation. |
| Control operator | Người thực hiện kiểm soát | Individual directly executing control activities per procedures or instructions. |
| Control evidence | Bằng chứng kiểm soát | Records or telemetry showing a control was designed, approved, or executed within a defined timeframe and scope. |

A well-designed control can still operate poorly. For example, a procedure requiring quarterly access reviews represents design; certified review reports, removed excess privileges, and timely records constitute operating evidence. Assessments must test both design and execution.

## 6. Compliance, assessment, and assurance terms

| Term | Vietnamese term | Definition in GRC context |
|---|---|---|
| Compliance | Tuân thủ | Extent to which legal, regulatory, contractual, policy, and applicable obligations are met. |
| Requirement | Yêu cầu | Stated need or expectation that is mandatory or voluntarily adopted. |
| Obligation | Nghĩa vụ | Requirement the organization must fulfill under binding law, regulation, contract, or commitment. |
| Conformity | Sự phù hợp | State of fulfilling an established requirement or criterion. |
| Nonconformity | Sự không phù hợp | State of failing to fulfill an applicable requirement. |
| Compliance obligation | Nghĩa vụ tuân thủ | Legal requirement or other commitment an organization must or chooses to meet. |
| Due diligence | Thẩm định thích đáng | Gathering and evaluating facts prior to decisions, e.g., vetting a vendor or launching a service. |
| Assurance | Bảo đảm | Activity delivering confidence based on methodical evaluation of governance, risk, or controls. |
| Audit | Kiểm toán / đánh giá có hệ thống | Independent, systematic process gathering evidence, comparing against criteria, and forming conclusions. Scope and independence depend on audit type. |
| Internal audit | Kiểm toán nội bộ | Independent, objective organizational function evaluating governance, risk management, and controls under charter. |
| External audit | Kiểm toán bên ngoài | Audit conducted by outside firms or specialists under agreed or mandated scope and criteria. |
| Assessment | Đánh giá | Methodical review of current posture or fulfillment against criteria. Not every assessment qualifies as an independent audit. |
| Review | Rà soát | Examining information, status, or decisions to verify suitability, currency, and needed changes. |
| Finding | Phát hiện | Result recorded when comparing evidence to criteria—ranging from conformity and nonconformity to weaknesses or improvement opportunities. |
| Observation | Quan sát | Note highlighting a condition or trend warranting attention, not necessarily a formal nonconformity. |
| Corrective action | Hành động khắc phục | Action eliminating the root cause of a nonconformity or issue to prevent recurrence. |
| Remediation | Khắc phục / xử lý tồn tại | Activity resolving weaknesses, vulnerabilities, or findings—spanning immediate fixes and root-cause measures. |
| Audit trail | Dấu vết kiểm toán | Chain of records, logs, and timestamps tracing who performed what action, when, and under what authority. |
| Evidence | Bằng chứng | Verifiable information supporting confirmation of an event, decision, state, or conclusion. |
| Evidence of design | Bằng chứng thiết kế | Records showing a control is defined, approved, and structured to meet its goal. |
| Evidence of operation | Bằng chứng vận hành | Records showing a control actually ran in practice across required scope and timing. |

### 6.1. Distinguishing compliance, conformity, and assurance

Compliance focuses on fulfilling obligations or applicable requirements. Conformity describes meeting a specific criterion. Assurance reflects the confidence derived from an evaluation. Organizations can self-assess conformity, yet independent assurance demands verifying the evaluator's objectivity, competence, and scope.

Audits involve more than gathering documents. Assessors establish criteria, draw representative samples, inspect evidence, and note conclusion boundaries. A signed policy document proves approval, not that every employee obeys it operationally.

## 7. Metrics and reporting terms

| Term | Vietnamese term | Definition in GRC context |
|---|---|---|
| Metric | Chỉ số đo lường | Quantitative or qualitative value tracking an activity, state, or outcome. |
| KPI (Key Performance Indicator) | Chỉ số hiệu quả hoạt động trọng yếu | Metric reflecting goal achievement or operational performance efficiency. |
| KRI (Key Risk Indicator) | Chỉ số rủi ro trọng yếu | Metric signaling shifts in risk exposure or likelihood. |
| KCI (Key Control Indicator) | Chỉ số kiểm soát trọng yếu | Metric tracking the health or effectiveness of a key control. |
| Threshold | Ngưỡng | Value or condition triggering alerts, action items, or escalation. |
| Baseline | Đường cơ sở | Initial value or state used as a reference to compare post-change outcomes. In configuration contexts, baseline can also denote minimum standards. |
| Target | Mục tiêu đo lường | Desired outcome level targeted within a defined timeframe. |
| Trend | Xu hướng | Direction of change in a metric or state over multiple periods. |
| Dashboard | Bảng điều khiển | Centralized display of metrics, statuses, and alerts supporting monitoring and decisions. |
| Reporting cadence | Nhịp báo cáo | Frequency and timing for refreshing, reviewing, and delivering reports. |

KPIs, KRIs, and KCIs interrelate yet answer different questions. KPIs show whether operations hit targets; KRIs warn whether risk is climbing toward thresholds; KCIs indicate whether critical controls function as expected. Metrics become useful only when paired with clear definitions, data sources, owners, frequencies, scopes, and interpretation rules.

## 8. Incident, continuity, and recovery terms

| Term | Vietnamese term | Definition in GRC context |
|---|---|---|
| Event | Sự kiện | Observable occurrence or change; not every event is an incident or causes negative impact. |
| Incident | Sự cố | Unwanted event or series of events harming or threatening information security, services, or operations. |
| Data breach | Vi phạm dữ liệu | Incident causing unauthorized access, disclosure, alteration, loss, or processing of data; exact legal meaning depends on applicable law. |
| Near miss | Tình huống suýt xảy ra | Event with potential to cause harm that avoided expected impact, often thanks to timely detection or intervention. |
| Incident response | Ứng phó sự cố | Process of detecting, triaging, coordinating, containing, handling, recovering, and learning from incidents. |
| Business continuity | Duy trì hoạt động kinh doanh | Capability to keep delivering products or services at acceptable levels during and after disruption. |
| Disaster recovery (DR) | Khôi phục sau thảm họa | Capability and plans to restore systems, infrastructure, or data following major disruption. |
| BIA (Business Impact Analysis) | Phân tích tác động kinh doanh | Process identifying critical activities, dependencies, and time-escalating consequences of disruption. |
| RTO (Recovery Time Objective) | Mục tiêu thời gian khôi phục | Target timeframe to restore an activity or system after disruption. |
| RPO (Recovery Point Objective) | Mục tiêu điểm khôi phục | Maximum tolerable data loss measured in time following an incident. |
| Resilience | Khả năng chống chịu và phục hồi | Capacity to prepare for, absorb, adapt to, sustain essential operations during, and recover from disruption or shocks. |

RTO and RPO are targets derived from business impact and technical feasibility. RTO measures recovery duration; RPO measures tolerable time-based data loss. They are distinct metrics and must be validated through appropriate testing.

## 9. Diagram linking terminology groups

GRC terms form a continuous chain. Governance sets objectives, scope, roles, and authority. Organizations identify assets and risks, compare against risk appetite, and select controls and treatments. Controls generate evidence; monitoring, assessment, and assurance inspect evidence to gauge effectiveness and inform subsequent decisions.

```mermaid
flowchart TD
    A[Governance: Objectives, Scope, Roles, Authority] --> B[Assets and Data]
    B --> C[Risk Identification: Sources, Threats, Vulnerabilities, Scenarios]
    C --> D[Risk Assessment: Likelihood and Impact]
    D --> E[Compare Against Appetite, Tolerance, and Criteria]
    E --> F[Risk Treatment and Acceptance Decisions]
    F --> G[Control Objectives and Control Activities]
    G --> H[Evidence and Audit Trail]
    H --> I[Monitoring, Assessment, and Assurance]
    I --> J[Reporting, Escalation, and Continuous Improvement]
    J --> A
```

For example, when assessing privileged account compromise risk:

1. Privileged accounts and data-bearing systems are recorded as assets needing protection.
2. Threats represent actors seeking account takeover; vulnerabilities may be weak authentication or excessive privileges.
3. Risk scenarios describe account compromise leading to unauthorized data access.
4. Likelihood and impact are scored per approved criteria and compared against risk appetite.
5. Risk owners choose treatment options and task control owners with deploying MFA, privilege limits, and monitoring.
6. Logs, configurations, access review records, and test outputs serve as control evidence.
7. KRIs and KCIs track risk trends and control health; audit findings or incidents can trigger reassessment.

## 10. Example applying terms in a risk record

Scenario: an employee leaves the company, yet their account accessing a customer data system has not been revoked.

| Element | Illustrative entry |
|---|---|
| Asset | Customer management system and personal data stored inside it |
| Threat | Unauthorized person continuing to use the active account |
| Vulnerability | Offboarding workflow failed to trigger timely account revocation |
| Risk scenario | Active leftover account used to access or exfiltrate data improperly |
| Impact | Data exposure, processing disruption, investigation costs, and potential breach notification duties |
| Inherent risk | Risk level prior to factoring in revocation and access review controls |
| Control | Offboarding notice workflow, automated account disabling, access reviews, and stale-account alerts |
| Control owner | Identity management team or operations owning revocation controls |
| Risk owner | Business unit leader accountable for the service and data risk |
| Evidence | Offboarding ticket, account disable logs, review reports, and exception records |
| Residual risk | Risk level remaining after accounting for operating controls |
| KRI / KCI | Count of unrevoked accounts post-departure; percentage of revocation tickets closed on time |
| Corrective action | Root-cause analysis, integrating HR system with identity platform, and re-testing workflow |

This record aligns stakeholders around shared understanding. HR supplies personnel change events; engineering executes account locking; risk owners weigh impact and decide treatment; GRC oversees methodology and reporting; audit can independently examine evidence within scope.

## 11. Rules for authoring and maintaining glossary terms

To minimize differing interpretations across units, enforce these practices:

1. Use one term consistently for the same concept across policies, procedures, forms, and tools.
2. Expand acronyms on first occurrence; never assume readers share specialist jargon.
3. Retain original English terms in parentheses where needed to map to standards, contracts, or tools.
4. Distinguish role names from department names. For example, risk owner is a responsibility assigned to a role or person, not necessarily a team title.
5. Separate mandatory obligations from recommendations. Policies and standards set mandatory rules; guidelines suggest practices unless an authoritative document states otherwise.
6. Avoid reusing broad verbs like "assess," "check," or "approve" for distinct activities carrying different scopes and owners.
7. Specify units of measure, timeframes, thresholds, and data sources alongside metrics or risk tiers.
8. Update the glossary whenever new regulations, standards, organizational models, or tools alter terminology usage.

### 11.1. Template for logging new terms

When adding terms to the organizational vocabulary, record these fields:

| Field | Required content |
|---|---|
| English term | Original term or wording used in standards |
| Vietnamese term | Organizational translation selected |
| Definition | Exact meaning within applicable scope |
| Usage scope | Policies, procedures, forms, or systems using the term |
| Related terms | Closely related or easily confused concepts |
| Definition source | Authoritative standard, regulation, contract, or internal document |
| Owner | Role accountable for maintaining the definition |
| Version and effective date | Change control metadata |

## 12. Self-check on terminology comprehension

Practice explaining these concept pairs using examples from your organization:

- How does a policy differ from a standard, procedure, and guideline?
- How does a threat differ from a vulnerability?
- How does likelihood differ from impact?
- How does inherent risk differ from residual risk?
- How does risk appetite differ from risk tolerance and risk capacity?
- How does a risk owner differ from a control owner and asset owner?
- Where does design effectiveness differ from operating effectiveness?
- How does compliance differ from conformity and assurance?
- How does a KPI differ from a KRI and KCI?
- How does RTO differ from RPO?

If any answer feels uncertain, revisit the definitions, identify the entity described, the term's purpose, and the decision it supports. Shared vocabulary enables units to describe risks, assign ownership, choose controls, and produce evidence with uniform clarity.
