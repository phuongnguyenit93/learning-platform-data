# What is Risk Assessment?

## Lesson Objectives

After this lesson, learners can:

- Explain risk assessment, its purpose, and its place in information security risk governance.
- Distinguish between risk identification, risk analysis, risk evaluation, and risk treatment.
- Determine the scope, context, criteria, and input information required before conducting an assessment.
- Describe a risk scenario and analyze likelihood, impact, and the effectiveness of existing controls.
- Compare results against risk criteria to determine priority levels and treatment needs.
- Record results, assumptions, evidence, and responsibilities to support governance decisions.

## 1. What is risk assessment?

**Risk assessment is the overall process comprising risk identification, risk analysis, and risk evaluation against defined criteria.** In information security risk governance, this process helps an organization understand which uncertainties can affect its objectives of protecting information and maintaining operations, how concerning each scenario is, and which risks need to be prioritized for treatment.

In the broad sense of risk management, risk is the effect of uncertainty on objectives. In an information security context, assessment teams typically focus on scenarios that can degrade confidentiality, integrity, availability, resilience, compliance, or stakeholder trust.

A risk assessment does not merely produce a number. Its results must help accountable individuals answer:

- What can happen, and which assets, services, or objectives are affected?
- Under what conditions can the scenario occur, and what evidence supports that judgment?
- If it occurs, how severe could the consequences be?
- How effective are current control measures?
- Does the risk level meet the organization's acceptance criteria?
- Who needs to decide, take action, or accept the residual risk?

A good assessment creates a transparent basis for selecting actions. It does not completely eliminate uncertainty and does not guarantee that every incident has been predicted.

## 2. Three activities that constitute risk assessment

Risk assessment is typically carried out through three interconnected activities: identification, analysis, and evaluation. These activities may be iterated when new information emerges or the context changes.

```mermaid
flowchart TD
    A[Scope, context, and criteria] --> B[Risk identification]
    B --> C[Risk analysis]
    C --> D[Risk evaluation]
    D --> E{Meets acceptance criteria?}
    E -->|Yes| F[Record decision and monitor]
    E -->|No| G[Proceed to consider risk treatment]
    G --> H[Re-evaluate residual risk]
    H --> D
```

### Risk identification

Risk identification is finding, describing, and recording risks that can affect objectives within the assessment scope. The assessment team examines assets, processes, risk sources, threats, vulnerabilities, possible events, and consequences.

For example, for an HR portal, the team might identify a scenario in which an attacker uses stolen credentials to access employee records. The scenario may involve phishing emails, accounts lacking multi-factor authentication, and insufficient login monitoring.

The output of this step is risk descriptions that are clear enough to analyze. Statements such as "there are hackers" or "the system has vulnerabilities" are not complete descriptions because they do not state the scenario, assets, and consequences.

### Risk analysis

Risk analysis helps understand the nature and level of each risk. The assessment team examines causes, conditions, likelihood, impact, level of uncertainty, and existing control measures.

For example, the team may examine the exposure of the HR portal, the frequency of phishing emails, the number of accounts without multi-factor authentication enabled, account access permissions, and the capability to detect anomalous logins. Impact is examined through the types of data that could be exposed, the number of affected individuals, notification obligations, investigation costs, and effects on HR operations.

The output is analysis results, such as qualitative descriptions, scores, estimated ranges, or probability distributions if appropriate data is available. Results must clearly state bases, assumptions, and limitations.

### Risk evaluation

Risk evaluation is comparing analysis results against the organization's risk criteria to determine whether a risk is acceptable, needs monitoring, or requires priority treatment. This step places analysis results into the context of objectives, obligations, and risk appetite.

For example, an organization may stipulate that any risk with the potential to expose sensitive data on a wide scale must be escalated to an authorized authority for review, even if its composite score is not in the highest tier. In that case, criteria regarding impact type also play a role in the decision, not just the score.

The output is a decision on acceptability and priority order, along with the rationale and the authorized decision-maker. Risks that do not meet the criteria are typically passed to the risk treatment process.

## 3. How does risk assessment differ from risk treatment?

These two activities are closely related but answer different questions:

| Activity | Core Question | Typical Output |
|---|---|---|
| Risk identification | What can happen and which objectives are affected? | A list or description of risk scenarios. |
| Risk analysis | What do likelihood, impact, and current controls signify? | Analysis level, score, or estimate along with assumptions. |
| Risk evaluation | Do the results meet acceptance criteria and what is the priority? | Decision to accept, monitor, or require treatment. |
| Risk treatment | What needs to change to modify the risk? | Measures, plans, accountable owner, deadline, and expected residual risk. |

For example, discovering that a server could have its data encrypted by malware is part of identification. Estimating likelihood and downtime is analysis. Comparing the result against the maximum downtime acceptable to the organization is evaluation. Implementing network segmentation, immutable backups, and recovery drills is risk treatment.

Risk assessment may be performed again after treatment measures have been implemented to determine residual risk. Unimplemented plans are not counted as active controls; control effectiveness must be verified with appropriate evidence.

## 4. Establishing scope, context, and criteria

Before scoring or estimating, the organization must clearly define what is being assessed and how the results will be used. Without this preparation step, two teams may produce different scores even when examining the same scenario.

### Assessment scope

The scope must specify:

- The unit, service, process, system, or project being assessed.
- Data and assets within scope, along with critical dependencies.
- Boundaries with vendors, partners, integrated systems, and external environments.
- Timeframe, point in time, and operational assumptions.
- Objectives, decisions, or governance requirements that the assessment results must support.

For example, "information technology system risk assessment" is too broad a scope. A clearer description would be "risk assessment for the online order intake and processing service, including the application, database, identity service, and infrastructure provider, under normal operating conditions and peak periods."

### Internal and external context

Internal context includes business objectives, governance structure, roles, personnel capability, system architecture, processes, culture, resources, and existing control measures. External context includes customers, vendors, competitors, legal environment, contractual requirements, technology trends, and threat methods.

Context determines how likelihood and impact are interpreted. One hour of downtime may have little effect on an internal reporting system but cause severe consequences for a payment service processing live transactions.

### Risk criteria

Risk criteria are the terms of reference used by the organization to evaluate the significance and acceptability of risk. Criteria should be agreed upon prior to analysis and may include:

- Likelihood and impact rating scales.
- Thresholds classifying risks as low, medium, high, or critical.
- Impact categories to consider: confidentiality, integrity, availability, legal, financial, operational, human safety, and reputation.
- The organization's risk appetite and risk tolerance.
- Mandatory reporting or escalation conditions, regardless of composite score.
- The person or level authorized to accept each type of risk.

Risk appetite expresses the level and type of risk the organization is willing to pursue or retain to achieve its objectives. Risk tolerance specifies acceptable limits within an activity or metric. For example, an organization may have a very low appetite for exposing identity data while accepting a brief outage of an internal reporting system.

Criteria must be approved, communicated, and applied consistently. When objectives, regulations, or acceptance levels change, the organization must consider updating the criteria.

## 5. Analyzing likelihood and impact

### Likelihood

Likelihood expresses how probable a scenario is to occur within a defined timeframe and set of conditions. It is not merely the number of times an event has occurred in the past. The assessment team may consider:

- History of incidents and near misses within the organization or industry.
- Exposure level of systems, data, and accounts.
- Capability, motivation, and opportunity of threat actors, where applicable.
- Prevalence and difficulty of exploitation methods.
- Activity frequency, transaction volume, or number of exposures to the event.
- Effectiveness of preventive, detective, and response controls.
- Upcoming changes that may increase or decrease likelihood.

When using a qualitative scale, the organization must describe the meaning of each level. For example, a five-level scale may be defined as follows:

| Level | Reference Label | Illustrative Interpretation |
|---:|---|---|
| 1 | Rare | Can occur only under exceptional circumstances; no significant indicators within the assessment context. |
| 2 | Unlikely | Could occur but requires a number of uncommon conditions. |
| 3 | Possible | Reasonable basis to occur within the assessment timeframe; similar indicators or cases have appeared. |
| 4 | Likely | Favorable conditions already exist or the event has appeared repeatedly. |
| 5 | Almost certain | Expected to occur frequently or strong evidence indicates it will occur within the assessment timeframe. |

The descriptions above are examples only. The organization must define appropriate timeframes and evidence for each level. "Rare" within one month may carry a different meaning from "rare" within five years.

### Impact

Impact describes the severity of consequences if the scenario occurs. One should not look only at direct costs. A single incident can simultaneously affect multiple objectives:

- **Confidentiality:** data is viewed, copied, or disclosed to unauthorized parties.
- **Integrity:** data or transactions are altered, deleted, or falsified.
- **Availability:** systems or information cannot be accessed when needed.
- **Legal and compliance:** breach of contractual obligations, regulations, or commitments to customers.
- **Operational:** work is delayed, disrupted, or must be performed manually.
- **Financial:** lost revenue, investigation, remediation, compensation, or recovery costs.
- **Reputation and trust:** customers, employees, or partners lose trust.
- **Human safety:** disrupted information or services could affect health and safety.

A five-level scale may be interpreted as follows:

| Level | Reference Label | Illustrative Interpretation |
|---:|---|---|
| 1 | Negligible | Localized impact, quickly resolved, does not disrupt critical objectives. |
| 2 | Minor | Limited impact, requires routine handling resources, minimal impact on customers. |
| 3 | Moderate | Significant disruption or loss within a unit; requires cross-team coordination to remediate. |
| 4 | Major | Affects critical services, many customers, or compliance obligations; requires leadership involvement to handle. |
| 5 | Severe | Threatens vital objectives, causes widespread disruption, or results in very large legal, financial, safety, or reputational consequences. |

When multiple impact categories are involved, the organization must establish how to aggregate them. It may use the most severe impact, evaluate each dimension separately, or apply specialized rules for sensitive data and essential services. Mechanical averaging should not be used if it dilutes a particularly severe consequence.

### Role of existing controls

Analysis must examine measures that are actually operating and their degree of effectiveness. For example:

- Preventive controls: multi-factor authentication, least privilege, network segmentation, patch management.
- Detective controls: log monitoring, anomalous behavior alerting, malware detection.
- Response and recovery controls: incident response procedures, backups, contingency plans, and recovery drills.

Merely recording "a policy exists" is not enough to conclude a control is effective. Implementation, coverage scope, compliance level, testing results, and operational evidence must be verified. A measure may exist on paper yet fail to operate on certain systems or user groups.

## 6. Risk assessment methods

Depending on objectives, data, and resources, an organization may choose qualitative, semi-quantitative, or quantitative methods. An assessment may combine multiple methods for different scenarios.

### Qualitative

Qualitative assessment uses descriptions and classification scales such as low, medium, high or rare, possible, almost certain. This method is suitable when numerical data is limited, discussion with multiple stakeholders is needed, or many risks require rapid screening.

The advantage is ease of communication and deployment. The limitation is that results may depend on the assessor's judgment. Scales must be defined, rationales clearly recorded, and evidence retained to limit variation between teams.

### Semi-quantitative

Semi-quantitative assessment assigns numerical scores to qualitative levels to support comparison and prioritization. For example, likelihood and impact are scored from 1 to 5; the composite score may be calculated as the product of the two values:

\[
R = L \times I
\]

Where `R` is the reference risk score, `L` is the likelihood score, and `I` is the impact score. If `L=4` and `I=5`, the composite score is 20.

An illustrative convention may divide scores into bands: 1–4 low, 5–9 medium, 10–16 high, and 17–25 critical. These are not universal thresholds. The organization must design score bands, escalation rules, and acceptance criteria appropriate to its objectives, appetite, and obligations.

Multiplication helps with relative ordering but has limitations: scores are ordinal conventions and do not prove that a risk of 20 is twice as large as a risk of 10. Two scenarios with the same product can also carry very different meanings, such as high likelihood with moderate impact versus low likelihood with catastrophic impact. Component scores and special escalation conditions must also be examined.

### Quantitative

Quantitative assessment estimates risk using measurable numerical values, such as probability, frequency, downtime duration, or financial loss over a defined timeframe. This method can support cost analysis, investment selection, and option comparison when data is sufficiently reliable.

For example, the organization may estimate expected annual outage hours, cost per hour of service downtime, and recovery costs. However, figures require sources, assumptions, and uncertainty ranges. When data is lacking or events are rare with very large consequences, a single number easily creates a false sense of precision.

Not every risk can be converted into monetary terms. Legal, trust, human safety, or obligation breaches may require separate criteria and decisions from authorized individuals.

## 7. Practical example: ransomware risk assessment

An enterprise operates an order management system and stores data backups on a device regularly connected to the internal network. Servers could have their data encrypted by ransomware. The organization has endpoint protection software and daily backups, but has not conducted a recovery drill recently; some servers have not been patched on schedule.

### Scenario identification

> Ransomware could infiltrate via a compromised device or account, exploit unpatched servers, and spread to the network-connected backup device, rendering order data inaccessible or unable to be recovered in time and disrupting sales operations.

### Likelihood analysis

The assessment team examines malware alert history, server exposure, patch status, endpoint protection coverage, write permissions to the backup repository, network segmentation capability, and monitoring results. Because some servers have not been patched on time and backups remain network-connected, the team has grounds to rate likelihood at level 4 on the internal scale.

### Impact analysis

If order data becomes inaccessible, the enterprise may be unable to process new orders, deliveries will be delayed, recovery costs will arise, and customers will be affected. If the incident persists during a peak period, impact on revenue and reputation could be major. The team scores impact at level 4 under the illustrative criteria.

### Evaluation against criteria

Using a 1–5 semi-quantitative scale, the reference score is:

\[
R = 4 \times 4 = 16
\]

If internal convention classifies 10–16 as high, the scenario falls in the high level and requires treatment consideration. This score is only the result under the example's assumed criteria. The team still needs to present the rationale, existing controls, evidence, and conditions that could change the assessment level.

### Results and next decisions

The team recommends prioritizing server patching, segmenting the network, restricting write permissions to backups, creating offline or immutable backups, and organizing recovery drills. The risk owner and authorized management review the plan, timeline, and resources. After controls are implemented and verified, the team reassesses likelihood, impact, and residual risk.

The example shows that risk assessment connects scenario descriptions with evidence, criteria, and decisions. Scores only support communication; decisions must still consider operational context and concrete consequences.

## 8. Inherent risk, current risk, and residual risk

Some methodologies distinguish risk states to clarify the role of controls:

- **Inherent risk:** the risk level before accounting for the effect of control measures.
- **Current risk:** the risk level under current conditions, after considering controls currently operating.
- **Residual risk:** the risk level remaining after treatment measures have been implemented and their effectiveness has been considered.

Not every organization or methodology uses all three labels; some distinguish only inherent risk and residual risk. Terminology must be defined in internal procedures so everyone shares the same understanding.

For example, before multi-factor authentication, an account takeover scenario might have high likelihood. Once multi-factor authentication and login monitoring are operating, likelihood may decrease and yield a lower current risk level. If the organization further deploys session revocation processes and account recovery controls, residual risk may decrease further. Each level may only be adjusted when there is evidence that the corresponding control is operating.

Impact does not necessarily decrease alongside likelihood. A preventive control may make an event harder to happen without reducing consequences if the event still occurs. Conversely, backups and recovery plans can reduce impact without preventing the initial attack.

## 9. Evidence, recording, and accountability

Assessment results must contain enough information for others to understand and review them. A record should include:

| Field | Content |
|---|---|
| Risk ID and name | Clear identifier and scenario description. |
| Scope and objectives | Systems, data, services, and objectives being assessed. |
| Source, cause, and event | Factors leading to the scenario and what can happen. |
| Consequences | Effect on confidentiality, integrity, availability, and related objectives. |
| Existing controls | Measures currently operating, scope, and evidence of effectiveness. |
| Likelihood and impact | Levels, scores, or estimates along with rationale. |
| Evaluation result | Priority level and comparison against acceptance criteria. |
| Assumptions and confidence | Uncertainties, data sources, and analysis limitations. |
| Risk owner | Person responsible for monitoring and proposing decisions. |
| Decision and next steps | Accept, monitor, escalate, or treat; decision-maker and deadline. |
| Review timing | Assessment date and conditions requiring reassessment. |

**The person performing the analysis and the person accepting the risk may be two different roles.** The technical team may provide evidence on vulnerabilities and controls, the process owner describes operational impact, the legal department explains obligations, and the person authorized to manage the objective decides whether to accept or require treatment under internal rules.

Rationale must be recorded if the organization accepts a high risk or departs from the assessment team's recommendation. The decision must be made by the appropriate authority level, with an expiration date or review conditions if suitable. The fact that a technical team cannot remediate immediately does not automatically mean the organization has accepted the risk.

## 10. When is reassessment needed?

Risk assessment is not performed only once at the start of a project. It must be revisited when changes occur that could alter the scenario, likelihood, impact, or control effectiveness, such as:

- Deploying a new system, application, data set, or service.
- Changing architecture, configuration, connectivity, or access permissions.
- Changing vendors, subcontractors, or service terms.
- Emergence of critical vulnerabilities, new attack methods, or relevant threat intelligence.
- Occurrence of an incident, near miss, or new audit finding.
- Changes in regulations, contracts, business objectives, or risk appetite.
- Controls failing to meet requirements, losing effectiveness, or no longer covering the scope.

The organization should also establish periodic review cycles based on the criticality and rate of change of the scope. Essential services or rapidly changing environments typically need to be reviewed more frequently than stable, low-impact systems.

## 11. Common mistakes in risk assessment

- **Scoring before defining the scenario:** causes team members to assess different events while recording a single shared risk level. Describe the asset, event, and consequence clearly first.
- **Unaligned criteria:** the same "high" level is understood differently by each person. Define scales, timeframes, and escalation conditions.
- **Looking only at the score:** a composite score can obscure a particularly severe impact or mandatory obligation. Examine component scores and qualitative criteria.
- **Counting planned controls as existing controls:** artificially lowers the risk level. Count only controls that are implemented and backed by appropriate evidence.
- **Using stale data or unstated assumptions:** causes results not to reflect current context. Record data sources, timestamps, and confidence levels.
- **Equating assessment with treatment:** proposing measures does not replace analyzing and comparing against criteria. A separate decision step and assignment of accountability are required.
- **Not identifying an owner:** leaves the risk unmonitored and acceptance decisions without clear authority.
- **Not reassessing:** allows scores and decisions to continue being used even though systems or threats have changed.

## 12. Applied exercise

A university uses a learning management system to store student information, academic records, and teaching materials. The system is operated on a cloud platform. Faculty and students access it over the Internet; administrator accounts are managed by a small team. The system has backups, but recovery has not been tested in six months. During course registration, the system must serve high traffic volumes.

**Requirements:**

1. Identify the scope, objectives, and at least two critical dependencies of the system.
2. Write two risk scenarios: one affecting data confidentiality or integrity, and one affecting availability.
3. For each scenario, state the source, cause, event, and consequences.
4. Propose likelihood and impact rating scales, explaining the criteria for each selected level.
5. Identify which existing controls need verification and what evidence must be collected.
6. Compare the results against the university's assumed acceptance criteria and propose next steps.

**Analysis hints:**

- Objectives may include protecting student records and academic results, and maintaining timely course registration capability.
- A confidentiality or integrity scenario may involve a compromised administrator account, overly broad access permissions, or unauthorized data modification.
- An availability scenario may involve overload during course registration or cloud platform disruption.
- Evidence to examine includes permission configurations, authentication status, access logs, infrastructure capacity, service level commitments, load test results, and recovery test records.
- If the university places strict requirements on registration deadlines, downtime can have a major impact even without data exposure.

## Key Takeaways

- Risk assessment comprises risk identification, risk analysis, and risk evaluation against defined criteria.
- Identification describes scenarios; analysis examines likelihood, impact, controls, and uncertainty; evaluation compares results against criteria to determine acceptance and priority.
- Scope, context, and criteria must be clear before analysis so results are consistent and explainable.
- Rating scales are only supporting tools. Evidence, component scores, special impacts, and organizational obligations must be examined.
- Controls are counted only when implemented and supported by appropriate evidence of effectiveness.
- Results must include an owner, decision-maker, assumptions, evidence, and review timing.

Risk assessment provides the basis for governance decisions: selecting response measures, allocating resources, accepting residual risk, and tracking changes. When context or evidence changes, the organization must revisit the assessment so decisions remain aligned with objectives and risk appetite.
