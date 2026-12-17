# Three lines model

The Three Lines Model is a way of organizing roles and relationships among the governing body, executive management, risk management functions, and internal audit. The model helps an organization determine who directly creates and operates services, who supports and monitors risk management, and who provides independent assurance to the governing body. In information security risk governance, this model clarifies accountability for assets, policies, controls, incidents, and audit evidence.

The Three Lines Model is commonly known through the "three lines of defense" approach. The Institute of Internal Auditors (IIA) Three Lines Model places greater emphasis on governance, collaboration, and the ability to both create and protect value. The three lines do not necessarily correspond to three departments or three hierarchical tiers. It is a way of distinguishing roles and responsibilities; a small organization may place multiple roles within the same unit, provided the necessary authority, accountability, and independence are still preserved.

## What problem does the three lines model solve?

Information security risks arise in day-to-day operations: employees use data, development teams modify software, operations teams configure infrastructure, vendors process information, and leadership decides acceptable risk levels. If responsibilities are unclear, teams may assume that the information security department is responsible for all risks. When that happens, business owners pay little attention to controls, oversight functions lack access, and internal audit may be pulled into operational work.

The Three Lines Model helps answer three questions:

1. **Who owns and manages risk in operations?** Managers and process owners are accountable for risks arising from the activities they manage.
2. **Who supports, monitors, and challenges risk management?** Second-line roles provide expertise, frameworks, monitoring, and challenge to help management fulfill its responsibilities.
3. **Who independently evaluates how the organization governs and manages risk?** Internal audit provides objective assurance and advice to the governing body and executive management within its assigned scope.

The model also helps leadership define information flows and reporting mechanisms. Risks exceeding thresholds must be escalated to those with decision-making authority; control findings must have an owner and a remediation deadline; monitoring and audit results must be tracked until remediation is verified.

## Overall model

The IIA Three Lines Model describes three primary role groups alongside the governing body and external assurance providers:

- **Governing body:** accountable for organizational oversight, setting expectations, and ensuring appropriate governance arrangements. Depending on the type of organization, this role may be held by a board of directors, board of members, or equivalent body.
- **Executive management and management roles:** responsible for achieving objectives, delivering services, and managing risk. This group includes first-line and second-line roles.
- **Internal audit:** performs the third-line role, providing independent and objective assurance and advice on governance, risk management, and controls.
- **External assurance providers:** such as external auditors, certification bodies, or specialized regulatory/industry assessors, who may supplement perspectives and assurance results within their scope.

```mermaid
flowchart TB
    G[ Governing Body ]
    M[ Executive Management and Management ]
    subgraph L1[ First Line ]
      A[Business, product, system, and operational owners]
    end
    subgraph L2[ Second Line ]
      B[Risk management, compliance, information security, and control expertise]
    end
    subgraph L3[ Third Line ]
      C[Independent internal audit]
    end
    E[External Assurance]
    G --> M
    M --> A
    M --> B
    A <--> B
    C --> G
    C --> M
    E --> G
    E --> M
```

The diagram illustrates the high-level relationships. In practice, the lines must communicate and coordinate. The third line may report functionally to the governing body or audit committee to maintain independence; administrative reporting lines may vary by organization. External assurance providers do not automatically become a "fourth line" in the model.

## Governing body: direction and oversight

The governing body is responsible for overseeing how the organization achieves its objectives and manages risk. For information security, this body typically:

- establishes expectations for conduct, ethics, and accountability;
- approves or oversees risk appetite and key risk limits;
- oversees security strategy, policies, and investment levels;
- requires executive management to report on material risks, incidents, weaknesses, and remediation plans;
- evaluates whether resources, capabilities, and governance mechanisms are sufficient to protect objectives;
- oversees the independence, scope, and effectiveness of internal audit.

The governing body does not need to configure systems directly or handle individual alerts. Its role is to set expectations, monitor outcomes, and require accountability when risks exceed limits or responsibilities are not fulfilled.

Executive management translates direction into concrete objectives, policies, resources, and activities. Executive management holds ultimate responsibility for managing risk within its assigned scope, including designing first-line and second-line roles, maintaining controls, and addressing reported issues.

## First line: direct operations and risk management

The first line comprises roles tied to delivering products and services and operating processes. Because they work directly with assets, data, systems, customers, and vendors, they are usually best positioned to identify changes and risks earliest.

In information security, the first line may include data owners, application owners, product managers, development teams, infrastructure operations, HR, finance, procurement, and employees using systems. Specific responsibilities depend on the activity, but typically include:

- identifying assets, data, and processes within their management scope;
- understanding security requirements, compliance obligations, and assigned risk levels;
- designing and operating controls in day-to-day workflows;
- managing access rights, changes, configurations, backups, and vendors according to policy;
- tracking metrics, detecting deviations, and reporting incidents or emerging risks;
- executing remediation and providing evidence for verification.

For example, the owner of an application processing customer data must determine the data classification level, approve business access rights, confirm backup requirements, track security defects, and ensure findings are remediated. The information security team may provide standards and advice, but the application owner remains accountable for managing risks in their service.

The core point is that risk accountability is tied to operations. If the first line shifts all responsibility to the information security or compliance department, controls easily become a formality and fail to be integrated into operational decisions.

## Second line: expertise, support, monitoring, and challenge

The second line comprises specialized roles that help build risk management frameworks, guide the first line, monitor compliance, and challenge inadequate assumptions or decisions. The second line generally sits within executive management and may include enterprise risk management, compliance, legal, information security, data protection, quality management, or specialized control functions.

In information security risk governance, the second line may:

- develop policies, standards, assessment methodologies, and risk acceptance criteria;
- advise on control design, security architecture, data classification, and vendor management;
- monitor risk indicators, compliance levels, and finding trends across multiple units;
- review or challenge risk assessments, treatment plans, and risk acceptance proposals;
- aggregate reporting for executive management and the governing body;
- support training, awareness, and coordination for cross-unit issue resolution.

For example, the information security team may issue server hardening standards, define multi-factor authentication requirements, provide risk assessment tools, and monitor adoption rates. When a system fails to meet standards, this team communicates the gap, assesses impact, and requires the system owner to submit a remediation plan or escalate a risk acceptance request to the proper authority.

The second line does not replace the first line in owning risk. The fact that the information security team monitors a control does not mean that team is responsible for operating that control across all systems. Advisory, standard-setting, and monitoring roles must be distinguished from directly approving access, configuring systems, or operating services.

In some organizations, one department may perform both operational activities and specialized oversight duties. In that case, activities, decision authority, and verification mechanisms must be separated to avoid self-review of one's own work. The degree of separation should be proportionate to size, complexity, and risk.

## Third line: independent internal audit

The third line is internal audit. This function provides independent and objective assurance and advice on the adequacy and effectiveness of governance, risk management, and controls. Internal audit evaluates how the governing body, executive management, and the lines fulfill their responsibilities, while also offering recommendations to improve the organization.

Within the scope of information security, internal audit may assess:

- the approval and implementation of information security strategy and policies;
- how the organization identifies assets, assesses risks, and tracks residual risk;
- the design and operating effectiveness of access control, change management, logging, backups, and incident response;
- system owner accountability and the effectiveness of second-line monitoring;
- vendor management, shared scope, and compliance evidence;
- processes for reporting, risk acceptance, and tracking remediation of findings.

Internal audit must have access to information, personnel, and systems appropriate to its mandate; possess professional competence; and be protected from inappropriate interference. Functional reporting to the governing body or audit committee helps ensure internal audit can raise sensitive findings, even when those findings involve leadership or management units.

Auditors may provide recommendations, advise on governance design, or hold early discussions on risks. However, if internal audit directly owns risks, approves controls, or operates activities that it must later audit, objectivity will be impaired. If an advisory role affects independence, the organization must assess and apply appropriate safeguards; management accountability remains with executive management.

## Coordination across the lines

The three lines operate effectively when they share information and collaborate around shared objectives. The first line provides operational data and handles risk; the second line aggregates, guides, monitors, and challenges; the third line uses that information for risk-based assurance planning and independent evaluation. The governing body oversees the entire mechanism.

Effective coordination requires:

1. **Common language and criteria:** aligning on definitions of risk, severity, appetite, control status, and finding closure criteria.
2. **Clear reporting flows:** defining which events must be reported, who receives them, timelines, formats, and escalation paths when unresolved.
3. **Traceable sources of information:** maintaining risk registers, asset inventories, policies, control evidence, incidents, and audit findings.
4. **Coordinated assurance planning:** where appropriate, oversight and audit functions may exchange scope, schedules, and results to reduce duplication, while internal audit determines its own scope and conclusions independently.
5. **Tracking through completion:** findings must have an owner, deadline, action plan, evidence, and someone to verify effectiveness after remediation.

```mermaid
flowchart TD
    A[First line: identifies and manages risk in operations] --> B[Reports risks, metrics, and evidence]
    B --> C[Second line: guides, monitors, and challenges]
    C --> D[Executive management: decides and addresses threshold breaches]
    D --> E[Governing body: oversees and requires accountability]
    F[Third line: independent internal audit] --> E
    F --> D
    C <--> A
    F -. independent assessment .-> A
    F -. independent assessment .-> C
```

Information must flow in both the reporting and feedback directions. When the second line detects a low patching rate, the system owner must explain the root cause and remediation plan. When internal audit finds that a risk acceptance mechanism lacks approval evidence, executive management must assign accountability and fix the process. If risk exceeds appetite, the issue must be escalated according to governance rules.

## Example: managing access to a customer system

An enterprise has a CRM system containing customer information. Access is granted to sales staff, customer support, administrators, and technical support vendors.

**First line:** the CRM owner defines business roles and approves access; HR managers notify on onboarding, role transfers, or offboarding; the operations team provisions accounts, revokes access, and monitors logs. These groups are accountable for executing controls within their operational scope.

**Second line:** the information security team defines authentication standards, least-privilege requirements, privileged account management, and review cadence. The oversight team tracks exceptions, inspects access samples, challenges accounts without owners, and reports trends to executive management.

**Third line:** internal audit samples access provisioning records, reconciles them against HR roles, verifies access revocation, and evaluates periodic review evidence. Audit assesses whether control design is adequate and whether controls operated effectively within the audit scope.

**Governing body and executive management:** establish acceptable risk levels, approve resources, and oversee material issues. If a vendor's administrative account is found to remain active after contract termination, executive management must mandate remediation, assess potential unauthorized access, and report if the impact exceeds thresholds.

The example shows that a single control can involve multiple roles, with each role contributing according to its distinct responsibility. The fact that internal audit inspects records does not make auditors the approvers or operators of access rights.

## Common pitfalls

- **Treating the three lines as three rigid departments:** the model distinguishes roles and responsibilities; organizational structures may vary.
- **Assuming the second line owns all risks:** business and system owners in the first line remain accountable for managing risks in operations.
- **Turning the second line into an approval bottleneck for every action:** overly centralized control can slow operations and blur management accountability.
- **Letting internal audit operate controls:** auditing one's own work impairs objectivity and independence.
- **Reporting only during audits:** risks, incidents, and control deviations must be monitored continuously.
- **Lacking an escalation mechanism:** issues exceeding risk appetite may be held at a level lacking sufficient authority.
- **Basing independent assessments solely on documentation:** audits must test evidence and, where needed, verify actual operations rather than merely reading policies.
- **Duplicating checks while missing risks:** poor coordination and lack of result sharing can produce many reports without improving controls.

## Self-check on applying the three lines model

When reviewing an information security governance model, verify whether the governing body has defined expectations and risk appetite; whether executive management is accountable for organizing risk management and providing resources; whether the first line has assigned owners and operates controls in daily work; whether the second line has appropriate expertise, access, and monitoring/challenge mechanisms; whether internal audit has sufficient independence, competence, and access to provide assurance; and whether the lines have clear reporting flows, coordination, escalation, and remediation tracking. If an activity lacks an owner or internal audit has to examine work it operated itself, responsibilities and independence safeguards must be adjusted.
