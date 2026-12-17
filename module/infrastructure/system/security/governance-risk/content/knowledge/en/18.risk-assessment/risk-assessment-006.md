# Determining Inherent Risk

When assessing a risk, organizations often already have multiple protective measures in place, such as access controls, multi-factor authentication, backups, monitoring, and approval procedures. Looking only at the current state after applying these measures can lead an organization to underestimate the severity of the underlying scenario or fail to recognize which controls it relies upon to keep risk within acceptable limits.

**Inherent risk** is the level of risk of a scenario before accounting for the risk-modifying effect of controls or response activities. Determining inherent risk helps the organization understand the inherent nature and exposure level of an activity, asset, or service without crediting control effectiveness. Only afterward does the organization assess existing controls to determine residual risk.

In information security risk governance, this step establishes the foundation for comparing risks across assets, setting priorities, selecting controls, and justifying why a risk requires treatment. Inherent risk must be built from a concrete scenario tied to assets, objectives, causes, events, and impacts; it should not be merely a "high" label or a list of technical weaknesses.

## 1. What is inherent risk?

**Inherent risk** is the level of risk associated with an activity, asset, process, or scenario before accounting for the effectiveness of controls designed to prevent, detect, respond to, or reduce impact.

For example, an application storing customer data is accessible over the Internet. Before accounting for measures such as multi-factor authentication, least privilege, encryption, monitoring, and security testing, account compromise could lead to unauthorized access and data exposure. The risk level before considering those measures forms the basis for determining inherent risk.

Inherent risk answers the question: **Without crediting the risk-reducing effect of controls, how likely is this scenario to occur and how severe would its impact be?**

### Distinguishing inherent risk, residual risk, and target risk

| Concept | Meaning | Core Question |
|---|---|---|
| Inherent risk | Risk level before accounting for control effectiveness | What level of exposure does the activity or scenario itself carry? |
| Residual risk | Risk level remaining after examining existing controls or implemented treatment measures | With controls genuinely operating, how much risk remains? |
| Target risk | Expected risk level after completing selected treatment measures | Once the treatment plan is complete, to what level does the organization expect risk to fall? |

Target risk is an intended goal, not a proven outcome. Only when measures are implemented and backed by evidence of effectiveness does the organization have grounds to update the residual risk assessment.

### Boundaries when determining inherent risk

To avoid confusion, agree on a consistent interpretation within the organization's assessment methodology:

- Do not deduct points or lower likelihood/impact levels of inherent risk due to existing controls such as MFA, backups, or monitoring.
- Still use understanding of operations, architecture, assets, environment, and context to describe the scenario realistically.
- Assess likelihood under conditions that exclude the effectiveness of relevant controls; do not assume every condition lacks all baseline structure if the organization's definition distinguishes other foundational factors.
- Assess impact according to plausible consequences to objectives, without lowering impact merely because the organization expects controls to prevent the event.
- Record assumptions, scope, and methodology clearly so others can understand and reproduce the assessment.

Some governance methodologies use slightly different naming or boundaries, such as distinguishing inherent risk from current risk prior to treatment plans. Organizations must therefore clearly define "inherent" in policy and use it consistently when aggregating reports.

## 2. Why determine inherent risk?

### Understanding baseline exposure

Inherent risk reveals what level of risk an activity itself can generate due to asset value, data sensitivity, connectivity, complexity, transaction volume, or impact upon disruption. This prevents underestimating a service simply because it currently has multiple defensive layers.

### Determining priorities and resources

Comparing inherent risk across systems lets the organization spot which assets carry high initial exposure and need suitable controls designed from the outset. A system processing sensitive data or supporting vital operations may require substantial investment even when current controls are operating well.

### Evaluating the role of controls

Comparing inherent risk with residual risk helps the organization understand how much controls contribute to risk reduction. If the gap is large, the organization must verify whether controls actually operate effectively and sustainably. If residual risk remains high, supplemental measures or operational changes must be considered.

### Supporting decisions aligned with risk appetite

Risk appetite defines the level of risk the organization is willing to accept. Inherent risk provides the baseline picture; residual risk serves as a critical basis for deciding whether the post-control state falls within approved limits.

### Providing a basis for accountability and improvement

Inherent risk records allow managers, risk/GRC functions, and auditors to understand how scenarios were defined, how likelihood and impact were assessed, and why measures were chosen. When context changes, the organization can reassess from the same baseline.

## 3. Required inputs prior to assessment

Inherent risk should not be scored from a brief phrase like "risk of data loss." Sufficient information must be gathered to understand context, assets, and the scenario.

| Input Category | Content to Identify | Example |
|---|---|---|
| Business objectives | Service or outcome the organization must sustain | Providing continuous payment service |
| Assets and services | Systems, data, applications, infrastructure, and owners | Customer database, CRM application |
| Data classification | Sensitivity level, confidentiality, integrity, and availability needs | Identity data, transaction history |
| Scope and dependencies | Users, connections, vendors, APIs, locations, and related systems | Internet access, identity service, and cloud provider |
| Threats | Sources or situations capable of initiating an event | Account takeover, software fault, vendor outage |
| Weaknesses or vulnerabilities | Conditions making events plausible or consequences more severe | Overly broad privileges, lack of zoning, design flaws, single dependencies |
| History and trends | Incidents, errors, alerts, changes, and industry data | Anomalous login incidents or recurring outages |
| Obligations and limits | Laws, regulations, contracts, SLAs, and internal requirements | Incident notification deadlines, data retention rules |
| Assessment criteria | Likelihood, impact, risk level, and appetite scales | Approved 5x5 matrix |

Existing controls can be gathered for assessing residual risk in the subsequent step. When calculating inherent risk, separate control information to avoid inadvertently lowering scores prematurely.

## 4. Building the risk scenario before scoring

The assessment unit must describe the scenario concretely enough to determine likelihood and consequences. A common phrasing is:

**Due to [cause or condition], [risk event] may occur, leading to [impact on objectives].**

Example:

> Because the customer management application allows Internet access and user accounts may be compromised, an attacker could gain unauthorized access to customer data, leading to information exposure, disrupted request processing, and notification obligations.

The scenario should specify:

1. **Affected asset or objective:** which system, data, service, or process is critical?
2. **Cause/condition:** what makes the event plausible?
3. **Risk event:** what could happen to the asset or operation?
4. **Consequences:** what impact could the organization, customers, or stakeholders suffer?
5. **Scope and timeframe:** which systems, units, locations, and phases does the scenario cover?

### Distinguishing threat, vulnerability, and risk

| Component | Interpretation | Example |
|---|---|---|
| Threat | Source or actor capable of causing an adverse event | Attacker, human error, natural disaster, hardware failure |
| Vulnerability | Condition that can be exploited or increases likelihood/impact | Account lacking MFA, outdated software, misconfiguration |
| Event | What happens or could happen | Account is compromised and used to download data |
| Impact | Consequence to objectives | Data exposure, service outage, remediation cost |
| Risk | Effect of uncertainty on objectives, expressed via scenario and level | Likelihood of account compromise leading to customer data exposure |

A standalone weakness is not yet a complete risk description. It must be linked with threat, event, and consequence to assess properly.

## 5. Assessing inherent risk likelihood

**Likelihood** describes how probable the scenario is to occur within the defined assessment timeframe and scope, before accounting for control effectiveness.

Factors usable for assessment:

- Prevalence and capability of the threat.
- Asset exposure level, such as Internet access, partner connections, or user count.
- Number and severity of relevant weaknesses.
- Environmental complexity and error proneness.
- Frequency of changes, releases, or transaction processing.
- Incident history and relevant industry data.
- Exposure duration and opportunity for the event to occur.

The existence of a control like MFA or monitoring must not be used to lower likelihood in the inherent risk step. Instead, assess the scenario before control effects; then separately assess whether controls reduce likelihood when determining residual risk.

### Example qualitative likelihood scale

The scale below is illustrative only. Organizations must adapt descriptions, timeframes, and thresholds to their own data and approved methodology.

| Level | Label | Illustrative Interpretation |
|---:|---|---|
| 1 | Rare | Can occur only under exceptional circumstances; no significant indicators within assessment context |
| 2 | Unlikely | Could occur but uncommon; requires relatively specific conditions or event chains |
| 3 | Possible | Reasonable basis to occur within the assessment timeframe |
| 4 | Likely | Multiple favorable conditions or indicators suggest the event may occur |
| 5 | Almost certain | Event has occurred frequently or is nearly expected to occur under current conditions |

When using a qualitative scale, avoid assigning levels by intuition alone. Record bases such as incident history, exposure data, asset counts, threat trends, and assumptions.

## 6. Assessing inherent risk impact

**Impact** is the severity of consequences if the scenario occurs, before accounting for the mitigating effect of relevant controls. Impact must be assessed against organizational objectives and context, not solely technical damage.

Impact dimensions typically examined:

| Impact Dimension | Assessment Question |
|---|---|
| Operational | Which services or processes stop operating? How does outage duration affect operations? |
| Financial | Is there lost revenue, incurred costs, compensation, or asset loss? |
| Customer and reputation | Are rights, trust, experience, or customer counts affected? |
| Data | Is data exposed, lost, corrupted, or rendered inaccessible? |
| Legal and compliance | Are obligations, contracts, or notification deadlines violated? |
| Human safety | Could the incident affect human health or safety? |
| Strategic | Does it hinder objectives, growth plans, or competitiveness? |

### Example qualitative impact scale

| Level | Label | Illustrative Interpretation |
|---:|---|---|
| 1 | Negligible | Small, localized effect, resolved quickly within routine operations |
| 2 | Low | Limited disruption or loss, minor effect on customers and objectives |
| 3 | Moderate | Clear impact on a unit or customer group; requires coordinated remediation |
| 4 | High | Major impact on critical services, many customers, financials, or compliance obligations |
| 5 | Severe | Widespread or prolonged impact that may threaten vital objectives, human safety, or operational viability |

When multiple dimensions differ in level, the organization must establish an aggregation rule. It may use the maximum level, weights, or a specialized approved model. One should not pick different calculation methods across assessments, as doing so destroys comparability.

## 7. Rating inherent risk

After assessing likelihood and impact, the organization combines the two factors per the agreed methodology to determine the inherent risk level. A simple approach uses a 5x5 matrix; some organizations use weights, thresholds, or more complex quantitative models.

### Example 5x5 matrix

In this example, risk score = likelihood × impact. This is illustrative only, not a mandatory formula for every organization.

| Likelihood \ Impact | 1 – Negligible | 2 – Low | 3 – Moderate | 4 – High | 5 – Severe |
|---|---:|---:|---:|---:|---:|
| 5 – Almost certain | 5 | 10 | 15 | 20 | 25 |
| 4 – Likely | 4 | 8 | 12 | 16 | 20 |
| 3 – Possible | 3 | 6 | 9 | 12 | 15 |
| 2 – Unlikely | 2 | 4 | 6 | 8 | 10 |
| 1 – Rare | 1 | 2 | 3 | 4 | 5 |

Example illustrative thresholds:

| Score | Illustrative Classification Level |
|---:|---|
| 1–4 | Low |
| 5–9 | Medium |
| 10–16 | High |
| 17–25 | Very High |

Thresholds must be calibrated to the organization's risk appetite, objectives, and requirements. A risk with severe impact on human safety or mandatory obligations may require special handling even if multiplication yields a modest composite score.

### Do not let scores replace judgment

Scores support comparison and prioritization, yet cannot capture every attribute of a scenario. Two risks with the same score may differ in onset speed, blast radius, uncertainty, detectability, and dependencies. Records must retain scenario descriptions, rationale, assumptions, and factors that could alter decisions.

## 8. Qualitative, semi-quantitative, and quantitative approaches

Organizations may select approaches depending on data, maturity, complexity, and decision needs.

| Approach | How It Works | Advantages | Limitations |
|---|---|---|---|
| Qualitative | Uses descriptions such as low, medium, high, very high per clear criteria | Easy to deploy when data is scarce; convenient for business discussion | May depend on subjective judgment if criteria are uncalibrated |
| Semi-quantitative | Assigns scores via scales, matrices, or weights | Easy to aggregate, compare, and report | Scores are ordinal proxies; arithmetic does not necessarily reflect true probability or loss |
| Quantitative | Estimates probability/frequency and loss using data, models, or scenarios | Supports cost analysis, loss sizing, and investment choices | Requires data, assumptions, and modeling capability; results may be highly sensitive to inputs |

Not every risk requires a quantitative model. With limited data, qualitative assessment with clear criteria and proper evidence can be more useful than a falsely precise number. For major investment decisions or comparing multiple financial scenarios, quantitative models can add perspective.

## 9. Process for determining inherent risk

A practical process can be executed in eight steps:

### Step 1: Define objectives and scope

Clarify decisions to support, services or assets assessed, accountable units, assessment timeframe, and stakeholders. Identify approved criteria and risk appetite.

### Step 2: Understand assets and context

Gather asset inventories, data classifications, architecture diagrams, data flows, vendor dependencies, users, and operational objectives. If asset information is incomplete, note limitations and the party responsible for supplementing it.

### Step 3: Identify sources and scenarios

Examine threats, weaknesses, changes, past incidents, and operating conditions. Write scenarios following the cause–event–impact structure, avoiding merely listing weaknesses.

### Step 4: Determine pre-control likelihood

Assess occurrence likelihood based on exposure, trends, history, technology characteristics, and scenario conditions. Do not reduce the rating for control effects.

### Step 5: Determine pre-control impact

Assess consequences across operations, data, customers, financials, legal, human safety, and strategic goals. Clearly identify the driving impact dimension.

### Step 6: Rate and verify consistency

Apply the approved matrix or methodology. Cross-check similar scenarios, verify assumptions, and require subject matter review when risk levels are high or disagreements arise.

### Step 7: Record and confirm

Save the scenario, assets, owner, likelihood/impact rationale, score or classification level, assumptions, assessment date, and participants. The risk owner confirms suitability within their scope of accountability.

### Step 8: Transition to control and residual risk assessment

After locking inherent risk, identify relevant controls, assess design and operation, and only then estimate residual risk. Compare results against appetite and decide to treat, accept, or escalate.

## 10. Practical example: risk of customer data exposure from an online application

An enterprise operates an online application storing customer identity information and transaction history. The application has many users, is accessed via the Internet, and integrates with an external authentication service.

### Defining the scenario

> Because the application processes valuable customer data and is accessible from the Internet, user accounts or active sessions could be hijacked, leading to unauthorized access and data exfiltration, harming customers, reputation, and the organization's compliance obligations.

### Inherent risk assessment

Suppose the organization uses the 1–5 scale and illustrative matrix above. Before accounting for controls, the assessment team determines:

| Component | Illustrative Rating | Basis |
|---|---|---|
| Asset | Application and customer data | Valuable data directly tied to customers |
| Cause/condition | Internet exposure, user accounts, and external integrations | Multiple access points and dependencies exist |
| Event | Account or session hijacked; data accessed without authorization | Plausible scenario in an online service environment |
| Key impact | Data exposure, customer harm, handling costs, and notification obligations | Sensitive data and potentially large customer scope |
| Likelihood | 4 – Likely | Assumes significant exposure and broad attack surface; must confirm with real data |
| Impact | 5 – Severe | Consequences could affect many customers and create substantial obligations |
| Inherent score | 20 – Very High per illustrative thresholds | 4 × 5 = 20 |

The score of 20 merely illustrates applying a hypothetical matrix. Real organizations must use approved criteria and data; this score must not be copied when context differs.

### Control assessment and residual risk

In the next step, the organization examines multi-factor authentication, session management, permission limits, encryption, access monitoring, anomalous download detection, and response procedures. Each control must be evaluated on design, coverage, and operating evidence. If MFA applies only to administrators and not to user accounts authorized to view large datasets, the control cannot be considered to cover the entire scenario.

Only after evaluating control effectiveness does the organization determine residual likelihood and impact. If residual risk still exceeds appetite, the risk owner must add measures, alter service delivery, or escalate to an authorized decision-maker. Having controls does not automatically make risk low.

## 11. Pitfalls to avoid when determining inherent risk

- **Deducting control points prematurely:** lowering likelihood for MFA or lowering impact for backups during the inherent risk step, blurring the boundary with residual risk.
- **Overly generic risk descriptions:** "information security risk" fails to specify concrete events, assets, and consequences.
- **Confusing weaknesses with risks:** "missing patches" is a condition or gap; describe plausible events and impacts.
- **Scoring without basis:** picking level 4 or 5 merely because it feels severe without data, assumptions, or criteria.
- **Assessing only one impact dimension:** overlooking customers, legal obligations, human safety, or strategic impacts.
- **Failing to define timeframe:** unclear whether likelihood is assessed for a month, year, or system lifecycle.
- **Double-counting scenarios:** recording the same event as multiple separate risks without relationships or a primary record.
- **Letting unverified controls skew ratings:** assuming implemented measures are effective without evidence.
- **Treating scores as absolute truth:** failing to record uncertainty, assumptions, data limitations, and differing viewpoints.
- **Failing to review when context shifts:** assets, threats, scale, or obligations change while the rating remains frozen.

## 12. Roles and responsibilities

Determining inherent risk requires input from people who understand operations, assets, technology, and risk governance methodology.

| Role | Typical Responsibilities |
|---|---|
| Asset / service owner | Provide context, asset value, scope, objectives, and business impact |
| Risk owner | Coordinate assessment, confirm scenarios, review risk levels, and hold accountability for response plans within authority |
| Technology / operations team | Provide architecture, configurations, dependencies, incidents, and technical details |
| Information security | Advise on threats, weaknesses, security impacts, and control measures |
| Risk / GRC | Maintain methodology, scales, taxonomy, consistency checks, and result aggregation |
| Compliance / legal | Identify obligations and compliance impacts tied to the scenario |
| Executive leadership / authorized level | Approve criteria, appetite, and decisions on risks exceeding limits |
| Internal audit | Independently evaluate design and operation of the risk governance process within audit scope |

The risk owner must confirm the assessment, yet should not unilaterally alter scales or lower risk ratings to fit unit execution capacity. The risk/GRC function can challenge and guide methodology; risk acceptance authority must belong to an authorized party.

## 13. Records and evidence to retain

An inherent risk record may include:

- Risk ID, assessment date, version, and scope.
- Related objectives, assets, services, data, and owners.
- Taxonomy domain and associated tags.
- Description of causes, events, and impacts.
- Threats, weaknesses, and supporting information sources.
- Assessment timeframe and assumptions.
- Likelihood and impact scores with rationale for each.
- Rating methodology, thresholds, and inherent risk outcome.
- Assessor, reviewer, and risk owner confirmation.
- Controls to assess in the next step and references to relevant evidence.

Records must preserve change history, data sources, updaters, and related decisions. Architecture documents, vulnerability details, or incident data may be sensitive and thus require classification and restricted access. Do not retain data beyond assessment needs.

## 14. Reviewing and updating inherent risk

Inherent risk is not a fixed number across the entire asset lifecycle. It must be revisited when:

- A service or process changes purpose, scale, or criticality.
- New data types arrive or data is reclassified.
- The system connects additional users, APIs, vendors, or external environments.
- New threats, weaknesses, or attack methods emerge.
- Incidents or indicators show prior assumptions no longer hold.
- The organization changes markets, obligations, contracts, or risk appetite.
- A prior assessment is found to lack data or have misclassifications.

When updating, retain the previous version and record the reason for change to explain trends. If changes affect only control effectiveness while the underlying scenario remains unchanged, residual risk may shift while inherent risk stays constant. If context, threats, or impact change, inherent risk must also be reassessed.

## 15. Alignment with frameworks and standards

Governance frameworks and standards provide methodologies for organizations to assess and treat risks:

- **ISO/IEC 27001** requires organizations to establish and maintain an information security risk assessment and treatment process with consistent criteria; determining inherent risk can form part of internal methodology to understand pre-control exposure.
- **ISO/IEC 27005** provides guidance on information security risk management, supporting context establishment, risk identification, analysis, evaluation, and treatment.
- **NIST SP 800-30** guides risk assessment, including analyzing threats, vulnerabilities, likelihood, and impact. These concepts support scenario building and assessing risk levels before examining treatment measures.
- **NIST Cybersecurity Framework 2.0** supports governing and prioritizing cybersecurity risks aligned with context, objectives, and risk profiles.
- **COBIT** helps align IT governance and management goals with enterprise objectives, accountability, and monitoring.

Reference frameworks do not force every organization to use the same inherent risk scale or scoring formula. Organizations must establish definitions, criteria, thresholds, and evidence retention suited to their operations.

## Conclusion

Determining inherent risk helps an organization understand the exposure level of an activity or scenario before accounting for the effectiveness of controls. To make assessments meaningful, start from objectives and assets, describe cause–event–impact, determine likelihood and impact against consistent criteria, and record rationale and assumptions.

Only after locking inherent risk does the organization evaluate control design and effectiveness to determine residual risk, compare against appetite, and select response options. Separating these two steps prevents underestimating baseline exposure, clarifies the value of controls, and creates a transparent basis for information security risk governance decisions.
