# What is Risk Treatment?

## Risk Treatment in Information Security Risk Governance

**Risk treatment** is the process of selecting and implementing options to modify risk. An organization may avoid the activity that creates the risk, change the likelihood, reduce the consequences, share a portion of the risk, or retain the risk through an informed decision with proper authority. Risk treatment must be based on the organization's objectives, current risk level, risk appetite, applicable obligations, and resources.

In the `SECURITY_GOVERNANCE_RISK` module, risk treatment connects risk identification and assessment results with concrete governance actions. After understanding the assets, scenarios, likelihood, and impact, the organization needs to decide what to do, who is responsible, what resources are required, when it will be completed, and how to prove that the risk has changed. An option is only considered effective treatment when it is implemented, tested, and reassessed with appropriate evidence.

For example, an organization identifies that a cloud administrative account is at risk of compromise and the consequences could affect customer data. Options may include closing accounts that are no longer needed, migrating access to managed identities, enforcing phishing-resistant MFA, limiting privileges on a time-bound basis, monitoring privileged sessions, or transferring part of the operational responsibility to the provider. If residual risk still exceeds risk appetite after these measures, the organization must continue treatment or escalate for a decision.

## 1. Purpose of Risk Treatment

Risk assessment helps an organization understand risk levels and prioritize issues. Risk treatment turns assessment results into options and actions to bring risk to a level aligned with the organization's objectives, appetite, and obligations.

Risk treatment helps the organization:

- Reduce the likelihood or severity of consequences of a risk scenario.
- Eliminate the activity, asset, or condition that creates the risk when necessary.
- Share part of the financial impact or responsibility through appropriate mechanisms.
- Determine which risks can be retained and who has the authority to decide.
- Allocate resources to effective and feasible measures.
- Ensure controls align with legal, contractual, and policy requirements.
- Track progress, effectiveness, and new risks arising from the treatment option.
- Create an accountability record for leadership, customers, regulators, and audits.

The goal is not to eliminate all risk. In practice, doing so is often infeasible or disproportionate to the benefit. The goal is to select a well-founded response, keep risk within approved limits, and ensure accountable individuals understand the remaining risk.

## 2. Where Does Risk Treatment Take Place in the Risk Governance Process?

Risk treatment is part of the risk management cycle. An organization needs to understand its context and criteria before identifying, analyzing, and evaluating risks; only then should it select treatment options, implement them, monitor, and communicate.

```mermaid
flowchart TD
    A[Establish context and criteria] --> B[Identify risks]
    B --> C[Analyze likelihood and impact]
    C --> D[Evaluate against appetite and criteria]
    D --> E[Select treatment option]
    E --> F[Develop and approve plan]
    F --> G[Implement measures]
    G --> H[Verify effectiveness and residual risk]
    H --> I{Is residual risk acceptable?}
    I -->|Yes| J[Monitor and review periodically]
    I -->|No| E
    J --> K[Monitor changes and trigger events]
    K --> B
```

Risk assessment results serve as inputs for treatment decisions. During implementation, the organization may discover additional assets, weaknesses, or dependencies that were not previously identified. When that happens, the record must be updated and reassessed rather than continuing to execute a plan based on outdated assumptions.

## 3. Risk Treatment Options

ISO 31000 describes multiple risk treatment options. Depending on the context, an option may be used alone or combined with others. In information security practice, options are commonly interpreted as avoiding, reducing, sharing/transferring, and retaining risk; it should be remembered that the full list also includes changing the risk source or deliberately increasing risk to pursue an opportunity.

### 3.1. Avoid the Risk

Risk avoidance is the decision not to start, not to continue, or to change an activity so that there is no longer exposure to that risk scenario. This may be an appropriate option when the risk is too high, obligations cannot be met, or mitigation measures are infeasible.

Examples:

- Not deploying an application that does not yet meet sensitive data protection requirements.
- Discontinuing the use of an insecure administrative protocol.
- Prohibiting vendor access to production until mandatory conditions are met.
- Removing a feature that is no longer needed but creates a significant attack surface.
- Stopping the processing of a data type when the organization lacks an appropriate purpose or basis.

Avoiding a risk may forfeit business benefits or create other risks. For example, shutting down a cloud service immediately may avoid provider risk but cause operational disruption and transition risk. The consequences of the decision must be assessed before execution.

### 3.2. Change or Remove the Risk Source

An organization can eliminate the risk source or alter the conditions that create the risk. This differs from simply adding another layer of control to an existing process.

Examples:

- Removing shared accounts to eliminate a source of poor traceability.
- Replacing an end-of-support software component with a version that still receives patches.
- Purging data that no longer has a retention purpose to reduce consequences if accessed without authorization.
- Changing architecture to remove direct Internet access paths to administrative systems.
- Fixing a provisioning process to remove an approval step that provides no control value.

Removing a risk source must be verified. For example, deleting an application from the active list is not enough if accounts, API keys, data copies, and connections still exist.

### 3.3. Reduce Likelihood (Change the Likelihood)

Reducing likelihood means changing conditions so that a scenario is less likely to occur. In information security, these are typically preventive measures.

Examples:

- Enabling MFA and phishing-resistant authentication for high-privilege accounts.
- Applying least privilege, segregation of duties, and time-bound access grants.
- Patching vulnerabilities, hardening configurations, and removing unnecessary services.
- Segmenting networks, restricting remote access, and controlling APIs.
- Input validation, dual approval, and independent verification for sensitive transactions.
- Training staff and reviewing procedures to reduce human error.
- Assessing vendor security before granting access or sharing data.

Likelihood-reduction measures must tie directly to the causes and pathways of the scenario. For instance, general awareness training may be insufficient to address credential theft via phishing if the system still permits login with a single weak password.

### 3.4. Reduce Consequences (Change the Consequences)

Reducing consequences means changing how an event affects the organization, even if the event can still occur. This group of measures typically includes early detection, containment, scope limitation, and recovery.

Examples:

- Segmenting systems to restrict lateral movement after a server is compromised.
- Limiting transaction value or volume before requiring additional approval.
- Immutable backups and recovery testing to reduce the impact of data destruction.
- Independent log storage to support investigation and scope determination.
- Rollback mechanisms, versioning, and reconciliation to restore accurate data.
- Incident response and business continuity plans to shorten disruption duration.
- Separating development, testing, and production environments to limit cascading impact.

Some detective measures do not prevent the initial event but reduce dwell time or the scope of consequences. When assessing, it must be clearly stated whether a measure affects likelihood or impact to avoid double-counting benefits.

### 3.5. Share or Transfer the Risk

Risk sharing involves allocating part of the consequences or responsibility to another party through contracts, insurance, partners, or service delivery models. It does not make the risk disappear.

Examples:

- Purchasing cyber insurance to share certain eligible financial losses.
- Engaging a monitoring or backup service provider under a contract with clear SLAs and obligations.
- Allocating incident handling, indemnification, and investigation support responsibilities in contracts.
- Using a payment service with fraud-handling mechanisms and clear liability allocation.

Before choosing this option, it is necessary to review policy or contract coverage, exclusions, indemnity caps, partner solvency, notification obligations, and vendor dependency risks. The organization may still bear legal liability, governance responsibility, or reputational impact with customers and regulators.

### 3.6. Retain the Risk by Informed Decision

Risk retention is the decision to continue an activity and accept the remaining risk after reviewing appropriate information. This decision must be made by someone with proper authority, based on clear criteria, risk appetite, and documentation.

For example, an organization may accept a low risk for a short period when mitigation cost is disproportionate, compensating controls are in place, and a review plan exists. However, "lack of budget" or "not enough time to fix" alone is not a valid risk acceptance decision.

The acceptance record must state the scenario, residual risk level, rationale, approver, expiration period, conditions, monitoring measures, and review triggers. Risks exceeding risk appetite or mandatory obligations must not be accepted solely by an unauthorized individual.

### 3.7. Deliberately Taking or Increasing Risk to Pursue an Opportunity

In some cases, an organization may deliberately accept or increase risk to achieve greater benefit, provided the limits are understood and managed. For example, launching a new digital service channel may increase the attack surface while expanding market reach. The organization must evaluate benefits, conditions, safeguards, and exposure limits before deciding.

This option should not be interpreted as ignoring controls. Deliberately increased risk still needs to be identified, approved, monitored, and kept within acceptable bounds.

## 4. Comparing Treatment Options

| Option | How It Modifies Risk | When Typically Appropriate | Key Considerations |
|---|---|---|---|
| Avoid | Stops or does not perform the risk-creating activity | Risk is unacceptable or cannot be sufficiently reduced | May lose benefits or create transition risks |
| Remove source | Eliminates the root cause or condition creating the scenario | Root cause of the risk can be fixed directly | Must verify no remaining copies, permissions, or dependencies |
| Reduce likelihood | Makes the event less likely to occur | Controllable causes or exploitation paths exist | Must prove controls operate and cover the right scope |
| Reduce consequences | Limits the scope, duration, or severity of damage | Event cannot be completely prevented | Must test detection, containment, and recovery |
| Share/transfer | Allocates part of losses or responsibilities | Suitable insurance, contract, or partner is available | Residual liability and risk still remain |
| Retain | Continues activity with an informed acceptance decision | Risk is within limits and approved by proper authority | Requires time bound, conditions, and monitoring |
| Deliberate increase | Accepts additional risk to pursue an opportunity | Strategic benefit is defined and managed | Requires clear limits and explicit approval |

A plan may combine multiple options. For example, an organization retains a cloud service, reduces likelihood via MFA and access control, reduces impact via immutable backups, shares part of the financial loss via insurance, and accepts a residual risk within approved limits.

## 5. Selecting an Appropriate Treatment Option

Option selection must be based on a structured evaluation rather than technical preference or initial deployment cost alone. The organization should consider:

- **Current risk level:** likelihood, impact, risk rating, and assessment confidence.
- **Appetite and tolerance:** is the risk within approved limits?
- **Mandatory obligations:** are there non-waivable legal, contractual, or policy requirements?
- **Expected effectiveness:** to what extent does the option reduce likelihood, impact, or both?
- **Feasibility:** required technology, staffing, skills, timeline, and dependencies.
- **Lifecycle cost:** procurement, deployment, operation, maintenance, training, and replacement.
- **Business impact:** customer experience, performance, availability, and processes.
- **New risks:** does the option introduce new points of failure, dependencies, or attack surfaces?
- **Verifiability:** can effectiveness be measured and proven with evidence?
- **Reversibility:** can the option be adjusted or rolled back if ineffective?

### Cost-Benefit Evaluation

Treatment cost must be weighed against risk-reduction benefits and obligations to be met. One should not simply compare tool purchase cost against a single loss estimate. Operational costs, deployment downtime, internal effort, and side effects must all be included.

A simple analysis may consider:

\[
\text{Expected Benefit} = \text{Expected Loss Before Treatment} - \text{Expected Loss After Treatment}
\]

Then compare expected benefit against the total cost of the option over the same time horizon. This formula provides only an economic perspective; it does not override mandatory obligations, non-financial impacts, or risks that are difficult to quantify. If an option fulfills a legal requirement or protects human safety, the decision cannot rely solely on a monetary comparison.

### Prioritizing Treatment

When multiple risks exist, the organization may prioritize based on:

- Risk level and degree of exceedance over appetite.
- Criticality of affected assets and services.
- Legal, contractual, and mandatory deadlines.
- Exploitability or active threat levels.
- Blast radius and propagation potential.
- Risk reduction per unit of resource.
- Implementation time and duration of continued risk exposure.
- Dependencies across actions and shared remediation opportunities.

Risks should not be prioritized solely by risk score if assessments vary widely in confidence. A low-confidence risk due to missing data may require investigation or interim controls before investment ranking.

## 6. From Treatment Option to Action Plan

Once an option is chosen, the organization must translate it into an assignable, trackable, and verifiable plan. A statement like "enhance security" is insufficient to manage progress or prove outcomes.

A treatment plan should specify:

- **Risk ID and scenario:** which risk is being treated, along with related assets and processes.
- **Objective:** target risk level or desired control outcome.
- **Option:** avoid, remove source, reduce likelihood, reduce impact, share, or retain.
- **Concrete actions:** what changes will be made and the applicable scope.
- **Risk owner:** person accountable for the risk and treatment outcome.
- **Action owner:** person or team responsible for executing each action.
- **Resources:** required budget, personnel, tools, skills, and support.
- **Timeline:** start date, intermediate milestones, deadlines, and dependencies.
- **Interim measures:** controls in place while awaiting completion.
- **Acceptance criteria:** conditions to determine that the action is complete.
- **Verification method:** tests, samples, data, or evidence used for verification.
- **Residual risk:** expected level post-treatment and how it will be reassessed.
- **Approvals:** individuals authorized to approve the plan, exceptions, and residual risk.

### Example: Translating an Objective into Actions

The objective "reduce the risk of administrative account compromise" can be translated into actions:

1. Identify all human administrative accounts, service accounts, and vendor accounts in scope.
2. Remove unneeded accounts and assign owners to remaining ones.
3. Enable phishing-resistant MFA for human administrative accounts per policy.
4. Restrict administrative privileges by role, time bound, and business need.
5. Route privileged access through controlled and logged channels.
6. Configure alerts for privilege changes, anomalous logins, and administrative sessions.
7. Test a sample or the entire scope against acceptance criteria.
8. Reassess likelihood, impact, and residual risk; escalate if still exceeding appetite.

## 7. Designing Success Criteria and Evidence

Each action needs criteria to determine completion and effectiveness. Criteria should be measurable or verifiable, tied to the risk objective and scope.

Examples:

| Action | Completion Criteria | Evidence |
|---|---|---|
| Enable MFA for admin accounts | All in-scope human accounts use approved MFA methods; exceptions have an owner and expiration date | IAM configuration report, account inventory, exception review results |
| Remove stale accounts | Unneeded accounts are disabled/deleted per process; associated permissions are revoked | Change ticket, change logs, login verification results |
| Establish immutable backups | Copies are created, protected, and pass restore testing criteria | Backup configuration, restore test report, integrity check log |
| Review vendors | Critical vendors are assessed per service scope; findings have owners and plans | Due diligence records, assurance reports, risk register and action plan |
| Improve reconciliation | Discrepancies exceeding thresholds are detected and resolved within the defined SLA | Reconciliation reports, alerts, exception handling records |

Screenshots or attestations may serve as supporting evidence, but their source, timestamp, scope, and susceptibility to alteration must be considered. For critical controls, logs or reports generated from authoritative systems with timestamps and traceability should be used.

## 8. Implementing Treatment and Change Management

Implementing controls can affect production systems, users, vendors, and business processes. Therefore, the plan must be coordinated with change management, architecture, operations, development, procurement, and relevant business units.

Before deployment, define:

- Scope and target environments.
- Change owner, approver, and implementer.
- Impact on services, data, performance, and availability.
- Technical, contractual, and vendor dependencies.
- Testing, phased rollout, and rollback plans.
- User communication, training, and support methods.
- Evidence collection and documentation update procedures.

After deployment, verify actual state and monitor over an appropriate period. A configuration change may be applied properly at first but overwritten by a pipeline, manual edit, or provisioning process. Therefore, control sustainability must also be checked.

## 9. Assessing Residual Risk After Treatment

After implementation, the organization must reassess the risk based on the actual effectiveness of the measures. **Residual risk** is the portion of risk that remains after accounting for implemented controls and treatment measures.

The assessment should examine:

- Have the actions been deployed across the full intended scope?
- Are controls properly designed and operating effectively?
- Are there any uncovered exceptions, accounts, systems, or data?
- Has likelihood changed?
- Has impact changed due to detection, containment, or recovery?
- Have any new risks emerged from the treatment option?
- What is the confidence level of the evidence and remaining assessment?
- Does residual risk fall within approved appetite and tolerance?

Risk scores should not be lowered automatically just because a treatment project has closed. Risk ratings only change when there is evidence that controls or risk conditions have changed. If an action is only partially complete, status must be recorded and risk assessed during the transition period.

### If Residual Risk Still Exceeds Appetite

The organization must consider one or more paths:

- Add or modify treatment measures.
- Expand control scope or remediate exceptions.
- Reduce activity, limit data, or suspend the service.
- Change the vendor or architecture.
- Escalate for a decision under proper authority.
- Accept only if policy and obligations permit, by the proper approver, and with justification.

If no feasible option exists to bring risk within limits, the authorized party must consider avoiding the activity or revising the objective. Marking a risk as "accepted" does not make an above-threshold risk appropriate.

## 10. Risk Acceptance and Approval Authority

Risk acceptance is a governance decision. The approver must hold authority commensurate with the risk level, understand the impact, and receive sufficient information to decide.

An acceptance record should include:

- Affected scenario and assets.
- Residual risk level, likelihood, impact, and confidence.
- Relevant appetite, tolerance, or obligations.
- Options considered and reasons other options were not chosen.
- Rationale for acceptance and related business benefits.
- Compensating controls, monitoring, and scope limits.
- Approver, basis of authority, and decision date.
- Acceptance duration or review date.
- Triggers that invalidate the decision or require reassessment.

Key principles to follow:

- The risk owner proposes or is accountable for tracking the risk; the approver must be at the right level per policy.
- A control owner must not self-accept a risk simply because they operate the control.
- Risk acceptance must not be used to waive non-waivable legal or contractual obligations.
- Exceptions must have expiration dates and compensating controls, never left open indefinitely.
- When context changes or an incident occurs, the decision must be revisited.

## 11. New Risks Arising from Treatment

Treatment measures can introduce secondary risks or shift risk distribution. The organization must evaluate side effects before and after deployment.

Examples:

- Enforcing multi-step approvals may reduce fraud but slow down emergency transactions.
- Consolidating all services onto one security vendor may create concentration risk.
- Increasing logging may improve investigations but generate additional sensitive data that must be protected.
- Encrypting data may reduce exposure risk, but losing keys can render data unrecoverable.
- Automating access revocation may reduce stale privileges, but misconfiguration can accidentally lock out operational accounts.
- Migrating services to a new platform may reduce legacy tech risk but introduce migration and outage risks.

Secondary risks must be identified, assessed, and managed within the same process. A treatment option should not be treated as completely safe merely because it was designed to reduce an initial risk.

## 12. Roles and Responsibilities in Risk Treatment

Treatment governance must distinguish the person accountable for the risk, the control owner, the action implementer, and the approver.

| Role | Responsibility in Treatment |
|---|---|
| **Risk owner** | Accountable for the risk, proposes options, tracks residual risk, and submits decisions per authority |
| **Control owner** | Designs or operates controls, provides evidence of effectiveness, and resolves deviations |
| **Action owner** | Executes concrete actions, manages schedules, dependencies, and acceptance criteria |
| **Asset/service owner** | Confirms impact on assets, services, data, and business processes |
| **Security/risk function** | Provides methodology, supports analysis, challenges options, and oversees portfolio |
| **IT/engineering/operations** | Designs, deploys, tests, and maintains technical/operational measures |
| **Procurement/legal/privacy** | Supports terms, vendors, data rights, and related obligations |
| **Approver/steering committee** | Approves resources, exceptions, or risk acceptance per authority |
| **Internal audit/assurance** | Conducts independent evaluation per mandate; does not take ownership of management actions |

### Reference RACI Matrix

| Activity | Risk owner | Control owner | Action owner | Security/risk | Approver |
|---|---|---|---|---|---|
| Propose treatment option | A/R | C | C | C | I |
| Evaluate feasibility and effectiveness | A | R/C | R/C | C | I |
| Plan actions and resources | A | C | R | C | I or A per threshold |
| Approve plan | R | C | C | C | A |
| Implement actions | A | R/C | R | C | I |
| Verify control effectiveness | A | C | C | R/C or independent reviewer | I |
| Assess residual risk | A/R | C | C | C/challenge | I or A per threshold |
| Accept residual risk | R/propose | C | I | C/challenge | A |

RACI must be tailored to organizational structure and delegation policies. For critical risks, the person evaluating effectiveness should maintain appropriate independence from those designing or operating the control.

## 13. Monitoring Treatment Progress and Effectiveness

Treatment monitoring must distinguish execution progress from risk-reduction effectiveness. An action can finish on time without changing the risk as expected.

Metrics may include:

| Metric | Meaning | Questions to Consider |
|---|---|---|
| On-time action completion rate | Ability to execute the plan | Did the action produce real control outcomes? |
| Overdue actions by risk level | Backlog of priority issues | Are there dependencies or resource gaps needing escalation? |
| Rate of actions with acceptance evidence | Ability to prove completion | Does evidence cover the intended scope and period? |
| Residual risk reduction | Treatment effectiveness upon reassessment | Is the score reduction backed by control testing? |
| Number of recurring findings | Ability to address root causes | Is the measure sustainable or merely treating symptoms? |
| Active exception rate | Level of reliance on exceptions | Do exceptions have owners, expiration dates, and compensating controls? |
| Secondary risks introduced | Side effects of treatment | Does architecture or the plan need adjustment? |

Each metric needs a definition, source, owner, frequency, and escalation threshold. Reporting should not stop at the number of closed actions; it must state the number of verified actions, residual risk levels, and unresolved issues.

## 14. Practical Example: Treating Cloud Privileged Account Risk

An enterprise uses the cloud to run its CRM and store customer data. Risk assessment reveals several administrative accounts with broad permissions, accessible from the Internet, and not regularly reviewed. The scenario is account compromise leading to unauthorized access or modification of production data.

### Initial Assessment

The risk owner identifies the assets as the production tenant, CRM data, and dependent services. Likelihood is rated high due to broad exposure and MFA exceptions; impact is rated high because the accounts hold privileges over critical data and configurations. The risk level exceeds internal thresholds and requires treatment.

### Reviewing Options

| Option | Specific Measure | Assessment |
|---|---|---|
| Avoid | Stop allowing direct administrative access from the Internet | Reduces exposure but requires ensuring an alternative administrative channel |
| Remove source | Delete stale accounts and shared accounts | Eliminates unnecessary identities |
| Reduce likelihood | Enable phishing-resistant MFA, least privilege, JIT access, and approvals | Reduces opportunities for takeover or privilege abuse |
| Reduce impact | Segmentation, permission boundaries, independent logs, and immutable backups | Limits blast radius and supports detection/recovery |
| Share | Add incident support obligations and vendor responsibilities | Supports coordination and shares some costs; does not replace internal controls |
| Retain | Accept a time-bound technical exception for one service account | Only performed with compensating controls and proper authority approval |

### Implementation Plan

The organization assigns the IAM team to compile a complete inventory, delete unneeded accounts, integrate local accounts into identity management, enforce MFA for human accounts, establish time-bound privileges, and enable alerts on privilege changes. The cloud operations team segments administrative paths, stores logs independently, and runs restore tests. The risk owner approves exception remediation deadlines and interim measures.

### Verification and Reassessment

Reviewers reconcile account lists across IAM, cloud, and applications; inspect MFA configuration; review privilege-grant logs; inspect exceptions; and examine restore test results. Only after obtaining appropriate evidence does the organization update likelihood, impact, and residual risk. If a service account still lacks a suitable authentication mechanism, that risk must be recorded separately and handled under proper authority.

This scenario demonstrates that treatment is typically a combination of measures. Completing deployment does not automatically prove the risk is within appetite; outcomes must be verified and the remaining risk assessed.

## 15. Risk Treatment Plan Template

A plan template may include:

| Field | Content to Record |
|---|---|
| Risk ID | Risk code and link to risk register |
| Risk scenario | Assets, threat source, event, and consequences |
| Current risk | Likelihood, impact, risk level, and confidence |
| Appetite/criteria | Thresholds, tolerance, and applicable obligations |
| Treatment option | Avoid, remove source, reduce likelihood, reduce impact, share, or retain |
| Rationale | Reason for selection and alternatives considered |
| Target outcome | Desired risk level or control outcome |
| Actions | Specific actions, scope, and acceptance criteria |
| Risk owner | Person accountable for the risk |
| Action/control owner | Implementer of each action and control owner |
| Resources | Budget, personnel, tools, and dependencies |
| Milestones | Start date, intermediate milestones, and completion deadline |
| Interim measures | Temporary controls while awaiting implementation |
| Evidence | Evidence required to verify outcomes |
| Residual risk | Post-treatment assessment and confidence level |
| Approval | Approver of the plan, exceptions, and risk acceptance |
| Review/trigger | Review date and events requiring reassessment |

Records should link to original evidence or controlled extracts. Do not store passwords, tokens, or unnecessary sensitive data inside the plan.

## 16. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Treating treatment as just buying a tool | Measures fail to address root causes or lack operational processes | Start from the scenario, root cause, and risk objective |
| Selecting only likelihood reduction | Ignores that events can still happen with severe consequences | Combine with impact-reduction, detection, and recovery measures |
| Treating transfer as risk elimination | Organization still bears obligations and reputational impact | Evaluate terms, limits, partner capability, and residual liabilities |
| Accepting risk due to lack of budget without approval | Risk is not governed under proper authority | Document rationale, options, approver, and expiration date |
| Writing only "improve security" in plans | Impossible to assign or accept deliverables | Specify concrete actions, owners, deadlines, and evidence |
| Closing actions without testing effectiveness | Risk may not drop as expected | Verify design, scope, and control operation |
| Lowering risk scores right when a project finishes | Assessment lacks evidence | Update only after control verification and reassessment |
| Ignoring secondary risks | Treatment creates new issues | Assess side effects before and after deployment |
| No interim measures | Risk remains exposed during implementation | Define compensating controls and transition monitoring |
| Not reviewing acceptance decisions | Exceptions linger even when context changes | Set expiration dates and review triggers |

## Self-Check

Before approving or closing a risk treatment plan, ask:

- Are the scenario and current risk level clear?
- Does the option address the causes or consequences of the scenario?
- Have avoid, remove source, reduce likelihood, reduce impact, share, and retain all been considered?
- Does the choice align with appetite, obligations, and business objectives?
- Have cost, benefit, feasibility, and secondary risks been reviewed?
- Does each action have an owner, resources, deadline, and acceptance criteria?
- Are interim measures in place during implementation?
- Can evidence verify actual scope and effectiveness?
- Is residual risk reassessed after controls are operating?
- If risk exceeds appetite, is there an authorized decision or additional option?
- Are review dates and plan update triggers defined?

If any question lacks an answer, document the gap, responsible owner, and next step. A sound treatment decision must explain why the option was chosen, who executes it, what outcome is required, and how the organization knows the risk has changed.

## Conclusion

Risk treatment is the process of selecting and implementing options to modify risk according to organizational objectives, appetite, and obligations. Options may include avoiding activities, removing risk sources, changing likelihood, reducing consequences, sharing risk, retaining via informed decision, or deliberately increasing risk to pursue an opportunity.

For effective treatment, the organization must compare options by risk level, benefit, cost, feasibility, and secondary risks; build a plan with owners, resources, deadlines, and acceptance criteria; deploy through change management; and then verify controls and assess residual risk. Risk acceptance must follow proper authority, rest on solid justification, and be reviewed when context changes. This chain of decisions, actions, and evidence makes risk governance transparent and accountable.
