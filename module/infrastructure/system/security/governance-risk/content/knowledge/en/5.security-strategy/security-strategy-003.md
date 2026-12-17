# Security Roadmap

In the **Security Strategy** chapter, a *security roadmap* is a prioritized plan for advancing information security capabilities from the current state to a target state. The roadmap describes which initiatives must be executed, why they are needed, who is accountable, resources, timelines, dependencies, and required outcomes. It helps the organization translate security direction into a governable and trackable portfolio of work.

In the **SECURITY_GOVERNANCE_RISK** module, a security roadmap must stem from the assets and operations requiring protection, risk appetite, impact assessments, and residual risks. The roadmap needs to demonstrate how the organization will establish policies, define responsibilities, deploy response measures, and generate evidence to support governance decisions and audits.

## 1. What Is a Security Roadmap and What Is It Used For?

A security roadmap is a time-bound plan for security improvements. It typically includes:

- **Objectives:** the security state or capability to be achieved.
- **Initiatives:** groups of work with concrete outputs, such as standardizing privileged account management or improving the supplier assessment process.
- **Priorities:** execution order based on risk, value, mandatory requirements, cost, and feasibility.
- **Schedule:** phases, decision gates, dependencies, and deadlines.
- **Ownership:** sponsors, initiative owners, delivery teams, and approvers.
- **Resources:** budget, personnel, technology, time, and required capabilities.
- **Measurement:** output metrics, effectiveness metrics, and residual risk levels after implementation.

A roadmap answers: what the organization needs to improve, why it needs improvement, what comes first, who is accountable, what resources are needed, and how to verify outcomes are achieved.

A security strategy states long-term direction, principles, and choices. The security roadmap operationalizes the strategy into sequenced, time-bound initiatives. Project plans go deeper into scope, tasks, and execution schedules for each initiative. These three levels connect: the roadmap must reflect strategic choices, while projects must deliver the outcomes committed in the roadmap.

## 2. Starting from Business Objectives and Risk Context

A security roadmap is meaningful only when tied to operations the organization needs to sustain or grow. Before proposing technologies or controls, it is necessary to understand:

- Which products, services, or processes the organization provides, and which are critical operations.
- Which information assets, data, systems, people, and suppliers support those operations.
- Which legal, contractual, industry regulatory requirements, and customer commitments must be met.
- Which threats, vulnerabilities, incidents, and technological changes could affect objectives.
- What level of risk the organization can accept and which cases must be escalated to higher authority.
- Which business changes are expected in the period, such as market expansion, cloud migration, system integration, or onboarding new suppliers.

For example, an enterprise expanding online services may need to prioritize identity management, API protection, activity monitoring, and incident response. An organization heavily reliant on suppliers may need to strengthen third-party assessments, contract management, access controls, and oversight of outsourced services.

Each initiative on the roadmap should indicate the objective or risk it supports. Without being able to explain this link, the organization will struggle to evaluate whether the initiative is truly necessary.

## 3. Assessing the Current State and Identifying Gaps

A roadmap must be grounded in evidence of the *current state*. A current-state assessment can examine the following capability groups:

| Capability Group | Areas to Review | Reference Evidence |
|---|---|---|
| Governance and policy | Roles, decision rights, policies, exceptions, and oversight mechanisms | Approved policies, responsibility matrices, governance minutes |
| Asset and data management | Asset inventory, owners, classification, lifecycle, and data flows | Asset inventory, data maps, owner records |
| Risk management | Assessment methodology, risk appetite, treatment, and tracking residual risk | Risk register, treatment plans, risk acceptance decisions |
| Identity and access | Account lifecycle, authentication, privileged rights, and access reviews | Access reports, provisioning and revocation logs |
| Infrastructure and application protection | Secure configuration, vulnerability management, secure development, and change control | Scan results, change records, test reports |
| Monitoring and response | Log collection, detection, triage, handling, and lessons learned from incidents | Logs, alerts, incident records, exercise results |
| Business continuity | Backups, recovery, fault tolerance, and service continuity plans | Recovery test results, continuity plans |
| Suppliers | Due diligence, security clauses, monitoring, and offboarding | Vendor assessment records, contracts, service reports |
| People and awareness | Role-based training, onboarding, and personnel change procedures | Training plans, assessment results, policy acknowledgments |
| Assurance and evidence | Effectiveness testing, recordkeeping, finding tracking, and remediation | Control reports, audit records, action item lists |

Do not rely solely on self-assessments. Cross-check interviews, documentation, configurations, logs, test results, and actual operational samples. If evidence is insufficient, record it as an information gap rather than assuming the capability exists.

From the current state, identify **gaps** between existing capabilities and target requirements. A well-defined gap should specify:

- Which capability or control is missing or ineffective.
- Which assets, processes, or objectives are affected.
- What risks and impacts could arise.
- What evidence confirms the gap.
- What conditions must be met to consider the gap closed.

For example: "Privileged access is not reviewed periodically" is an initial gap statement. A more actionable description is: "Admin accounts on critical systems lack periodic owner confirmation; there is no process to revoke permissions when users change roles; review evidence is not stored centrally." The latter clarifies the scope and outputs needed.

## 4. Defining the Target State

The *target state* describes what the organization wants to achieve after executing the roadmap. Targets must be specific, measurable, and tied to risks or business needs.

A well-formed target typically specifies:

1. Scope of application: systems, business units, data types, or supplier groups.
2. Required capability: processes, controls, technology, or governance mechanisms.
3. Achievement criteria: coverage, quality, timeliness, or effectiveness thresholds.
4. Owner: the role accountable for the outcome.
5. Evidence: records used to verify the outcome.

For example, the target "improve access management" is too broad. It can be restated as: "Critical systems use multi-factor authentication (MFA) for administrative accounts; privileged permissions are approved, assigned an owner, and reviewed periodically; non-compliant cases have approved exceptions and remediation deadlines."

Targets must also be realistic. An organization cannot treat every capability as needing high maturity immediately. The target state should reflect risk appetite, mandatory obligations, resources, and the criticality of each asset.

## 5. Developing and Describing Initiatives

Gaps are usually grouped into initiatives with defined outputs and owners. An initiative may encompass multiple projects or process changes. For example:

| Initiative | Gap Addressed | Expected Outputs |
|---|---|---|
| Establish governance and decision rights | Unclear roles, authorities, and escalation paths | Policies, responsibility matrix, delegation matrix, and review schedule |
| Complete asset and data management | Inventory missing owners or classification | Confirmed inventory, classification rules, and update procedures |
| Enhance identity management | Uncontrolled privileged access and account lifecycle | Provisioning/revocation processes, appropriate authentication, periodic reviews |
| Improve vulnerability management | Findings exist without consistent prioritization or remediation SLAs | Triage process, risk-based remediation deadlines, exception reporting |
| Strengthen monitoring and response | Logs and alerts do not cover critical systems | Priority log sources, detection rules, response procedures, and exercises |
| Strengthen supplier governance | Third-party risks not tracked end-to-end | Supplier tiering, due diligence, contractual clauses, and periodic reviews |
| Improve assurance and evidence | Missing operational or remediation evidence | Evidence catalog, testing schedule, finding remediation process |

Each initiative should have a minimal description including:

- Initiative ID and name.
- Problem, risk, or requirement the initiative addresses.
- Scope and affected business units.
- Outputs and acceptance criteria.
- Business owner, sponsor, and delivery team.
- Resources, estimated costs, and required capabilities.
- Dependencies, assumptions, and implementation risks.
- Start milestone, decision gates, and expected completion date.
- Tracking metrics and evidence to retain.

Avoid bundling unrelated work into an initiative so large that accountability cannot be assigned or progress verified. Conversely, avoid fragmenting the roadmap into hundreds of small technical tasks that obscure objectives and outcomes from governance leadership.

## 6. Prioritizing Initiatives by Risk and Value

Resources are typically limited, making it impossible to run all initiatives at once. Prioritization must consider both risk level and value creation potential.

Criteria that can be used include:

- **Risk reduction:** degree of reduction in incident likelihood or impact.
- **Asset criticality:** sensitive data, critical systems, and processes with high customer impact.
- **Mandatory nature:** legal, contractual, regulatory, or committed obligations to meet.
- **Urgency:** actively exploited vulnerabilities, recent incidents, or firm deadlines.
- **Impact scope:** number of systems, business units, and users protected.
- **Cost and capacity:** budget, staffing, skills, and implementation timeline.
- **Dependencies:** which initiatives must finish first before others can start.
- **Sustainability:** ongoing operating costs and ownership capacity after project completion.

A scoring scale can support discussion. For example, rate each criterion from 1 to 5, where 5 is high. An illustrative priority score can be calculated as:

$$
P = 0.35R + 0.25B + 0.20U + 0.10F + 0.10D
$$

Where:

- **R:** expected risk reduction.
- **B:** importance to business operations.
- **U:** urgency or mandatory nature.
- **F:** resource feasibility.
- **D:** contribution to prerequisites or foundational dependencies.

Weights are illustrative examples only. Organizations must agree on criteria, scoring scales, weights, and how mandatory requirements are handled. Scores do not replace governance decisions. A time-bound legal requirement or a risk exceeding appetite may require mandatory prioritization even with a low composite score.

Example comparing two initiatives:

| Criterion | Protect Admin Accounts | Refresh Training Portal |
|---|---:|---:|
| Risk reduction | 5 | 2 |
| Operational importance | 5 | 3 |
| Urgency | 5 | 2 |
| Feasibility | 4 | 4 |
| Dependency support | 4 | 2 |

In this example, protecting admin accounts takes higher priority because of its impact on critical systems and ability to prevent unauthorized access. Scores only clarify rationale; portfolio owners must still consider costs, deadlines, and related obligations.

## 7. Sequencing the Roadmap by Phases and Dependencies

A roadmap is typically structured into phases by target outcomes rather than merely listing start and end dates. The three-phase structure below is an illustrative reference; actual duration depends on organizational size and capacity.

| Phase | Focus | Example Initiatives and Outcomes |
|---|---|---|
| Short-term: stabilize and address urgent risks | Address high risks, establish ownership, and build control foundations | Confirm critical system owners; review privileged accounts; remediate critical vulnerabilities; approve risk escalation process |
| Medium-term: standardize and expand | Standardize processes, expand control scope, and integrate monitoring | Centralized asset management; deploy periodic access reviews; standardize supplier assessments; improve log collection |
| Long-term: optimize and enhance adaptability | Automate, measure effectiveness, and drive continuous improvement | Automate identity lifecycle; measure control effectiveness; cross-unit exercises; integrate risk data into investment decisions |

Execution order must reflect dependencies. For example, automating access reviews requires relatively stable system inventories, owners, identity data, and approval rules. Deploying a tool before defining who has approval authority may end up automating a process with unclear accountability.

The diagram below illustrates how phases connect:

```mermaid
flowchart LR
    A["Current State and Risks"] --> B["Governance Foundation"]
    B --> C["Control Standardization"]
    C --> D["Automation and Optimization"]
    D --> E["Measurement and Continuous Improvement"]
    B --> F["Urgent Risk Remediation"]
    F --> C
```

Some initiatives can run in parallel if they are independent and do not compete for the same scarce resources. The roadmap must document technical, data, contractual, staffing, and governance-decision dependencies to avoid unrealistic scheduling.

## 8. Linking the Roadmap to Owners, Budgets, and Governance

A roadmap is a portfolio of investments and changes. Therefore, a portfolio governance mechanism is required:

- **Sponsor:** ensures the initiative aligns with objectives and has management support.
- **Initiative owner:** accountable for outputs, schedule, resources, and reporting.
- **Risk owner:** tracks the risk the initiative aims to reduce and evaluates residual risk.
- **Control owner:** ensures the control is designed, operated, and evidenced after handover.
- **Information security or risk management:** guides methodology, aggregates risk levels, and supports oversight.
- **Finance and procurement:** confirms budgets, contracts, and operating costs.
- **Portfolio approval authority:** decides priorities, scope changes, resource reallocation, and risk acceptance within authority.

Each initiative requires an implementation budget and post-implementation operating costs. A solution with low acquisition cost that demands heavy manual maintenance may be unsustainable. Account for licenses, integration, training, support, storage, upgrades, and process changes.

Decisions at governance gates may include:

1. **Proposal:** problem and expected benefits are described.
2. **Approval:** scope, owner, budget, and achievement criteria are accepted.
3. **Execution:** progress, risks, and dependencies are tracked.
4. **Acceptance:** outputs are verified against criteria and evidence.
5. **Operational handover:** a control owner, maintenance process, and ongoing resources are in place.
6. **Benefit realization review:** confirm risk decreased to expected levels and remaining issues are managed.

If an initiative generates exceptions or residual risk exceeding appetite, a decision from the appropriately authorized level is required. Completing a project does not mean the risk has been eliminated.

## 9. Measuring Roadmap Progress and Effectiveness

A roadmap needs to track both execution progress and security outcomes. Progress metrics indicate whether work is proceeding according to plan; effectiveness metrics show how risk or capability has changed.

| Metric Group | Example | Meaning |
|---|---|---|
| Progress | Percentage of milestones completed on time; number of delayed initiatives | Tracks execution capability |
| Coverage | Percentage of critical systems with controls applied | Measures coverage level |
| Effectiveness | Percentage of controls passing tests; percentage of findings remediated | Evaluates control quality |
| Risk | Number of open high risks; residual risk level; overdue exceptions | Tracks exposure level |
| Operations | Time to detect and handle incidents; recovery rate meeting targets | Evaluates operational and response capability |
| Governance | Percentage of initiatives with owners; percentage of decisions with approval evidence | Evaluates accountability and governance |
| Value | Expected loss reduction, disruption reduction, or improved ability to meet obligations | Links investments to business objectives |

Each metric requires a formula, data source, frequency, accountable owner, *baseline*, and target. For example, "percentage of critical systems with MFA enabled" must specify which systems count, which account types are in the denominator, and how exceptions are treated. If definitions change across periods, metrics may produce misleading trends.

Distinguish between:

- **Output:** what is produced, such as a policy, tool, or process.
- **Outcome:** the change after the output is used, such as fewer uncontrolled accounts.
- **Impact:** broader benefits, such as reduced likelihood of service disruption or lower damage when incidents occur.

An initiative completed on time only proves progress. The organization must verify whether controls actually operate and whether risk has decreased.

## 10. Managing Changes and Updating the Roadmap

A roadmap is a living document. It must be reviewed when significant changes occur:

- Business objectives, operating models, or markets.
- New assets, new systems, new data, or new suppliers.
- Threats, vulnerabilities, incidents, or audit results.
- Regulations, contractual obligations, or compliance deadlines.
- Budgets, personnel, capacity, or technical dependencies.
- Actual results diverging significantly from initial assumptions.

A roadmap change requires a rationale, impact on risk, cost, deadlines, dependencies, and an approver. Do not automatically extend delayed initiatives without examining whether the risk level during the waiting period is acceptable.

The organization can review progress monthly at the execution level, review the portfolio quarterly, and re-evaluate direction during annual planning or major disruptions. The exact cadence should fit the pace of change and risk level.

## 11. Example: Building a Security Roadmap for an Online Customer Service

An enterprise is expanding its customer service portal. The service processes personal information, connects to payment systems, and relies on cloud providers. An initial assessment reveals:

- Data and system inventories are incomplete.
- Administrative permissions are not reviewed consistently.
- Some services do not send logs to the central monitoring system.
- Supplier assessment records are not updated according to criticality.
- Response and recovery plans have not been exercised with relevant teams.

The organization sets objectives to protect customer data, maintain service availability, and maintain evidence meeting governance requirements. An illustrative roadmap could look like:

| Phase | Initiative | Primary Owner | Outcome to Verify |
|---|---|---|---|
| Short-term | Confirm asset, data, and owner inventory | Service and data owners | Inventory confirmed, classified, and assigned accountable owners |
| Short-term | Review admin permissions and remove unnecessary access | System owners | Account list, permission approvals, and review evidence |
| Short-term | Remediate critical vulnerabilities and establish exception process | Operations and information security | Vulnerabilities remediated or covered by approved exceptions with clear deadlines |
| Medium-term | Standardize log monitoring and alerting | Security operations owner | Critical log sources connected and alert scenarios tested |
| Medium-term | Improve supplier assessment and monitoring | Supplier owner and legal | Tiering records, assessments, contractual clauses, and gap treatment plans |
| Medium-term | Conduct service response and recovery exercises | Service owner | Exercise scenarios, results, corrective actions, and assignees |
| Long-term | Automate identity management and control reporting | Technology and information security | Automated processes with controls, logs, and effectiveness metrics |
| Long-term | Evaluate effectiveness and adjust investments | Executive management and assurance function | Residual risk report, control effectiveness, and next roadmap proposals |

This sequence builds foundations before expanding automation. If asset inventories and owners are unclear, automating access rights may apply wrong rules. If logs do not cover critical systems, the organization cannot easily verify detection and response effectiveness.

After each phase, governance leadership reviews evidence, residual risk levels, and operational capacity. If high risks persist, the roadmap must adjust priorities or add measures before advancing to long-term optimization initiatives.

## 12. Common Mistakes When Building a Roadmap

- **Starting from a tool list:** buying products before defining problems and requirements can drive high costs without commensurate risk reduction.
- **Lacking a baseline:** capability improvement cannot be demonstrated without describing the current state and evidence sources.
- **Overly generic targets:** phrases like "enhance security" cannot be accepted without scope and pass criteria.
- **Missing owners:** initiatives without someone accountable for outcomes are easily delayed or abandoned.
- **Ignoring dependencies:** scheduling automation before standardizing data and processes creates rework.
- **Omitting operating costs:** solutions get deployed without staffing, budget, or processes to sustain them.
- **Measuring progress only:** completing a project does not prove controls are effective or risk has decreased.
- **Ignoring interim risk:** long-term initiatives may leave substantial exposure if interim measures are absent.
- **Failing to update when context changes:** a roadmap quickly loses relevance after incidents, business shifts, or new requirements.

## 13. Self-Check for a Security Roadmap

Before approving or updating a roadmap, verify:

1. Does every initiative link to specific business objectives, assets, obligations, or risks?
2. Are current state and gaps backed by verified evidence?
3. Does the target state include measurable scope and acceptance criteria?
4. Does the priority order reflect risk level, mandatory requirements, cost, and dependencies?
5. Does each initiative have a clear sponsor, owner, delivery team, and approval level?
6. Does the budget account for implementation, integration, training, and long-term operations?
7. Do phases include decision gates, transition conditions, and plans for handling schedule slippage?
8. Do metrics have baselines, targets, data sources, and accountable owners?
9. Does acceptance evidence verify that controls work and residual risk is managed?
10. Is there a mechanism to update the roadmap when incidents or major changes occur?

A strong security roadmap helps the organization allocate resources according to risk, clarify responsibilities, and verify the return on security investments. When each initiative has objectives, owners, deadlines, criteria, and evidence, the security strategy becomes an actionable roadmap that can be governed and adapted to reality.
