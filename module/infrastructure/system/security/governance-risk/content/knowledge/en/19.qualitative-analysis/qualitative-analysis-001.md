# Qualitative risk assessment

## 1. What is qualitative risk assessment?

**Qualitative risk assessment** is a way of analyzing and rating risk levels using criteria-based descriptions, such as Very Low, Low, Medium, High, and Very High. Instead of requiring an exact probability or loss figure, this method uses the knowledge of responsible personnel, available data, operational context, and agreed rating scales to produce an assessment that can be explained and reviewed.

In information security risk management, organizations often need to assess many situations when historical data is scarce, losses are difficult to convert into monetary terms, or threats change rapidly. Qualitative assessment helps stakeholders communicate in a common language, identify risks that need prioritization, select treatment options, and determine when escalation for decision-making is required.

For example, instead of concluding “the probability of a data leak is 17.4%”, an assessment team can rate likelihood as **Medium** because the system is Internet-facing and has had misconfiguration alerts in the past, but now has strong authentication and monitoring in place. Impact can be rated **High** because the data contains customer information and an incident could disrupt services and trigger handling obligations. This assessment is useful when the rationale and criteria are clearly documented.

In the **SECURITY_GOVERNANCE_RISK** module, qualitative assessment helps connect risk scenarios with risk appetite, response decisions, and residual risk tracking. Results need to help managers understand which risks require action, who is accountable, what evidence is needed, and which decisions require approval.

## 2. When should the qualitative method be used?

Qualitative assessment is suitable when:

- The organization does not yet have sufficiently reliable data to estimate probability or loss numerically.
- Multiple types of consequences are difficult to convert into a single unit, such as service disruption, loss of trust, compliance breaches, and impacts on human safety.
- A large portfolio of scenarios needs to be screened to identify cases requiring deeper analysis.
- Assessment participants come from multiple units and need a set of criteria that is easy to understand and apply.
- A rapid assessment is needed for a change, vendor, project, or new incident.
- It is necessary to communicate with leadership about priorities and risk acceptance levels without creating false precision.

The qualitative method also has limitations. Results depend on the quality of criteria, input information, and the judgment of the assessors. Two teams may assign different ratings if they interpret the level descriptions differently. Therefore, the organization needs to calibrate shared understanding, document evidence, and state the level of uncertainty.

When making major investment decisions, comparing multiple options, or estimating financial losses, the organization may need supplementary quantitative or semi-quantitative analysis. It is possible to start with qualitative assessment to identify critical scenarios, and then collect data for cases that need deeper analysis.

## 3. Distinguishing qualitative, semi-quantitative, and quantitative approaches

The three approaches can be combined, but the meaning of the results must be properly understood.

| Approach | Representation | Example | Key considerations |
|---|---|---|---|
| Qualitative | Labels and criteria-based descriptions | Likelihood: Medium; Impact: High | Depends on level definitions and evidence-based judgment |
| Semi-quantitative | Ordinal scores or conventional scales | Likelihood: 3/5; Impact: 4/5 | Scores represent rank order or prioritization rules, not automatically actual probability or loss |
| Quantitative | Probability, frequency, duration, or loss values estimated using data and models | Expected frequency, annual loss range | Requires appropriate data, assumptions, models, and sensitivity analysis |

A rating table using numbers 1 to 5 can still be qualitative or semi-quantitative if the numbers only represent descriptive levels. Attaching numbers to labels does not turn a judgment into a probability measurement. Ordinal levels should not be added, subtracted, or multiplied and interpreted as mathematical quantities unless the methodology specifies and explains that operation.

## 4. Concepts to align on before assessment

### 4.1. Risk scenario

A risk scenario describes a situation that could occur, including the cause or risk source, the event, and the consequence for objectives. The assessment should be tied to a sufficiently specific scenario. The statement “the system has cybersecurity risk” is too broad to determine likelihood and impact.

A clearer example: “Because a vendor administrator account is compromised and remote support connections are not adequately restricted, an unauthorized person could access the order-processing server, disrupting services and affecting revenue.”

### 4.2. Likelihood

Likelihood is a judgment about how probable it is for a scenario to occur within a **defined timeframe and scope**. Assessors may consider the frequency of similar events, exposure level, actor capability and opportunity, vulnerabilities, operating conditions, environmental changes, and control effectiveness.

Likelihood should not be assessed without specifying a timeframe. A scenario may have low likelihood over one month but become significant over three years. It is also necessary to distinguish the frequency of a single event from the likelihood that a complete chain of events leads to the final consequence.

### 4.3. Impact

Impact is the severity of consequences if the scenario occurs. In information security, impact may relate to:

- **Confidentiality:** data is accessed, disclosed, or used without authorization.
- **Integrity:** data, transactions, or configurations are altered or destroyed.
- **Availability:** services or data cannot be used when needed.
- **Privacy and obligations:** effects on individuals, contracts, laws, or internal regulations.
- **Operational and financial:** process disruption, revenue loss, and investigation and recovery costs.
- **Reputation and strategy:** erosion of trust, loss of business opportunities, or hindrance to long-term objectives.
- **Human safety:** impacts on health or safety if the system supports essential operations.

Not every scenario affects all dimensions. Identify the relevant impact dimensions and use consistent criteria to assign ratings.

### 4.4. Existing controls

Existing controls are measures currently deployed to prevent, detect, respond to, or reduce consequences. Scope, how they operate, and evidence of effectiveness must be evaluated. A published policy, a purchased tool, or an unimplemented plan is not sufficient to prove that risk has been reduced.

### 4.5. Inherent risk, current risk, and residual risk

- **Inherent risk:** the level of risk before accounting for the effect of controls.
- **Current risk:** the level of risk under conditions where existing controls are actually operating.
- **Residual risk:** the portion of risk that remains after treatment measures have been implemented or after a risk acceptance decision.

Some methodologies use different terminology or calculation methods. The organization must define these clearly in its internal methodology and use them consistently. Risk levels must not be reduced merely because a treatment plan exists; reassessment is required once measures are implemented and backed by evidence.

## 5. Establishing assessment criteria

Before scoring a scenario, the organization needs to agree on criteria. If each team interprets “High” in its own way, aggregated results will be difficult to compare.

At a minimum, a set of criteria should define:

1. Objectives, risk types, and scope being assessed.
2. Timeframe used to consider likelihood.
3. Impact dimensions to be considered and criteria for each dimension.
4. Classification levels and observable descriptions for each level.
5. How likelihood and impact are combined to determine the risk level.
6. Escalation rules, exceptions, and cases requiring mandatory treatment under obligations.
7. Approval roles, assessors, and evidence retention requirements.

Criteria should reflect the organization's actual scale, industry, criticality, and obligations. A given level of disruption may be severe for a payment service but less severe for an internal information page. Therefore, impact descriptions should be tied to operational thresholds and organizational objectives.

## 6. Building a likelihood scale

The example below uses five levels. The organization may adjust the number of levels and descriptions, but should keep a consistent reference timeframe.

| Level | Label | Illustrative description over 12 months |
|---|---|---|
| 1 | Very Low | Could only occur under exceptional conditions; no significant indicators and multiple necessary conditions are unlikely to occur simultaneously |
| 2 | Low | Could occur but is uncommon; requires some uncommon conditions or multiple effective barriers exist |
| 3 | Medium | Likely to occur under current conditions; significant indicators, precedent, or favorable conditions exist |
| 4 | High | Likely to occur multiple times or clear indicators have emerged; favorable conditions are present |
| 5 | Very High | Ongoing, recurring frequently, or almost certain to appear if current conditions continue |

These descriptions are examples, not a standard frequency applicable to every organization. For each level, assessors should record supporting rationale such as incident history, testing results, alerts, exposure levels, industry intelligence, or expert judgment.

### 6.1. Supporting questions for assessing likelihood

- Have similar events occurred in the organization or in the industry?
- To what extent is the asset exposed to the risk source?
- Does the threat actor have the motivation, capability, and opportunity to act?
- What weaknesses or favorable conditions currently exist?
- Are preventive controls fully deployed and operating effectively?
- Are there changes that increase or decrease likelihood within the assessment timeframe?
- Is the data used sufficient, current, and representative of the scope under review?

When historical data is unavailable, state clearly which experts, assumptions, or reference information the judgment relies on. Lack of data does not equate to low likelihood.

## 7. Building an impact scale

Impact should be assessed across multiple dimensions aligned with objectives. The following table illustrates a five-level scale for operations and services; the organization needs to add specific thresholds based on its context.

| Level | Label | Illustrative description |
|---|---|---|
| 1 | Very Low | Minor, localized impact; handled with routine resources; does not delay important objectives |
| 2 | Low | Limited disruption or loss; can be handled by a single team; minor impact on customers or obligations |
| 3 | Medium | Significant impact on a process or customer group; requires cross-unit coordination; clear remediation cost and effort |
| 4 | High | Disruption of a critical service, affecting multiple units or many customers; may trigger reporting obligations, major costs, or significant reputational harm |
| 5 | Very High | Severe or prolonged impact on core operations, multiple customer groups, human safety, critical obligations, or ability to achieve strategic objectives |

### 7.1. Using thresholds by impact dimension

To avoid overly generic assessments, the organization can establish specific criteria for each dimension:

| Impact dimension | Question | Examples of thresholds to define |
|---|---|---|
| Confidentiality and privacy | What type of data is exposed? How many individuals or records may be affected? | Data classification, number of individuals, sensitivity level, and notification obligations |
| Integrity | Which transactions or decisions could be distorted? | Number of transactions, ability to detect and restore accurate data |
| Availability | Which services are disrupted and for how long? | Downtime compared to RTO, number of affected users and processes |
| Financial | What level of loss and remediation cost may occur? | Cost range, affected revenue, and response budget |
| Compliance and contractual | Which obligations may not be met? | Severity of breach, reporting deadlines, clauses, and applicable consequences |
| Reputation and strategy | What trust or objectives may be affected? | Customer scope, trust recovery time, delayed business objectives |
| Human safety | Is there a risk of harm to users or staff? | Severity level, intervention capability, and relevant safety requirements |

If impact dimensions have different levels, record each dimension. The rule for selecting the overall level must be defined in advance—for example, using the most severe dimension or using priority criteria for mandatory obligations and human safety. One should not arbitrarily take an average to downplay a severe impact.

## 8. Combining likelihood and impact into a risk level

A risk matrix helps translate two assessments into an overall priority level. The matrix below is illustrative only; the organization needs to approve zoning and exception rules appropriate to its risk appetite.

| Likelihood \ Impact | 1 Very Low | 2 Low | 3 Medium | 4 High | 5 Very High |
|---|---|---|---|---|---|
| **5 Very High** | Medium | High | High | Very High | Very High |
| **4 High** | Low | Medium | High | High | Very High |
| **3 Medium** | Low | Medium | Medium | High | High |
| **2 Low** | Low | Low | Medium | Medium | High |
| **1 Very Low** | Low | Low | Low | Medium | Medium |

For example, a scenario with likelihood at level 3 and impact at level 4 is rated **High** according to the illustrative matrix. This label is the result of the selected classification rule; it does not mean probability equals 3/5 or loss equals a specific quantity.

### 8.1. Prioritization and escalation rules

The matrix should not be the sole basis for decision-making. The organization may specify cases that require escalation or special review, such as:

- Potential impact on human life, health, or safety.
- Risk of breaching legal, contractual, or mandatory requirements.
- Impact on essential services, critical systems, or large volumes of sensitive data.
- Risk exceeding the risk appetite approved by leadership.
- Indicators of an ongoing event or failure of a critical control.

These cases may require reporting even when the matrix score is not at the highest level. Conversely, a risk rated Low still requires monitoring if it is trending upward or could accumulate into a major impact.

## 9. Process for conducting a qualitative assessment

This can be carried out in the following eight steps for a scenario or risk group.

### Step 1. Define scope and objectives

State clearly the systems, data, processes, units, services, and timeframe being assessed. Identify which objectives need protection and who will use the assessment results.

### Step 2. Describe the scenario

Write the scenario following a cause, event, and consequence relationship. If multiple pathways lead to different consequences, split them into separate scenarios for appropriate assessment.

### Step 3. Gather information and evidence

Review asset inventories, data flow diagrams, incident history, test results, vulnerabilities, logs, vendor records, contracts, procedures, and input from operators. State clearly which information is verified, which is assumed, and which data is missing.

### Step 4. Assess existing controls

Identify preventive, detective, responsive, and recovery controls. Check applicability scope, compliance level, operating frequency, and evidence of effectiveness. If a control has not been verified, document the limitations of the judgment.

### Step 5. Rate likelihood

Use the agreed scale and reference timeframe. Record the rating along with rationale, data, and assumptions. If assessors disagree, document the differing viewpoints and rationales before reaching consensus or escalating.

### Step 6. Rate impact

Assess each relevant impact dimension. Consider direct impact, cascading impact, downtime duration, customer scope, obligations, and recovery capability. Document clearly which criterion determines the overall level.

### Step 7. Determine risk level and compare against appetite

Use the approved matrix or rules to determine the risk level. Compare results against risk appetite and acceptance thresholds. Determine which risks require mitigation, avoidance, sharing, acceptance, or escalation.

### Step 8. Document decisions and review schedule

Record the assessor, risk owner, approver, actions, deadlines, monitoring metrics, and additional evidence required. Set a review schedule or re-assessment triggers when context changes.

```mermaid
flowchart TD
    A[Define scope and objectives] --> B[Describe risk scenario]
    B --> C[Gather data and evidence]
    C --> D[Assess existing controls]
    D --> E[Rate likelihood]
    D --> F[Rate impact]
    E --> G[Combine using approved matrix]
    F --> G
    G --> H[Compare with appetite and thresholds]
    H --> I[Decide treatment, assign ownership, and review]
```

## 10. Practical example: assessing customer data exposure risk

### 10.1. Context and scenario

An enterprise uses a cloud storage platform to store customer records and share data with customer support. Operations discovered that some folders had previously been configured with broad sharing permissions. The system currently has multi-factor authentication for administrator accounts, access logs, and permission-change alerts, but there is no evidence showing that all folders have been reviewed recently.

**Scenario:** Because the sharing configuration of a folder containing customer data is broadened beyond business need and the permission review process does not provide full coverage, an unauthorized person could access or download the data. This could expose personal information, trigger investigations, complaint handling, notification obligations, and erode customer trust.

### 10.2. Assessing likelihood

The assessment team selects level **3 – Medium** over 12 months based on the illustrative scale, supported by these observations:

- Folders previously configured with broad sharing were found, showing that favorable conditions have appeared.
- Data is accessed through an Internet-connected platform, so exposure scope must be considered.
- MFA for administrator accounts and permission-change alerts partially reduce the likelihood of unauthorized access.
- There is no evidence of complete reviews across all folders, so control effectiveness cannot yet be fully confirmed.

Level 3 is an illustrative judgment. The team needs to verify actual configurations, access logs, folder scope, and alert-handling history before approving the assessment.

### 10.3. Assessing impact

The assessment team selects level **4 – High** based on the illustrative scale because the data may contain personal information and transaction records, and an incident could affect many customers, triggering investigation, remediation, and obligations under applicable regulations or contracts.

| Impact dimension | Illustrative assessment | Level |
|---|---|---|
| Confidentiality and privacy | Could expose personal data of many customers | High |
| Integrity | No indication that data is altered in this scenario | Low to Medium, needs verification |
| Availability | May need to restrict sharing or temporarily suspend part of the service for investigation | Medium |
| Financial and operational | Incurs investigation, notification, customer support, and remediation costs | High |
| Compliance and reputation | May trigger handling obligations and loss of trust | High |

Under the rule of selecting the most severe dimension assumed for this example, the overall impact level is **High**. The organization needs to verify actual obligations and data scope to confirm.

### 10.4. Determining risk level and treatment

With Medium likelihood and High impact, the example matrix rates the risk as **High**. The risk owner may be the customer data service owner; control owners include the platform administration team, identity management, and data protection function according to organizational structure.

Possible actions include restricting sharing to authenticated identities, periodic access permission reviews, public-link alerting, log checks, and setting expiration times for sharing links. Evidence to retain includes sharing configurations, folder lists, access logs, permission review records, alerts, and exception-handling records.

After actions are implemented and verified, the team reassesses residual likelihood and impact. If sharing permissions have been narrowed but external copies of data still exist or it has not been determined who accessed the data, residual impact may remain high. Impact should not be automatically lowered merely because the misconfiguration has been closed.

## 11. Calibrating assessments across teams

Qualitative assessments can vary across assessors. Calibration helps reduce discrepancies caused by interpretation and produces comparable results.

### 11.1. Using benchmark examples

The organization should build a set of agreed sample scenarios accompanied by evidence and reference ratings. During training, teams independently assess the same situation, then compare their reasons for choosing ratings. The goal is to align understanding of criteria, not to force everyone to pick the same rating regardless of evidence.

### 11.2. Documenting rationales and disagreements

When two teams produce different ratings, identify the cause: different scope, different assumptions, different timeframes, different data, or different interpretations of the scale. Record key viewpoints and the authorized person who decides the final classification.

### 11.3. Separating risk level from confidence

The risk level reflects judgment on likelihood and impact. **Assessment confidence** reflects the completeness and reliability of evidence, data, and assumptions. These two factors must be recorded separately.

For example, a scenario may be rated High while confidence is only Medium because complete logs are not yet available. That does not mean the risk is automatically lower; it indicates the organization needs to collect more information and may apply precautionary measures while awaiting verification.

An illustrative confidence scale:

| Level | Description |
|---|---|
| High | Up-to-date, verifiable data, appropriate scope, and supported by multiple independent sources |
| Medium | Relevant evidence exists, but assumptions or gaps remain that need verification |
| Low | Insufficient data, unverified sources, or assessment relies primarily on expert judgment |

## 12. Common biases and errors

| Error or bias | Manifestation | Mitigation |
|---|---|---|
| Recency bias | A recent incident causes all similar risks to be rated too high | Consider multi-period data and specific context |
| Overconfidence | Rating based on personal experience without recording assumptions | Require evidence, challenge/review, and confidence level |
| Under-rating due to missing data | No recorded incidents leads to rating likelihood very low | Examine exposure level, industry intelligence, and incident logging quality |
| Bundling multiple scenarios | One generic risk label obscures different consequences | Separate scenarios by pathway and affected objective |
| Using vague scales | Different people interpret “High” differently | Write observable descriptions and thresholds for each level |
| Confusing scores with probabilities | Interpreting 4/5 as an 80% probability | State clearly that scores are ordinal or prioritization conventions |
| Considering paper controls only | Assuming a control is effective because a policy exists | Verify scope, operation, and evidence |
| Averaging impact dimensions | A severe consequence is masked by low dimensions | Define the overall selection rule and exceptions in advance |
| Lowering risk before actions complete | A plan is treated as an active control | Reassess only after implementation and verification |

## 13. Documenting assessment results

An assessment record must enable others to understand the scenario, rating rationale, decisions, and missing information. The following structure can be used to standardize records.

```yaml
assessment_id: QRA-EXAMPLE-01
risk_id: RSK-CUSTOMER-DATA-01
title: Unauthorized access to folder containing customer data
scope: Storage platform and customer record sharing process
assessment_period: 12 months
scenario: >-
  Due to broad sharing configuration and incomplete coverage of the permission review process,
  unauthorized individuals could access or download customer data.
likelihood:
  level: 3
  label: Medium
  rationale:
    - Found folders previously configured with broad sharing
    - Scope of permission reviews not yet fully confirmed
impact:
  level: 4
  label: High
  dimensions:
    confidentiality_privacy: High
    integrity: Needs verification
    availability: Medium
    financial_operational: High
    compliance_reputation: High
  aggregation_rule: Select most severe impact dimension per internal methodology
overall_rating: High
rating_basis: Organization-approved qualitative risk matrix
confidence: Medium
existing_controls:
  - MFA for administrator accounts
  - Access logs
  - Permission-change alerts
control_effectiveness: Folder review scope not yet fully verified
risk_owner: Customer data service owner
control_owners:
  - Platform administration team
  - Identity management team
evidence:
  - Sharing configuration
  - Access logs
  - Permission review records
assumptions:
  - Data in the folder contains customer information
actions:
  - Review and narrow sharing permissions
  - Check logs and address public links
review_trigger:
  - Detection of anomalous access
  - Change in data scope or sharing configuration
approval: Pending confirmation by authorized person
```

The levels and data in this example only illustrate how to document a record. When applying in practice, replace them with actual evidence, approved scales, accountable individuals, and authorized decisions. Do not include sensitive information in the record unless necessary; apply appropriate access controls and retention periods.

## 14. Roles and responsibilities

- **Risk owner:** ensures the scenario is assessed, explains the risk level, proposes treatment options, and monitors outcomes.
- **Asset or process owner:** provides business context, asset value, scope, and consequences.
- **Information security team:** supports analysis of threats, vulnerabilities, controls, and technical evidence.
- **Control owner:** confirms that controls are deployed, operating, and backed by appropriate evidence.
- **Risk management function:** maintains methodology, scales, calibration guidance, and consolidates results.
- **Authorized leadership:** reviews risks exceeding appetite, approves acceptance, or requires additional measures.
- **Internal audit or independent oversight function:** evaluates methodology compliance and process reliability within assigned scope.

Assessors may support analysis, but responsibility for accepting risk rests with the authorized person under the organization's governance mechanism. A team should not both self-assess and self-approve all exceptions without proper oversight.

## 15. Practical exercise

A company provides an online appointment booking service. The system stores customer contact information and appointment schedules. Operations discovered that the API server has an endpoint without rate limiting. Logs show many anomalous requests, though it has not yet been determined which data was accessed. The system has a web application firewall, log monitoring, and an incident handling procedure; however, off-hours alerts do not yet have consistent on-call coverage.

Perform the following tasks:

1. Write a risk scenario with a clear cause, event, and consequence.
2. Rate likelihood on a five-level scale and state the rationale.
3. Assess impact across at least three dimensions: confidentiality/privacy, availability, and reputation/operations.
4. Determine the risk level using the matrix agreed upon by the class or organization.
5. Record the assessment confidence level and the information requiring verification.
6. Propose actions, responsible parties, and evidence to collect.

**Analysis hint:** The scenario could be that a user or automated actor exploits the API endpoint to send a high volume of requests, retrieving data beyond intended needs or exhausting service resources. Anomalous logs are an indicator requiring investigation, though not yet sufficient to conclude a data leak occurred. Likelihood could be rated Medium or High depending on exposure level, log analysis results, and WAF effectiveness. Impact should consider customer count, data types, disruption potential, and applicable obligations. Confidence could be Medium or Low if logs are insufficient to determine scope. Initial actions include applying rate limiting, reviewing the endpoint, preserving logs, investigating anomalous requests, and establishing on-call alert coverage. The risk owner may be the service owner; control owners may be the API, operations, and information security monitoring teams.

## 16. Pre-approval checklist for an assessment

- [ ] Scope, objectives, and assessment timeframe are clear.
- [ ] Scenario describes cause, event, and consequence.
- [ ] Likelihood and impact scales are agreed upon by the organization.
- [ ] Likelihood level has supporting rationale and a reference timeframe.
- [ ] Impact is examined across relevant dimensions.
- [ ] Existing controls are evaluated based on operational status and evidence.
- [ ] Inherent, current, or residual risk is clearly identified.
- [ ] Matrix and escalation rules are applied consistently.
- [ ] Confidence, assumptions, and data gaps are recorded separately.
- [ ] Results are compared against risk appetite and acceptance thresholds.
- [ ] Risk owner, control owner, approver, and actions are identified.
- [ ] A review schedule or re-assessment trigger is in place.

## 17. Conclusion

Qualitative risk assessment uses criteria-based descriptive levels to analyze likelihood, impact, and priority of a scenario. This method is especially useful when quantitative data is limited or when risks need to be communicated across multiple units. Result quality depends on clear scenarios, appropriate scales, verifiable evidence, consistent calibration, and confidence documentation. When results are compared against risk appetite and tied to accountable owners, the organization has a solid basis for selecting responses and tracking residual risk to support governance and audit decisions.
