# Responsibility boundaries

In information security risk governance, multiple roles participate in a single activity: business owners define requirements, engineering teams operate systems, the information security department sets standards and monitors, internal audit independently evaluates, and leadership decides acceptable risk levels. When responsibility boundaries are unclear, a control may lack an executor, a risk may lack an accountable owner, or an oversight department may inadvertently take over operational duties.

The Three Lines Model helps an organization distinguish these roles. Responsibility boundaries are not meant to create isolated departments; they clarify who has decision authority, who executes, who supports and challenges, who independently evaluates, and where information must flow. Each party must understand its own scope of work as well as handoff points with others.

## Why define boundaries?

Responsibility boundaries define the allocation of authority, duties, and accountability among the governing body, executive management, first-line roles, second-line roles, third-line roles, and external parties. Boundaries must answer who owns the risk, who owns the control, who operates the control, who monitors effectiveness, and who has authority to accept residual risk.

When boundaries are ambiguous, organizations typically encounter these problems:

- **Accountability gaps:** each party assumes another party is handling a control or finding.
- **Overlapping decision authority:** multiple parties approve the same matter without clarity on who holds final decision rights.
- **Self-monitoring one's own work:** a single department operates a control and independently certifies that the control is effective.
- **Slow resolution:** findings pass through multiple points of contact without a coordinator or escalation deadline.
- **Insufficient evidence:** operators hold data without knowing whom to supply it to; monitors lack access or cannot determine inspection scope.
- **Unauthorized risk acceptance:** someone who neither owns the objective nor holds decision authority approves residual risk.

Clear boundaries integrate security into operations, enable the second line to oversee effectively, and help internal audit preserve independence. They also let leadership know whom to hold accountable when outcomes fall short.

## Distinguishing types of responsibility

Within a process, the phrase "responsible" can refer to several distinct duties. At minimum, the following roles should be distinguished:

- **Risk owner:** the person accountable for managing risk relative to an assigned objective or activity, deciding treatment options within authority, and tracking residual risk.
- **Control owner:** the person accountable for ensuring a control is designed, maintained, and supported by appropriate evidence. The control owner may differ from the risk owner.
- **Operator:** the individual or group directly executing control steps per procedure, such as reviewing access or deploying patches.
- **Monitor/challenger:** the role tracking compliance levels, inspecting information, evaluating exceptions, and demanding accountability or remediation.
- **Approver:** the party authorized to approve policies, changes, exceptions, budgets, or residual risk.
- **Independent assurer:** internal audit or an independent external assessor delivering conclusions based on defined scope, criteria, and evidence.

One individual may hold multiple roles in a small organization, yet the organization must evaluate conflicts of interest and define appropriate verification mechanisms. In particular, operators should not self-approve exceptions exceeding their authority; control operators should not be the sole source of independent assurance on that control's effectiveness.

## Boundaries among the governing body, executive management, and the three lines

The **governing body** sets expectations, oversees strategy and risk appetite, holds executive management accountable for material risks, and oversees internal audit independence. The governing body does not directly manage individual accounts, patches, or security alerts.

**Executive management** is responsible for organizing objective execution, allocating resources, and ensuring risk is managed across the organization. Executive management defines structures, delegates authority, establishes reporting mechanisms, and decides issues within its scope of authority.

The **first line** consists of roles directly delivering products and services and operating processes. They own operational risks, operate controls, and report deviations. Application owners, product managers, and operations teams are typical examples.

The **second line** consists of specialist roles in risk, compliance, information security, and control functions. They establish methodologies, advise, monitor, aggregate information, and challenge management decisions when needed. The second line is part of management operations; its oversight role does not transfer risk ownership from the first line to specialist departments.

The **third line** is internal audit, providing independent and objective assurance and advice on governance, risk management, and controls. Internal audit does not assume risk ownership, does not operate controls, and does not make decisions on executive management's behalf. The governing body must protect this function's access, scope, and independence.

The three lines are role groups, not three mandatory departments. Organizations may arrange roles flexibly, provided actual responsibilities are clarified and third-line independence is protected. External assurance functions may supplement evidence or perspectives; their scope and conclusions must be interpreted per specific contracts or assessment mandates.

## Boundaries across the lifecycle of a control

A control typically passes through multiple stages: defining requirements, design, approval, implementation, operation, monitoring, evaluation, and improvement. One department does not have to perform every step. Boundaries should be documented per activity rather than assigning a single blanket label to the entire control.

For example, for an access review control:

1. Business owners define who needs which permissions and confirm access needs.
2. Application owners or system managers design the review process, scope, and cadence.
3. Operations or identity administration teams generate access reports, revoke unneeded rights, and retain evidence.
4. Information security or risk management tracks completion, analyzes exceptions, and challenges delayed items.
5. Internal audit samples and independently evaluates whether the process is suitably designed and operating effectively within audit scope.
6. Risk owners address weaknesses and escalate to authorized levels if residual risk exceeds limits.

```mermaid
flowchart TD
    A[Control requirements and objectives] --> B[Control owner designs process]
    B --> C[Authorized party approves]
    C --> D[First line operates]
    D --> E[Second line monitors and challenges]
    E --> F[Remediation by owners and operators]
    F --> G[Internal audit independently evaluates]
    G --> H[Governing body reporting and oversight]
    H --> I[Control improvement]
    I --> B
```

The diagram is an example workflow, not a mandatory process for every control. Some automated controls can be monitored continuously; some controls require manual approval; internal audit selects timing and test samples based on risk assessment.

## Boundaries between the first line and the second line

The most easily confused boundary lies between operating units and the information security or risk management department. The first line is accountable for managing operational risk; the second line provides expertise, methodology, monitoring, and challenge. The second line may perform certain specialized control activities, yet that role must be clearly defined without eroding business owner accountability.

For example, the information security department may:

- issue server hardening standards;
- provide vulnerability scanning tools and aggregate results;
- track patching rates by severity;
- require system owners to explain overdue vulnerabilities;
- advise on compensating controls and report threshold-breaching risks.

Meanwhile, the system operations team is responsible for confirming in-scope assets, assessing patch impact, scheduling and deploying changes, testing post-change, and retaining evidence. Service owners determine priorities within business context and are accountable for residual risk within their authority limits.

If the information security department directly operates a control, that specific execution responsibility must be explicitly documented. Organizations should assign another role to monitor or independently evaluate where risk and scale warrant. Having a department both advise and monitor can be appropriate, yet the actual executor should not self-certify results without proper verification.

## Boundaries between the second line and the third line

The second line conducts monitoring within the management system; the third line independently evaluates the adequacy and effectiveness of that system. Both lines may examine the same topic, yet their objectives, authority, and accountability differ.

| Aspect | Second line | Third line |
|---|---|---|
| Objective | Support and oversee operational risk management | Provide independent assurance and advice on governance, risk, and controls |
| Accountability placement | Belongs to executive management and the management system | Independent internal audit function |
| Typical work | Set standards, track metrics, challenge exceptions, aggregate risks | Risk-based audit planning, evidence testing, evaluation, and reporting findings |
| Decision authority | May decide within delegated management scope; does not replace risk owners unless legitimately assigned | Does not approve or assume risks on executive management's behalf; delivers independent conclusions and recommendations |
| Relationship to controls | May design, advise, monitor, or execute certain specialized controls | Evaluates design and effectiveness; does not own or operate audited controls |

Internal audit may exchange plans and results with second-line functions to reduce duplication and leverage information. However, internal audit must independently assess the reliability of that work, set appropriate scope, and take responsibility for its own conclusions. Second-line reports must not be treated as an automatic substitute for independent assurance.

If internal audit previously advised on designing a process, the organization must assess whether that advisory role creates a self-review threat. Safeguards may include assigning different auditors, disclosing limitations, engaging external specialists, or adjusting scope. Accountability for decisions and implementation remains with executive management.

## Delineating responsibilities with RACI and decision records

A RACI matrix translates boundaries into concrete assignments:

- **R – Responsible:** the person or group directly executing the task. Multiple R's may exist if coordination is needed.
- **A – Accountable:** the person holding final accountability and authority to ensure task completion. Each activity should have one clear A.
- **C – Consulted:** parties consulted before deciding or executing.
- **I – Informed:** parties notified of progress or outcomes.

Example for a vulnerability remediation process:

| Activity | Service owner | Operations team | Information security | Risk management | Internal audit |
|---|---|---|---|---|---|
| Determine service criticality | A/R | C | C | C | I |
| Define vulnerability handling standards and thresholds | C | C | A/R | C | I |
| Scan and validate system vulnerabilities | A | R | C/R per tool | I | I |
| Schedule and deploy patches | A | R | C | I | I |
| Track exceptions and overdue vulnerabilities | A/R | R | R | C/monitor | I |
| Accept residual risk | A within authority | C | C | C/challenge | I |
| Independently evaluate process | I | I | I | I | A/R |

The matrix above is illustrative only. In practice, organizations must tailor it to actual structures and authority. For instance, if risk management approves exceptions per policy, the A role for risk acceptance must shift to that authorized level. Do not keep a template matrix if it does not reflect real decision authority.

RACI must be accompanied by records defining scope and escalation mechanisms. Each key activity should define inputs, outputs, completion criteria, approvers, evidence, and deadlines. When multiple parties execute an activity, a coordination lead and a disagreement resolution mechanism must be designated.

## Risk acceptance authority and accountability

Risk owners must understand impacts and are responsible for proposing treatment options. Those authorized to accept risk must be defined in policy or governance frameworks based on risk severity, impact scope, and approved risk appetite. Multiple approval tiers with varying limits may exist.

A risk acceptance decision should clearly document:

- the scenario and affected assets or services;
- evaluation of likelihood, impact, and residual risk;
- rationale for why mitigation cannot be or was not selected;
- compensating measures and monitoring methods;
- acceptance duration, review date, and termination conditions;
- proposer, challenger, and approver with proper authority.

The second line may challenge the basis for acceptance and propose escalation. Internal audit may evaluate whether the decision followed policy, has adequate evidence, and is being tracked. Internal audit does not approve risks on management's behalf. Internal decisions also do not waive legal obligations or contractual commitments that prohibit exceptions.

## Resolving overlap and gap situations

When two departments both claim ownership of an activity, or neither accepts responsibility, resolution must be grounded in objectives, authority, and evidence rather than job titles.

1. Describe the overlapping or unassigned activity or decision.
2. Identify related risks, assets, services, and obligations.
3. Reconcile against policies, procedures, job descriptions, responsibility matrices, and contracts.
4. Designate an authorized party to decide the final owner and collaborating parties.
5. Pending resolution, apply interim risk controls and assign a tracking lead.
6. Update RACI, procedures, access rights, reporting flows, and evidence records.
7. Re-verify after one operational cycle to confirm the updated boundary functions properly.

If a dispute concerns internal audit independence, the issue must be reported to the governing body or audit committee through appropriate mechanisms. If a gap involves risk breaching appetite, it must be escalated under the governance framework rather than waiting for departments to negotiate informally.

## Example: incident at a cloud provider

An enterprise uses a cloud platform to store customer data. The provider operates physical infrastructure and certain platform services; the enterprise's engineering team configures virtual networks, accounts, keys, and backups; the business owner determines data and service criticality; the information security department sets requirements, monitors alerts, and coordinates specialist input.

When signs of an access key leak appear:

- The service owner identifies potentially affected data, processes, and customers, and sets business priorities.
- The engineering team revokes or rotates keys, audits related permissions, preserves logs, and deploys necessary changes.
- The information security department guides the investigation, assesses impact severity, tracks remediation timelines, and challenges unverified assumptions.
- Legal or compliance assesses notification obligations under regulations and contracts.
- Executive management decides matters exceeding operational authority, allocates resources, and reports material risks.
- Internal audit may perform a post-incident evaluation to assess whether key management, vendor oversight, and response procedures were adequate and effective.

The contract stipulates that the vendor must support investigations and supply evidence within service scope. That does not mean the vendor decides customer impact or notification obligations on the enterprise's behalf. Boundaries must be established prior to incidents and reflected in agreements, response plans, and responsibility matrices.

## Maintaining and reviewing responsibility boundaries

Responsibility boundaries must be reviewed when the organization changes products, architectures, vendors, structures, processes, or risk levels. A new team may take over system operations; a shared service may expand to another unit; a contract amendment may shift certain technical duties to a vendor. Every change can introduce new gaps or overlaps.

Organizations should watch for warning signs such as overdue findings lacking owners, multiple exceptions waiting on a single approval tier, second-line reports receiving no response, internal audit performing management work, or untraceable evidence. These signals indicate boundaries may no longer fit operational reality.

Reviews must examine both documentation and actual operations: does the listed owner genuinely hold authority and resources; do operators understand completion criteria; do monitors possess data and challenge rights; can internal audit reach independent conclusions? Review outcomes require concrete actions, owners, and deadlines.

## Responsibility boundaries self-check

Before approving a process or control, verify that the risk owner and control owner are identified; operators have necessary procedures, access, and resources; the second line has a clear monitoring scope and challenge mechanism; approvers hold proper authority; the third line can evaluate independently without auditing its own work; handoff points, reporting timelines, and escalation mechanisms are documented; and evidence is retained to verify execution. If a responsibility is described only with the word "coordinate" without naming a decision-maker or deliverable output, that boundary is not clear enough to operate.
